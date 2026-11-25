import gzip
import hashlib
import json
from types import SimpleNamespace

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_archive import previous_capture_ends
from pmliq.pilot_collect import Pilot, VERSION, frozen_roster
from pmliq.pilot_evidence import CLOCK_ID, receipt, token_hash
from pmliq.pilot_io import JobStorageLimit, PublicClient, StopPilot, Store
from pmliq.pilot_ws import MarketSocket
from test_pilot import Clock, Socket, prepare, refresh_runner, run


@pytest.fixture
def runner(tmp_path):
    client, config = prepare(tmp_path)
    roster, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    result = Pilot(
        Store(tmp_path, config["pilot_id"]),
        roster,
        config,
        "new",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
        mono_ns=lambda: int(clock.mono() * 1e9),
    )
    result.start_socket()
    return result


def records(runner, table):
    return previous_rows(runner.store.root, table)


def test_capture_end_survives_rejected_close_evidence(tmp_path, monkeypatch):
    client, config = prepare(tmp_path)
    clock = Clock()

    class ClosingSocket(Socket):
        close_request = None

        def stop(self, reason, intent):
            self.events.append(("ws_close_requested", {}, "2026-11-21T12:00:00Z"))

    original = Store.write

    def write(store, table, rows, run_id, control=False):
        if table == "ws_events" and rows[0]["event_type"] == "ws_close_requested":
            store.cap_exceeded = True
            store.cap_error = JobStorageLimit("job_size_cap_bytes=28000000")
        return original(store, table, rows, run_id, control=control)

    monkeypatch.setattr(Store, "write", write)
    result = run(tmp_path, client, clock, socket=ClosingSocket, minutes=0.2)
    assert result["status"] == "storage_limited"
    assert result["capture_started_at"] and result["capture_finished_at"]
    saved = json.loads(
        (tmp_path / "run_manifests" / f"{result['run_id']}.json").read_text()
    )
    assert saved["capture_finished_at"] == result["capture_finished_at"]
    assert (
        previous_capture_ends(tmp_path, config["pilot_id"])["c0"]
        == previous_rows(tmp_path, "trade_polls")[-1]["poll_window_end"]
    )


@pytest.mark.parametrize("status", [401, 403, 429, 451])
@pytest.mark.parametrize("frame_first", [False, True])
def test_required_ws_stop_precedes_any_batch_evidence(
    runner, status, frame_first, monkeypatch
):
    runner.ws_notices = 1 if status in (429, 451) else 0
    runner.store.cap_exceeded = True
    runner.store.cap_error = JobStorageLimit("job_size_cap_bytes=28000000")

    reason = (
        "websocket_requires_auth_or_forbidden"
        if status in (401, 403)
        else "repeated_websocket_rate_limit_or_terms_notice"
    )
    attempted = []

    def rejected_write(*args, **kwargs):
        attempted.append(True)
        assert runner.global_stop_reason == reason
        assert (
            json.loads((runner.store.root / "STOP.json").read_text())["reason"]
            == reason
        )
        raise JobStorageLimit("job_size_cap_bytes=28000000")

    monkeypatch.setattr(runner.evidence, "write", rejected_write)
    batch = [
        (
            "frame",
            '{"event_type":"book","asset_id":"t0","bids":[],"asks":[]}',
            "2026-11-21T12:00:00Z",
        ),
        ("ws_error", {"status": status}, "2026-11-21T12:00:01Z"),
    ]
    if not frame_first:
        batch.reverse()
    with pytest.raises(StopPilot, match=reason) as error:
        runner.process_events(batch)
    assert not isinstance(error.value, JobStorageLimit)
    assert bool(attempted) is (not frame_first)
    assert runner.global_stop_reason == reason
    assert json.loads((runner.store.root / "STOP.json").read_text())["reason"] == reason


def test_ws_stop_preserves_drained_frames_and_trigger_when_storage_available(
    runner, monkeypatch
):
    reason = "websocket_requires_auth_or_forbidden"
    original = runner.evidence.write

    def write(*args, **kwargs):
        assert runner.global_stop_reason == reason
        assert (runner.store.root / "STOP.json").exists()
        return original(*args, **kwargs)

    monkeypatch.setattr(runner.evidence, "write", write)
    meta = dict(
        receipt(lambda: 1, lambda: 7), ws_connection_id=runner.evidence.connection_id
    )
    frame = json.dumps(dict(event_type="book", asset_id="t0", bids=[], asks=[]))
    with pytest.raises(StopPilot, match=reason):
        runner.process_events(
            [
                ("frame", frame, meta["received_at"], meta),
                ("ws_error", {"status": 403}, meta["received_at"], meta),
            ]
        )
    assert records(runner, "raw_ws")[0]["payload"] == frame
    assert records(runner, "quotes")[0]["source"] == "ws_book"
    trigger = records(runner, "ws_events")[-1]
    assert trigger["event_type"] == "ws_error"
    assert json.loads(trigger["details"])["status"] == 403
    assert trigger["callback_received_at"] == meta["received_at"]
    assert trigger["callback_received_mono_ns"] == "7"


@pytest.mark.parametrize("already_open", [False, True])
def test_terminal_gap_and_event_share_prepared_incident(runner, already_open):
    meta = dict(
        receipt(lambda: 1, lambda: 7), ws_connection_id=runner.evidence.connection_id
    )
    if already_open:
        runner.evidence.incident("ws_drop", meta)
    with pytest.raises(StopPilot, match="websocket_requires_auth_or_forbidden"):
        runner.process_events(
            [("ws_error", {"status": 403}, meta["received_at"], meta)]
        )
    gap = next(r for r in records(runner, "gaps") if r["gap_type"] == "ws_error")
    event = next(
        r for r in records(runner, "ws_events") if r["event_type"] == "ws_error"
    )
    incidents = [
        r for r in records(runner, "ws_incident_events") if r["kind"] == "ws_error"
    ]
    assert len(incidents) == 1
    assert gap["event_id"] == event["event_id"] == meta["event_id"]
    assert (
        json.loads(gap["incident_ids"])
        == json.loads(event["incident_ids"])
        == [incidents[0]["incident_id"]]
    )
    assert incidents[0]["state"] == ("updated" if already_open else "opened")


def test_terminal_incident_does_not_link_earlier_connection_attempt(runner):
    attempt = dict(
        receipt(lambda: 1, lambda: 7), ws_connection_id=runner.evidence.connection_id
    )
    failure = dict(
        receipt(lambda: 2, lambda: 8), ws_connection_id=runner.evidence.connection_id
    )
    with pytest.raises(StopPilot, match="websocket_requires_auth_or_forbidden"):
        runner.process_events(
            [
                ("ws_attempt", {}, attempt["received_at"], attempt),
                ("ws_error", {"status": 403}, failure["received_at"], failure),
            ]
        )
    events = records(runner, "ws_events")
    assert json.loads(events[0]["incident_ids"]) == []
    assert len(json.loads(events[1]["incident_ids"])) == 1
    gap = next(r for r in records(runner, "gaps") if r["gap_type"] == "ws_error")
    assert gap["incident_ids"] == events[1]["incident_ids"]


def test_ws_stop_flushes_buffered_quotes_before_terminal_frames(runner):
    runner.store.flush_seconds = 120
    runner.book(dict(asset_id="t0", bids=[], asks=[]), "rest_checkpoint")
    assert any(key[0] == "quotes" for key in runner.store.pending)
    runner.store.cap = runner.store.state["raw_bytes"] + 12288
    payload = json.dumps(
        dict(
            event_type="book",
            asset_id="t0",
            bids=[],
            asks=[],
            extra=hashlib.shake_256(b"terminal").hexdigest(12000),
        )
    )
    reason = "websocket_requires_auth_or_forbidden"
    with pytest.raises(StopPilot, match=reason):
        runner.process_events(
            [
                ("frame", payload, "2026-11-21T12:00:00Z"),
                ("ws_error", {"status": 403}, "2026-11-21T12:00:01Z"),
            ]
        )
    quotes = records(runner, "quotes")
    assert len(quotes) == 1
    assert quotes[0]["source"] == "rest_checkpoint"
    with pytest.raises(StopPilot, match="raw_size_cap_2GB"):
        runner.store.flush()
    assert not records(runner, "raw_ws")
    assert runner.store.discarded_counts["raw_ws"] == 1
    assert runner.store.counts["quotes"] == 1
    assert runner.store.discarded_counts["quotes"] == 1
    assert json.loads((runner.store.root / "STOP.json").read_text())["reason"] == reason


def test_callback_identity_clock_and_bounded_overflow():
    wall, mono = iter([10, 9, 8]), iter([1, 2, 3])
    socket = MarketSocket(
        ["t"], max_queue=1, wall=lambda: next(wall), mono_ns=lambda: next(mono)
    )
    socket.message(None, " first ")
    socket.message(None, "lost")
    socket.message(None, "also lost")
    overflow, frame = socket.drain()
    assert frame[1] == " first "
    assert frame[3]["received_mono_ns"] == 1
    assert overflow[1] == {"count": 2}
    assert overflow[3]["loss_onset_at"] == receipt(lambda: 9, lambda: 2)["received_at"]
    assert overflow[3]["loss_onset_mono_ns"] == 2
    assert overflow[3]["ws_connection_id"] == frame[3]["ws_connection_id"]
    assert socket.drain() == []


def test_terminal_notice_gap_survives_shutdown_flush_cap_failure(runner):
    runner.store.flush_seconds = 120
    runner.book(dict(asset_id="t0", bids=[], asks=[]), "rest_checkpoint")
    runner.store.cap = runner.store.state["raw_bytes"]
    meta = dict(
        receipt(lambda: 1, lambda: 7), ws_connection_id=runner.evidence.connection_id
    )
    reason = "websocket_requires_auth_or_forbidden"
    with pytest.raises(StopPilot, match=reason):
        runner.process_events(
            [
                ("frame", '{"event_type":"book"}', meta["received_at"], meta),
                ("ws_error", {"status": 403}, meta["received_at"], meta),
            ]
        )
    assert runner.store.cap_exceeded
    assert not records(runner, "quotes")
    assert not records(runner, "raw_ws")
    gaps = [r for r in records(runner, "gaps") if r["gap_type"] == "ws_error"]
    assert len(gaps) == 1
    assert json.loads(gaps[0]["reason"]) == {"status": 403}
    assert gaps[0]["callback_received_at"] == meta["received_at"]
    assert gaps[0]["callback_received_mono_ns"] == "7"
    assert json.loads(gaps[0]["incident_ids"]) == list(
        runner.evidence.reserved_incidents.values()
    )
    assert not runner.evidence.ids()
    assert len(runner.evidence.reserved_incidents) == 1
    assert json.loads((runner.store.root / "STOP.json").read_text())["reason"] == reason


@pytest.mark.parametrize("already_open", [False, True])
def test_overflow_recovery_rejects_queued_frames_before_last_loss(runner, already_open):
    if already_open:
        meta = dict(
            receipt(lambda: 1, lambda: 5),
            ws_connection_id=runner.evidence.connection_id,
        )
        runner.process_events([("ws_drop", {}, meta["received_at"], meta)])
    times = iter([10, 20, 30, 40, 50, 60])
    socket = MarketSocket(
        ["t0", "n0"], max_queue=2, wall=lambda: 1, mono_ns=lambda: next(times)
    )
    socket.ws_session_id = runner.evidence.session_id
    socket.ws_connection_id = runner.evidence.connection_id
    payload = json.dumps(dict(event_type="last_trade_price", asset_id="t0"))
    for _ in range(4):
        socket.message(None, payload)
    batch = socket.drain(limit=1)
    assert batch[0][0] == "ws_message_drop"
    runner.process_events(batch)
    assert not records(runner, "ws_token_recovery")
    socket.message(None, payload)
    runner.process_events(socket.drain())
    recovered = records(runner, "ws_token_recovery")
    assert len(recovered) == 1
    assert recovered[0]["received_mono_ns"] == "50"
    assert recovered[0]["evidence_kind"] == "ws_frame_observed"
    socket.message(None, payload)
    runner.process_events(socket.drain())
    assert len(records(runner, "ws_token_recovery")) == 1


@pytest.mark.parametrize("message", ["", "socket is None", "x" * 250])
def test_socket_error_message_reaches_existing_json_details(runner, message):
    socket = MarketSocket(["t0"])
    socket.error(None, AttributeError(message))
    runner.process_events(socket.drain())
    event = next(
        row for row in records(runner, "ws_events") if row["event_type"] == "ws_error"
    )
    gap = next(row for row in records(runner, "gaps") if row["gap_type"] == "ws_error")
    expected = dict(type="AttributeError", status=None, message=message[:200])
    assert json.loads(event["details"]) == expected
    assert json.loads(gap["reason"]) == expected


def test_subscription_changes_failures_and_close_intent():
    socket = MarketSocket(["b", "a"])
    sent = []
    app = SimpleNamespace(send=sent.append)
    socket.open(app)
    socket.subscribe(app, ["c"], "subscribe")
    socket.subscribe(app, ["b"], "unsubscribe")
    assert socket.tokens == ["a", "c"]
    subscriptions = [e for e in socket.drain() if e[0] == "ws_subscription"]
    assert subscriptions[0][1]["token_list_sha256"] == token_hash(["a", "b"])
    assert all(
        e[1]["ack_unknown"] and e[1]["ack_received_at"] is None for e in subscriptions
    )
    assert json.loads(sent[1])["operation"] == "subscribe"
    assert (
        subscriptions[0][1]["sent_mono_ns"] == subscriptions[0][3]["received_mono_ns"]
    )
    socket.close(None, None, "remote first")
    first = socket.drain()[0]
    assert first[1]["close_initiator"] == "unknown"
    socket.stop("capture_end", "planned")
    socket.close(None, 1000, "done")
    last = socket.drain()[-1]
    assert first[1]["close_intent"] == "unknown"
    assert last[1]["shutdown_reason"] == "capture_end"
    assert last[1]["close_intent"] == "planned"
    with pytest.raises(OSError):
        socket.subscribe(
            SimpleNamespace(send=lambda _: (_ for _ in ()).throw(OSError())), ["x"]
        )
    assert socket.drain()[-1][1]["send_status"] == "failed"


@pytest.mark.parametrize("invalid", ["missing", "crossed"])
@pytest.mark.parametrize("empty_valid", [False, True])
def test_rest_recovery_waits_for_valid_snapshot(runner, invalid, empty_valid):
    runner.process_events([("ws_message_drop", {"count": 1}, "2026-11-21T12:00:00Z")])
    runner.socket.connected = False
    original = runner.client.books
    bodies = []
    valid = False

    def books(tokens):
        result = original(tokens)
        for book in result:
            if not valid and invalid == "missing":
                book.pop("bids")
            elif not valid:
                book["bids"] = [{"price": "0.9", "size": "1"}]
                book["asks"] = [{"price": "0.1", "size": "1"}]
            elif empty_valid:
                book.update(bids=[], asks=[])
        body = json.dumps(result).encode()
        bodies.append(body)
        runner.raw("https://clob.polymarket.com/books", body)
        return result

    runner.client.books = books
    runner.books()
    assert not records(runner, "ws_token_recovery")
    valid = True
    runner.books()
    rows = records(runner, "ws_token_recovery")
    assert len(rows) == 2
    assert {r["evidence_kind"] for r in rows} == {"rest_snapshot_observed"}
    assert {r["raw_sha256"] for r in rows} == {hashlib.sha256(bodies[-1]).hexdigest()}
    assert runner.evidence.ids()
    runner.books()
    assert len(records(runner, "ws_token_recovery")) == 2


def test_delayed_loss_dedup_and_token_recovery(runner):
    meta = dict(
        receipt(lambda: 1, lambda: 42), ws_connection_id=runner.evidence.connection_id
    )
    runner.process_events(
        [
            ("ws_error", {"type": "Timeout"}, meta["received_at"], meta),
            ("ws_drop", {"code": None}, meta["received_at"], meta),
        ]
    )
    incidents = runner.evidence.ids()
    assert len(incidents) == 1
    gap = records(runner, "gaps")[-1]
    assert gap["callback_received_mono_ns"] == "42"
    assert gap["collected_at"] != gap["callback_received_at"]
    assert records(runner, "ws_incident_events")[0]["loss_onset_unknown"] == "True"
    original = runner.client.books
    runner.client.books = lambda tokens: original(tokens[:1])
    runner.books()
    assert runner.evidence.ids() == incidents
    assert runner.ws_resync_tokens == {"n0"}
    runner.client.books = original
    runner.books()
    assert not runner.evidence.ids()
    assert records(runner, "ws_incident_events")[-1]["state"] == "recovered"
    recovery = records(runner, "ws_token_recovery")
    assert {
        r["token_id"]
        for r in recovery
        if r["evidence_kind"] == "collector_resync_cleared"
    } == {"t0", "n0"}


@pytest.mark.parametrize("invalid", ["missing", "crossed"])
def test_invalid_checkpoint_does_not_invent_ws_loss(runner, invalid):
    assert not runner.ws_resync_tokens
    original = runner.client.books

    def books(tokens):
        result = original(tokens)
        for book in result:
            if invalid == "missing":
                book.pop("asks")
            else:
                book["bids"] = [{"price": "0.9", "size": "1"}]
                book["asks"] = [{"price": "0.1", "size": "1"}]
        return result

    runner.client.books = books
    runner.books()
    assert not runner.needs_resync
    assert not runner.evidence.ids()
    assert not records(runner, "ws_token_recovery")
    assert {r["source"] for r in records(runner, "quotes")} == {"rest_checkpoint"}
    runner.process_events(
        [
            (
                "frame",
                json.dumps(dict(event_type="book", asset_id="t0", bids=[], asks=[])),
                "2026-11-21T12:00:01Z",
            )
        ]
    )
    assert records(runner, "quotes")[-1]["ws_resync_required"] == "False"


@pytest.mark.parametrize(
    "failure", ["empty", "disconnect", "new_loss", "bad", "missing", "crossed"]
)
def test_failed_or_racing_snapshot_cannot_claim_recovery(runner, failure):
    runner.process_events([("ws_message_drop", {"count": 1}, "2026-11-21T12:00:00Z")])
    original = runner.client.books

    def books(tokens):
        if failure == "empty":
            return []
        if failure == "disconnect":
            runner.socket.connected = False
        if failure == "new_loss":
            runner.loss_generation += 1
        result = original(tokens)
        if failure == "bad":
            result[0]["bids"] = [{"price": "nan", "size": "1"}]
            result[1]["asks"] = [{"price": "2", "size": "1"}]
        if failure == "missing":
            for book in result:
                book.pop("bids")
        if failure == "crossed":
            for book in result:
                book["bids"] = [{"price": "0.9", "size": "1"}]
                book["asks"] = [{"price": "0.1", "size": "1"}]
        return result

    runner.client.books = books
    runner.books()
    assert runner.evidence.ids()
    assert not any(
        r["evidence_kind"] == "collector_resync_cleared"
        for r in records(runner, "ws_token_recovery")
    )
    runner.evidence.finish()
    assert (
        records(runner, "ws_incident_events")[-1]["state"]
        == "capture_ended_unrecovered"
    )


def test_late_socket_frames_sampling_and_planned_close(runner):
    old = runner.evidence.connection_id
    runner.start_socket()
    new = runner.evidence.connection_id
    assert old != new
    payload = json.dumps(
        [dict(event_type="price_change", market="c0", price_changes=[])]
    )
    meta = dict(receipt(lambda: 1, lambda: 1), ws_connection_id=old)
    runner.process_events(
        [
            ("frame", payload, meta["received_at"], meta),
            ("frame", payload, meta["received_at"], meta),
        ]
    )
    runner.sampling_gap()
    assert records(runner, "raw_ws")[0]["ws_connection_id"] == old
    assert records(runner, "book_events")[0]["received_mono_ns"] == "1"
    assert records(runner, "gaps")[-1]["ws_connection_id"] == old
    runner.process_events(
        [("ws_drop", {"close_intent": "planned"}, meta["received_at"], meta)]
    )
    assert not runner.evidence.ids()


def test_late_loss_keeps_original_scope_and_overlaps(runner):
    old = runner.evidence.connection_id
    runner.store.state["excluded"]["c0"] = {"reason": "test"}
    runner.start_socket()
    new = runner.evidence.connection_id
    assert not runner.evidence.scopes[new]
    runner.process_events(
        [
            ("ws_error", {}, "2026-11-21T12:00:00Z", {"ws_connection_id": old}),
            ("ws_error", {}, "2026-11-21T12:00:00Z", {"ws_connection_id": new}),
        ]
    )
    assert len(runner.evidence.ids()) == 2
    incidents = records(runner, "ws_incident_events")
    assert json.loads(incidents[0]["affected_token_ids"]) == ["n0", "t0"]
    assert json.loads(incidents[1]["affected_token_ids"]) == []
    assert incidents[0]["replacement_connection_id"] == new


def test_heartbeat_close_unknowns_and_malformed_receipt(runner):
    meta = dict(
        receipt(lambda: 1, lambda: 7), ws_connection_id=runner.evidence.connection_id
    )
    runner.process_events(
        [("ws_drop", {"reason": "heartbeat_send_failed"}, meta["received_at"], meta)]
    )
    row = records(runner, "ws_events")[-1]
    assert row["close_initiator"] == "unknown"
    assert row["close_code_unknown"] == "True"
    runner.process_events([("frame", "bad json", meta["received_at"], meta)])
    assert records(runner, "gaps")[-1]["received_mono_ns"] == "7"


@pytest.mark.parametrize(
    "dates,state",
    [
        ([], "missing"),
        (["bad"], "invalid"),
        (["Sat, 21 Nov 2026 12:00:00 GMT"] * 2, "valid"),
    ],
)
def test_http_individual_headers_retries_errors_and_dedup(runner, dates, state):
    client = PublicClient(
        100,
        runner.config["end_utc"],
        runner.gap,
        clock=runner.clock,
        wall=runner.wall,
        sleep=runner.sleep,
        raw=runner.raw,
        evidence=runner.http_evidence,
        mono_ns=lambda: 123,
    )
    runner.client = client
    calls = iter([500, 200, 200])

    def request(*args, **kwargs):
        status = next(calls)

        def check():
            if status >= 400:
                raise requests.HTTPError(response=SimpleNamespace(status_code=status))

        return SimpleNamespace(
            status_code=status,
            content=b"[]",
            text="[]",
            headers={},
            raw=SimpleNamespace(headers=SimpleNamespace(getlist=lambda _: dates)),
            raise_for_status=check,
            json=lambda: [],
        )

    client.session = SimpleNamespace(request=request)
    client.get("https://clob.polymarket.com/books")
    client.get("https://clob.polymarket.com/books")
    requests_seen = records(runner, "http_requests")
    assert len(requests_seen) == 3
    assert {r["date_state"] for r in requests_seen} == {state}
    assert json.loads(requests_seen[0]["date_header_values"]) == dates
    assert len({r["request_id"] for r in requests_seen}) == 3
    assert requests_seen[0]["operation_id"] == requests_seen[1]["operation_id"]
    assert requests_seen[0]["received_mono_ns"] == "123"
    raw = records(runner, "raw_http")
    assert raw[0]["payload_base64"] and not raw[1]["payload_base64"]
    assert raw[2]["request_id"] == requests_seen[2]["request_id"]


def test_http_timeout_has_no_fabricated_receipt(runner):
    client = PublicClient(
        100,
        runner.config["end_utc"],
        runner.gap,
        clock=runner.clock,
        wall=runner.wall,
        sleep=runner.sleep,
        evidence=runner.http_evidence,
    )
    client.session = SimpleNamespace(
        request=lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout())
    )
    with pytest.raises(requests.Timeout):
        client.get("https://clob.polymarket.com/books")
    rows = records(runner, "http_requests")
    assert len(rows) == 3
    assert all(
        r["received_at"] == "" and r["date_state"] == "no_response" for r in rows
    )
    assert all(
        r["received_at_unknown"] == "True" and r["body_sha256_unknown"] == "True"
        for r in rows
    )


def test_lifecycle_unknowns_transitions_and_source_times_only(runner):
    obs = dict(at="2026-11-21T12:00:00Z", sha="raw", request_id="request")
    gamma = dict(active=True, closed=False, acceptingOrders=True, endDate="2000-01-01")
    runner.evidence.observe_lifecycle("c0", gamma, obs)
    runner.evidence.observe_lifecycle("c0", gamma, obs)
    assert len(records(runner, "market_lifecycle")) == 1
    gamma.update(
        closed=True,
        closedTime="2026-11-21T13:00:00+01:00",
        umaResolutionStatus="resolved",
        umaEndDate="2026-11-21T12:00:00Z",
    )
    runner.evidence.observe_lifecycle("c0", gamma, obs)
    row = records(runner, "market_lifecycle")[-1]
    assert row["closed_time"] == "2026-11-21T12:00:00+00:00"
    assert row["uma_resolution_time_unknown"] == "True"
    assert json.loads(row["transition_fields"])["closed"] == dict(
        before=False, after=True
    )
    gamma.update(
        closedTime="bad", umaResolutionTime="2026-11-21T12:00:00Z", active=None
    )
    runner.evidence.observe_lifecycle("c0", gamma, obs)
    row = records(runner, "market_lifecycle")[-1]
    assert row["active"] == "" and row["active_unknown"] == "True"
    assert row["closed_time_unknown"] == "True" and row["closed_time_parse_error"]
    assert row["uma_resolution_time_unknown"] == "False"


@pytest.mark.parametrize("mode", ["complete", "empty", "failed", "stalled"])
def test_paginated_lifecycle_uses_returning_page_after_complete_sweep(tmp_path, mode):
    runner, fixture, clock = refresh_runner(tmp_path, 121)
    source = "https://gamma-api.polymarket.com/markets"
    transport = PublicClient(
        100,
        runner.config["end_utc"],
        runner.gap,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
        raw=runner.raw,
        evidence=runner.http_evidence,
        mono_ns=lambda: int(clock.mono() * 1e9),
    )
    runner.client = transport
    runner.market_settings = lambda *args: None
    pages = {}

    def request(method, url, **kwargs):
        assert url == source
        offset = kwargs["params"].get("offset", 0)
        if offset and mode == "failed":
            raise requests.Timeout("second page failed")
        if mode == "empty":
            page = []
        elif offset == 0 or mode == "stalled":
            page = fixture.markets[:100]
        else:
            page = [fixture.markets[99], *fixture.markets[100:120]]
        body = json.dumps(page).encode()
        pages[offset] = hashlib.sha256(body).hexdigest()
        clock.sleep(1)
        response = requests.Response()
        response.status_code = 200
        response._content = body
        return response

    transport.session = SimpleNamespace(request=request)
    runner.safe(lambda: runner.refresh("start"), "metadata_start")
    rows = records(runner, "market_lifecycle")
    if mode != "complete":
        assert rows == []
        assert runner.evidence.lifecycle == {}
        return
    assert len(rows) == 120
    assert len({r["condition_id"] for r in rows}) == 120
    http = records(runner, "http_requests")
    assert len(http) == 2
    by_sha = {r["body_sha256"]: r for r in http}
    for row in rows:
        offset = 0 if int(row["condition_id"][1:]) < 99 else 100
        response = by_sha[pages[offset]]
        assert row["raw_sha256"] == pages[offset]
        assert row["request_id"] == response["request_id"]
        assert row["observed_at"] == response["received_at"]
        assert row["record_kind"] == "initial"
    fixture.markets[0] = dict(fixture.markets[0], closed=True)
    runner.refresh("end")
    rows = records(runner, "market_lifecycle")
    assert len(rows) == 121
    changed = rows[-1]
    assert changed["condition_id"] == "c0"
    assert changed["record_kind"] == "change"
    assert changed["closed"] == "True"
    assert changed["raw_sha256"] == pages[0]
    assert changed["request_id"] == records(runner, "http_requests")[-2]["request_id"]


@pytest.mark.parametrize(
    "job_cap,global_cap,error",
    [(65536, 2000000, JobStorageLimit), (None, 1, StopPilot)],
)
def test_new_evidence_obeys_caps_and_old_parts_immutable(
    tmp_path, job_cap, global_cap, error
):
    old = tmp_path / "old.csv.gz"
    old.write_bytes(gzip.compress(b"old evidence"))
    before = hashlib.sha256(old.read_bytes()).hexdigest()
    store = Store(tmp_path, "p", cap=global_cap, job_cap=job_cap)
    with pytest.raises(error):
        store.write(
            "http_requests",
            [dict(collected_at="2026-11-21T12:00:00Z", request_id="new")],
            "r",
        )
    assert hashlib.sha256(old.read_bytes()).hexdigest() == before
    assert store.counts["http_requests"] == 0
    assert VERSION == "pilot-0.5.0" and CLOCK_ID
