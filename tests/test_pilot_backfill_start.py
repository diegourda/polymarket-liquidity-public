import json

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_archive import previous_capture_ends, previous_trade_bounds
from pmliq.pilot_collect import Pilot, frozen_roster, stamp
from pmliq.pilot_io import Store, utc_seconds
from pmliq.roster import roster
from test_pilot import Client, Clock, Socket, prepare
from test_pilot_continuous import collect, fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY_OWNER", raising=False)

    def fail(*args, **kwargs):
        raise AssertionError("Network prohibited in offline tests")

    monkeypatch.setattr(requests.sessions.Session, "request", fail)


def seed_history(root, config, clock):
    t0, t1, t2 = [stamp(clock.wall() - offset) for offset in (300, 200, 100)]
    folder = root / "run_manifests"
    folder.mkdir()
    (folder / "historical.json").write_text(
        json.dumps(
            dict(
                run_id="historical",
                pilot_id=config["pilot_id"],
                started_at=stamp(clock.wall() - 400),
                capture_finished_at=t2,
            )
        )
    )
    rows = [
        dict(
            condition_id="c0",
            poll_window_end=t1,
            error_type=None,
            possibly_truncated=False,
        ),
        dict(
            condition_id="c1",
            poll_window_end=t0,
            error_type=None,
            possibly_truncated=False,
        ),
        dict(
            condition_id="c1",
            poll_window_end=t1,
            error_type="ReadTimeout",
            possibly_truncated=False,
        ),
        dict(
            condition_id="c0",
            poll_window_end=t2,
            error_type=None,
            possibly_truncated=True,
        ),
    ]
    store = Store(root, config["pilot_id"])
    store.write(
        "trade_polls",
        [
            dict(
                row,
                run_id="historical",
                pilot_id=config["pilot_id"],
                collected_at=row["poll_window_end"],
                poll_window_start=t0,
                window_start_reached=True,
            )
            for row in rows
        ],
        "historical",
        control=True,
    )
    store.write(
        "trade_polls",
        [
            dict(
                run_id="foreign",
                pilot_id="other-pilot",
                condition_id="c0",
                collected_at=t2,
                poll_window_end=t2,
                error_type=None,
                possibly_truncated=False,
            )
        ],
        "foreign",
        control=True,
    )
    return t0, t1, t2


def test_archive_and_first_polls_use_each_markets_successful_end(tmp_path):
    client, config = prepare(tmp_path, count=3)
    clock = Clock()
    t0, t1, t2 = seed_history(tmp_path, config, clock)
    expected = {"c0": t1, "c1": t0, "c2": t2}
    assert previous_capture_ends(tmp_path, config["pilot_id"], expected) == expected
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        frozen,
        config,
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    client.get = lambda *args, **kwargs: []
    for condition in expected:
        runner.trades(condition)
    polls = [
        row for row in previous_rows(tmp_path, "trade_polls") if row["run_id"] == "new"
    ]
    assert len(polls) == 3
    for row in polls:
        condition = row["condition_id"]
        assert row["poll_window_start"] == expected[condition]
        assert row["poll_window_start_unknown"] == "False"
        assert row["poll_window_start_reason"] == (
            "previous_capture_end" if condition == "c2" else "previous_market_poll_end"
        )
        assert int(row["page_cap"]) == config["trade_backfill_page_cap"]


def test_empty_history_and_unmanifested_poll_is_not_replayed(tmp_path):
    _, config = prepare(tmp_path)
    assert previous_trade_bounds(tmp_path, config["pilot_id"], ["c0"]) == ({}, {})
    end = stamp(Clock().wall() - 100)
    store = Store(tmp_path, config["pilot_id"])
    store.write(
        "trade_polls",
        [
            dict(
                run_id="unsealed",
                pilot_id=config["pilot_id"],
                condition_id="c0",
                collected_at=end,
                poll_window_end=end,
                error_type=None,
                possibly_truncated=False,
            )
        ],
        "unsealed",
        control=True,
    )
    assert previous_trade_bounds(tmp_path, config["pilot_id"], ["c0", "c1"]) == ({}, {})


def test_failed_and_capped_attempts_do_not_advance_successful_bound(tmp_path):
    client, config = prepare(tmp_path)
    config.update(trade_page_cap=1, trade_backfill_page_cap=1, trade_page_size=1)
    clock = Clock()
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        frozen,
        config,
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    before = stamp(clock.wall() - 100)
    runner.previous_capture_ends["c0"] = before

    def capped(*args, **kwargs):
        return dict(
            data=[
                dict(
                    condition_id="c0",
                    token_id="t0",
                    side="BUY",
                    size=1,
                    price=0.5,
                    timestamp=clock.wall() - 1,
                )
            ],
            pagination=dict(has_more=True, next_cursor="next"),
        )

    client.get = capped
    runner.trades("c0")
    assert not runner.last_successful_poll
    assert any(
        row["gap_type"] == "trade_page_cap" for row in previous_rows(tmp_path, "gaps")
    )

    def failed(*args, **kwargs):
        raise requests.ReadTimeout("fixture failure")

    client.get = failed
    clock.sleep(30)
    runner.trades("c0")
    assert not runner.last_successful_poll

    def qualifying(*args, **kwargs):
        result = capped()
        result["data"][0]["timestamp"] = clock.wall() - 1000
        return result

    client.get = qualifying
    clock.sleep(30)
    runner.trades("c0")
    assert runner.last_successful_poll == {"c0": stamp(clock.wall())}


@pytest.mark.parametrize("rotate", [False, True])
def test_boundary_retains_different_market_successful_ends(tmp_path, rotate):
    old_root = tmp_path / "old"
    old_root.mkdir()
    config, clock, client = fixture(old_root, count=2, exit_at=130)
    if rotate:
        new_root = tmp_path / "new"
        new_root.mkdir()
        destination = dict(config, pilot_id="destination")
        roster(new_root, destination["pilot_id"], client=Client(2))
        path = new_root / "config.json"
        path.write_text(json.dumps(destination))
        (old_root / "ROTATE_TO.json").write_text(
            json.dumps(dict(data_dir=str(new_root), config=str(path)))
        )

        def rotated():
            if not (old_root / "ROTATE_TO.json").exists():
                clock.root = new_root

        clock.hooks.append(rotated)
    else:
        new_root = old_root
    calls = {"c0": 0, "c1": 0}
    original = client.get

    def get(url, **params):
        if "data-api.polymarket.com" in url:
            condition = params["condition"]
            calls[condition] += 1
            if condition == "c1" and calls[condition] > 1:
                client.respond(url, [])
                raise requests.ReadTimeout("later poll failed")
            return client.respond(
                url,
                [
                    dict(
                        condition_id=condition,
                        token_id="t" + condition[1:],
                        side="BUY",
                        price=0.5,
                        size=1,
                        timestamp=clock.wall() - 1000,
                    )
                ],
            )
        return original(url, **params)

    client.get = get
    collect(old_root, clock, client)
    old_polls = previous_rows(old_root, "trade_polls")
    old_run = min(old_polls, key=lambda r: utc_seconds(r["collected_at"]))["run_id"]
    succeeded = [
        row for row in old_polls if row["run_id"] == old_run and not row["error_type"]
    ]
    expected = {
        condition: max(
            (
                row["poll_window_end"]
                for row in succeeded
                if row["condition_id"] == condition
            ),
            key=utc_seconds,
        )
        for condition in calls
    }
    assert utc_seconds(expected["c1"]) < utc_seconds(expected["c0"])
    next_polls = [
        row
        for row in previous_rows(new_root, "trade_polls")
        if row["run_id"] != old_run
    ]
    for condition, bound in expected.items():
        first = min(
            (row for row in next_polls if row["condition_id"] == condition),
            key=lambda r: utc_seconds(r["collected_at"]),
        )
        assert first["poll_window_start"] == bound
        assert first["poll_window_start_reason"] == "previous_market_poll_end"
        assert int(first["page_cap"]) == config["trade_backfill_page_cap"]
        seeds = [
            row
            for row in previous_rows(new_root, "trade_watermarks")
            if row["run_id"] == first["run_id"] and row["condition_id"] == condition
        ]
        assert len(seeds) == 1 and seeds[0]["watermark_end"] == bound
    destination_pilot = destination["pilot_id"] if rotate else config["pilot_id"]
    assert previous_trade_bounds(new_root, destination_pilot)[0]["c1"] == expected["c1"]
