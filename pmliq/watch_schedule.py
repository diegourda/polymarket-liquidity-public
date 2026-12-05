"""Decide whether an operational reward-watcher poll is due.

GitHub's scheduled workflows are best-effort: during load a cron run can be
delayed or skipped. The workflow therefore wakes often, but this module makes
only the latest missed logical poll due so catch-up runs do not multiply the
expensive reward/book snapshots.
"""

import argparse
import gzip
import json
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

POLL_HOURS = (1, 5, 8, 9, 10, 11, 14, 19)
POLL_MINUTE = 15


def parse_instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def latest_slot(now):
    now = now.astimezone(timezone.utc)
    today = [
        datetime.combine(now.date(), time(hour, POLL_MINUTE, tzinfo=timezone.utc))
        for hour in POLL_HOURS
    ]
    passed = [slot for slot in today if slot <= now]
    if passed:
        return passed[-1]
    yesterday = now.date() - timedelta(days=1)
    return datetime.combine(
        yesterday, time(POLL_HOURS[-1], POLL_MINUTE, tzinfo=timezone.utc)
    )


def next_slot(now):
    now = now.astimezone(timezone.utc)
    today = [
        datetime.combine(now.date(), time(hour, POLL_MINUTE, tzinfo=timezone.utc))
        for hour in POLL_HOURS
    ]
    future = [slot for slot in today if slot > now]
    if future:
        return future[0]
    tomorrow = now.date() + timedelta(days=1)
    return datetime.combine(
        tomorrow, time(POLL_HOURS[0], POLL_MINUTE, tzinfo=timezone.utc)
    )


def assess(fetched_at, now):
    slot = latest_slot(now)
    last = parse_instant(fetched_at)
    return dict(
        due=last < slot,
        slot=slot.isoformat(timespec="seconds").replace("+00:00", "Z"),
        last_fetched_at=last.isoformat(timespec="seconds").replace("+00:00", "Z"),
    )


def assess_state_file(path, now):
    path = Path(path)
    if not path.exists():
        return dict(due=None, reason="missing_state")
    try:
        with gzip.open(path, "rt") as handle:
            state = json.load(handle)
        return assess(state["fetched_at"], now)
    except (OSError, EOFError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return dict(due=None, reason="unreadable_state")


def write_github_output(path, result):
    lines = []
    for key, value in result.items():
        if value is None:
            value = "unknown"
        elif isinstance(value, bool):
            value = str(value).lower()
        lines.append(f"{key}={value}")
    with open(path, "a") as handle:
        handle.write("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", default="reward-state/snapshot.json.gz")
    parser.add_argument("--github-output")
    args = parser.parse_args(argv)
    result = assess_state_file(args.state, datetime.now(timezone.utc))
    if args.github_output:
        write_github_output(args.github_output, result)
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == "__main__":
    main()
