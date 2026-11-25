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
        or (
            discarded_at is not None
            and utc_seconds(row["collected_at"]) >= utc_seconds(discarded_at)
        )
    ):
        return watermark
    if watermark is not None and utc_seconds(row["poll_window_start"]) > utc_seconds(
        watermark
    ):
        return watermark
    end = row["poll_window_end"]
    return (
        end
        if watermark is None or utc_seconds(end) > utc_seconds(watermark)
        else watermark
    )


def trade_history(root, pilot_id, conditions=()):
    runs = manifests(root, pilot_id)
    capture_ends = [
        r["capture_finished_at"] for r in runs if r.get("capture_finished_at")
    ]
    fallback = max(capture_ends, key=utc_seconds) if capture_ends else None
    result, reasons = {}, {}
    conditions = set(conditions)
    for run in runs:
        cutoff = run.get("storage_discard_started_at")
        discarded_without_time = not cutoff and any(
            run.get("discarded_row_counts", {}).values()
        )
        for table in ("trade_watermarks", "trade_polls"):
            for row, _ in records(root, table, {run["run_id"]}):
                if row.get("run_id") != run["run_id"] or row.get("pilot_id") not in (
                    None,
                    "",
                    pilot_id,
                ):
                    continue
                condition = row.get("condition_id")
                if not condition:
                    continue
                conditions.add(condition)
                if table == "trade_watermarks":
                    result[condition] = row["watermark_end"]
                    reasons[condition] = row["watermark_reason"]
                    continue
                if discarded_without_time:
                    continue
                previous = result.get(condition)
                end = advance_trade_watermark(previous, row, cutoff)
                if end is not None:
                    result[condition] = end
                    if end != previous:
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
