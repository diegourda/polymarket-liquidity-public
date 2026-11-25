from scripts.reward_change_full_coverage import (
    CLOSE,
    PENDING,
    RESTART,
    STOP1,
    assess_window,
    utc,
    windows,
)


def test_event_two_keeps_restart_gap_in_denominator_and_flags_pending_fills():
    t = utc("2026-11-24T10:50:24.365479Z")
    at = utc("2026-11-24T16:14:25Z")
    result = assess_window(
        windows(2, t)["0-6h"],
        event=2,
        t=t,
        cid="ordinary",
        excluded=None,
        books={},
        receipts={},
        fills=[(t, "before_restart"), (at, "audit")]
        + [(RESTART, f"fill_{i}") for i in range(9)],
        capture=[(RESTART, CLOSE)],
        outages=[],
    )
    assert result["scheduled_book_slots"] == 1440
    assert result["deduplicated_event_fills"] == 10
    assert result["late_fetch_flags"] == PENDING
    assert result["fill_floor_depends_if_audit_fills_rejected"]
    assert not result["joint_count_verdict_depends_if_audit_fills_rejected"]


def test_event_one_does_not_extend_past_second_change():
    t = utc("2026-11-23T11:28:50.955Z")
    result = assess_window(
        windows(1, t)["6-24h"],
        event=1,
        t=t,
        cid="ordinary",
        excluded=None,
        books={},
        receipts={},
        fills=[(STOP1, "after_event_one")],
        capture=[(RESTART, CLOSE)],
        outages=[],
    )
    assert result["scheduled_book_slots"] == 4320
    assert result["deduplicated_event_fills"] == 0
    assert result["post_count_gates"] == "unavailable"
