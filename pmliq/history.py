"""Small append-only state helpers shared by subsequent collection runs."""

import csv
import gzip
import json
from datetime import datetime
from pathlib import Path

csv.field_size_limit(2**31 - 1)
EXPECTED_SECONDS = 100


def previous_rows(root, table):
    rows = []
    for path in sorted(Path(root).glob(f"{table}/date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def changes(rows, previous):
    last = {r["token_id"]: r["new_config"] for r in previous}
    result = []
    fields = (
        "fees_enabled",
        "fee_type",
        "fee_schedule",
        "maker_base_bps",
        "taker_base_bps",
        "token_base_bps",
    )
    for row in rows:
        config = json.dumps({k: row.get(k) for k in fields}, sort_keys=True)
        old = last.get(row["token_id"])
        if config != old:
            result.append(
                dict(
                    run_id=row["run_id"],
                    collected_at=row["collected_at"],
                    observed_at=row["collected_at"],
                    condition_id=row["condition_id"],
                    token_id=row["token_id"],
                    previous_config=old,
                    new_config=config,
                )
            )
            last[row["token_id"]] = config
    return result


def gaps(rows, previous, expected_seconds):
    last = {r["token_id"]: r["collected_at"] for r in previous}
    result = []
    for row in rows:
        old = last.get(row["token_id"])
        if old:
            elapsed = (
                datetime.fromisoformat(row["collected_at"])
                - datetime.fromisoformat(old)
            ).total_seconds()
            if elapsed > expected_seconds:
                result.append(
                    dict(
                        run_id=row["run_id"],
                        collected_at=row["collected_at"],
                        condition_id=row["condition_id"],
                        token_id=row["token_id"],
                        previous_at=old,
                        gap_seconds=elapsed,
                        expected_seconds=expected_seconds,
                    )
                )
        last[row["token_id"]] = row["collected_at"]
    return result
