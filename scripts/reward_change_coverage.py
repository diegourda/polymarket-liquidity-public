"""Outcome-blind primary-window coverage for the 23 November registration v1.1."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

PILOT = "public-postchange-20261123"
PIN = "7f926bf41ba95c566b5c196053b8b6a116b32c07"
CARD = "research/identification_cards/2026-11-23-reward-change-event-study.md"
ROOT = Path(__file__).resolve().parents[1]
ROSTER = "data/roster/public-20261121.json"
STATE = "data/pilot_state/public-20261121.json"
REGIMES = (
    "data/pilot_fee_regimes/date=2026-11-23/"
    "a95e3353c4f547bb8dbef3ba0f2e9afe-00000008-54060fc2.csv.gz"
)
SETTINGS = (
    "data/fees/date=2026-11-23/"
    "c25adac335934be19683d1a56f42b715-00000828-48c9a263.csv.gz"
)
REMOVED = (
    "0x40bd1def67a1650a4615cecbe8b009d1bb131e5fbd4576a360b6955835fd602e",
    "0x7a274e1d3469bdda5db81edd9c5cfc22a8cdfc771ff7a01b91ec88287be31da4",
    "0xbf4501d2e52133b5d8328033ecea297ff81b08d7811e9da65e7fe4550315943c",
)
RAISE = "0x32018ac6e226dbcf3154e78f6f834e381077a23bb412dc9d28f480613e34b21e"
START, SWITCH, END = (
    datetime.fromisoformat(f"2026-11-23T{t}+00:00")
    for t in ("12:54:01", "13:23:55", "13:30:00")
)
STEP = timedelta(seconds=15)
REST = {"rest_checkpoint", "rest_fallback"}
FIELDS = {
    "runs": "run_id logger_version git_commit capture_started_at capture_finished_at",
    "quotes": "run_id collected_at condition_id token_id source book_incomplete "
    "levels_unknown book_crossed received_at received_at_unknown",
    "fills": "run_id collected_at condition_id token_id trade_key fill_ts "
    "received_at received_at_unknown",
    "trade_polls": "run_id collected_at condition_id possibly_truncated error_type",
    "gaps": "run_id collected_at condition_id token_id gap_type reason gap_start "
    "gap_end invalidates_sources",
}


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args])


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def utc(value):
    if not value:
        return None
    if value.isdecimal():
        number = int(value)
        return datetime.fromtimestamp(number / (1000 if number >= 10**12 else 1), UTC)
    at = datetime.fromisoformat(value)
    if at.utcoffset() is None:
        raise ValueError("timestamp without an offset")
    return at.astimezone(UTC)


def csv_rows(raw):
    return csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8")))


def frozen_roster():
    raw = {p: git("show", f"{PIN}:{p}") for p in (ROSTER, STATE, REGIMES, SETTINGS)}
    roster = {r["condition_id"]: r for r in json.loads(raw[ROSTER])["selected"]}
    origins = {}
    for row in csv_rows(raw[REGIMES]):
        if row["token_role"] == "yes":
            condition = row["condition_id"]
            at = utc(row["excluded_from"])
            origins[condition] = min(at, origins.get(condition, at))
    rates = defaultdict(dict)
    for row in csv_rows(raw[SETTINGS]):
        if row["phase"] == "end":
            rates[row["condition_id"]][row["token_role"]] = json.loads(row["settings"])[
                "rewards"
            ]["rates"]
    excluded = json.loads(raw[STATE])["excluded"]
    groups = {cid: "changed" for cid in origins}
    for cid in roster.keys() - excluded.keys() - set(REMOVED):
        known = rates[cid]
        if set(known) != {"yes", "no"} or (known["yes"] is None) != (
            known["no"] is None
        ):
            raise ValueError(f"Inconsistent frozen rate evidence: {cid}")
        if known["yes"] is None:
            groups[cid] = "unknown_rate_sensitivity"
        elif roster[cid]["stratum"] == "fee":
            groups[cid] = "primary_fee"
        else:
            groups[cid] = "broader_no_fee"
    if Counter(groups.values()) != {
        "changed": 6,
        "primary_fee": 11,
        "broader_no_fee": 20,
        "unknown_rate_sensitivity": 13,
    }:
        raise ValueError("Frozen roster does not reproduce registered pool sizes")
    return roster, origins, groups, {p: digest(b) for p, b in raw.items()}


def release_rows(manifests):
    rows = defaultdict(list)
    seen = {}
    inputs = []
    for path in manifests:
        payload = path.read_bytes()
        manifest = json.loads(payload)
        pilots = set(manifest.get("pilot_ids", [manifest.get("pilot_id")]))
        shard = path.with_name(manifest["shard"])
        with shard.open("rb") as fh:
            actual = hashlib.file_digest(fh, "sha256").hexdigest()
        if (
            PILOT not in pilots
            or actual != manifest["shard_sha256"]
            or shard.stat().st_size != manifest["shard_bytes"]
        ):
            raise ValueError(
                f"Unexpected pilot, shard checksum, or length: {shard.name}"
            )
        inputs.append(
            {
                "release_tag": manifest["release_tag"],
                "manifest": path.name,
                "manifest_sha256": digest(payload),
                "shard": shard.name,
                "shard_sha256": actual,
                "files": len(manifest["files"]),
            }
        )
        with tarfile.open(shard) as archive:
            names = set(archive.getnames())
            for file in manifest["files"]:
                member = file["path"]
                table = member.split("/")[1]
                if table not in FIELDS:
                    continue
                if member in seen:
                    if seen[member] != file["sha256"]:
                        raise ValueError(f"Shard overlap changed file: {member}")
                    continue
                seen[member] = file["sha256"]
                archive_path = (
                    member if member in names else "./" + member.removeprefix("data/")
                )
                with archive.extractfile(archive_path) as fh:
                    raw = fh.read()
                if digest(raw) != file["sha256"] or len(raw) != file["bytes"]:
                    raise ValueError(f"File checksum or length mismatch: {member}")
                for row in csv_rows(raw):
                    if row["pilot_id"] not in pilots:
                        raise ValueError(f"Unexpected pilot in {member}")
                    if row["pilot_id"] == PILOT:
                        rows[table].append(
                            {k: row.get(k, "") for k in FIELDS[table].split()}
                        )
    return rows, inputs


def slot(at):
    return at.replace(second=at.second // 15 * 15, microsecond=0)


def scheduled(start, end):
    at = slot(start)
    result = set()
    while at < end:
        if at >= start:
            result.add(at)
        at += STEP
    return result


def runs_and_capture(rows):
    versions = {}
    spans = {}
    for row in rows:
        run = row["run_id"]
        pair = (row["logger_version"], row["git_commit"])
        if versions.setdefault(run, pair) != pair:
            raise ValueError(f"Conflicting version metadata: {run}")
        a, b = utc(row["capture_started_at"]), utc(row["capture_finished_at"])
        if a and b:
            spans[run] = (a, b)
    if not any(a <= END < b for a, b in spans.values()):
        raise ValueError(
            "No completed run manifest demonstrates capture through the cutoff"
        )
    return versions, spans


def time_text(at):
    return at.isoformat().replace("+00:00", "Z") if at else None


def recorded_gaps(rows, token_to_condition, all_conditions):
    gaps = []
    for row in rows:
        a, b, logged = map(utc, (row["gap_start"], row["gap_end"], row["collected_at"]))
        token = row["token_id"]
        reason = row["reason"]
        condition = row["condition_id"] or token_to_condition.get(token)
        if not condition and reason in all_conditions:
            condition = reason
        if token and not condition:
            raise ValueError(f"Unknown token in gap stream: {token}")
        if (a and b and b > START and a < END) or START <= logged < END:
            gaps.append((a, b, logged, condition, token, row))
    return sorted(gaps, key=lambda g: (g[2], g[5]["gap_type"], g[4]))


def market_rows(
    rows, gaps, tokens, condition, start, end, grid, *, version_segment=False
):
    quotes, fills, polls = rows["quotes"], rows["fills"], rows["trade_polls"]
    rest = Counter()
    supported = set()
    checkpoints = {}
    ws_rows = quote_rows = 0
    active_gaps = [
        (a, b, token)
        for a, b, _, _, token, row in gaps
        if a and b and "rest" in json.loads(row["invalidates_sources"] or "[]")
    ]
    for at, row in quotes:
        if not start <= at < end:
            continue
        quote_rows += 1
        source, token = row["source"], row["token_id"]
        if source not in REST:
            ws_rows += source == "ws_book"
            continue
        rest[source] += 1
        cell = slot(at)
        if (
            cell in grid
            and token in tokens
            and all(
                row[k] == "False"
                for k in ("book_incomplete", "levels_unknown", "book_crossed")
            )
            and not any(a < at < b and (not t or token == t) for a, b, t in active_gaps)
        ):
            key = (cell, token)
            checkpoints[key] = min(at, checkpoints.get(key, at))
    supported.update(s for s in grid if all((s, t) in checkpoints for t in tokens))
    in_window = [(at, row) for at, row in fills if start <= at < end]
    event_source = in_window if version_segment else fills
    event_fills = [
        row
        for _, row in event_source
        if (at := utc(row["fill_ts"])) is not None and start <= at < end
    ]
    fill_keys = {row["trade_key"] for row in event_fills}
    catch_up_keys = {
        row["trade_key"]
        for _, row in in_window
        if version_segment
        and (at := utc(row["fill_ts"])) is not None
        and START <= at < start
    }
    if "" in fill_keys or "" in catch_up_keys:
        raise ValueError(f"Missing trade key in {condition}")
    window_polls = [row for at, row in polls if start <= at < end]
    return {
        "quote_rows": quote_rows,
        "ws_quote_rows": ws_rows,
        "rest_checkpoint_rows": rest["rest_checkpoint"],
        "rest_fallback_rows": rest["rest_fallback"],
        "valid_rest_token_slots": len(checkpoints),
        "supported_book_slots": len(supported),
        "supported_book_minutes": len(supported) / 4,
        "scheduled_book_slots": len(grid),
        "book_coverage_percent": 100 * len(supported) / len(grid) if grid else None,
        "fill_rows_by_receipt": len(in_window),
        "fill_rows_by_event_time": len(event_fills),
        "deduplicated_fills_by_event_time": len(fill_keys),
        **(
            {"deduplicated_pre_segment_fills_by_receipt": len(catch_up_keys)}
            if version_segment
            else {}
        ),
        "trade_poll_rows": len(window_polls),
        "flagged_trade_poll_rows": sum(
            r["possibly_truncated"] == "True" or bool(r["error_type"])
            for r in window_polls
        ),
        "gap_rows": sum(
            (a is not None and b is not None and b > start and a < end)
            or start <= logged < end
            for a, b, logged, *_ in gaps
        ),
    }


def thresholds(counts):
    supported = counts["supported_book_slots"]
    book = supported >= 120 and 4 * supported >= counts["scheduled_book_slots"]
    fills = counts["deduplicated_fills_by_event_time"] >= 5
    return {
        "post_book_minimum_met": book,
        "post_deduplicated_fill_floor_met": fills,
        "post_count_gates": "met" if book and fills else "insufficient",
    }


def summarize_clocks(by_clock):
    head = next(iter(by_clock.values()))
    if all(report == head for report in by_clock.values()):
        return head
    result = {"post_count_gates": "see_event_clocks", "by_event_clock": by_clock}
    for key in (
        "post_count_gates",
        "post_book_minimum_met",
        "post_deduplicated_fill_floor_met",
    ):
        if all(report[key] == head[key] for report in by_clock.values()):
            result[key] = head[key]
    return result


def row_receipt(table, row):
    if table == "fills" or (table == "quotes" and row["source"] in REST):
        if row.get("received_at_unknown") == "True":
            return None
        if row.get("received_at"):
            return utc(row["received_at"])
    return utc(row["collected_at"])


def assess(rows, roster, origins, groups):
    versions, spans = runs_and_capture(rows["runs"])
    tokens = {
        cid: set(json.loads(m["gamma"]["clobTokenIds"])) for cid, m in roster.items()
    }
    if any(len(tokens[cid]) != 2 for cid in groups):
        raise ValueError("Expected two frozen tokens per reported market")
    gaps = recorded_gaps(
        rows["gaps"], {t: c for c, ts in tokens.items() for t in ts}, roster
    )
    gaps = [g for g in gaps if g[3] is None or g[3] in groups]
    capture = []
    for run, (a, b) in sorted(spans.items(), key=lambda item: item[1][0]):
        lo, hi = max(a, START), min(b, END)
        if lo < hi:
            version, commit = versions[run]
            capture.append(
                {
                    "run_id": run,
                    "version": version,
                    "git_commit": commit,
                    "start": time_text(lo),
                    "end": time_text(hi),
                    "seconds": (hi - lo).total_seconds(),
                }
            )
    by_condition = defaultdict(lambda: defaultdict(list))
    for table in ("quotes", "fills", "trade_polls"):
        for row in rows[table]:
            at = row_receipt(table, row)
            if at is None or not START <= at < END or row["condition_id"] not in groups:
                continue
            version = versions[row["run_id"]][0]
            if version != ("pilot-0.4.2" if at < SWITCH else "pilot-0.5.0"):
                raise ValueError(
                    "Row receipt crosses the reported logger version switch"
                )
            by_condition[row["condition_id"]][table].append((at, row))
    markets = []
    for cid, pool in sorted(groups.items(), key=lambda p: (p[1], p[0])):
        scoped = [g for g in gaps if not g[3] or g[3] == cid]

        counts = partial(market_rows, by_condition[cid], scoped, tokens[cid], cid)
        clocks = (
            [origins[cid]]
            if cid in origins
            else [t for origin_cid, t in origins.items() if origin_cid != RAISE]
        )
        bins = {}
        for label, interval in {
            "primary": lambda t: (t, END),
            "first_hour": lambda t: (t, t + timedelta(hours=1)),
            "second_short_bin": lambda t: (t + timedelta(hours=1), END),
        }.items():
            by_clock = {}
            for t in clocks:
                a, b = interval(t)
                measured = counts(a, b, scheduled(a, b))
                assessment = measured | thresholds(measured)
                if b <= START:
                    assessment["post_count_gates"] = "unavailable_no_book_capture"
                by_clock[time_text(t)] = assessment
            bins[label] = summarize_clocks(by_clock)
        version_bins = {}
        for version, a, b in (
            ("pilot-0.4.2", START, SWITCH),
            ("pilot-0.5.0", SWITCH, END),
        ):
            grid = {s for s in scheduled(slot(a), b) if a < s + STEP}
            version_bins[version] = counts(a, b, grid, version_segment=True) | {
                "capture_seconds": sum(
                    c["seconds"] for c in capture if c["version"] == version
                )
            }
        markets.append(
            {
                "condition_id": cid,
                "pool": pool,
                "fee_stratum": roster[cid]["stratum"],
                "registered_change": (
                    ("raise" if cid == RAISE else "cut") if cid in origins else None
                ),
                "event_time_utc": time_text(origins.get(cid)),
                "bins": bins,
                "observed_window": counts(START, END, scheduled(slot(START), END)),
                "by_logger_version": version_bins,
                "manifest_capture_seconds": sum(c["seconds"] for c in capture),
                "primary_gap_ids": [
                    i for i, g in enumerate(gaps, 1) if not g[3] or g[3] == cid
                ],
            }
        )
    return {
        "description": "Coverage-only first read on roughly 36 minutes of post-change data",
        "capture_window": [time_text(START), time_text(END)],
        "reported_version_switch": time_text(SWITCH),
        "reported_startup_gap": ["2026-11-23T12:51:21Z", time_text(START)],
        "capture_manifest_intervals_without_support": [
            [lo, hi]
            for lo, hi in zip(
                [time_text(START)] + [c["end"] for c in capture],
                [c["start"] for c in capture] + [time_text(END)],
                strict=True,
            )
            if utc(lo) < utc(hi)
        ],
        "capture_spans": capture,
        "recorded_gaps": [
            {
                "id": i,
                "start": time_text(a),
                "end": time_text(b),
                "logged_at": time_text(at),
                "condition_id": cid,
                "token_id": token or None,
                "type": row["gap_type"],
                "invalidates_sources": json.loads(row["invalidates_sources"] or "[]"),
            }
            for i, (a, b, at, cid, token, row) in enumerate(gaps, 1)
        ],
        "markets": markets,
    }


def write_json(path, value):
    with path.open("x") as fh:
        json.dump(value, fh, indent=2, sort_keys=True)
        fh.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest-output", type=Path, required=True)
    parser.add_argument("shard_manifests", type=Path, nargs="+")
    args = parser.parse_args()
    if (
        args.output.exists()
        or args.manifest_output.exists()
        or args.output == args.manifest_output
    ):
        parser.error("Choose two new immutable output paths")
    roster, origins, groups, frozen_hashes = frozen_roster()
    rows, inputs = release_rows(args.shard_manifests)
    result = assess(rows, roster, origins, groups)
    write_json(args.output, result)
    write_json(
        args.manifest_output,
        {
            "run_id": args.manifest_output.stem,
            "created_at_utc": time_text(datetime.now(UTC)),
            "git_commit": git("rev-parse", "HEAD").decode().strip(),
            "research_plan_version": "2026-11-23 reward-change card v1.1",
            "mode": "preregistered",
            "question": "Is observed post-change primary-window coverage sufficient for the registered post count gates?",
            "estimand": "None; descriptive per-market coverage counts only",
            "treatment_definition": "None constructed; frozen coverage reporting labels only",
            "outcomes": [],
            "sample": "6 changed markets and 44 live candidates; excludes the three registered drops",
            "input_manifests": inputs
            + [{"git_commit": PIN, "files_sha256": frozen_hashes}],
            "config_hash": digest((ROOT / CARD).read_bytes()),
            "environment_lock_hash": digest((ROOT / "requirements.txt").read_bytes()),
            "random_seed": 0,
            "estimator": "No estimator; UTC 15-second receipt bins, earliest valid REST per token and slot",
            "inference": "None",
            "outputs": [
                {"path": str(args.output), "sha256": digest(args.output.read_bytes())}
            ],
            "known_limitations": [
                "The main denominator starts at the registered immutable YES event time, not logger startup.",
                "Version splits are diagnostics; a clock slot spanning the switch can appear in both segment denominators.",
                "Version fill counts require both clocks in segment. In-window earlier exchange events are shown separately under the version that received them.",
                "Capture spans reflect completed run metadata (first to last capture), not continuous per-market presence.",
                "Fill events count only rows received in the first-read capture window; late arrivals are not evaluated.",
                "REST quotes and fills use recorded HTTP receipt where available, omit explicitly unknown receipts, and use collected_at for legacy rows without receipt fields.",
                "The event-time bins include catch-up fills where the exchange time is in-bin; those rows do not restore earlier capture. Observed-window counts restrict both clocks to the reported capture window.",
                "A within-window fill-count pass is not fill-horizon eligibility; baseline, matched-clock and horizon support, interior attrition and treatment/comparison eligibility were not evaluated under open Gate 0.",
                "Gap rows can indicate overlapping incidents or have unknown bounds; their counts are not durations.",
            ],
        },
    )
    for pool in sorted(set(groups.values())):
        market_pool = [m for m in result["markets"] if m["pool"] == pool]
        print(
            pool, Counter(m["bins"]["primary"]["post_count_gates"] for m in market_pool)
        )


if __name__ == "__main__":
    main()
