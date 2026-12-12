"""Strictly outcome-blind coverage check for the watcher-snapshot study.

Reads ONLY private ``reward-baselines-*`` releases from
``diegourda/polymarket-liquidity``:

* ``manifest-<stamp>.json`` and ``rewards-<stamp>.json.gz`` (cached outside any
  git work tree, SHA-256 verified against the poll manifest);
* ``books-<stamp>.json.gz`` streamed in memory ONLY (never written to disk),
  SHA-256 verified against the poll manifest, and reduced immediately by
  ``project_book_presence`` to presence and timing metadata ONLY:
    - top-level fetch epochs and condition/token request/missing counts;
    - per-book ``asset_id``, ``market`` (condition_id, if present), and
      ``received_at``.

NO price, size, bid, ask, spread, midpoint, level count, fill, or outcome value
is ever read, kept, printed, or written. The projected presence index is
validated through ``pmliq.watcher_snapshot_study.audit_poll_coverage_blind``,
which refuses any forbidden outcome key with ``BlindingError``.

Usage:
    python scripts/blind_watcher_coverage.py --cache /tmp/pml-watcher-cov \
        --out-json research/audits/watcher_coverage/coverage_summary.json
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import statistics
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pmliq.watcher_snapshot_study import (  # noqa: E402
    CONTAMINATION_SECONDS,
    HOUR_SECONDS,
    HOURLY_BRACKET_MAX_SECONDS,
    MIN_VALID_POLLS_IN_3,
    POST_PRIMARY_END_HOURS,
    POST_PRIMARY_START_HOURS,
    PRE_WINDOW_START_HOURS,
    audit_poll_coverage_blind,
    classify_rate_event,
    is_venue_wide_bracket,
    material_including_sponsor,
)
from scripts.blind_metadata_fetch import (  # noqa: E402
    BASELINE_PREFIX,
    PRIVATE,
    GitHub,
    credential,
    inside_git_work_tree,
    release_index,
)

# Only top-level presence/timing keys are ever inspected on a books-* archive.
BOOK_TOP_ALLOWLIST = (
    "fetched_at",
    "rewards_fetch_started_at",
    "rewards_fetch_finished_at",
    "rewards_fetch_finished_epoch",
    "books_fetch_started_at",
    "books_fetch_started_epoch",
    "books_fetch_finished_at",
    "books_fetch_finished_epoch",
    "conditions_requested",
    "conditions_with_tokens",
    "tokens_requested",
)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def project_book_presence(raw_gzip: bytes) -> dict:
    """Reduce raw ``books-*.json.gz`` bytes in memory to presence + timing ONLY.

    Never accesses ``bids``, ``asks``, ``price``, ``size``, ``spread``, ``mid``,
    ``bids_levels_total``, ``asks_levels_total``, ``hash``, or ``timestamp``.
    """
    payload = json.loads(gzip.decompress(raw_gzip))
    out = {k: payload.get(k) for k in BOOK_TOP_ALLOWLIST}
    without_cond = payload.get("conditions_without_tokens") or []
    without_tok = payload.get("tokens_without_book") or []
    out["conditions_without_tokens_count"] = len(without_cond)
    out["tokens_without_book_count"] = len(without_tok)

    token_received: dict[str, float | None] = {}
    condition_token_counts: Counter[str] = Counter()
    for entry in payload.get("books") or []:
        if not isinstance(entry, dict):
            continue
        asset_id = entry.get("asset_id")
        if asset_id is not None:
            rec_at = entry.get("received_at")
            token_received[str(asset_id)] = (
                float(rec_at) if isinstance(rec_at, (int, float)) else None
            )
        cond = entry.get("market")
        if cond is not None:
            condition_token_counts[str(cond)] += 1

    out["tokens_present"] = len(token_received)
    out["conditions_with_both_tokens"] = sum(
        1 for n in condition_token_counts.values() if n >= 2
    )
    out["conditions_with_one_token_only"] = sum(
        1 for n in condition_token_counts.values() if n == 1
    )
    out["token_received_epochs"] = token_received
    out["condition_token_counts"] = dict(condition_token_counts)
    return out


def _quantiles(values: list[float]) -> dict:
    if not values:
        return dict(n=0, min=None, p10=None, median=None, p90=None, max=None)
    s = sorted(values)
    n = len(s)

    def pct(p: float) -> float:
        idx = p * (n - 1)
        lo = int(idx)
        hi = min(lo + 1, n - 1)
        frac = idx - lo
        return round(s[lo] * (1.0 - frac) + s[hi] * frac, 4)

    return dict(
        n=n,
        min=round(s[0], 4),
        p10=pct(0.10),
        median=round(statistics.median(s), 4),
        p90=pct(0.90),
        max=round(s[-1], 4),
    )


def _poll_epoch(fetched_at: str) -> float:
    return datetime.fromisoformat(fetched_at.replace("Z", "+00:00")).timestamp()


def _contamination_clean(
    cid: str,
    polls: list[tuple[float, dict[str, dict]]],
    idx_L: int,
    idx_t0: int,
) -> str:
    t_L, _ = polls[idx_L]
    t_0, _ = polls[idx_t0]
    start = t_L - CONTAMINATION_SECONDS
    end = t_0 + CONTAMINATION_SECONDS
    times = [p[0] for p in polls]
    pairs = list(zip(polls, polls[1:]))
    pre = [p for p in pairs if p[0][0] < t_L and p[1][0] > start]
    post = [p for p in pairs if p[0][0] < end and p[1][0] > t_0]
    for (_, a), (_, b) in pre:
        ta, tb = a.get(cid), b.get(cid)
        if ta is None or tb is None or material_including_sponsor(ta, tb):
            return "contaminated_pre"
    if times[0] > start:
        return "screen_incomplete_pre"
    for (_, a), (_, b) in post:
        ta, tb = a.get(cid), b.get(cid)
        if ta is None or tb is None or material_including_sponsor(ta, tb):
            return "contaminated_post"
    if times[-1] < end:
        return "screen_incomplete_post"
    return "clean"


def summarize_blind_coverage(
    reward_polls: list[dict],
    presence_by_stamp: dict[str, dict],
) -> dict:
    """Audit poll/token presence, fetch lag, and clean event eligibility blindly."""
    audit_index = {
        stamp: {
            k: v
            for k, v in rec.items()
            if k != "condition_token_counts"
        }
        for stamp, rec in presence_by_stamp.items()
    }
    base_audit = audit_poll_coverage_blind(reward_polls, audit_index)

    polls_sorted = sorted(
        reward_polls, key=lambda p: _poll_epoch(str(p["fetched_at"]))
    )
    poll_epochs = [_poll_epoch(str(p["fetched_at"])) for p in polls_sorted]
    poll_stamps = [str(p["fetched_at"]) for p in polls_sorted]
    poll_markets = [
        {str(r["condition_id"]): r for r in p["rows"] if r.get("condition_id")}
        for p in polls_sorted
    ]
    poll_tuples = list(zip(poll_epochs, poll_markets))

    hourly_polls = 0
    sparse_polls = 0
    timing_ok_polls = 0
    timing_unknown_polls = 0
    both_token_shares = []
    token_avail_list = []
    poll_lag_list = []
    token_lag_medians = []
    per_poll_compact = []

    for i, row in enumerate(base_audit["polls"]):
        stamp = row["fetched_at"]
        pres = presence_by_stamp.get(stamp)
        gap_prev = poll_epochs[i] - poll_epochs[i - 1] if i > 0 else None
        cadence = (
            None
            if gap_prev is None
            else ("hourly" if gap_prev <= HOURLY_BRACKET_MAX_SECONDS else "sparse")
        )
        if cadence == "hourly":
            hourly_polls += 1
        elif cadence == "sparse":
            sparse_polls += 1
        if row["timing_status"] == "ok":
            timing_ok_polls += 1
        else:
            timing_unknown_polls += 1
        if row["token_availability"] is not None:
            token_avail_list.append(row["token_availability"])
        if row["poll_fetch_lag_seconds"] is not None and row["poll_fetch_lag_seconds"] >= 0:
            poll_lag_list.append(row["poll_fetch_lag_seconds"])
        if row["token_lag_median_seconds"] is not None:
            token_lag_medians.append(row["token_lag_median_seconds"])

        both_share = None
        cond_req = pres.get("conditions_requested") if pres else None
        cond_both = pres.get("conditions_with_both_tokens") if pres else None
        if cond_req and cond_both is not None:
            both_share = round(cond_both / cond_req, 6)
            both_token_shares.append(both_share)

        per_poll_compact.append(
            dict(
                fetched_at=stamp,
                gap_from_prev_seconds=round(gap_prev, 1) if gap_prev is not None else None,
                cadence=cadence,
                rewarded_markets=row["rewarded_markets"],
                tokens_requested=row["tokens_requested"],
                tokens_present=row["tokens_present"],
                token_availability=(
                    round(row["token_availability"], 6)
                    if row["token_availability"] is not None
                    else None
                ),
                conditions_with_both_tokens=cond_both,
                conditions_both_tokens_share=both_share,
                timing_status=row["timing_status"],
                poll_fetch_lag_seconds=(
                    round(row["poll_fetch_lag_seconds"], 3)
                    if row["poll_fetch_lag_seconds"] is not None
                    else None
                ),
                token_lag_median_seconds=(
                    round(row["token_lag_median_seconds"], 3)
                    if row["token_lag_median_seconds"] is not None
                    else None
                ),
            )
        )

    # Clean event + 3-poll pre/post presence eligibility across ALL brackets.
    event_counts = {
        cadence: {
            direction: {
                "brackets_with_clean": 0,
                "days_with_clean": set(),
                "clean_events": 0,
                "clean_with_timing_and_window_presence": 0,
                "brackets_with_supported_events": 0,
                "days_with_supported_events": set(),
                "by_exposure_type": Counter(),
                "supported_by_exposure_type": Counter(),
            }
            for direction in ("cut", "increase")
        }
        for cadence in ("hourly", "sparse")
    }
    all_large_moves = Counter()
    screen_reasons = Counter()
    venue_wide_list = []

    for idx in range(len(polls_sorted) - 1):
        t_L, m_L = poll_epochs[idx], poll_markets[idx]
        t_0, m_0 = poll_epochs[idx + 1], poll_markets[idx + 1]
        gap = t_0 - t_L
        cadence = "hourly" if gap <= HOURLY_BRACKET_MAX_SECONDS else "sparse"
        if is_venue_wide_bracket(m_L, m_0):
            venue_wide_list.append(
                dict(
                    poll_L=poll_stamps[idx],
                    poll_t0=poll_stamps[idx + 1],
                    cadence=cadence,
                    bracket_seconds=round(gap, 1),
                )
            )
            continue

        # Identify pre [-2.5h, L] and post [t0+0.5h, t0+3.5h] poll indices.
        pre_indices = [
            j
            for j, ep in enumerate(poll_epochs)
            if t_L + PRE_WINDOW_START_HOURS * HOUR_SECONDS <= ep <= t_L + 60.0
        ]
        post_indices = [
            j
            for j, ep in enumerate(poll_epochs)
            if t_0 + POST_PRIMARY_START_HOURS * HOUR_SECONDS
            <= ep
            <= t_0 + POST_PRIMARY_END_HOURS * HOUR_SECONDS
        ]
        t0_day = poll_stamps[idx + 1][:10]
        bracket_clean = {"cut": 0, "increase": 0}
        bracket_supported = {"cut": 0, "increase": 0}

        for cid in sorted(m_L.keys() & m_0.keys()):
            ev = classify_rate_event(m_L[cid], m_0[cid])
            if ev is None:
                continue
            direction = ev["direction"]
            exp_type = ev["exposure_type"]
            all_large_moves[(cadence, direction, exp_type)] += 1
            screen = _contamination_clean(cid, poll_tuples, idx, idx + 1)
            screen_reasons[screen] += 1
            if screen != "clean":
                continue

            slot = event_counts[cadence][direction]
            slot["clean_events"] += 1
            slot["by_exposure_type"][exp_type] += 1
            bracket_clean[direction] += 1

            # Check presence + timing across >=2 pre polls and >=2 post polls
            # (strictly presence & timing, never book validity/prices/sizes).
            pre_present = sum(
                1
                for j in pre_indices
                if (
                    presence_by_stamp.get(poll_stamps[j], {})
                    .get("condition_token_counts", {})
                    .get(cid, 0)
                    >= 2
                    and presence_by_stamp.get(poll_stamps[j], {}).get(
                        "rewards_fetch_finished_epoch"
                    )
                    is not None
                    and presence_by_stamp.get(poll_stamps[j], {}).get(
                        "books_fetch_started_epoch"
                    )
                    is not None
                )
            )
            post_present = sum(
                1
                for j in post_indices
                if (
                    presence_by_stamp.get(poll_stamps[j], {})
                    .get("condition_token_counts", {})
                    .get(cid, 0)
                    >= 2
                    and presence_by_stamp.get(poll_stamps[j], {}).get(
                        "rewards_fetch_finished_epoch"
                    )
                    is not None
                    and presence_by_stamp.get(poll_stamps[j], {}).get(
                        "books_fetch_started_epoch"
                    )
                    is not None
                )
            )
            if pre_present >= MIN_VALID_POLLS_IN_3 and post_present >= MIN_VALID_POLLS_IN_3:
                slot["clean_with_timing_and_window_presence"] += 1
                slot["supported_by_exposure_type"][exp_type] += 1
                bracket_supported[direction] += 1

        for direction in ("cut", "increase"):
            slot = event_counts[cadence][direction]
            if bracket_clean[direction] > 0:
                slot["brackets_with_clean"] += 1
                slot["days_with_clean"].add(t0_day)
            if bracket_supported[direction] > 0:
                slot["brackets_with_supported_events"] += 1
                slot["days_with_supported_events"].add(t0_day)

    clean_summary = {}
    for cadence, dirs in event_counts.items():
        clean_summary[cadence] = {}
        for direction, slot in dirs.items():
            clean_summary[cadence][direction] = dict(
                brackets_with_clean=slot["brackets_with_clean"],
                days_with_clean=len(slot["days_with_clean"]),
                clean_events=slot["clean_events"],
                clean_with_timing_and_window_presence=slot[
                    "clean_with_timing_and_window_presence"
                ],
                brackets_with_supported_events=slot["brackets_with_supported_events"],
                days_with_supported_events=len(slot["days_with_supported_events"]),
                by_exposure_type=dict(sorted(slot["by_exposure_type"].items())),
                supported_by_exposure_type=dict(
                    sorted(slot["supported_by_exposure_type"].items())
                ),
            )

    return dict(
        mode="blind_coverage_only",
        outcomes_read=False,
        audited_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        first_poll_utc=poll_stamps[0] if poll_stamps else None,
        last_poll_utc=poll_stamps[-1] if poll_stamps else None,
        polls_total=len(polls_sorted),
        hourly_brackets=base_audit["hourly_brackets"],
        sparse_brackets=base_audit["sparse_brackets"],
        timing_ok_polls=timing_ok_polls,
        timing_unknown_polls=timing_unknown_polls,
        venue_wide_brackets_count=len(venue_wide_list),
        venue_wide_brackets=venue_wide_list,
        token_availability_quantiles=_quantiles(token_avail_list),
        both_tokens_condition_share_quantiles=_quantiles(both_token_shares),
        poll_fetch_lag_seconds_quantiles=_quantiles(poll_lag_list),
        token_lag_median_seconds_quantiles=_quantiles(token_lag_medians),
        all_large_moves_non_venue_wide={
            f"{c}|{d}|{e}": n for (c, d, e), n in sorted(all_large_moves.items())
        },
        contamination_screen_counts=dict(sorted(screen_reasons.items())),
        clean_events_summary=clean_summary,
        polls=per_poll_compact,
    )


def fetch_and_project(gh: GitHub, cache: Path, workers: int = 6) -> tuple[list[dict], dict[str, dict], dict]:
    """Download reward tables + manifests to cache; project books-* in memory only."""
    index = release_index(gh)
    baseline_assets = {}
    releases_seen = []
    for tag, assets in sorted(index.items()):
        if not tag.startswith(BASELINE_PREFIX):
            continue
        releases_seen.append(tag)
        for asset in assets:
            baseline_assets[asset["name"]] = (tag, asset)

    rew_dir = cache / "rewards"
    man_dir = cache / "manifests"
    pres_dir = cache / "presence"
    for d in (rew_dir, man_dir, pres_dir):
        d.mkdir(parents=True, exist_ok=True)

    manifests = sorted(n for n in baseline_assets if n.startswith("manifest-"))
    manifest_hashes: dict[str, tuple[int, str]] = {}

    def fetch_manifest(name: str):
        _, asset = baseline_assets[name]
        path = man_dir / name
        if not path.exists() or path.stat().st_size != asset["size"]:
            path.write_bytes(gh.asset_bytes(PRIVATE, asset["id"]))
        return json.loads(path.read_text(encoding="utf-8"))

    with ThreadPoolExecutor(workers) as pool:
        loaded_manifests = list(pool.map(fetch_manifest, manifests))
    for man in loaded_manifests:
        for row in man.get("files") or []:
            manifest_hashes[row["name"]] = (int(row["bytes"]), str(row["sha256"]))

    rewards_names = sorted(n for n in baseline_assets if n.startswith("rewards-"))
    books_names = sorted(n for n in baseline_assets if n.startswith("books-"))
    integrity_problems = []

    def fetch_reward(name: str):
        _, asset = baseline_assets[name]
        path = rew_dir / name
        if not path.exists() or path.stat().st_size != asset["size"]:
            raw = gh.asset_bytes(PRIVATE, asset["id"])
            path.write_bytes(raw)
        else:
            raw = path.read_bytes()
        expected = manifest_hashes.get(name)
        if expected and (len(raw) != expected[0] or sha256_bytes(raw) != expected[1]):
            integrity_problems.append(f"{name}: sha256/size mismatch vs manifest")
        return json.loads(gzip.decompress(raw))

    def fetch_book_presence(name: str):
        _, asset = baseline_assets[name]
        proj_path = pres_dir / (name + ".presence.json")
        if proj_path.exists():
            return json.loads(proj_path.read_text(encoding="utf-8"))
        # NEVER write raw books-* bytes to disk; project strictly in memory.
        raw = gh.asset_bytes(PRIVATE, asset["id"])
        expected = manifest_hashes.get(name)
        if expected and (len(raw) != expected[0] or sha256_bytes(raw) != expected[1]):
            integrity_problems.append(f"{name}: sha256/size mismatch vs manifest")
        projected = project_book_presence(raw)
        del raw
        proj_path.write_text(
            json.dumps(projected, sort_keys=True), encoding="utf-8"
        )
        return projected

    with ThreadPoolExecutor(workers) as pool:
        reward_polls = list(pool.map(fetch_reward, rewards_names))
    with ThreadPoolExecutor(workers) as pool:
        projected_books = list(pool.map(fetch_book_presence, books_names))

    presence_by_stamp = {
        str(rec["fetched_at"]): rec
        for rec in projected_books
        if rec.get("fetched_at") is not None
    }
    meta = dict(
        releases_audited=releases_seen,
        manifests_loaded=len(manifests),
        rewards_loaded=len(reward_polls),
        books_projected_in_memory=len(projected_books),
        raw_book_files_written_to_disk=0,
        integrity_problems=integrity_problems,
        api_calls=gh.calls,
    )
    return reward_polls, presence_by_stamp, meta


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args(argv)

    cache = args.cache.resolve()
    if inside_git_work_tree(cache):
        raise SystemExit("The cache must lie outside every git work tree")
    cache.mkdir(parents=True, exist_ok=True)

    gh = GitHub(credential())
    reward_polls, presence_by_stamp, fetch_meta = fetch_and_project(
        gh, cache, workers=args.workers
    )
    summary = summarize_blind_coverage(reward_polls, presence_by_stamp)
    summary["fetch_meta"] = fetch_meta

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                k: summary[k]
                for k in (
                    "mode",
                    "outcomes_read",
                    "first_poll_utc",
                    "last_poll_utc",
                    "polls_total",
                    "hourly_brackets",
                    "sparse_brackets",
                    "timing_ok_polls",
                    "timing_unknown_polls",
                    "venue_wide_brackets_count",
                    "token_availability_quantiles",
                    "both_tokens_condition_share_quantiles",
                    "poll_fetch_lag_seconds_quantiles",
                    "clean_events_summary",
                    "fetch_meta",
                )
            },
            indent=2,
            sort_keys=True,
        )
    )
    if fetch_meta["integrity_problems"]:
        raise SystemExit(
            f"Integrity problems: {len(fetch_meta['integrity_problems'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
