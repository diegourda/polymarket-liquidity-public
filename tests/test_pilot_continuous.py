import copy
import hashlib
import json
import threading
import time
from types import SimpleNamespace

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_archive import manifests
from pmliq.pilot_collect import frozen_roster, stamp
from pmliq.pilot_continuous import ContinuousPilot, MANIFEST_ONLY, continuous
from pmliq.pilot_continuous_store import ContinuousStore, RunStore
from pmliq.pilot_evidence import CLOCK_ID, uid
from pmliq.pilot_io import JobStorageLimit, PublicClient, StopPilot, utc_seconds
from pmliq.pilot_ws import MarketSocket
from test_pilot import Clock, Client, prepare


@pytest.fixture(autouse=True)
def no_billing_requests(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY_OWNER", raising=False)


class YieldingClock(Clock):
    def __init__(self, root, exit_at=130):
        super().__init__()
        self.root, self.exit_at = root, exit_at
        self.hooks = []
        self.last_ns = -1
        self.ns_lock = threading.Lock()

    def sleep(self, seconds):
        super().sleep(seconds)
        if self.exit_at is not None and self.elapsed >= self.exit_at:
            (self.root / "EXIT_AT_BOUNDARY").touch(exist_ok=True)
            self.exit_at = None
        for hook in self.hooks:
            hook()
        time.sleep(0.0005)

    def ns(self):
        with self.ns_lock:
            self.last_ns = max(self.last_ns + 1, int(self.mono() * 1e9))
            return self.last_ns


class Transport(PublicClient):
    def __init__(
        self, clock, config, count=1, change_at=None, one_change=False, delay=0
    ):
        super().__init__(
            clock.mono() + 10000,
            config["end_utc"],
            lambda *a, **kw: None,
            clock.mono,
            clock.wall,
            clock.sleep,
            mono_ns=clock.ns,
        )
        self.fixture, self.clock = Client(count), clock
        self.gamma_calls = 0
        self.change_at, self.one_change, self.delay = change_at, one_change, delay
        self.pass_intervals, self.book_times, self.thread_ids = [], [], set()
        self.fail_token = None
        self.empty_gamma = False

    def respond(self, url, body):
        self.thread_ids.add(threading.get_ident())
        content = json.dumps(body).encode()
        timing = dict(
            request_id=uid(),
            operation_id=uid(),
            attempt=1,
            endpoint=url,
            method="GET",
            sent_at=stamp(self.clock.wall()),
            received_at=stamp(self.clock.wall()),
            received_mono_ns=self.clock.ns(),
            finished_at=stamp(self.clock.wall()),
            clock_id=CLOCK_ID,
            body_sha256=hashlib.sha256(content).hexdigest(),
        )
        self.record_timing(timing)
        if self.raw:
            self.raw(url, content)
        return body

    def get(self, url, **params):
        self.check_stop()
        if "gamma-api" in url:
            self.gamma_calls += 1
            if self.gamma_calls > 1 and self.delay:
                started = self.clock.mono()
                target = started + self.delay
                while self.clock.mono() < target:
                    self.check_stop()
                    time.sleep(0.0001)
                self.pass_intervals.append((started, self.clock.mono()))
            body = [] if self.empty_gamma else copy.deepcopy(self.fixture.markets)
        elif "/fee-rate" in url:
            if self.fail_token == params["token_id"]:
                raise requests.ConnectionError("fixture failure")
            changed = self.change_at is not None and self.gamma_calls >= self.change_at
            if self.one_change:
                changed = changed and params["token_id"] in ("t0", "n0")
            body = {"base_fee": int(changed)}
        else:
            body = self.fixture.get(url, **params)
        return self.respond(url, body)

    def books(self, tokens):
        self.check_stop()
        self.book_times.append(self.clock.mono())
        return self.respond(
            "https://clob.polymarket.com/books", self.fixture.books(tokens)
        )


class Socket(MarketSocket):
    instances = []

    def __init__(self, tokens):
        super().__init__(tokens)
        self.last_frame = -1
        self.instances.append(self)

    def start(self):
        self.app = SimpleNamespace(send=lambda payload: None)
        self.open(self.app)

    def drain(self, limit=1000):
        now = self.wall()
        if self.connected and now - self.last_frame >= 1 and self.tokens:
            self.last_frame = now
            self.emit(
                "frame",
                json.dumps(
                    [
                        dict(
                            event_type="book",
                            asset_id=self.tokens[0],
                            bids=[dict(price=".49", size="1")],
                            asks=[dict(price=".51", size="1")],
                        ),
                        dict(event_type="last_trade_price", asset_id=self.tokens[0]),
                    ]
                ),
            )
        return super().drain(limit)

    def stop(self, reason="unspecified", intent="unknown"):
        self.connected = False
        self.emit(
            "ws_close_requested",
            dict(close_initiator="local", close_intent=intent, shutdown_reason=reason),
        )


def fixture(tmp_path, count=1, exit_at=130, **transport):
    _, config = prepare(tmp_path, count)
    clock = YieldingClock(tmp_path, exit_at)
    client = Transport(clock, config, count=count, **transport)
    Socket.instances = []
    return config, clock, client


def collect(tmp_path, clock, client, **kwargs):
    return continuous(
        tmp_path,
        minutes=2,
        client=client,
        socket_factory=Socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
        clock_sampler=lambda *a, **kw: [],
        mono_ns=clock.ns,
        **kwargs,
    )


def test_three_runs_keep_connection_capture_and_complete_boundary_settings(tmp_path):
    config, clock, client = fixture(tmp_path, exit_at=160, delay=8)
    result = collect(tmp_path, clock, client)
    runs = manifests(tmp_path)
    captured = [row for row in runs if row["capture_started_at"]]
    assert len(captured) >= 3
    assert result["exit_at_boundary"]
    assert len(Socket.instances) == 1
    assert len({row["continuous_session_id"] for row in runs}) == 1
    assert captured[0]["boundary_mode"] == "cold_start"
    assert captured[0]["previous_run_id"] is None
    for previous, current in zip(captured, captured[1:]):
        assert previous["capture_finished_at"] == current["capture_started_at"]
        assert (
            previous["capture_finished_mono_ns"] == current["capture_started_mono_ns"]
        )
        assert not current["capture_monotonic_unknown"]
        assert current["previous_run_id"] == previous["run_id"]
        assert current["boundary_mode"] == "continuous"
    for run in captured:
        assert 0 < run["capture_duration_seconds"] <= 120
        fees = [
            r for r in previous_rows(tmp_path, "fees") if r["run_id"] == run["run_id"]
        ]
        assert {r["phase"] for r in fees} == {"start", "end"}
        assert len(fees) == 4
        lifecycle = [
            r
            for r in previous_rows(tmp_path, "market_lifecycle")
            if r["run_id"] == run["run_id"]
        ]
        assert lifecycle[0]["record_kind"] == "initial"
        for table, count in run["row_counts"].items():
            assert (
                sum(
                    r["run_id"] == run["run_id"] for r in previous_rows(tmp_path, table)
                )
                == count
            )
    ws = previous_rows(tmp_path, "raw_ws")
    assert len({r["ws_connection_id"] for r in ws}) == 1
    for row in ws:
        owned = next(run for run in captured if run["run_id"] == row["run_id"])
        assert (
            owned["capture_started_mono_ns"]
            <= int(row["received_mono_ns"])
            < owned["capture_finished_mono_ns"]
        )
    assert {r["run_id"] for r in ws} == {r["run_id"] for r in captured}
    assert len(previous_rows(tmp_path, "fills")) == 1
    for current in captured[1:]:
        polls = [
            r
            for r in previous_rows(tmp_path, "trade_polls")
            if r["run_id"] == current["run_id"]
        ]
        assert polls[0]["poll_window_start"] == current["capture_started_at"]
        assert polls[0]["poll_window_start_reason"] == "previous_capture_end"
    for start, end in client.pass_intervals:
        assert any(
            start <= utc_seconds(row["received_at"]) - clock.epoch <= end for row in ws
        )
    assert any(
        start < tick < end
        for start, end in client.pass_intervals
        for tick in client.book_times
    )
    gaps = [
        r
        for r in previous_rows(tmp_path, "gaps")
        if r["gap_type"] == "planned_job_boundary"
    ]
    assert len(gaps) == 2
    assert any("control_file_consumed" in row["reason"] for row in gaps)
    assert not (tmp_path / "EXIT_AT_BOUNDARY").exists()
    assert not (tmp_path / "STOP.json").exists()
    assert not set(previous_rows(tmp_path, "runs")[0]) & MANIFEST_ONLY
    assert client.gamma_calls == 1 + 2 * len(captured)
    assert config["raw_cap_bytes"] == 2_000_000_000


@pytest.mark.parametrize("change_at", [2, 3])
def test_boundary_pass_stop_is_complete_and_successor_has_no_capture(
    tmp_path, change_at
):
    config, clock, client = fixture(tmp_path, count=6, change_at=change_at)
    result = collect(tmp_path, clock, client)
    runs = manifests(tmp_path)
    assert len(runs) == 2
    captured, stopped = sorted(runs, key=lambda row: row["capture_started_at"] is None)
    assert result["status"] == captured["status"] == "completed"
    assert captured["capture_finished_at"]
    assert stopped["status"] == "stopped"
    assert stopped["capture_started_at"] is stopped["capture_finished_at"] is None
    reason = "rule_fee_reward_change_over_20_percent"
    assert stopped["stop_reason"] == reason
    assert json.loads((tmp_path / "STOP.json").read_text())["reason"] == reason
    phase = "end" if change_at == 2 else "start"
    owner = captured if change_at == 2 else stopped
    rows = [
        r
        for r in previous_rows(tmp_path, "fees")
        if r["run_id"] == owner["run_id"] and r["phase"] == phase
    ]
    assert {r["condition_id"] for r in rows} == {f"c{i}" for i in range(6)}
    assert len(rows) == 12
    assert (
        len(
            json.loads(
                (tmp_path / "pilot_state" / f"{config['pilot_id']}.json").read_text()
            )["excluded"]
        )
        == 6
    )


def test_exclusion_at_boundary_reconnects_with_honest_gap(tmp_path):
    _, clock, client = fixture(
        tmp_path, count=6, change_at=3, one_change=True, exit_at=90
    )
    collect(tmp_path, clock, client)
    assert len(Socket.instances) == 2
    assert set(Socket.instances[0].tokens) - set(Socket.instances[1].tokens) == {
        "t0",
        "n0",
    }
    assert Socket.instances[0].ws_connection_id != Socket.instances[1].ws_connection_id
    assert Socket.instances[0].ws_session_id == Socket.instances[1].ws_session_id
    gaps = previous_rows(tmp_path, "gaps")
    reconnect = next(row for row in gaps if row["reason"] == "active_token_set_changed")
    assert reconnect["gap_type"] == "ws_reconnect"
    assert json.loads(reconnect["incident_ids"])
    assert not (tmp_path / "STOP.json").exists()


def test_receipts_before_at_and_after_boundary_route_not_processing_time(tmp_path):
    config, clock, client = fixture(tmp_path)
    roster, _ = frozen_roster(tmp_path, config["pilot_id"])
    store = ContinuousStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
    runner = ContinuousPilot(
        store,
        roster,
        config,
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    runner.boundaries = [(0, clock.epoch, "old"), (10, clock.epoch + 1, "new")]
    try:
        for table in (
            "quotes",
            "book_events",
            "raw_ws",
            "ws_events",
            "ws_incident_events",
            "http_requests",
            "fills",
            "trade_polls",
        ):
            for mono in (9, 10, 11):
                client.local.timing = dict(received_mono_ns=mono)
                runner.write(
                    table, [dict(runner.base(), received_mono_ns=mono, token_id="t0")]
                )
        store.flush()
        for table in (
            "quotes",
            "book_events",
            "raw_ws",
            "ws_events",
            "ws_incident_events",
            "http_requests",
            "fills",
            "trade_polls",
        ):
            assert len(previous_rows(tmp_path, table)) == 3
            for row in previous_rows(tmp_path, table):
                assert row["run_id"] == (
                    "old" if int(row["received_mono_ns"]) < 10 else "new"
                )
    finally:
        store.close()


def test_terminal_receipts_keep_raw_without_post_capture_quotes(tmp_path):
    config, clock, client = fixture(tmp_path)
    roster, _ = frozen_roster(tmp_path, config["pilot_id"])
    store = ContinuousStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
    runner = ContinuousPilot(
        store,
        roster,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    runner.boundaries = [(0, clock.epoch, "r")]
    runner.capture_cutoff = 10, clock.epoch + 1
    try:
        for mono in (9, 10, 11):
            runner.write(
                "quotes", [dict(runner.base(), received_mono_ns=mono, token_id="t0")]
            )
        runner.write(
            "raw_ws", [dict(runner.base(), received_mono_ns=11, payload="raw evidence")]
        )
        store.flush()
        assert len(previous_rows(tmp_path, "quotes")) == 1
        assert previous_rows(tmp_path, "raw_ws")[0]["payload"] == "raw evidence"
        assert runner.post_capture_rows == {"quotes": 2}
    finally:
        store.close()


def test_manifest_io_is_off_capture_path(tmp_path, monkeypatch):
    _, clock, client = fixture(tmp_path, exit_at=90)
    original = RunStore._write_part
    blocked, released = threading.Event(), threading.Event()
    at = []

    def write(store, table, day, run_id, fields, rows, control):
        if (
            table == "runs"
            and store.run_counts[run_id]["runs"] == 1
            and not blocked.is_set()
        ):
            at.append(clock.mono())
            blocked.set()
            assert released.wait(3), "collector waited for boundary I/O"
        return original(store, table, day, run_id, fields, rows, control)

    monkeypatch.setattr(RunStore, "_write_part", write)
    clock.hooks.append(
        lambda: released.set() if at and clock.mono() > at[0] + 2 else None
    )
    collect(tmp_path, clock, client)
    assert blocked.is_set() and released.is_set()
    assert any(at[0] < tick <= at[0] + 3 for tick in client.book_times) or any(
        utc_seconds(row["received_at"]) - clock.epoch > at[0]
        for row in previous_rows(tmp_path, "raw_ws")
    )


def test_run_storage_cap_is_not_cumulative_across_logical_runs(tmp_path):
    store = RunStore(tmp_path, "p", 2_000_000_000, 65536 + 8192)
    row = dict(collected_at="2026-11-21T12:00:00Z", token_id="t")
    store.flush_seconds = 0
    store.write("quotes", [row], "first")
    store.write("quotes", [row], "second")
    assert (
        store.run_counts["first"]["quotes"] == store.run_counts["second"]["quotes"] == 1
    )
    with pytest.raises(JobStorageLimit):
        store.write("quotes", [row], "first")
    assert not (tmp_path / "STOP.json").exists()


def test_successor_raw_parts_cannot_displace_incumbent_quotes(tmp_path):
    store = RunStore(tmp_path, "p", 2_000_000_000, 65536 + 12288)
    row = dict(collected_at="2026-11-21T12:00:00Z", token_id="t")
    store.write("quotes", [row], "old")
    store.write("raw_ws", [row], "new")
    store.run_bytes["new"] = 12288
    with pytest.raises(JobStorageLimit):
        store.flush()
    assert len(previous_rows(tmp_path, "quotes")) == 1
    assert store.run_discarded["new"]["raw_ws"] == 1
    assert store.run_discarded["old"]["quotes"] == 0


def test_global_cap_still_stops_and_writer_errors_outrank_job_cap(tmp_path):
    store = RunStore(tmp_path, "p", 0, None)
    with pytest.raises(StopPilot, match="raw_size_cap_2GB"):
        store.write(
            "quotes", [dict(collected_at="2026-11-21T12:00:00Z", token_id="t")], "r"
        )
        store.flush()
    assert (
        json.loads((tmp_path / "STOP.json").read_text())["reason"] == "raw_size_cap_2GB"
    )
    writer = ContinuousStore(tmp_path, "p", 2_000_000_000, None)
    try:
        writer.record_error(JobStorageLimit("first"))
        writer.record_error(OSError("disk"))
        writer.record_error(JobStorageLimit("later"))
        assert isinstance(writer.error, OSError)
    finally:
        writer.close()


def test_writer_failure_is_reported_with_immutable_manifest(tmp_path, monkeypatch):
    _, clock, client = fixture(tmp_path)
    original = RunStore._write_part

    def write(store, table, *args):
        if table == "quotes":
            raise OSError("fixture disk failure")
        return original(store, table, *args)

    monkeypatch.setattr(RunStore, "_write_part", write)
    with pytest.raises(OSError, match="fixture disk failure"):
        collect(tmp_path, clock, client)
    assert any(row["status"] == "failed" for row in manifests(tmp_path))


@pytest.mark.parametrize("empty", [True, False])
def test_empty_gamma_and_failed_token_keep_observable_pass_rows(tmp_path, empty):
    _, clock, client = fixture(tmp_path, exit_at=1)
    client.empty_gamma = empty
    client.fail_token = None if empty else "n0"
    collect(tmp_path, clock, client)
    gaps = previous_rows(tmp_path, "gaps")
    if empty:
        assert previous_rows(tmp_path, "fees") == []
        assert any(row["gap_type"] == "metadata_missing" for row in gaps)
    else:
        rows = previous_rows(tmp_path, "fees")
        assert {row["token_id"] for row in rows} == {"t0"}
        assert {row["phase"] for row in rows} == {"start", "end"}
        assert any("token_settings:ConnectionError" in row["reason"] for row in gaps)
    assert not (tmp_path / "STOP.json").exists()


def test_unready_boundary_stops_at_span_limit_instead_of_extending_capture(tmp_path):
    _, clock, client = fixture(tmp_path, exit_at=None, delay=180)
    result = collect(tmp_path, clock, client)
    assert result["status"] == "deadline"
    assert result["capture_duration_seconds"] <= 120
    assert len(Socket.instances) == 1
    assert not (tmp_path / "STOP.json").exists()


def test_auth_stop_survives_full_continuous_evidence_queue(tmp_path):
    config, clock, _ = fixture(tmp_path)
    roster, _ = frozen_roster(tmp_path, config["pilot_id"])
    store = ContinuousStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
    transport = PublicClient(
        100,
        config["end_utc"],
        lambda *a, **kw: None,
        clock.mono,
        clock.wall,
        clock.sleep,
        mono_ns=clock.ns,
    )
    runner = ContinuousPilot(
        store,
        roster,
        config,
        "r",
        transport,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    transport.raw, transport.evidence = runner.raw, runner.http_evidence
    response = requests.Response()
    response.status_code, response._content = 401, b"forbidden fixture"
    transport.session = SimpleNamespace(request=lambda *a, **kw: response)
    store.queue_limit = 0
    try:
        with pytest.raises(
            StopPilot, match="endpoint_requires_auth_or_forbidden"
        ) as raised:
            transport.get("https://clob.polymarket.com/fee-rate", token_id="t0")
        runner.stop_acquisition(raised.value)
        assert (
            json.loads((tmp_path / "STOP.json").read_text())["reason"]
            == "endpoint_requires_auth_or_forbidden:clob.polymarket.com"
        )
        assert isinstance(store.error, JobStorageLimit)
    finally:
        store.close()


def test_approved_window_and_invalid_or_empty_entry_paths(tmp_path):
    config, clock, client = fixture(tmp_path, exit_at=None)
    with pytest.raises(ValueError):
        continuous(tmp_path, minutes=31)
    outside = continuous(tmp_path, wall=lambda: utc_seconds(config["end_utc"]))
    assert outside == dict(status="outside_approved_window")
    config["end_utc"] = stamp(clock.wall() + 145)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    result = collect(tmp_path, clock, client, config_path=path)
    assert result["status"] == "deadline"
    assert clock.mono() <= 145.00001
    assert all(
        row["capture_duration_seconds"] <= 120
        for row in manifests(tmp_path)
        if row["capture_started_at"]
    )
    (tmp_path / "STOP.json").write_text("{}")
    assert collect(tmp_path, clock, client) == dict(
        status="stopped", reason="existing_STOP_marker"
    )


def test_cli_dispatch_keeps_one_shot_call_unchanged(monkeypatch, capsys):
    from pmliq.__main__ import main

    calls = []
    monkeypatch.setattr(
        "pmliq.pilot_collect.pilot",
        lambda *args: calls.append(("single", args)) or {"status": "single"},
    )
    monkeypatch.setattr(
        "pmliq.pilot_continuous.continuous",
        lambda *args: calls.append(("continuous", args)) or {"status": "continuous"},
    )
    monkeypatch.setattr("sys.argv", ["pmliq", "pilot"])
    main()
    assert json.loads(capsys.readouterr().out) == {"status": "single"}
    monkeypatch.setattr("sys.argv", ["pmliq", "pilot", "--continuous"])
    main()
    assert json.loads(capsys.readouterr().out) == {"status": "continuous"}
    assert calls[0][1] == calls[1][1]
