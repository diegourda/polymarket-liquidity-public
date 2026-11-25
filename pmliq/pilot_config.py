"""Versioned acquisition bounds, not assertions of observed policy execution."""

import json
import os
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "configs/pilot/public.json"


def load_config(path=DEFAULT_CONFIG):
    from .pilot_io import utc_seconds

    config = json.loads(Path(path).read_text())
    if "trade_polling_enabled" in config and not isinstance(
        config["trade_polling_enabled"], bool
    ):
        raise ValueError("trade_polling_enabled must be a boolean")
    if "global_change_stop_enabled" in config and not isinstance(
        config["global_change_stop_enabled"], bool
    ):
        raise ValueError("global_change_stop_enabled must be a boolean")
    start, end = config["start_utc"], config["end_utc"]
    config["start_utc"] = os.getenv("PILOT_START_UTC", start)
    config["end_utc"] = os.getenv("PILOT_END_UTC", end)
    if not (
        utc_seconds(start)
        <= utc_seconds(config["start_utc"])
        < utc_seconds(config["end_utc"])
        <= utc_seconds(end)
    ):
        raise ValueError("Environment may shorten, never extend, approved window")
    if not 0 < config["capture_minutes"] <= 30:
        raise ValueError("Capture must be at most 30 minutes")
    if not (
        1 <= config["trade_page_size"] <= 500 and 1 <= config["trade_page_cap"] <= 10
    ):
        raise ValueError("Trade page size/cap outside bounded pilot limits")
    if not (
        config["trade_page_cap"]
        <= config.get("trade_backfill_page_cap", config["trade_page_cap"])
        <= 10
    ):
        raise ValueError("Trade backfill cap outside bounded pilot limits")
    if (
        config["budget_ceiling_minutes"] > 1800
        or config["raw_cap_bytes"] > 2_000_000_000
    ):
        raise ValueError("Config exceeds free-pilot resource ceiling")
    if "job_total_storage_bytes" in config and not (
        0
        < config["job_capture_storage_bytes"]
        < config["job_total_storage_bytes"]
        <= 28_000_000
    ):
        raise ValueError("Invalid per-job storage allocation")
    return config
