"""Detect CLOB liquidity-reward term changes between two public snapshots.

Standard library only so the Actions watcher needs no dependency install.
Read-only: one paginated sweep of the public ``/rewards/markets/current``
endpoint per run. A market counts as changed only when its reward terms
differ; a new ``start_date`` with identical terms is not a change, because
most configs are re-issued daily. Daily rates also drift by $1-3 between
polls seconds apart (observed 2026-11-25), so a change is "material" when a
program rule (max spread or min size) moves or the daily rate moves by at
least ``MATERIAL_RATE_DOLLARS``. Every change, material or not, is written to
the per-poll change log; the flag only decides which changes alert. A stricter
large-rate rule decides whether a poll may dispatch an event-study capture.
"""

import argparse
import gzip
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://clob.polymarket.com/rewards/markets/current"
SAMPLING = "https://clob.polymarket.com/sampling-markets"
BOOKS = "https://clob.polymarket.com/books"
BOOK_BATCH = 500
END_CURSOR = "LTE="
MATERIAL_RATE_DOLLARS = 5.0
CAPTURE_RATE_DOLLARS = 25.0
CAPTURE_RATE_RELATIVE = 0.20
TERMS = ("rate_per_day", "rewards_max_spread", "rewards_min_size", "total_daily_rate")


def fetch_all(get=None, page_cap=200, spacing=0.2, url=URL):
    get = get or _get
    rows, cursor, seen = [], "", set()
    for _ in range(page_cap):
        body = get(url + "?next_cursor=" + cursor)
        rows.extend(body["data"])
        cursor = body.get("next_cursor") or ""
        if not cursor or cursor == END_CURSOR:
            return rows
        if cursor in seen:
            raise ValueError("Repeating rewards cursor")
        seen.add(cursor)
        time.sleep(spacing)
    raise ValueError("Rewards page cap reached")


def _get(url):
    request = Request(url, headers={"User-Agent": "pmliq-reward-watch/1.0"})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def _post(url, body):
    request = Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "User-Agent": "pmliq-reward-watch/1.0",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def trim(book, levels):
    # /books returns bids ascending and asks descending, so the touch is last.
    return dict(
        book,
        bids=book.get("bids", [])[-levels:],
        asks=book.get("asks", [])[-levels:],
        levels_kept_per_side=levels,
        bids_levels_total=len(book.get("bids", [])),
        asks_levels_total=len(book.get("asks", [])),
    )


def books_snapshot(conditions, get=None, post=None, levels=20, spacing=0.2):
    """One public order-book snapshot per outcome token of each rewarded market.

    Tokens come from ``/sampling-markets``; rewarded markets it does not list
    are reported as ``conditions_without_tokens``, never filled in.
    """
    post = post or _post
    tokens = {}
    for market in fetch_all(get, url=SAMPLING, spacing=spacing):
        if market["condition_id"] in conditions:
            tokens[market["condition_id"]] = [t["token_id"] for t in market["tokens"]]
    flat = [t for c in sorted(tokens) for t in tokens[c]]
    books = []
    for i in range(0, len(flat), BOOK_BATCH):
        requested_at = time.time()
        batch = post(BOOKS, [{"token_id": t} for t in flat[i : i + BOOK_BATCH]])
        received_at = time.time()
        for book in batch:
            books.append(
                dict(
                    trim(book, levels),
                    requested_at=requested_at,
                    received_at=received_at,
                )
            )
        time.sleep(spacing)
    returned = {b.get("asset_id") for b in books}
    return dict(
        source=BOOKS,
        token_source=SAMPLING,
        conditions_requested=len(conditions),
        conditions_with_tokens=len(tokens),
        conditions_without_tokens=sorted(set(conditions) - tokens.keys()),
        tokens_requested=len(flat),
        tokens_without_book=sorted(set(flat) - returned),
        books=books,
    )


def terms(row):
    configs = row.get("rewards_config") or []
    return dict(
        rate_per_day=sum(float(c.get("rate_per_day") or 0) for c in configs),
        rewards_max_spread=row.get("rewards_max_spread"),
        rewards_min_size=row.get("rewards_min_size"),
        total_daily_rate=row.get("total_daily_rate"),
        reward_ids=sorted(str(c.get("id")) for c in configs),
    )


def snapshot(rows, fetched_at):
    return dict(
        fetched_at=fetched_at,
        source=URL,
        markets={row["condition_id"]: terms(row) for row in rows},
    )


def material(before, after):
    if any(
        before.get(k) != after.get(k)
        for k in ("rewards_max_spread", "rewards_min_size")
    ):
        return True
    a, b = before.get("rate_per_day") or 0.0, after.get("rate_per_day") or 0.0
    return abs(b - a) >= MATERIAL_RATE_DOLLARS


def sponsor_material(before, after):
    """Whether the sponsored daily-rate component moved by >= MATERIAL_RATE_DOLLARS.

    In the CLOB rewards table, ``total_daily_rate`` equals native
    ``rate_per_day`` plus the sponsored daily rate. Null ``total_daily_rate``
    values stay unknown (return False) and are never coerced to zero.
    """
    tb, ta = before.get("total_daily_rate"), after.get("total_daily_rate")
    if tb is None or ta is None:
        return False
    try:
        sb = float(tb) - float(before.get("rate_per_day") or 0.0)
        sa = float(ta) - float(after.get("rate_per_day") or 0.0)
    except (TypeError, ValueError):
        return False
    delta = abs(sa - sb)
    return math.isfinite(delta) and delta >= MATERIAL_RATE_DOLLARS


def large_rate(before, after):
    if any(
        before.get(k) != after.get(k)
        for k in ("rewards_max_spread", "rewards_min_size")
    ):
        return False
    a, b = before.get("rate_per_day") or 0.0, after.get("rate_per_day") or 0.0
    delta = abs(b - a)
    return (
        a > 0 and delta >= CAPTURE_RATE_DOLLARS and delta >= CAPTURE_RATE_RELATIVE * a
    )


def diff(old, new, watchlist=()):
    before, after = old["markets"], new["markets"]
    changed = []
    for condition in sorted(before.keys() & after.keys()):
        a, b = before[condition], after[condition]
        fields = [k for k in TERMS if a.get(k) != b.get(k)]
        if fields:
            changed.append(
                dict(
                    condition_id=condition,
                    fields=fields,
                    before={k: a.get(k) for k in TERMS},
                    after={k: b.get(k) for k in TERMS},
                    watched=condition in watchlist,
                    material=material(a, b),
                    sponsor_material=sponsor_material(a, b),
                    large_rate=large_rate(a, b),
                )
            )
    return dict(
        previous_fetched_at=old["fetched_at"],
        fetched_at=new["fetched_at"],
        markets_before=len(before),
        markets_after=len(after),
        added=len(after.keys() - before.keys()),
        removed=len(before.keys() - after.keys()),
        changed=changed,
        watched_changed=sum(c["watched"] for c in changed),
        material_changed=sum(c["material"] for c in changed),
        sponsor_material_changed=sum(c["sponsor_material"] for c in changed),
        watched_material_changed=sum(c["watched"] and c["material"] for c in changed),
        large_rate_changed=sum(c["large_rate"] for c in changed),
    )


def should_alert(report, min_changed):
    return (
        report["watched_material_changed"] > 0
        or report["material_changed"] >= min_changed
    )


def public_change_counts(result):
    return (
        f"- Changed markets: {int(result['changed'])}\n"
        f"- Materially changed markets: {int(result['material_changed'])}\n"
        f"- Watched markets changed: {int(result['watched_changed'])}\n"
        f"- Markets with capture-eligible rate changes: {int(result['large_rate_changed'])}\n"
    )


def markdown(report, limit=40):
    lines = [
        f"Reward terms changed between {report['previous_fetched_at']} and "
        f"{report['fetched_at']} (UTC, poll times, not change times).",
        "",
        f"- changed: {len(report['changed'])} (watched: {report['watched_changed']})",
        f"- markets: {report['markets_before']} -> {report['markets_after']} "
        f"(added {report['added']}, removed {report['removed']})",
        "",
        "| condition_id | watched | material | field | before | after |",
        "|---|---|---|---|---|---|",
    ]
    ordered = sorted(
        report["changed"], key=lambda c: (not c["watched"], not c["material"])
    )
    for c in ordered[:limit]:
        for field in c["fields"]:
            lines.append(
                f"| `{c['condition_id']}` | {'yes' if c['watched'] else ''} | "
                f"{'yes' if c['material'] else ''} | "
                f"{field} | {c['before'][field]} | {c['after'][field]} |"
            )
    if len(ordered) > limit:
        lines.append(
            f"\n{len(ordered) - limit} more changed markets in the private change log."
        )
    return "\n".join(lines) + "\n"


def load(path):
    path = Path(path)
    if not path.exists():
        return None
    with gzip.open(path, "rt") as f:
        return json.load(f)


def write_snapshot(path, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(state, f, sort_keys=True)


def bootstrap_from_raw(raw_path, state_path):
    """Seed watcher state from a raw reward baseline asset."""
    with gzip.open(raw_path, "rt") as f:
        payload = json.load(f)
    state = snapshot(payload["rows"], payload["fetched_at"])
    write_snapshot(state_path, state)
    return dict(bootstrapped=True, markets=len(state["markets"]))


def select_newest_state(paths, state_path):
    """Copy the newest readable snapshot among recovery candidates."""
    states = []
    for name in paths:
        try:
            state = load(name)
        except (OSError, EOFError, json.JSONDecodeError):
            continue
        if state is not None and "fetched_at" in state and "markets" in state:
            states.append(state)
    if not states:
        raise ValueError("No readable watcher-state snapshot")
    newest = max(states, key=lambda state: state["fetched_at"])
    write_snapshot(state_path, newest)
    return dict(bootstrapped=True, fetched_at=newest["fetched_at"], markets=len(newest["markets"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", default="reward-state/snapshot.json.gz")
    parser.add_argument("--out", default="reward-report")
    parser.add_argument("--watchlist", default="configs/watch/reward_watchlist.json")
    parser.add_argument("--min-changed", type=int, default=1)
    parser.add_argument(
        "--raw-dir", help="Also write raw reward and book snapshots here"
    )
    parser.add_argument(
        "--bootstrap-from-raw",
        help="Write watcher state from this raw reward baseline asset and exit",
    )
    parser.add_argument(
        "--select-newest-state",
        nargs="+",
        help="Write the newest readable candidate watcher state and exit",
    )
    parser.add_argument("--levels", type=int, default=20)
    args = parser.parse_args(argv)
    if args.bootstrap_from_raw:
        result = bootstrap_from_raw(args.bootstrap_from_raw, args.state)
        print(json.dumps(result))
        return result
    if args.select_newest_state:
        result = select_newest_state(args.select_newest_state, args.state)
        print(json.dumps(result))
        return result
    now = (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    reward_started_epoch = time.time()
    rows = fetch_all()
    reward_finished_epoch = time.time()
    rewards_finished_at = (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    new = snapshot(rows, now)
    watch_path = Path(args.watchlist)
    watchlist = (
        set(json.loads(watch_path.read_text())["condition_ids"])
        if watch_path.exists()
        else set()
    )
    if args.raw_dir:
        raw = Path(args.raw_dir)
        raw.mkdir(parents=True, exist_ok=True)
        stamp = now.replace("-", "").replace(":", "")
        with gzip.open(raw / f"rewards-{stamp}.json.gz", "wt") as f:
            json.dump(
                dict(
                    fetched_at=now,
                    fetch_started_at=now,
                    fetch_finished_at=rewards_finished_at,
                    fetch_started_epoch=reward_started_epoch,
                    fetch_finished_epoch=reward_finished_epoch,
                    source=URL,
                    rows=rows,
                ),
                f,
            )
        books_started_epoch = time.time()
        books_started_at = (
            datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        books = dict(
            books_snapshot(set(new["markets"]), levels=args.levels),
            fetched_at=now,
            rewards_fetch_started_at=now,
            rewards_fetch_finished_at=rewards_finished_at,
            rewards_fetch_finished_epoch=reward_finished_epoch,
            books_fetch_started_at=books_started_at,
            books_fetch_started_epoch=books_started_epoch,
        )
        books["books_fetch_finished_epoch"] = time.time()
        books["books_fetch_finished_at"] = (
            datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        with gzip.open(raw / f"books-{stamp}.json.gz", "wt") as f:
            json.dump(books, f)
    old = load(args.state)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_snapshot(args.state, new)
    if old is None:
        result = dict(alert=False, reason="first_snapshot", markets=len(new["markets"]))
    else:
        report = diff(old, new, watchlist)
        (out / "report.json").write_text(json.dumps(report, indent=1, sort_keys=True))
        (out / "report.md").write_text(markdown(report))
        if args.raw_dir:
            with gzip.open(raw / f"changes-{stamp}.json.gz", "wt") as f:
                json.dump(report, f, sort_keys=True)
        alert = should_alert(report, args.min_changed)
        result = dict(
            alert=alert,
            capture=report["large_rate_changed"] > 0,
            reason="changes" if alert else "below_threshold",
            changed=len(report["changed"]),
            material_changed=report["material_changed"],
            watched_changed=report["watched_changed"],
            large_rate_changed=report["large_rate_changed"],
        )
    (out / "result.json").write_text(json.dumps(result))
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    main()
