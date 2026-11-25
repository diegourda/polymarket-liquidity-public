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


def advance_trade_watermark(watermark, row, discarded_at=None):
    if (
        row.get("error_type")
        or row.get("failed_page") not in (None, "")
        or row.get("possibly_truncated") not in (False, "False", "false")
        or row.get("window_start_reached") not in (True, "True", "true")
        or not row.get("poll_window_start")
        or not row.get("poll_window_end")
        or (discarded_at is not None and utc_seconds(row["collected_at"]) >= utc_seconds(discarded_at))
    ):
        return watermark
    if watermark is not None and utc_seconds(row["poll_window_start"]) > utc_seconds(watermark):
        return watermark
    end = row["poll_window_end"]
    return end if watermark is None or utc_seconds(end) > utc_seconds(watermark) else watermark


def trade_history(root, pilot_id, conditions=()):
    runs = {r["run_id"]: r for r in manifests(root, pilot_id)}
    capture_ends = [
        r["capture_finished_at"] for r in runs.values() if r.get("capture_finished_at")
    ]
    fallback = max(capture_ends, key=utc_seconds) if capture_ends else None
    result, reasons = {}, {}
    conditions = set(conditions)
    events = [(row, False) for row, _ in records(root, "trade_polls", set(runs))]
    events.extend((row, True) for row, _ in records(root, "trade_watermarks", set(runs)))
    events.sort(key=lambda item: (utc_seconds(item[0]["collected_at"]), not item[1]))
    for row, seed in events:
        if row.get("pilot_id") != pilot_id and not (
            not row.get("pilot_id") and row.get("run_id") in runs
        ):
            continue
        condition = row.get("condition_id")
        if not condition:
            continue
        conditions.add(condition)
        if seed:
            result[condition] = row["watermark_end"]
            reasons[condition] = row["watermark_reason"]
            continue
        run = runs.get(row.get("run_id"), {})
        cutoff = run.get("storage_discard_started_at")
        if not cutoff and any(run.get("discarded_row_counts", {}).values()):
            continue
        end = advance_trade_watermark(result.get(condition), row, cutoff)
        if end is not None:
            result[condition] = end
            reasons[condition] = "previous_market_poll_end"
    watermarks = dict(result)
    if fallback is not None:
        for condition in conditions - result.keys():
            result[condition] = fallback
            reasons[condition] = "previous_capture_end"
    return result, reasons, watermarks


def previous_trade_bounds(root, pilot_id, conditions=()):
    return trade_history(root, pilot_id, conditions)[:2]


def previous_capture_ends(root, pilot_id, conditions=()):
    return previous_trade_bounds(root, pilot_id, conditions)[0]
