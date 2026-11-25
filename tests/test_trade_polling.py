import json

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_archive import manifests, previous_capture_ends
from pmliq.pilot_collect import Pilot, frozen_roster, pilot, stamp
from pmliq.pilot_config import load_config
from pmliq.pilot_continuous import continuous
from pmliq.pilot_io import Store
from test_pilot import Client
from test_pilot_continuous import Socket, Transport, fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY_OWNER", raising=False)

    def fail(*args, **kwargs):
        raise AssertionError("Network prohibited in offline tests")

    monkeypatch.setattr(requests.sessions.Session, "request", fail)


def config_file(root, config, enabled):
    config = dict(config)
    if enabled is not None:
        config["trade_polling_enabled"] = enabled
    path = root / f"trade-config-{enabled}.json"
    path.write_text(json.dumps(config))
    return path


def execute(root, clock, client, path, mode):
    return (pilot if mode == "single" else continuous)(
        root,
        config_path=path,
        minutes=0.2 if mode == "single" else 2,
        client=client,
        socket_factory=Socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
        clock_sampler=lambda *args, **kwargs: [],
        mono_ns=clock.ns,
    )


@pytest.mark.parametrize("value", [None, "false", 0, 1, [], {}])
def test_trade_polling_rejects_non_boolean(tmp_path, value):
    config = dict(load_config(), trade_polling_enabled=value)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="trade_polling_enabled must be a boolean"):
        load_config(path)


@pytest.mark.parametrize("enabled", [None, True, False])
@pytest.mark.parametrize(
    "mode,workers", [("single", False), ("single", True), ("continuous", True)]
)
def test_trade_polling_flag_controls_requests_and_state(
    tmp_path, monkeypatch, enabled, mode, workers
):
    config, clock, transport = fixture(tmp_path)
    client = transport if workers else Client()
    path = config_file(tmp_path, config, enabled)
    runners, scheduled, requests_made = [], [], []
    original_init, original_trades, original_get = (
        Pilot.__init__,
        Pilot.trades,
        client.get,
    )
    history = {"c0": stamp(clock.wall() - 3600)}

    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        if enabled is False:
            self.last_poll = dict(history)
            self.previous_capture_ends = dict(history)
        runners.append(self)

    def trades(self, condition):
        scheduled.append(condition)
        return original_trades(self, condition)

    def get(url, **params):
        requests_made.append(url)
        return original_get(url, **params)

    monkeypatch.setattr(Pilot, "__init__", init)
    monkeypatch.setattr(Pilot, "trades", trades)
    monkeypatch.setattr(client, "get", get)
    execute(tmp_path, clock, client, path, mode)
    saved = [row for row in manifests(tmp_path) if row["capture_started_at"]]
    assert len(saved) >= (2 if mode == "continuous" else 1)
    assert all(row["status"] == "completed" for row in saved)
    data_calls = [url for url in requests_made if "data-api.polymarket.com" in url]
    polls = previous_rows(tmp_path, "trade_polls")
    if enabled is False:
        assert not data_calls and not polls and not scheduled
        assert not previous_rows(tmp_path, "fills")
        assert all(runner.last_poll == history for runner in runners)
        assert all(runner.previous_capture_ends == history for runner in runners)
        assert all(row["config"]["trade_polling_enabled"] is False for row in saved)
        assert all(row["row_counts"].get("trade_polls", 0) == 0 for row in saved)
    else:
        assert data_calls and polls and scheduled
        assert all(runner.last_poll for runner in runners)
        assert all(
            ("trade_polling_enabled" in row["config"]) == (enabled is not None)
            for row in saved
        )
    assert previous_rows(tmp_path, "raw_ws")
    assert previous_rows(tmp_path, "book_events")
    assert previous_rows(tmp_path, "fees")
    assert any(
        row["source"] == "rest_checkpoint" for row in previous_rows(tmp_path, "quotes")
    )
    if mode == "continuous":
        assert all(
            old["capture_finished_at"] == new["capture_started_at"]
            for old, new in zip(saved, saved[1:])
        )


def test_direct_disabled_trades_is_noop_before_http_or_poll_state(tmp_path):
    config, clock, client = fixture(tmp_path)
    config["trade_polling_enabled"] = False
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        frozen,
        config,
        "direct",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.last_poll = {"c0": stamp(clock.wall() - 60)}
    before = dict(runner.last_poll)
    calls = []

    def get(*args, **kwargs):
        calls.append(args)
        raise AssertionError("Disabled direct call reached HTTP")

    client.get = get
    runner._trades("c0")
    runner.trades("c0")
    runner._trades("unknown_condition")
    assert not calls
    assert runner.last_poll == before
    assert not runner.last_poll_started
    assert not runner.poll_window_unknown and not runner.poll_window_reason
    assert not runner.store.counts


@pytest.mark.parametrize("deferred_mode", ["single", "continuous"])
def test_reenabled_poll_backfills_from_last_successful_market_poll(
    tmp_path, deferred_mode
):
    config, clock, client = fixture(tmp_path)
    enabled_path = config_file(tmp_path, config, True)
    execute(tmp_path, clock, client, enabled_path, "single")
    expected = {"c0": previous_rows(tmp_path, "trade_polls")[-1]["poll_window_end"]}
    assert previous_capture_ends(tmp_path, config["pilot_id"]) == expected
    old_polls = len(previous_rows(tmp_path, "trade_polls"))
    disabled_path = config_file(tmp_path, config, False)
    execute(tmp_path, clock, client, disabled_path, deferred_mode)
    assert len(previous_rows(tmp_path, "trade_polls")) == old_polls
    assert previous_capture_ends(tmp_path, config["pilot_id"]) == expected
    clock.sleep(30)
    client = Transport(clock, config)
    result = execute(tmp_path, clock, client, enabled_path, "single")
    resumed = [
        row
        for row in previous_rows(tmp_path, "trade_polls")
        if row["run_id"] == result["run_id"]
    ]
    assert resumed
    assert resumed[0]["poll_window_start"] == expected["c0"]
    assert resumed[0]["poll_window_start_reason"] == "previous_market_poll_end"
    assert resumed[0]["poll_window_start_unknown"] == "False"
    assert int(resumed[0]["page_cap"]) == config["trade_backfill_page_cap"]
