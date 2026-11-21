"""Add immutable annotations for first polls that did not cover an inter-job gap."""

import argparse
import base64
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from .pilot_archive import manifests, records
from .pilot_io import utc_seconds


def detect(root):
    runs = manifests(root)
    polls = defaultdict(list)
    for row, ref in records(root, "trade_polls", {r["run_id"] for r in runs}):
        polls[row["run_id"]].append((row, ref))
    previous, candidates = {}, []
    for run in runs:
        first = {}
        for row, ref in sorted(
            polls[run["run_id"]], key=lambda r: utc_seconds(r[0]["poll_window_end"])
        ):
            first.setdefault(row["condition_id"], (row, ref))
        for condition, (row, ref) in first.items():
            end = previous.get((run["pilot_id"], condition))
            oldest = row.get("oldest_fill_ts")
            if (
                end
                and oldest
                and row.get("possibly_truncated") == "False"
                and row.get("pages_fetched") == "1"
                and utc_seconds(row["poll_window_start"]) > utc_seconds(end)
                and float(oldest) > utc_seconds(end)
            ):
                candidates.append((run, row, ref, end))
        if run.get("capture_finished_at"):
            for condition in first:
                previous[(run["pilot_id"], condition)] = run["capture_finished_at"]
    responses, payloads = defaultdict(list), {}
    for row, ref in records(root, "raw_http", {r[0]["run_id"] for r in candidates}):
        if row["source"] != "https://data-api.polymarket.com/v2/trades":
            continue
        if row.get("payload_base64"):
            content = base64.b64decode(row["payload_base64"])
            if hashlib.sha256(content).hexdigest() != row["sha256"]:
                raise ValueError("Archived trade payload checksum mismatch")
            payloads[row["sha256"]] = content
        responses[row["run_id"]].append((row, ref))
    findings = []
    for run, poll, poll_ref, end in candidates:
        for raw, raw_ref in responses[run["run_id"]]:
            if not (
                utc_seconds(poll["poll_window_end"])
                <= utc_seconds(raw["collected_at"])
                <= utc_seconds(poll["collected_at"])
            ):
                continue
            try:
                body = json.loads(payloads[raw["sha256"]])
            except (KeyError, ValueError):
                continue
            if not isinstance(body, dict):
                continue
            pagination = body.get("pagination", body)
            if (
                not isinstance(pagination, dict)
                or pagination.get("has_more") is not True
            ):
                continue
            trades = body.get("data")
            if (
                not isinstance(trades, list)
                or not trades
                or not all(
                    t.get("condition_id") == poll["condition_id"] for t in trades
                )
            ):
                continue
            findings.append(
                dict(
                    annotation_version=1,
                    annotation_type="first_poll_gap_incomplete",
                    immutable_manifest_modified=False,
                    run_id=run["run_id"],
                    condition_id=poll["condition_id"],
                    poll_row_reference=poll_ref,
                    previous_capture_end=end,
                    oldest_fetched_ts=poll["oldest_fill_ts"],
                    possibly_incomplete=True,
                    raw_row_reference=raw_ref,
                    raw_sha256=raw["sha256"],
                    reason="first_poll_stopped_before_previous_capture_end_with_more_pages",
                )
            )
            break
    return findings


def annotate(root, dry_run=False):
    root = Path(root)
    findings = detect(root)
    planned, existing = [], []
    for record in findings:
        if not re.fullmatch(r"[0-9a-f]{32}", record["run_id"]) or not re.fullmatch(
            r"[A-Za-z0-9_-]+", record["condition_id"]
        ):
            raise ValueError("Unsafe annotation identifier")
        path = (
            root
            / "run_annotations"
            / f"{record['run_id']}.{record['condition_id']}.backfill.json"
        )
        if path.exists():
            old = json.loads(path.read_text())
            if any(old.get(k) != v for k, v in record.items()):
                raise ValueError("Conflicting backfill annotation; refusing overwrite")
            existing.append(str(path))
        else:
            planned.append((path, record))
    if not dry_run:
        for path, record in planned:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x") as handle:
                json.dump(
                    {
                        **record,
                        "annotated_at_utc": datetime.now(timezone.utc).isoformat(),
                    },
                    handle,
                    indent=2,
                    sort_keys=True,
                )
    return dict(
        findings=findings,
        created=[] if dry_run else [str(p) for p, _ in planned],
        planned=[str(p) for p, _ in planned],
        existing=existing,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = annotate(args.data_dir, args.dry_run)
    print(
        f"{'DRY RUN' if args.dry_run else 'ANNOTATED'}: {len(result['findings'])} findings; "
        f"{len(result['planned'])} new files; {len(result['existing'])} existing; "
        f"{'no files written' if args.dry_run else str(len(result['created'])) + ' files written'}."
    )
    for row in result["findings"]:
        print(
            f"{row['run_id']} {row['condition_id']} previous_end={row['previous_capture_end']} "
            f"oldest={row['oldest_fetched_ts']} poll={row['poll_row_reference']}"
        )


if __name__ == "__main__":
    main()
