from pathlib import Path

import pytest

from scripts.reward_change_full_coverage import (
    CLOSE,
    RESTART,
    STOP1,
    assess_window,
    comparator_exclusion,
    complete_hourly_inventory,
    exclusion_times,
    registered_change_exclusion,
    trade_poll_flagged,
    utc,
    windows,
)


def test_hourly_inventory_rejects_missing_middle_shard_with_both_endpoints(tmp_path):
    paths = [tmp_path / f"postchange-20261123T{hour:02}.json" for hour in range(13, 24)]
    paths += [tmp_path / f"postchange-20261124T{hour:02}.json" for hour in range(24)]
    paths += [tmp_path / f"postchange-20261125T{hour:02}.json" for hour in range(14)]
    complete_hourly_inventory(paths)
    omitted = Path("postchange-20261124T01.json")
    with pytest.raises(ValueError, match=omitted.name):
        complete_hourly_inventory([p for p in paths if p.name != omitted.name])


def test_event_two_keeps_restart_gap_in_denominator_and_links_late_fetch_flags():
    t = utc("2026-11-24T10:50:24.365479Z")
    at = utc("2026-11-24T16:14:25Z")
    result = assess_window(
        windows(2, t)["0-6h"],
        event=2,
        t=t,
        excluded=None,
        books={},
        receipts={},
        fills=[(t, RESTART, "before_restart"), (at, at, "audit")]
        + [(RESTART, RESTART, f"fill_{i}") for i in range(9)],
        capture=[(RESTART, CLOSE)],
        outages=[],
        audits=[(at, utc("2026-11-24T16:29:40Z"), 11), (CLOSE, CLOSE, 12)],
    )
    assert result["scheduled_book_slots"] == 1440
    assert result["deduplicated_event_fills"] == 10
    assert result["late_fetch_window_ids"] == [11]
    assert result["fill_floor_met"]
    assert result["post_count_gates"] == "insufficient"


def test_event_one_does_not_extend_past_second_change():
    t = utc("2026-11-23T11:28:50.955Z")
    result = assess_window(
        windows(1, t)["6-24h"],
        event=1,
        t=t,
        excluded=None,
        books={},
        receipts={},
        fills=[(STOP1, STOP1, "after_event_one")],
        capture=[(RESTART, CLOSE)],
        outages=[],
    )
    assert result["scheduled_book_slots"] == 4320
    assert result["deduplicated_event_fills"] == 0
    assert result["post_count_gates"] == "unavailable"


def test_event_one_catchup_receipt_must_precede_event_cutoff():
    t = utc("2026-11-23T11:28:50.955Z")
    trade = utc("2026-11-23T13:00:00Z")
    later_receipt = utc("2026-11-23T13:31:00Z")
    result = assess_window(
        windows(1, t)["primary"],
        event=1,
        t=t,
        excluded=None,
        books={},
        receipts={},
        fills=[(trade, later_receipt, "ordinary_catchup"), (trade, STOP1, "too_late")],
        capture=[(trade, STOP1)],
        outages=[],
    )
    assert result["deduplicated_event_fills"] == 1


def test_successful_fallback_trade_poll_has_unknown_earlier_bound():
    poll = {
        "possibly_truncated": "False",
        "error_type": "",
        "window_start_reached": "True",
        "poll_window_start": "2026-11-23T13:00:00Z",
    }
    assert not trade_poll_flagged(
        poll | {"poll_window_start_reason": "previous_capture_end"}
    )
    assert trade_poll_flagged(
        poll | {"poll_window_start_reason": "unknown_previous_capture_end"}
    )
    assert trade_poll_flagged(poll | {"poll_window_start_unknown": "True"})


def test_registered_event_two_uses_first_post_reset_change_not_treatment_row():
    cid = "0xc2ea0e9bbe2da497f533cb1fecf389410c2095b1153b602fb81a7662f6ba7830"
    t0 = utc("2026-11-24T10:50:24.365479Z")
    later = utc("2026-11-25T08:19:57.089667Z")
    times = exclusion_times(
        {
            "public-postchange-20261123": {cid: [t0]},
            "public-postchange-20261123b": {cid: [later]},
        }
    )
    assert registered_change_exclusion(times, cid, t0) == later


def test_registered_event_two_without_later_change_is_not_excluded_by_treatment_row():
    cid = "0x9b786700f51dc9540f016267a69245616f53e93563de3fc5a1ac3a16f66310c4"
    t0 = utc("2026-11-24T10:50:24.429677Z")
    times = exclusion_times({"public-postchange-20261123": {cid: [t0]}})
    assert registered_change_exclusion(times, cid, t0) is None


def test_comparator_uses_earliest_raw_settings_row_across_pilot_reset():
    cid = "0x33b2636d05ee172f370049ccc84d185aedf23cc893f4c82e7997e13ecc29c704"
    first = utc("2026-11-23T14:23:23.534082Z")
    later = utc("2026-11-25T04:35:56.795212Z")
    times = exclusion_times(
        {
            "public-postchange-20261123": {cid: [first]},
            "public-postchange-20261123b": {cid: [later]},
        }
    )
    assert comparator_exclusion(times, cid) == first


def test_event_two_post_reset_reward_change_invalidates_containing_bin():
    t0 = utc("2026-11-24T10:50:24.365479Z")
    later = utc("2026-11-25T08:19:57.089667Z")
    result = assess_window(
        windows(2, t0)["6-24h"],
        event=2,
        t=t0,
        excluded=later,
        books={},
        receipts={},
        fills=[],
        capture=[(RESTART, CLOSE)],
        outages=[],
    )
    assert result["post_count_gates"] == "insufficient_exclusion"
