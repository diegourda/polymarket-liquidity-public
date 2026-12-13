import copy
import hashlib
import json
import shutil
import threading
import time
from types import SimpleNamespace

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_archive import manifests
from pmliq.pilot_collect import frozen_roster, outcome_tokens, pilot, stamp
from pmliq.pilot_continuous import ContinuousPilot, MANIFEST_ONLY, Session, continuous
from pmliq.pilot_continuous_store import ContinuousStore, RunStore
from pmliq.pilot_evidence import CLOCK_ID, uid
from pmliq.pilot_io import (
    JobStorageLimit,
    PublicClient,
    StopPilot,
    _allocated_bytes,
    utc_seconds,
)
from pmliq.pilot_ws import MarketSocket
from pmliq.roster import roster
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
        if self.evidence:
            self.evidence(timing)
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


def test_incumbent_job_cap_preserves_buffered_successor(tmp_path):
    store = RunStore(tmp_path, "p", 2_000_000, 73728)
    store.run_bytes["old"] = 8192
    row = dict(collected_at="2026-11-23T00:00:00Z", value="x")
    store.write("raw_ws", [row], "old")
    store.write("raw_ws", [row], "new")
    with pytest.raises(JobStorageLimit):
        store.flush()
    assert store.run_counts["new"]["raw_ws"] == 1
    assert store.run_discarded["old"]["raw_ws"] == 1
    assert not store.run_discarded["new"]


def test_capture_budget_measures_compressed_parts_not_pending_estimates(tmp_path):
    store = ContinuousStore(tmp_path, "p", 2_000_000, None)
    try:
        store.write(
            "raw_ws",
            [dict(collected_at="2026-11-23T00:00:00Z", payload="x" * 200000)],
            "a",
        )
        store.queue.join()
        assert store.usage["a"] < 65536
        store.capture_usage("a", 65536)
        store.queue.join()
        assert store.disk.run_counts["a"]["raw_ws"] == 1
        assert store.usage["a"] < 65536
    finally:
        store.close()


def test_short_approved_window_still_observes_terminal_end_settings(tmp_path):
    config, clock, client = fixture(tmp_path, exit_at=None)
    config["end_utc"] = stamp(clock.wall() + 30)
    path = tmp_path / "short-config.json"
    path.write_text(json.dumps(config))
    result = collect(tmp_path, clock, client, config_path=path)
    assert result["status"] == "deadline"
    assert {row["phase"] for row in previous_rows(tmp_path, "fees")} == {"start", "end"}
    assert len(manifests(tmp_path)) == 1


@pytest.mark.parametrize("crossing", ["fetch", "replay", "drain", "receipt_fence"])
def test_deadline_never_admits_or_consumes_prepared_rotation(
    tmp_path, monkeypatch, crossing
):
    old_root, new_root, config, next_config, clock, client, _ = rotation_fixture(
        tmp_path
    )
    for value, path in (
        (config, old_root / "bounded-config.json"),
        (next_config, new_root / "rotation-config.json"),
    ):
        value["end_utc"] = stamp(clock.wall() + 121)
        path.write_text(json.dumps(value))
    if crossing == "fetch":
        client.delay = 180
    elif crossing == "replay":
        original = ContinuousPilot.refresh

        def refresh(runner, phase):
            result = original(runner, phase)
            if runner.store.disk.pilot_id == "rotation-successor":
                clock.elapsed = 121
            return result

        monkeypatch.setattr(ContinuousPilot, "refresh", refresh)
    else:
        original = ContinuousPilot.events

        def events(runner, full=False):
            result = original(runner, full)
            if full and client.gamma_calls >= 3:
                if crossing == "drain":
                    clock.elapsed = 121
                else:

                    class DeadlineLock:
                        entered = False

                        def __enter__(self):
                            if not self.entered:
                                clock.elapsed = 121
                                self.entered = True

                        def __exit__(self, *args):
                            pass

                    runner.socket.receipt_lock = DeadlineLock()
            return result

        monkeypatch.setattr(ContinuousPilot, "events", events)
    result = collect(
        old_root, clock, client, config_path=old_root / "bounded-config.json"
    )
    assert result["status"] == "deadline"
    assert len(manifests(old_root)) == 1 and manifests(new_root) == []
    assert previous_rows(new_root, "runs") == []
    assert previous_rows(new_root, "fees") == []
    assert (old_root / "ROTATE_TO.json").exists()


def test_pre_boundary_ws_receipt_blocks_retirement_fence_until_enqueued(tmp_path):
    config, clock, client = fixture(tmp_path)
    ready, release = threading.Event(), threading.Event()

    class DelayedSocket(Socket):
        def message(self, app, payload):
            meta = dict(received_at=stamp(clock.wall()), received_mono_ns=clock.ns())
            ready.set()
            assert release.wait(5)
            self.emit("frame", payload, meta)

    store = ContinuousStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = ContinuousPilot(
        store,
        frozen,
        config,
        "old",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        DelayedSocket,
        clock.ns,
    )
    runner.start_socket()
    thread = threading.Thread(target=runner.socket.message, args=(None, "[]"))
    thread.start()
    try:
        assert ready.wait(5)
        lock = getattr(runner.socket, "receipt_lock", threading.RLock())
        acquired = lock.acquire(timeout=0.02)
        if acquired:
            lock.release()
        assert not acquired, "a pre-B producer must publish before retirement can fence"
    finally:
        release.set()
        thread.join(5)
        runner.events(full=True)
        store.close()


def test_writer_failure_with_open_incident_still_seals_manifest(tmp_path, monkeypatch):
    _, clock, client = fixture(tmp_path, exit_at=None)
    original = ContinuousPilot.start_socket

    def start(runner):
        original(runner)
        runner.evidence.incident(
            "fixture_loss",
            dict(received_at=stamp(clock.wall()), received_mono_ns=clock.ns()),
        )
        runner.store.record_error(OSError("fixture persistent writer failure"))

    monkeypatch.setattr(ContinuousPilot, "start_socket", start)
    with pytest.raises(OSError, match="fixture persistent writer failure"):
        collect(tmp_path, clock, client)
    assert len(manifests(tmp_path)) == 1
    assert manifests(tmp_path)[0]["status"] == "failed"
    assert manifests(tmp_path)[0]["error_type"] == "OSError"


def test_rotation_failed_start_gamma_still_restores_book_reappearance(
    tmp_path, monkeypatch
):
    old_root, new_root, _, config, clock, client, _ = rotation_fixture(tmp_path)
    disk = RunStore(new_root, config["pilot_id"], config["raw_cap_bytes"], None)
    frozen, _ = frozen_roster(new_root, config["pilot_id"])
    store = ContinuousStore(new_root, config["pilot_id"], config["raw_cap_bytes"], None)
    seed = ContinuousPilot(
        store,
        frozen,
        config,
        "historical",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    seed.roster_status.load()
    seed.roster_status.books(
        ["t0", "n0"], set(), dict(at=stamp(clock.wall() - 60), sha=None), report=True
    )
    disk.write(
        "roster_status_state",
        [dict(seed.base(), state=seed.roster_status.checkpoint("historical"))],
        "historical",
        control=True,
    )
    store.close()
    original = client.get

    def get(url, **params):
        if "gamma-api" in url and client.gamma_calls == 2:
            client.gamma_calls += 1
            raise requests.ConnectionError("fixture successor START Gamma failure")
        return original(url, **params)

    monkeypatch.setattr(client, "get", get)
    collect(old_root, clock, client)
    first_book = min(
        utc_seconds(row["collected_at"])
        for row in previous_rows(new_root, "quotes")
        if row["source"].startswith("rest_")
    )
    assert any(
        row["source"] == "books"
        and row["transition"] == "reappearance"
        and utc_seconds(row["collected_at"]) == first_book
        for row in previous_rows(new_root, "roster_status")
    )


def test_rotation_boundary_budget_stop_stays_in_destination(tmp_path, monkeypatch):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path)
    calls = []

    def allowed(*args):
        calls.append(args)
        return len(calls) == 1

    monkeypatch.setattr("pmliq.pilot_continuous.allowed", allowed)
    collect(old_root, clock, client)
    assert manifests(old_root)[0]["status"] == "completed"
    assert manifests(new_root)[0]["status"] == "stopped"
    assert len(previous_rows(new_root, "fees")) == 2
    assert (new_root / "STOP.json").exists() and not (old_root / "STOP.json").exists()


def test_candidate_writer_error_during_stage_commit_still_finalizes(
    tmp_path, monkeypatch
):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path)
    original = ContinuousStore.begin_stage

    def begin(store, run_id):
        original(store, run_id)
        store.record_error(OSError("fixture candidate writer failure"))

    monkeypatch.setattr(ContinuousStore, "begin_stage", begin)
    with pytest.raises(OSError, match="fixture candidate writer failure"):
        collect(old_root, clock, client)
    assert manifests(old_root) and manifests(new_root)
    assert manifests(new_root)[0]["status"] == "failed"


def test_cancelled_same_directory_start_keeps_drained_incumbent_frames(
    tmp_path, monkeypatch
):
    config, clock, client = fixture(tmp_path, exit_at=None)
    config["end_utc"] = stamp(clock.wall() + 121)
    path = tmp_path / "bounded-config.json"
    path.write_text(json.dumps(config))
    original = ContinuousPilot.events
    injected = []
    payload = json.dumps(
        dict(
            event_type="book",
            asset_id="t0",
            bids=[dict(price=".49", size="321")],
            asks=[dict(price=".51", size="321")],
        )
    )

    def events(runner, full=False):
        result = original(runner, full)
        if full and client.gamma_calls >= 3 and not injected:
            injected.append(True)
            at = stamp(clock.wall())
            runner.process_events(
                [
                    (
                        "frame",
                        payload,
                        at,
                        dict(received_at=at, received_mono_ns=clock.ns()),
                    )
                ]
            )
            clock.elapsed = 121
        return result

    monkeypatch.setattr(ContinuousPilot, "events", events)
    result = collect(tmp_path, clock, client, config_path=path)
    assert result["status"] == "deadline"
    assert len(manifests(tmp_path)) == 1
    assert any(row["payload"] == payload for row in previous_rows(tmp_path, "raw_ws"))
    assert any("321" in row["bids"] for row in previous_rows(tmp_path, "quotes"))


def test_shutdown_terminal_end_stop_finalizes_active_run(tmp_path, monkeypatch):
    config, clock, client = fixture(tmp_path, exit_at=None, change_at=2)
    config["end_utc"] = stamp(clock.wall() + 30)
    path = tmp_path / "short-config.json"
    path.write_text(json.dumps(config))
    monkeypatch.setattr(Session, "boundary", lambda session: None)
    result = collect(tmp_path, clock, client, config_path=path)
    assert result["status"] == "stopped"
    saved = manifests(tmp_path)
    assert len(saved) == 1 and saved[0]["status"] == "stopped"
    assert saved[0]["capture_finished_at"] is not None
    assert {row["phase"] for row in previous_rows(tmp_path, "fees")} == {"start", "end"}
    assert len(previous_rows(tmp_path, "fees")) == 4
    assert (tmp_path / "STOP.json").exists()


def test_queued_rows_after_rejected_raw_part_cannot_persist_for_that_run(tmp_path):
    store = ContinuousStore(tmp_path, "p", 2_000_000, 65536 + 8192)
    gate = threading.Event()
    raw = dict(
        collected_at="2026-11-23T00:00:00Z",
        payload="".join(
            hashlib.sha256(str(i).encode()).hexdigest() for i in range(500)
        ),
    )
    row = dict(collected_at=raw["collected_at"], raw_ws_sha256="missing-raw")
    try:
        store.submit(lambda: gate.wait())
        store.write("raw_ws", [raw], "old")
        store.submit(store.disk.flush)
        store.write("book_events", [row], "old")
        store.write("raw_ws", [row], "new")
        store.submit(store.disk.flush)
        store.write("gaps", [row], "old", control=True)
        gate.set()
        store.queue.join()
        assert not previous_rows(tmp_path, "book_events")
        assert store.disk.run_discarded["old"]["raw_ws"] == 1
        assert store.disk.run_discarded["old"]["book_events"] == 1
        assert store.disk.run_counts["new"]["raw_ws"] == 1
        assert store.disk.run_counts["old"]["gaps"] == 1
    finally:
        gate.set()
        store.close()


@pytest.mark.parametrize("pressure_at", [5, 31, 40])
def test_byte_boundary_can_start_successor_within_final_time_span(
    tmp_path, monkeypatch, pressure_at
):
    config, clock, client = fixture(tmp_path, exit_at=None, delay=2)
    config.update(end_utc=stamp(clock.wall() + 90), job_capture_storage_bytes=1_000_000)
    path = tmp_path / "short-config.json"
    path.write_text(json.dumps(config))
    original = ContinuousStore.capture_usage
    first = []

    def usage(store, run_id, limit):
        if not first:
            first.append(run_id)
        if run_id == first[0] and clock.elapsed >= pressure_at:
            with store.lock:
                store.disk.run_bytes[run_id] = max(
                    store.disk.run_bytes[run_id], int(limit * 0.85)
                )
                store.usage[run_id] = store.disk.run_bytes[run_id]
        return original(store, run_id, limit)

    monkeypatch.setattr(ContinuousStore, "capture_usage", usage)
    result = collect(tmp_path, clock, client, config_path=path)
    saved = sorted(manifests(tmp_path), key=lambda m: m["capture_started_at"] or "")
    assert result["status"] == "deadline"
    assert len(saved) == 2
    assert saved[0]["status"] == "completed"
    assert saved[0]["capture_finished_at"] == saved[1]["capture_started_at"]
    assert saved[1]["capture_finished_at"] == config["end_utc"]


@pytest.mark.parametrize("queued", [False, True])
def test_capture_usage_flushes_at_preparation_watermark(tmp_path, queued):
    store = ContinuousStore(tmp_path, "p", 2_000_000, None)
    gate = threading.Event()
    payload = "".join(hashlib.sha256(str(i).encode()).hexdigest() for i in range(450))
    try:
        if queued:
            store.submit(lambda: gate.wait())
        store.write(
            "raw_ws", [dict(collected_at="2026-11-23T00:00:00Z", payload=payload)], "a"
        )
        if not queued:
            store.queue.join()
        store.capture_usage("a", 32768)
        gate.set()
        store.queue.join()
        assert store.disk.run_counts["a"]["raw_ws"] == 1
        assert store.usage["a"] < 32768
        store.write(
            "raw_ws",
            [dict(collected_at="2026-11-23T00:00:00Z", payload="x" * 2000)],
            "a",
        )
        store.queue.join()
        store.capture_usage("a", 32768)
        store.queue.join()
        assert store.disk.run_counts["a"]["raw_ws"] == 2
        assert 32768 * 0.8 <= store.usage["a"] < 32768
    finally:
        gate.set()
        store.close()


@pytest.mark.parametrize("delay, expected_pause", [(70, False), (200, True)])
def test_missed_logical_boundary_continues_with_bounded_overrun(
    tmp_path, delay, expected_pause
):
    config, clock, client = fixture(tmp_path, exit_at=None, delay=delay)
    end = 520 if expected_pause else 240
    config["end_utc"] = stamp(clock.wall() + end)
    path = tmp_path / "bounded-config.json"
    path.write_text(json.dumps(config))
    result = collect(tmp_path, clock, client, config_path=path)
    saved = sorted(manifests(tmp_path), key=lambda m: m["capture_started_at"] or "")
    assert result["status"] == "deadline"
    assert len(saved) == 2
    old, new = saved
    assert old["status"] == "completed"
    assert old["capture_span_overrun_seconds"] > 0
    assert old["capture_span_overrun_reason"]
    assert old["capture_duration_seconds"] <= 420.001
    assert new["capture_finished_at"] == config["end_utc"]
    if expected_pause:
        assert old["capture_duration_seconds"] == pytest.approx(420, abs=0.001)
        assert utc_seconds(new["capture_started_at"]) > utc_seconds(
            old["capture_finished_at"]
        )
        assert new["boundary_gap_before_seconds"] > 0
        polls = [
            row
            for row in previous_rows(tmp_path, "trade_polls")
            if row["run_id"] == new["run_id"]
        ]
        prior_polls = [
            row
            for row in previous_rows(tmp_path, "trade_polls")
            if row["run_id"] == old["run_id"]
            and not row["error_type"]
            and row["possibly_truncated"] == "False"
        ]
        assert polls and min(polls, key=lambda row: row["collected_at"])[
            "poll_window_start"
        ] == max((row["poll_window_end"] for row in prior_polls), key=utc_seconds)
        quotes = previous_rows(tmp_path, "quotes")
        assert not any(
            old["capture_finished_mono_ns"]
            <= int(row["received_mono_ns"])
            < new["capture_started_mono_ns"]
            for row in quotes
        )
        assert any(
            row["gap_type"] == "planned_job_boundary"
            and "grace_exhausted" in row["reason"]
            for row in previous_rows(tmp_path, "gaps")
        )
    else:
        assert old["capture_finished_at"] == new["capture_started_at"]
    assert len(Socket.instances) == 1


@pytest.mark.parametrize("mismatch", [False, True])
def test_second_boundary_handles_mid_start_rotation_without_ending_session(
    tmp_path, mismatch
):
    old_root, new_root, config, next_config, clock, client, _ = rotation_fixture(
        tmp_path, mismatch=mismatch
    )
    control = old_root / "ROTATE_TO.json"
    request = control.read_text()
    control.unlink()
    clock.exit_at, client.change_at = None, None
    for value, path in (
        (config, old_root / "bounded-config.json"),
        (next_config, new_root / "rotation-config.json"),
    ):
        value["end_utc"] = stamp(clock.wall() + 300)
        path.write_text(json.dumps(value))
    original = client.get

    def get(url, **params):
        if "gamma-api" in url:
            client.delay = 20 if client.gamma_calls < 3 else 35
        return original(url, **params)

    client.get = get
    requested, consumed = [], []

    def late_rotation():
        if not requested and client.gamma_calls == 5:
            control.write_text(request)
            requested.append(True)
        if requested and not control.exists() and not consumed:
            consumed.append(client.gamma_calls)

    clock.hooks.append(late_rotation)
    result = collect(
        old_root, clock, client, config_path=old_root / "bounded-config.json"
    )
    saved = sorted(
        manifests(old_root) + manifests(new_root),
        key=lambda m: m["capture_started_at"] or "",
    )
    assert result["status"] == "deadline"
    assert len(saved) == 3
    assert consumed == [5]
    assert all(
        a["capture_finished_at"] == b["capture_started_at"]
        for a, b in zip(saved, saved[1:])
    )
    assert len(Socket.instances) == 1
    if mismatch:
        assert not manifests(new_root)
        assert any(
            row["gap_type"] == "rotation_refused"
            for row in previous_rows(old_root, "gaps")
        )
    else:
        assert len(manifests(new_root)) == 1
        assert "rotated_from" in saved[2]


def test_paused_fill_is_not_marked_seen_and_backfill_can_admit_it(
    tmp_path, monkeypatch
):
    config, clock, client = fixture(tmp_path)
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    store = ContinuousStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
    runner = ContinuousPilot(
        store,
        frozen,
        config,
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    runner.boundaries = [(0, clock.wall(), "old"), (4, clock.wall() + 1, "new")]
    runner.capture_cutoffs["old"] = (1, clock.wall())
    calls = []

    def trades(receiver, condition):
        calls.append(condition)
        receiver.write(
            "fills",
            [
                dict(
                    collected_at=stamp(clock.wall()),
                    condition_id=condition,
                    received_mono_ns=2 if len(calls) == 1 else 5,
                    trade_key="fixture-fill",
                )
            ],
        )
        receiver.seen.add("fixture-fill")
        client.record_timing(
            dict(
                received_at=stamp(clock.wall()),
                received_mono_ns=2 if len(calls) == 1 else 5,
            )
        )
        receiver.write(
            "trade_polls",
            [
                dict(
                    collected_at=stamp(clock.wall()),
                    condition_id=condition,
                    poll_window_end=stamp(clock.wall()),
                    poll_window_start=stamp(clock.wall()),
                    window_start_reached=True,
                    possibly_truncated=False,
                    error_type=None,
                    received_mono_ns=2 if len(calls) == 1 else 5,
                )
            ],
        )

    monkeypatch.setattr("pmliq.pilot_collect.Pilot.trades", trades)
    try:
        runner.trades("c0")
        assert "fixture-fill" not in runner.seen
        assert not runner.last_successful_poll
        assert runner.post_capture_by_run["old"]["fills"] == 1
        runner.trades("c0")
        store.flush()
        assert "fixture-fill" in runner.seen
        assert runner.last_successful_poll["c0"] == stamp(clock.wall())
        assert [row["run_id"] for row in previous_rows(tmp_path, "fills")] == ["new"]
    finally:
        store.close()


def test_preparation_lead_and_grace_respect_measured_pair_and_thirty_minute_ceiling():
    session = SimpleNamespace(last_pair_duration=80, cold_pass_duration=30)
    assert Session.boundary_lead(session) == 120
    session.last_pair_duration = 0
    assert Session.boundary_lead(session) == 120
    for span, expected in ((120, 420), (1800, 1800)):
        assert (
            Session.capture_deadline(
                SimpleNamespace(span=span, window=10000, current={"_capture_mono": 0})
            )
            == expected
        )


@pytest.mark.parametrize("prior_offset", [None, -60, 430])
@pytest.mark.parametrize("incumbent_excluded", [False, True])
def test_paused_rotation_preserves_earliest_trade_backfill_bound(
    tmp_path, prior_offset, incumbent_excluded
):
    old_root, new_root, config, next_config, clock, client, _ = rotation_fixture(
        tmp_path, changed_tokens=incumbent_excluded
    )
    clock.exit_at, client.change_at, client.delay = None, None, 200
    if incumbent_excluded:
        for root, pilot_id, excluded in (
            (old_root, config["pilot_id"], {"c0": stamp(clock.wall())}),
            (new_root, next_config["pilot_id"], {}),
        ):
            state = RunStore(root, pilot_id, config["raw_cap_bytes"], None)
            state.state["excluded"] = excluded
            state.save()
    for value, path in (
        (config, old_root / "bounded-config.json"),
        (next_config, new_root / "rotation-config.json"),
    ):
        value["end_utc"] = stamp(clock.wall() + 520)
        path.write_text(json.dumps(value))
    before = stamp(clock.wall() + prior_offset) if prior_offset is not None else None
    if before is not None:
        folder = new_root / "run_manifests"
        folder.mkdir()
        (folder / "historical.json").write_text(
            json.dumps(
                dict(
                    run_id="historical",
                    pilot_id=next_config["pilot_id"],
                    started_at=before,
                    capture_finished_at=before,
                )
            )
        )
        history = RunStore(
            new_root, next_config["pilot_id"], config["raw_cap_bytes"], None
        )
        history.write(
            "trade_polls",
            [
                dict(
                    run_id="historical",
                    condition_id="c0",
                    collected_at=before,
                    poll_window_end=before,
                    poll_window_start=before,
                    window_start_reached=True,
                    possibly_truncated=False,
                    error_type=None,
                )
            ],
            "historical",
            control=True,
        )
    collect(old_root, clock, client, config_path=old_root / "bounded-config.json")
    old = next(m for m in manifests(old_root) if "rotated_to" in m)
    new = next(m for m in manifests(new_root) if "rotated_from" in m)
    assert new["boundary_gap_before_seconds"] > 0
    polls = [
        row
        for row in previous_rows(new_root, "trade_polls")
        if row["run_id"] == new["run_id"]
    ]
    incumbent_polls = [
        row
        for row in previous_rows(old_root, "trade_polls")
        if row["run_id"] == old["run_id"] and row["condition_id"] == "c0"
    ]
    assert bool(incumbent_polls) is not incumbent_excluded
    successful = [
        row["poll_window_end"]
        for row in incumbent_polls
        if not row["error_type"] and row["possibly_truncated"] == "False"
    ]
    candidates = [max(successful, key=utc_seconds)] if successful else []
    if before is not None:
        candidates.append(before)
    expected = (
        min(candidates, key=utc_seconds) if candidates else old["capture_finished_at"]
    )
    first = min(
        (row for row in polls if row["condition_id"] == "c0"),
        key=lambda row: row["collected_at"],
    )
    assert first["poll_window_start"] == expected
    assert first["poll_window_start_unknown"] == "False"
    assert first["poll_window_start_reason"] == (
        "previous_market_poll_end" if candidates else "previous_capture_end"
    )


@pytest.mark.parametrize("wake_at", [430, 530])
def test_delayed_collector_enforces_scheduled_grace_cutoff(
    tmp_path, monkeypatch, wake_at
):
    config, clock, client = fixture(tmp_path, exit_at=None, delay=200)
    config["end_utc"] = stamp(clock.wall() + 520)
    path = tmp_path / "bounded-config.json"
    path.write_text(json.dumps(config))
    original = Session.mark_capture
    first = {}

    def mark(session, manifest, at, mono, ns):
        original(session, manifest, at, mono, ns)
        if not first:
            first.update(runner=session.runner, ns=ns, at=utc_seconds(at))

    monkeypatch.setattr(Session, "mark_capture", mark)
    jumped = []
    payloads = []

    def delayed_wakeup():
        if not jumped and clock.elapsed >= 410:
            jumped.append(True)
            clock.elapsed = wake_at
            for offset in (419, 420, 421):
                payload = json.dumps(
                    dict(
                        event_type="book",
                        asset_id="t0",
                        bids=[dict(price=".49", size=str(offset))],
                        asks=[dict(price=".51", size=str(offset))],
                    )
                )
                payloads.append(payload)
                first["runner"].socket.emit(
                    "frame",
                    payload,
                    dict(
                        received_at=stamp(first["at"] + offset),
                        received_mono_ns=first["ns"] + offset * 10**9,
                    ),
                )
            writer = threading.Thread(
                target=lambda: first["runner"].write(
                    "quotes",
                    [
                        dict(
                            collected_at=stamp(first["at"] + 421),
                            token_id="t0",
                            source="fixture_background",
                            received_mono_ns=first["ns"] + 421 * 10**9,
                        )
                    ],
                )
            )
            writer.start()
            writer.join()

    clock.hooks.append(delayed_wakeup)
    collect(tmp_path, clock, client, config_path=path)
    saved = manifests(tmp_path)
    old = next(m for m in saved if m["boundary_mode"] == "cold_start")
    quotes = [
        row
        for row in previous_rows(tmp_path, "quotes")
        if row["run_id"] == old["run_id"]
    ]
    assert not any(row["source"] == "fixture_background" for row in quotes)
    assert old["capture_duration_seconds"] == 420
    assert old["capture_finished_mono_ns"] == first["ns"] + 420 * 10**9
    assert old["capture_finished_at"] == stamp(first["at"] + 420)
    assert old["capture_finished_basis"] == "scheduled_admission_deadline"
    assert old["capture_end_observed_at"] == stamp(first["at"] + wake_at)
    assert any(row.get("bids") and "419" in row["bids"] for row in quotes)
    assert not any(
        first["ns"] + 420 * 10**9 <= int(row["received_mono_ns"]) for row in quotes
    )
    assert all(
        any(row["payload"] == payload for row in previous_rows(tmp_path, "raw_ws"))
        for payload in payloads
    )
    assert len(saved) == (2 if wake_at == 430 else 1)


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


def test_continuous_manifest_legacy_key_set_and_per_run_meanings(tmp_path):
    legacy_root, continuous_root = tmp_path / "legacy", tmp_path / "continuous"
    legacy_root.mkdir()
    continuous_root.mkdir()
    config, clock, client = fixture(legacy_root, exit_at=None)
    legacy = pilot(
        legacy_root,
        minutes=2,
        client=client,
        socket_factory=Socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
        clock_sampler=lambda *a, **kw: [],
        mono_ns=clock.ns,
    )
    shutil.copytree(legacy_root / "roster", continuous_root / "roster")
    clock = YieldingClock(continuous_root, exit_at=1)
    client = Transport(clock, config)
    Socket.instances = []
    collect(continuous_root, clock, client)
    current = next(
        row for row in manifests(continuous_root) if row["capture_started_at"]
    )
    assert set(current) - MANIFEST_ONLY == set(legacy)
    for key in (
        "logger_version",
        "coverage",
        "config",
        "config_hash",
        "dependency_lock_path",
        "dependency_lock_hash",
        "roster_sha256",
        "upstream_hash",
        "raw_snapshot_sha256",
        "markets_subscribed",
        "tokens_subscribed",
        "budget_reserved_minutes",
        "budget_used_minutes",
        "budget_source",
        "errors",
        "excluded_markets",
        "status",
    ):
        assert current[key] == legacy[key]
    for root, manifest in ((legacy_root, legacy), (continuous_root, current)):
        tokens = set(
            outcome_tokens(frozen_roster(root, config["pilot_id"])[0]["selected"])
        )
        quotes = [
            row
            for row in previous_rows(root, "quotes")
            if row["run_id"] == manifest["run_id"]
        ]
        assert quotes
        covered = {row["token_id"] for row in quotes}
        assert manifest["coverage_tokens_with_quotes"] == sorted(covered)
        assert manifest["coverage_tokens_without_quotes"] == sorted(tokens - covered)
        for table, count in manifest["row_counts"].items():
            assert (
                sum(
                    row["run_id"] == manifest["run_id"]
                    for row in previous_rows(root, table)
                )
                == count
            )
        assert manifest["discarded_row_counts"] == {}
        assert (
            0
            < manifest["raw_bytes"]
            <= sum(
                _allocated_bytes(path)
                for path in root.rglob("*")
                if path.is_file()
            )
        )
        assert manifest["actual_duration_seconds"] == pytest.approx(
            utc_seconds(manifest["finished_at"]) - utc_seconds(manifest["started_at"]),
            abs=0.001,
        )


def rotation_fixture(tmp_path, changed_tokens=False, mismatch=False, stop=False):
    old_root, new_root = tmp_path / "old", tmp_path / "new"
    old_root.mkdir()
    new_root.mkdir()
    config, clock, client = fixture(
        old_root,
        count=6 if changed_tokens else 1,
        exit_at=140,
        change_at=None if mismatch else 3,
    )
    next_config = dict(config, pilot_id="rotation-successor")
    if mismatch:
        next_config["checkpoint_seconds"] += 1
    roster(new_root, next_config["pilot_id"], client=Client(6 if changed_tokens else 1))
    path = new_root / "rotation-config.json"
    path.write_text(json.dumps(next_config))
    (old_root / "ROTATE_TO.json").write_text(
        json.dumps(dict(data_dir=str(new_root), config=str(path)))
    )
    if changed_tokens or stop:
        state_dir = new_root / "pilot_state"
        state_dir.mkdir()
        state = dict(
            baseline={},
            excluded={"c0": stamp(clock.wall())} if changed_tokens else {},
            rule_changes=[],
            last_quotes={},
            raw_bytes=0,
        )
        if stop:
            state["baseline"] = {
                "t0": dict(fees={}, contract={}),
                "n0": dict(fees={}, contract={}),
            }
        (state_dir / f"{next_config['pilot_id']}.json").write_text(json.dumps(state))
    snapshots = []

    def observe():
        if not mismatch and not (old_root / "ROTATE_TO.json").exists():
            clock.root = new_root

    clock.hooks.append(observe)
    return old_root, new_root, config, next_config, clock, client, snapshots


@pytest.mark.parametrize("changed_tokens", [False, True])
def test_rotation_keeps_receipt_boundary_connection_and_fresh_state(
    tmp_path, changed_tokens, monkeypatch
):
    old_root, new_root, config, next_config, clock, client, snapshots = (
        rotation_fixture(tmp_path, changed_tokens)
    )
    stores = []
    original = ContinuousStore.__init__

    def initialize(self, *args, **kwargs):
        original(self, *args, **kwargs)
        stores.append(self)

    monkeypatch.setattr(ContinuousStore, "__init__", initialize)

    def freeze_retired_directory():
        if stores and stores[0].closed and not snapshots:
            snapshots.append(
                {
                    str(path.relative_to(old_root)): path.read_bytes()
                    for path in old_root.rglob("*")
                    if path.is_file()
                }
            )

    clock.hooks.append(freeze_retired_directory)
    result = collect(old_root, clock, client)
    old = next(row for row in manifests(old_root) if "rotated_to" in row)
    new = next(row for row in manifests(new_root) if "rotated_from" in row)
    assert result["exit_at_boundary"]
    assert old["capture_finished_at"] == new["capture_started_at"]
    assert old["capture_finished_mono_ns"] == new["capture_started_mono_ns"]
    boundary = new["capture_started_mono_ns"]
    assert new["previous_run_id"] == old["run_id"]
    assert new["pilot_id"] == next_config["pilot_id"]
    assert new["config"] == dict(next_config, requested_minutes=2)
    assert old["rotated_to"]["data_dir"] == str(new_root)
    assert new["rotated_from"]["data_dir"] == str(old_root)
    for root, before, pilot_id in (
        (old_root, True, config["pilot_id"]),
        (new_root, False, next_config["pilot_id"]),
    ):
        for table in (
            "quotes",
            "raw_ws",
            "http_requests",
            "book_events",
            "ws_events",
            "ws_incident_events",
        ):
            for row in previous_rows(root, table):
                assert row["pilot_id"] == pilot_id
                if row.get("received_mono_ns"):
                    assert (int(row["received_mono_ns"]) < boundary) == before
    assert len(Socket.instances) == (2 if changed_tokens else 1)
    assert len(
        {
            row["ws_connection_id"]
            for root in (old_root, new_root)
            for row in previous_rows(root, "raw_ws")
        }
    ) == (2 if changed_tokens else 1)
    assert len(stores) == 2 and stores[0] is not stores[1]
    assert stores[0].disk.pilot_id != stores[1].disk.pilot_id
    assert set(stores[0].disk.run_bytes).isdisjoint(stores[1].disk.run_bytes)
    assert all(store.closed and not store.thread.is_alive() for store in stores)
    assert snapshots and snapshots[0] == {
        str(path.relative_to(old_root)): path.read_bytes()
        for path in old_root.rglob("*")
        if path.is_file()
    }
    old_state = json.loads(
        (old_root / "pilot_state" / f"{config['pilot_id']}.json").read_text()
    )
    new_state = json.loads(
        (new_root / "pilot_state" / f"{next_config['pilot_id']}.json").read_text()
    )
    assert old_state["baseline"]["t0"] != new_state["baseline"]["t0"]
    assert new_state["baseline"]["t0"]["fees"]["token_base_bps"] == 1
    assert new_state["excluded"] == (
        {"c0": stamp(clock.epoch)} if changed_tokens else {}
    )
    assert not (old_root / "ROTATE_TO.json").exists()
    assert (
        not (old_root / "STOP.json").exists() and not (new_root / "STOP.json").exists()
    )
    gap = next(
        row
        for row in previous_rows(new_root, "gaps")
        if row["gap_type"] == "data_dir_rotation"
    )
    assert (
        json.loads(gap["invalidates_sources"]) == []
        and gap["gap_start"] == gap["gap_end"]
    )
    if changed_tokens:
        assert any(
            row["reason"] == "active_token_set_changed"
            for row in previous_rows(new_root, "gaps")
        )


@pytest.mark.parametrize("malformed", [False, True])
def test_rotation_refusal_keeps_old_directory_and_configuration(tmp_path, malformed):
    old_root, new_root, config, _, clock, client, _ = rotation_fixture(
        tmp_path, mismatch=True
    )
    if malformed:
        (old_root / "ROTATE_TO.json").write_text("{")
    untouched = {
        str(path.relative_to(new_root)): path.read_bytes()
        for path in new_root.rglob("*")
        if path.is_file()
    }
    collect(old_root, clock, client)
    assert manifests(new_root) == []
    assert untouched == {
        str(path.relative_to(new_root)): path.read_bytes()
        for path in new_root.rglob("*")
        if path.is_file()
    }
    assert all(
        row["pilot_id"] == config["pilot_id"] and "rotated_to" not in row
        for row in manifests(old_root)
    )
    assert any(
        row["gap_type"] == "rotation_refused" for row in previous_rows(old_root, "gaps")
    )
    assert len(Socket.instances) == 1
    assert not (old_root / "ROTATE_TO.json").exists()
    assert sum(bool(row["capture_started_at"]) for row in manifests(old_root)) >= 2
    assert not (old_root / "STOP.json").exists()


def test_rotation_start_stop_only_marks_destination_and_completes_pass(tmp_path):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path, stop=True)
    collect(old_root, clock, client)
    old = next(row for row in manifests(old_root) if row["capture_started_at"])
    new = manifests(new_root)[0]
    assert old["status"] == "completed"
    assert new["status"] == "stopped" and new["capture_started_at"] is None
    assert new["stop_reason"] == "rule_fee_reward_change_over_20_percent"
    assert new["settings_evidence_data_dir"] == str(old_root)
    assert len(previous_rows(new_root, "fees")) == 2
    assert not (old_root / "STOP.json").exists()
    assert (new_root / "STOP.json").exists()


def test_rotation_retains_destination_trade_backfill_bounds(tmp_path):
    old_root, new_root, _, config, clock, client, _ = rotation_fixture(tmp_path)
    before = stamp(clock.epoch - 600)
    folder = new_root / "run_manifests"
    folder.mkdir()
    (folder / "historical.json").write_text(
        json.dumps(
            dict(
                run_id="historical",
                pilot_id=config["pilot_id"],
                started_at=before,
                capture_finished_at=before,
            )
        )
    )
    disk = RunStore(new_root, config["pilot_id"], config["raw_cap_bytes"], None)
    disk.write(
        "trade_polls",
        [
            dict(
                run_id="historical",
                pilot_id=config["pilot_id"],
                condition_id="c0",
                collected_at=before,
                poll_window_end=before,
                poll_window_start=before,
                window_start_reached=True,
                possibly_truncated=False,
                error_type=None,
            )
        ],
        "historical",
        control=True,
    )
    collect(old_root, clock, client)
    polls = [
        row
        for row in previous_rows(new_root, "trade_polls")
        if row["run_id"] != "historical"
    ]
    assert (
        polls
        and min(polls, key=lambda row: utc_seconds(row["collected_at"]))[
            "poll_window_start"
        ]
        == before
    )


def test_rotation_requested_during_provisional_start_refetches_before_handoff(tmp_path):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path)
    control = old_root / "ROTATE_TO.json"
    request = control.read_text()
    control.unlink()
    client.delay = 8
    requested = []

    def request_late():
        if not requested and client.gamma_calls == 3:
            control.write_text(request)
            requested.append(True)

    clock.hooks.append(request_late)
    collect(old_root, clock, client)
    old = next(row for row in manifests(old_root) if "rotated_to" in row)
    new = next(row for row in manifests(new_root) if "rotated_from" in row)
    assert old["capture_finished_at"] == new["capture_started_at"]
    assert old["capture_duration_seconds"] <= 120
    assert len(Socket.instances) == 1
    assert any(
        row["gap_type"] == "rotation_reprepare"
        for row in previous_rows(old_root, "gaps")
    )
    assert len(previous_rows(old_root, "fees")) == 4


def test_aborted_rotation_closes_unadmitted_destination_store(tmp_path, monkeypatch):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path)
    client.delay = 8
    stores = []
    original = ContinuousStore.__init__

    def initialize(self, *args, **kwargs):
        original(self, *args, **kwargs)
        stores.append(self)

    monkeypatch.setattr(ContinuousStore, "__init__", initialize)

    def exhaust_incumbent():
        if len(stores) == 2 and client.gamma_calls == 3 and stores[0].error is None:
            stores[0].record_error(JobStorageLimit("fixture_incumbent_limit"))

    clock.hooks.append(exhaust_incumbent)
    result = collect(old_root, clock, client)
    assert result["status"] == "storage_limited"
    assert len(stores) == 2 and all(store.closed for store in stores)
    assert manifests(new_root) == []
    assert not (new_root / "STOP.json").exists()


def test_rotation_control_io_failure_never_seals_successor_twice(tmp_path, monkeypatch):
    old_root, new_root, _, _, clock, client, _ = rotation_fixture(tmp_path)
    original = type(old_root).unlink

    def fail_consumption(path, *args, **kwargs):
        if path.name == "ROTATE_TO.json":
            raise OSError("fixture control consumption failure")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(type(old_root), "unlink", fail_consumption)
    with pytest.raises(OSError, match="fixture control consumption failure"):
        collect(old_root, clock, client)
    assert len(manifests(old_root)) == len(manifests(new_root)) == 1
    for root in (old_root, new_root):
        manifest = manifests(root)[0]
        assert manifest["row_counts"]["runs"] == len(previous_rows(root, "runs")) == 2
    assert manifests(new_root)[0]["status"] == "failed"


def test_rotation_routes_exact_boundary_receipt_to_destination_store(tmp_path):
    old_root = tmp_path / "old"
    old_root.mkdir()
    config, clock, client = fixture(old_root)
    next_root = tmp_path / "destination"
    next_root.mkdir()
    stores = [
        ContinuousStore(root, pilot_id, config["raw_cap_bytes"], None)
        for root, pilot_id in ((old_root, config["pilot_id"]), (next_root, "successor"))
    ]
    frozen, _ = frozen_roster(old_root, config["pilot_id"])
    runner = ContinuousPilot(
        stores[0],
        frozen,
        config,
        "old",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    runner.destinations = dict(old=stores[0], new=stores[1])
    runner.boundaries = [(0, clock.epoch, "old"), (10, clock.epoch + 1, "new")]
    successor = ContinuousPilot(
        stores[1],
        frozen,
        dict(config, pilot_id="successor"),
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        clock.ns,
    )
    successor.store.state["excluded"]["c0"] = stamp(clock.wall())
    successor.destinations, successor.boundaries = (
        runner.destinations,
        runner.boundaries,
    )
    successor.receipt_owners = dict(old=runner, new=successor)
    try:
        for ns in (9, 10, 11):
            runner.write("raw_ws", [dict(runner.base(), received_mono_ns=ns)])
            client.record_timing(dict(received_mono_ns=ns))
            runner.raw("https://clob.polymarket.com/books", b"same raw bytes")
        for ns in (9, 10):
            successor.book(
                client.fixture.books(["t0"])[0],
                "ws_book",
                meta=dict(received_mono_ns=ns),
            )
        for store in stores:
            store.flush()
        assert [
            int(row["received_mono_ns"]) for row in previous_rows(old_root, "raw_ws")
        ] == [9]
        assert {
            int(row["received_mono_ns"]) for row in previous_rows(next_root, "raw_ws")
        } == {10, 11}
        assert {row["pilot_id"] for row in previous_rows(next_root, "raw_ws")} == {
            "successor"
        }
        assert [
            int(row["received_mono_ns"]) for row in previous_rows(old_root, "quotes")
        ] == [9]
        assert previous_rows(next_root, "quotes") == []
        raw = sorted(
            previous_rows(next_root, "raw_http"),
            key=lambda row: int(row["received_mono_ns"]),
        )
        assert (
            raw[0]["payload_base64"] and raw[0]["payload_omitted_duplicate"] == "False"
        )
        assert (
            not raw[1]["payload_base64"]
            and raw[1]["payload_omitted_duplicate"] == "True"
        )
        assert set(stores[0].disk.run_counts) == {"old"} and set(
            stores[1].disk.run_counts
        ) == {"new"}
    finally:
        for store in stores:
            store.close()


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
        previous_polls = [
            row
            for row in previous_rows(tmp_path, "trade_polls")
            if row["run_id"] == current["previous_run_id"]
            and not row["error_type"]
            and row["possibly_truncated"] == "False"
        ]
        assert polls[0]["poll_window_start"] == max(
            (row["poll_window_end"] for row in previous_polls), key=utc_seconds
        )
        assert polls[0]["poll_window_start_reason"] == "previous_market_poll_end"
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


@pytest.mark.parametrize("change_at", [None, 2, 3])
def test_opt_out_stops_continuous_when_no_eligible_markets(tmp_path, change_at):
    config, clock, client = fixture(tmp_path, count=6, change_at=change_at)
    config["global_change_stop_enabled"] = False
    path = tmp_path / "optout.json"
    path.write_text(json.dumps(config))
    if change_at is None:
        state = RunStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
        state.state["excluded"] = {f"c{i}": stamp(clock.wall()) for i in range(6)}
        state.save()
    collect(tmp_path, clock, client, config_path=path)
    saved = manifests(tmp_path)
    stopped = next(run for run in saved if run["status"] == "stopped")
    assert stopped["stop_reason"] == "no_eligible_markets"
    assert stopped["capture_started_at"] is stopped["capture_finished_at"] is None
    assert (
        json.loads((tmp_path / "STOP.json").read_text())["reason"]
        == "no_eligible_markets"
    )
    assert len(Socket.instances) == (0 if change_at is None else 1)
    assert all(socket.tokens for socket in Socket.instances)
    if change_at is not None:
        captured = next(run for run in saved if run["capture_started_at"])
        assert captured["status"] == "completed" and captured["capture_finished_at"]
        phase = "end" if change_at == 2 else "start"
        owner = captured if change_at == 2 else stopped
        fees = [
            row
            for row in previous_rows(tmp_path, "fees")
            if row["run_id"] == owner["run_id"] and row["phase"] == phase
        ]
        assert len(fees) == 12 and all(row["excluded"] == "True" for row in fees)


@pytest.mark.parametrize("change_at", [None, 2, 3])
def test_global_change_stop_disabled_continues_across_boundaries(tmp_path, change_at):
    config, clock, client = fixture(tmp_path, count=6, change_at=change_at)
    config["global_change_stop_enabled"] = False
    path = tmp_path / "optout.json"
    path.write_text(json.dumps(config))
    if change_at is None:
        state = RunStore(tmp_path, config["pilot_id"], config["raw_cap_bytes"], None)
        state.state["excluded"] = {c: stamp(clock.wall()) for c in ("c0", "c1")}
        state.save()
    original = client.get

    def get(url, **params):
        if "/fee-rate" in url and params["token_id"] not in {"t0", "n0", "t1", "n1"}:
            return client.respond(url, {"base_fee": 0})
        return original(url, **params)

    client.get = get
    result = collect(tmp_path, clock, client, config_path=path)
    captured = [run for run in manifests(tmp_path) if run["capture_started_at"]]
    assert result["status"] == "completed" and len(captured) >= 2
    assert all(
        run["status"] == "completed"
        and run["config"]["global_change_stop_enabled"] is False
        for run in captured
    )
    assert all(
        a["capture_finished_at"] == b["capture_started_at"]
        for a, b in zip(captured, captured[1:])
    )
    assert set(captured[-1]["excluded_markets"]) == {"c0", "c1"}
    assert any(
        row["run_id"] == captured[-1]["run_id"]
        for row in previous_rows(tmp_path, "quotes")
    )
    assert not (tmp_path / "STOP.json").exists()
    assert any(
        row["gap_type"] == "stop_suppressed"
        and "changed_conditions=2; roster_conditions=6" in row["reason"]
        for row in previous_rows(tmp_path, "gaps")
    )
    if change_at is not None:
        changed = [
            row
            for row in previous_rows(tmp_path, "pilot_fee_regimes")
            if row["reason"] == "fee_or_reward_change"
        ]
        assert {row["condition_id"] for row in changed} == {"c0", "c1"}
        assert all(row["excluded_from"] for row in changed)


@pytest.mark.parametrize("destination_flag", [False, True])
def test_rotation_compares_global_change_stop_setting(tmp_path, destination_flag):
    old_root, new_root, config, next_config, clock, client, _ = rotation_fixture(
        tmp_path
    )
    config["global_change_stop_enabled"] = False
    next_config["global_change_stop_enabled"] = destination_flag
    path = old_root / "optout.json"
    path.write_text(json.dumps(config))
    (new_root / "rotation-config.json").write_text(json.dumps(next_config))
    collect(old_root, clock, client, config_path=path)
    if destination_flag:
        assert not manifests(new_root)
        assert any(
            row["gap_type"] == "rotation_refused"
            and "rotation config differs beyond pilot_id" in row["reason"]
            for row in previous_rows(old_root, "gaps")
        )
    else:
        assert any(
            run["config"]["global_change_stop_enabled"] is False
            and "rotated_from" in run
            for run in manifests(new_root)
        )
    assert not (old_root / "ROTATE_TO.json").exists()


@pytest.mark.parametrize("handshake_seconds", [1, None])
def test_boundary_reconnect_allows_fresh_handshake(
    tmp_path, monkeypatch, handshake_seconds
):
    _, clock, client = fixture(
        tmp_path, count=6, change_at=3, one_change=True, exit_at=90
    )
    attempts, cancelled = [], []

    class DelayedSocket(Socket):
        pending = False

        def start(self):
            attempts.append(clock.mono())
            if len(attempts) == 2:
                self.pending = True
                self.app = SimpleNamespace(send=lambda payload: None)
            else:
                super().start()

        def drain(self, limit=1000):
            if (
                self.pending
                and handshake_seconds is not None
                and clock.mono() >= attempts[1] + handshake_seconds
            ):
                self.pending = False
                self.open(self.app)
            return super().drain(limit)

        def stop(self, reason="unspecified", intent="unknown"):
            if self.pending:
                cancelled.append((clock.mono(), reason))
            super().stop(reason, intent)

    monkeypatch.setitem(globals(), "Socket", DelayedSocket)
    collect(tmp_path, clock, client)
    if handshake_seconds is not None:
        assert len(attempts) == 2
        assert not cancelled
        assert DelayedSocket.instances[1].subscription_id
    else:
        assert len(attempts) == 3
        assert attempts[2] - attempts[1] >= 15
        assert cancelled[0][1] == "reconnect_replacement"
    assert not (tmp_path / "STOP.json").exists()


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


def test_unready_boundary_cannot_extend_approved_window(tmp_path):
    config, clock, client = fixture(tmp_path, exit_at=None, delay=180)
    config["end_utc"] = stamp(clock.wall() + 120)
    path = tmp_path / "bounded-config.json"
    path.write_text(json.dumps(config))
    result = collect(tmp_path, clock, client, config_path=path)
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
