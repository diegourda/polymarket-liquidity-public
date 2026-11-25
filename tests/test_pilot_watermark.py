import pytest

from pmliq.pilot_archive import advance_trade_watermark


def poll(start=10, end=20, **changes):
    row = dict(condition_id="c0", collected_at=f"2026-11-21T12:00:{end:02d}Z",
               poll_window_start=f"2026-11-21T12:00:{start:02d}Z",
               poll_window_end=f"2026-11-21T12:00:{end:02d}Z",
               possibly_truncated=False, window_start_reached=True,
               failed_page=None, error_type=None)
    row.update(changes)
    return row


@pytest.mark.parametrize("changes", [
    {"possibly_truncated": True}, {"window_start_reached": False},
    {"failed_page": 1}, {"error_type": "ReadTimeout"},
])
def test_nonqualifying_poll_does_not_advance(changes):
    row = poll(**changes)
    assert advance_trade_watermark(None, row) is None
    assert advance_trade_watermark(row["poll_window_start"], row) == row["poll_window_start"]


def test_capped_then_disconnected_success_retains_hole_until_backfill():
    watermark = poll()["poll_window_start"]
    assert advance_trade_watermark(watermark, poll(possibly_truncated=True)) == watermark
    assert advance_trade_watermark(watermark, poll(start=20, end=30)) == watermark
    assert advance_trade_watermark(watermark, poll(start=10, end=40)) == poll(end=40)["poll_window_end"]
    assert advance_trade_watermark(None, poll()) == poll()["poll_window_end"]
