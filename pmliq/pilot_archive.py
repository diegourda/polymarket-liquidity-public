"""Read immutable pilot observations without altering archived artifacts."""

import csv
import gzip
import json
from pathlib import Path

from .pilot_io import utc_seconds


def records(root, table, run_ids=None):
    csv.field_size_limit(2**31 - 1)
    for path in sorted(Path(root).glob(f"{table}/date=*/*.csv.gz")):
        if run_ids is not None and path.name.split("-", 1)[0] not in run_ids:
            continue
        with gzip.open(path, "rt", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                yield row, f"{path.relative_to(root)}:{reader.line_num}"


def manifests(root, pilot_id=None):
    result = []
    for path in (Path(root) / "run_manifests").glob("*.json"):
        row = json.loads(path.read_text())
        if pilot_id is None or row.get("pilot_id") == pilot_id:
            result.append(row)
    return sorted(result, key=lambda r: utc_seconds(r["started_at"]))


def previous_capture_ends(root, pilot_id):
    runs = {
        r["run_id"]: r
        for r in manifests(root, pilot_id)
        if r.get("capture_finished_at")
    }
    result = {}
    for row, _ in records(root, "trade_polls", set(runs)):
        condition = row.get("condition_id")
        end = runs[row["run_id"]]["capture_finished_at"]
        if condition and (
            condition not in result or utc_seconds(end) > utc_seconds(result[condition])
        ):
            result[condition] = end
    return result
