import json

import pytest

from pmliq.pilot_archive import advance_trade_watermark, previous_trade_bounds
from pmliq.pilot_collect import Pilot, frozen_roster, stamp
from pmliq.history import previous_rows
from pmliq.pilot_continuous_store import RunStore
from pmliq.pilot_io import JobStorageLimit, Store
from test_pilot import Clock, Socket, prepare


def poll(start=10, end=20, **changes):
    row = dict(
        condition_id="c0",
        collected_at=f"2026-11-21T12:00:{end:02d}Z",
        poll_window_start=f"2026-11-21T12:00:{start:02d}Z",
        poll_window_end=f"2026-11-21T12:00:{end:02d}Z",
        possibly_truncated=False,
        window_start_reached=True,
        failed_page=None,
        error_type=None,
    )
    row.update(changes)
    return row


@pytest.mark.parametrize(
    "changes",
    [
        {"possibly_truncated": True},
        {"window_start_reached": False},
        {"failed_page": 1},
        {"error_type": "ReadTimeout"},
    ],
)
def test_nonqualifying_poll_does_not_advance(changes):
    row = poll(**changes)
    assert advance_trade_watermark(None, row) is None
    assert (
        advance_trade_watermark(row["poll_window_start"], row)
        == row["poll_window_start"]
    )


def test_capped_then_disconnected_success_retains_hole_until_backfill():
    watermark = poll()["poll_window_start"]
    assert (
        advance_trade_watermark(watermark, poll(possibly_truncated=True)) == watermark
    )
    assert advance_trade_watermark(watermark, poll(start=20, end=30)) == watermark
    assert (
        advance_trade_watermark(watermark, poll(start=10, end=40))
        == poll(end=40)["poll_window_end"]
    )
    assert advance_trade_watermark(None, poll()) == poll()["poll_window_end"]


@pytest.mark.parametrize("continuous", [False, True])
def test_cap_discard_rewinds_live_and_disk_watermarks(tmp_path, continuous):
    client, config = prepare(tmp_path)
    pilot = config["pilot_id"]
    store = (
        RunStore(tmp_path, pilot, 2_000_000_000, 73728)
        if continuous
        else Store(tmp_path, pilot, flush_seconds=10**9, job_cap=73728)
    )
    frozen, _ = frozen_roster(tmp_path, pilot)
    clock = Clock()
    runner = Pilot(
        store,
        frozen,
        config,
        "run",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    first = dict(poll(), run_id="run", pilot_id=pilot)
    last = dict(poll(start=20, end=30), run_id="run", pilot_id=pilot)
    runner.write("trade_polls", [first])
    runner.write("fills", [dict(collected_at=last["collected_at"], trade_key="lost")])
    runner.write("trade_polls", [last])
    assert runner.last_successful_poll["c0"] == last["poll_window_end"]
    with pytest.raises(JobStorageLimit):
        store.flush()
    assert store.counts["trade_polls"] == 2
    assert store.counts["fills"] == 0
    assert store.discarded_counts["fills"] == 1
    assert runner.last_successful_poll["c0"] == first["poll_window_end"]
    assert store.first_discard_at == last["collected_at"]
    runner.record_trade_poll(dict(poll(start=20, end=40), condition_id="c1"))
    assert "c1" not in runner.last_successful_poll
    folder = tmp_path / "run_manifests"
    folder.mkdir()
    (folder / "run.json").write_text(
        json.dumps(
            dict(
                run_id="run",
                pilot_id=pilot,
                started_at=first["collected_at"],
                capture_finished_at=poll(end=50)["poll_window_end"],
                discarded_row_counts=dict(store.discarded_counts),
                storage_discard_started_at=store.first_discard_at,
            )
        )
    )
    assert previous_trade_bounds(tmp_path, pilot)[0]["c0"] == first["poll_window_end"]


@pytest.mark.parametrize("failed_poll", [False, True])
@pytest.mark.parametrize("reason", ["previous_market_poll_end", "previous_capture_end"])
def test_rotation_seed_survives_destination_without_success(
    tmp_path, failed_poll, reason
):
    pilot = "destination"
    store = Store(tmp_path, pilot)
    anchor = poll()["poll_window_start"]
    store.write(
        "trade_watermarks",
        [
            dict(
                run_id="run",
                pilot_id=pilot,
                collected_at=poll()["collected_at"],
                condition_id="c0",
                watermark_end=anchor,
                watermark_reason=reason,
            )
        ],
        "run",
        control=True,
    )
    if failed_poll:
        store.write(
            "trade_polls",
            [
                dict(
                    poll(start=20, end=30, error_type="ReadTimeout"),
                    run_id="run",
                    pilot_id=pilot,
                )
            ],
            "run",
            control=True,
        )
    folder = tmp_path / "run_manifests"
    folder.mkdir()
    (folder / "run.json").write_text(
        json.dumps(
            dict(
                run_id="run",
                pilot_id=pilot,
                started_at=poll()["collected_at"],
                capture_finished_at=poll(end=50)["poll_window_end"],
                rotated_from=dict(pilot_id="incumbent", run_id="old"),
            )
        )
    )
    assert previous_trade_bounds(tmp_path, pilot)[0]["c0"] == anchor
    assert previous_trade_bounds(tmp_path, pilot)[1]["c0"] == reason


def test_unmanifested_partial_poll_and_seed_gzip_are_not_opened(tmp_path):
    for table in ("trade_polls", "trade_watermarks"):
        folder = tmp_path / table / "date=2026-11-21"
        folder.mkdir(parents=True)
        (folder / "orphan-0001.csv.gz").write_bytes(b"\x1f\x8b\x08\x00")
    assert previous_trade_bounds(tmp_path, "p", ["c0"]) == ({}, {})


def test_actual_capped_then_short_success_keeps_watermark_and_cadence(tmp_path):
    client, config = prepare(tmp_path)
    config.update(trade_page_size=1, trade_page_cap=1, trade_backfill_page_cap=1)
    clock = Clock()
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        frozen,
        config,
        "run",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    anchor = stamp(clock.wall() - 100)
    runner.watermark_initial = {"c0": anchor}
    runner.previous_capture_ends["c0"] = anchor
    timestamp = clock.wall() - 1
    client.get = lambda *a, **kw: dict(
        data=[
            dict(
                condition_id="c0",
                token_id="t0",
                timestamp=timestamp,
                side="BUY",
                price=0.5,
                size=1,
            )
        ],
        pagination=dict(has_more=True, next_cursor="next"),
    )
    runner.trades("c0")
    clock.sleep(30)
    runner.trades("c0")
    rows = previous_rows(tmp_path, "trade_polls")
    assert rows[0]["possibly_truncated"] == "True"
    assert rows[1]["window_start_reached"] == "True"
    assert rows[1]["poll_window_start"] == rows[0]["poll_window_end"]
    assert runner.last_poll["c0"] == rows[1]["poll_window_end"]
    assert runner.last_successful_poll["c0"] == anchor
    assert len(previous_rows(tmp_path, "fills")) == 1


def test_archive_disconnected_success_cannot_skip_seeded_hole(tmp_path):
    pilot = "p"
    store = Store(tmp_path, pilot)
    anchor = poll()["poll_window_start"]
    store.write(
        "trade_watermarks",
        [
            dict(
                run_id="run",
                pilot_id=pilot,
                collected_at=anchor,
                condition_id="c0",
                watermark_end=anchor,
                watermark_reason="previous_market_poll_end",
            )
        ],
        "run",
        control=True,
    )
    store.write(
        "trade_polls",
        [
            dict(row, run_id="run", pilot_id=pilot)
            for row in (
                poll(possibly_truncated=True),
                poll(start=20, end=30),
            )
        ],
        "run",
        control=True,
    )
    folder = tmp_path / "run_manifests"
    folder.mkdir()
    (folder / "run.json").write_text(
        json.dumps(
            dict(
                run_id="run",
                pilot_id=pilot,
                started_at=anchor,
                capture_finished_at=poll(end=50)["poll_window_end"],
            )
        )
    )
    assert previous_trade_bounds(tmp_path, pilot)[0]["c0"] == anchor
