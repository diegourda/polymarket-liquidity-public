"""Opt-in logical-run rotation without an acquisition shutdown at healthy boundaries."""

import bisect
import copy
import json
import math
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import requests

from .collect import CLOB, GAMMA
from .history import previous_rows
from .pilot_budget import allowed, budget_usage
from .pilot_clock import HTTPDates, sample_clock
from .pilot_collect import Pilot, VERSION, frozen_roster, outcome_tokens, stamp
from .pilot_config import DEFAULT_CONFIG, load_config
from .pilot_continuous_store import ContinuousStore
from .pilot_evidence import CLOCK_ID, receipt, uid
from .pilot_io import (
    Deadline,
    JobStorageLimit,
    PublicClient,
    StopPilot,
    active_window,
    utc_seconds,
)
from .pilot_trigger import trigger_provenance
from .provenance import provenance


RECOVERABLE = (requests.RequestException, ValueError, KeyError, TypeError)
MANIFEST_ONLY = {
    "continuous_session_id",
    "previous_run_id",
    "boundary_mode",
    "capture_duration_seconds",
    "boundary_pair_duration_seconds",
    "clock_diagnostics_scope",
    "exit_at_boundary",
    "capture_started_mono_ns",
    "capture_finished_mono_ns",
    "capture_monotonic_unknown",
    "capture_clock_id",
    "post_capture_rows_not_emitted",
}


class Recording:
    def __init__(self, runner):
        self.runner = runner
        self.items = []

    def get(self, url, **params):
        value, error = None, None
        try:
            value = self.runner.transport.get(url, **params)
            return value
        except Exception as exc:
            error = exc
            raise
        finally:
            timing = (
                self.runner.transport.response_timing()
                if isinstance(self.runner.transport, PublicClient)
                else {}
            )
            observation = self.runner.raw_observations.get(
                url, dict(at=stamp(self.runner.wall()), sha=None)
            )
            self.items.append(
                (url, params, value, error, dict(timing), dict(observation))
            )


class Replay(PublicClient):
    def __init__(self, recording):
        self.recording = recording
        self.items = iter(recording.items)
        self.timing = {}
        self.error = None

    def get(self, url, **params):
        source, expected, value, error, self.timing, observation = next(self.items)
        if source != url or params != expected:
            raise RuntimeError("settings replay diverged from frozen-roster fetch")
        self.recording.runner.raw_observations[url] = dict(observation)
        if error is not None:
            if (
                isinstance(error, JobStorageLimit)
                and str(error) == "continuous_session_shutdown"
            ):
                raise Deadline from error
            raise error
        return value

    def response_timing(self):
        return self.timing

    def stop(self, error):
        self.error = error
        if isinstance(self.recording.runner.transport, PublicClient):
            self.recording.runner.transport.stop(error)

    @property
    def stop_error(self):
        transport = self.recording.runner.transport
        return (
            transport.stop_error if isinstance(transport, PublicClient) else self.error
        )


class ContinuousPilot(Pilot):
    def __init__(self, *args, **kwargs):
        self.local = threading.local()
        self.boundaries = []
        self.error_counts = Counter()
        self.lifecycle_by_run = {}
        self._errors = 0
        self.callback_error = None
        self.capture_cutoff = None
        self.post_capture_rows = Counter()
        super().__init__(*args, **kwargs)

    @property
    def errors(self):
        return self._errors

    @errors.setter
    def errors(self, value):
        delta = value - self._errors
        self._errors = value
        if delta:
            self.error_counts[getattr(self.local, "settings_run", self.run_id)] += delta

    @property
    def client(self):
        return getattr(self.local, "client", self.transport)

    @client.setter
    def client(self, value):
        self.transport = value

    @contextmanager
    def applying(self, recording, run_id):
        self.local.client, self.local.settings_run = Replay(recording), run_id
        self.evidence.lifecycle = self.lifecycle_by_run.setdefault(run_id, {})
        try:
            yield
        finally:
            del self.local.client
            del self.local.settings_run

    def write(self, table, rows, control=False):
        with self.write_lock:
            for original in rows:
                row = dict(original)
                if self.capture_cutoff is not None and table in (
                    "quotes",
                    "book_events",
                    "fills",
                    "trade_polls",
                ):
                    timing = (
                        self.client.response_timing()
                        if table == "trade_polls"
                        and isinstance(self.client, PublicClient)
                        else row
                    )
                    mono, at = timing.get("received_mono_ns"), timing.get("received_at")
                    after = (
                        int(mono) >= self.capture_cutoff[0]
                        if mono is not None
                        else utc_seconds(at or row["collected_at"])
                        >= self.capture_cutoff[1]
                    )
                    if after:
                        self.post_capture_rows[table] += 1
                        continue
                forced = getattr(self.local, "settings_run", None)
                if forced is not None:
                    run_id = forced
                elif self.boundaries:
                    mono = row.get(
                        "received_mono_ns", row.get("callback_received_mono_ns")
                    )
                    at = row.get("received_at") or row.get("callback_received_at")
                    if table == "trade_polls" and isinstance(self.client, PublicClient):
                        timing = self.client.response_timing()
                        mono, at = (
                            timing.get("received_mono_ns"),
                            timing.get("received_at"),
                        )
                    if mono is not None:
                        index = (
                            bisect.bisect_right(
                                [b[0] for b in self.boundaries], int(mono)
                            )
                            - 1
                        )
                    else:
                        index = (
                            bisect.bisect_right(
                                [b[1] for b in self.boundaries],
                                utc_seconds(at or row["collected_at"]),
                            )
                            - 1
                        )
                    run_id = self.boundaries[max(0, index)][2]
                else:
                    run_id = self.run_id
                row["run_id"] = run_id
                self.store.write(table, [row], run_id, control)

    def raw(self, source, content):
        try:
            super().raw(source, content)
        except Exception as exc:
            self.callback_error = self.callback_error or exc

    def http_evidence(self, timing):
        try:
            super().http_evidence(timing)
        except Exception as exc:
            self.callback_error = self.callback_error or exc

    def fetch_pass(self):
        recording = Recording(self)
        try:
            snapshot = recording.get(
                GAMMA + "/markets", condition_ids=list(self.markets), limit=100
            )
            by_id = {market["conditionId"]: market for market in snapshot}
            for condition in self.markets:
                if condition not in by_id:
                    continue
                try:
                    recording.get(CLOB + "/markets/" + condition)
                except RECOVERABLE:
                    continue
                for token, market in self.tokens.items():
                    if market["condition_id"] == condition:
                        try:
                            recording.get(CLOB + "/fee-rate", token_id=token)
                        except RECOVERABLE:
                            continue
        except (*RECOVERABLE, StopPilot, Deadline):
            pass
        return recording

    def fetch_books(self):
        socket = self.socket
        generation = (self.loss_generation, getattr(socket, "loss_generation", None))
        connected = bool(socket and socket.connected)
        pages = []
        tokens = self.active_tokens()
        for offset in range(0, len(tokens), 60):
            batch = tokens[offset : offset + 60]
            try:
                books = self.transport.books(batch)
                if not isinstance(books, list) or not all(
                    isinstance(book, dict) for book in books
                ):
                    raise ValueError("Expected book records")
                timing = (
                    self.transport.response_timing()
                    if isinstance(self.transport, PublicClient)
                    else {}
                )
                pages.append((batch, books, dict(timing), None))
            except RECOVERABLE as exc:
                pages.append((batch, [], {}, exc))
        return socket, generation, connected, pages

    def apply_books(self, result):
        socket, generation, connected, pages = result
        for tokens, books, timing, error in pages:
            if error is not None:
                self.errors += 1
                self.ws_resync_tokens.update(tokens)
                for token in tokens:
                    self.gap(
                        "missed_poll", f"book_batch_error:{type(error).__name__}", token
                    )
                continue
            returned = {str(book.get("asset_id")) for book in books}
            if all(book.get("asset_id") is not None for book in books):
                self.roster_status.books(
                    tokens,
                    returned,
                    dict(
                        at=timing.get("received_at") or stamp(self.wall()),
                        sha=timing.get("body_sha256"),
                        **self.http_context(timing),
                    ),
                )
            for token in set(tokens) - returned:
                self.gap("missed_poll", "book_absent_from_batch", token)
                self.ws_resync_tokens.add(token)
            for book in books:
                token = str(book.get("asset_id", ""))
                source = (
                    "rest_fallback"
                    if not connected or token in self.ws_resync_tokens
                    else "rest_checkpoint"
                )
                if (
                    self.safe(
                        lambda: self.book(book, source, meta=timing), "parse_book"
                    )
                    is not True
                ):
                    if token in tokens:
                        self.ws_resync_tokens.add(token)
                    continue
                complete = book.get("bids") is not None and book.get("asks") is not None
                uncrossed = not (book.get("bids") and book.get("asks")) or max(
                    float(v["price"]) for v in book["bids"]
                ) <= min(float(v["price"]) for v in book["asks"])
                stable = (
                    connected
                    and socket is self.socket
                    and socket.connected
                    and generation
                    == (self.loss_generation, getattr(socket, "loss_generation", None))
                )
                if complete and uncrossed:
                    self.evidence.recovery(
                        token,
                        "rest_snapshot_observed",
                        timing,
                        timing.get("request_id"),
                        timing.get("body_sha256"),
                    )
                    if stable:
                        self.evidence.recovery(
                            token,
                            "collector_resync_cleared",
                            timing,
                            timing.get("request_id"),
                            timing.get("body_sha256"),
                            clear=True,
                        )
                        self.ws_resync_tokens.discard(token)
                if not stable:
                    self.ws_resync_tokens.add(token)
        self.store.save()


class Session:
    def __init__(
        self,
        root,
        config,
        minutes,
        client,
        socket_factory,
        clock,
        wall,
        sleep,
        clock_sampler,
        mono_ns,
    ):
        self.root, self.config, self.minutes = Path(root), config, minutes
        self.clock, self.wall, self.sleep, self.mono_ns = clock, wall, sleep, mono_ns
        self.span = min(minutes, config["capture_minutes"]) * 60
        self.window = clock() + utc_seconds(config["end_utc"]) - wall()
        self.clock_sampler = clock_sampler
        self.session_id = uid()
        self.roster, self.roster_hash = frozen_roster(root, config["pilot_id"])
        self.store = ContinuousStore(
            root,
            config["pilot_id"],
            config["raw_cap_bytes"],
            config.get("job_total_storage_bytes"),
        )
        self.template = dict(
            **provenance(dict(config, requested_minutes=minutes)),
            **trigger_provenance(),
        )
        self.dates = (
            client.http_dates if isinstance(client, PublicClient) else HTTPDates()
        )
        self.diagnostics = dict(
            version=1,
            timestamps_corrected=False,
            ntp=clock_sampler("start", wall=wall),
            http_date_resolution_seconds=1,
            http_offset_definition="server_date_minus_local_request_response_midpoint_seconds",
            http_dates=self.dates.summary(),
        )
        self.used, self.budget_source = budget_usage(
            previous_rows(root, "runs"), stamp(wall())
        )
        self.current = self.new_run(None)
        self.runner = ContinuousPilot(
            self.store,
            self.roster,
            config,
            self.current["run_id"],
            client,
            clock,
            wall,
            sleep,
            socket_factory,
            mono_ns,
        )
        self.store.owner = lambda: getattr(
            self.runner.local, "settings_run", self.runner.run_id
        )
        if client is None:
            self.runner.client = PublicClient(
                self.window,
                config["end_utc"],
                self.runner.gap,
                clock,
                wall,
                sleep,
                self.runner.raw,
                http_dates=self.dates,
                evidence=self.runner.http_evidence,
                mono_ns=mono_ns,
            )
        elif isinstance(client, PublicClient):
            client.raw, client.evidence = self.runner.raw, self.runner.http_evidence
            client.mono_ns = mono_ns
            client.deadline = self.window
        self.pool = ThreadPoolExecutor(max_workers=5)
        self.settings_pool = ThreadPoolExecutor(max_workers=1)
        self.pending, self.book_future = {}, None
        self.preparing, self.phase, self.pass_future = None, None, None
        self.retiring = []
        self.results = []
        self.last_pair_duration = 0
        self.reconnect, self.heartbeat = clock() + 15, clock() + 10
        self.next_book = clock()
        self.next_trade = {condition: clock() for condition in self.runner.markets}
        self.ending = False
        self.exit_requested = False
        self.boundary_stop = False
        self.applied_future = None
        self.cleanup_error = None

    def new_run(self, previous):
        return dict(
            **self.template,
            run_id=uid(),
            pilot_id=self.config["pilot_id"],
            logger_version=VERSION,
            started_at=stamp(self.wall()),
            finished_at=None,
            roster_sha256=self.roster_hash,
            upstream_hash=self.roster["sha256"],
            raw_snapshot_sha256=self.roster["raw_snapshot_sha256"],
            markets_subscribed=len(self.roster["selected"]),
            tokens_subscribed=len(outcome_tokens(self.roster["selected"])),
            budget_reserved_minutes=0,
            status="started",
            errors=0,
            coverage="Duty-cycled public snapshots/events; no sequence validation or reconstruction; trade completeness UNKNOWN",
            continuous_session_id=self.session_id,
            previous_run_id=previous,
            boundary_mode="cold_start" if previous is None else "continuous",
            clock_diagnostics=copy.deepcopy(self.diagnostics),
            clock_diagnostics_scope="continuous_session_cold_start_and_cumulative_http",
        )

    def row(self, manifest):
        result = {k: v for k, v in manifest.items() if k not in MANIFEST_ONLY}
        result["collected_at"] = stamp(self.wall())
        result["clock_diagnostics"] = json.dumps(
            result["clock_diagnostics"], sort_keys=True
        )
        return result

    def admit(self, manifest):
        manifest.update(budget_used_minutes=self.used, budget_source=self.budget_source)
        if not allowed(
            self.used,
            self.config["budget_reserve_minutes"],
            self.config["budget_ceiling_minutes"],
        ):
            raise StopPilot("projected_Actions_use_exceeds_1800_minutes")
        manifest["budget_reserved_minutes"] = self.config["budget_reserve_minutes"]
        self.used += self.config["budget_reserve_minutes"]
        self.store.write("runs", [self.row(manifest)], manifest["run_id"], control=True)

    def mark_capture(self, manifest, boundary, mono, ns):
        manifest["capture_started_at"] = boundary
        manifest["capture_started_mono_ns"] = ns
        manifest["_capture_mono"] = mono

    def end_capture(self, manifest, boundary, mono, ns=None):
        if manifest.get("capture_started_at") is not None:
            manifest["capture_finished_at"] = boundary
            manifest["capture_finished_mono_ns"] = self.mono_ns() if ns is None else ns
            manifest["capture_duration_seconds"] = mono - manifest["_capture_mono"]

    def seal(self, manifest):
        if self.runner.roster_status.loaded and self.store.error is None:
            try:
                self.store.write(
                    "roster_status_state",
                    [
                        dict(
                            self.runner.base(),
                            run_id=manifest["run_id"],
                            state=self.runner.roster_status.checkpoint(
                                manifest["run_id"]
                            ),
                        )
                    ],
                    manifest["run_id"],
                )
            except StopPilot as exc:
                self.runner.stop_acquisition(exc)
        manifest.pop("_capture_mono", None)
        manifest.setdefault("capture_started_at", None)
        manifest.setdefault("capture_finished_at", None)
        manifest.setdefault("capture_duration_seconds", None)
        manifest.setdefault("capture_started_mono_ns", None)
        manifest.setdefault("capture_finished_mono_ns", None)
        manifest["capture_monotonic_unknown"] = (
            manifest["capture_started_mono_ns"] is None
            or manifest["capture_finished_mono_ns"] is None
        )
        manifest["capture_clock_id"] = CLOCK_ID
        manifest["post_capture_rows_not_emitted"] = (
            dict(self.runner.post_capture_rows)
            if manifest["run_id"] == self.runner.run_id
            else {}
        )
        manifest.update(
            finished_at=stamp(self.wall()),
            actual_duration_seconds=self.wall() - utc_seconds(manifest["started_at"]),
            errors=self.runner.error_counts[manifest["run_id"]],
            discarded_row_counts=dict(self.store.discarded_counts),
            excluded_markets=copy.deepcopy(self.store.state["excluded"]),
            row_counts={},
            raw_bytes=self.store.state["raw_bytes"],
            coverage_tokens_with_quotes=[],
            coverage_tokens_without_quotes=[],
        )
        manifest["clock_diagnostics"]["http_dates"] = self.dates.summary()
        self.store.finish(manifest, self.row(manifest), self.runner.tokens)
        self.results.append(manifest)

    def start_boundary(self):
        self.preparing = self.new_run(self.current["run_id"])
        self.phase, self.pair_started = "end", self.clock()
        self.admit(self.preparing)
        self.pass_future = self.settings_pool.submit(self.runner.fetch_pass)

    def boundary(self):
        if not self.pass_future.done():
            return
        # Let already-running trade polls finish; no poll is split or relabelled.
        if self.phase == "start" and self.pending:
            return
        manifest = self.current if self.phase == "end" else self.preparing
        with self.runner.applying(self.pass_future.result(), manifest["run_id"]):
            try:
                self.runner.safe(
                    lambda: self.runner.refresh(self.phase), "metadata_" + self.phase
                )
            except StopPilot:
                self.boundary_stop = True
                raise
            finally:
                self.applied_future = self.pass_future
        if self.phase == "end":
            self.phase = "start"
            self.pass_future = self.settings_pool.submit(self.runner.fetch_pass)
            return
        self.last_pair_duration = self.clock() - self.pair_started
        with self.runner.write_lock:
            boundary_wall, boundary_ns, mono = self.wall(), self.mono_ns(), self.clock()
            boundary = stamp(boundary_wall)
            self.exit_requested = (self.root / "EXIT_AT_BOUNDARY").exists()
            if not self.exit_requested:
                self.runner.boundaries.append(
                    (boundary_ns, boundary_wall, self.preparing["run_id"])
                )
        self.current["boundary_pair_duration_seconds"] = self.last_pair_duration
        self.end_capture(self.current, boundary, mono, boundary_ns)
        self.current["status"] = "completed"
        if self.exit_requested:
            self.preparing.update(status="completed", exit_at_boundary=True)
            self.current["exit_at_boundary"] = True
            self.ending = True
            return
        previous = self.current
        self.current = self.preparing
        with self.runner.write_lock:
            self.runner.run_id = self.current["run_id"]
            self.runner.seen_http.clear()
        self.mark_capture(self.current, boundary, mono, boundary_ns)
        self.runner.previous_capture_ends = {
            condition: boundary for condition in self.runner.markets
        }
        self.runner.last_poll.clear()
        self.runner.last_poll_started.clear()
        self.runner.poll_window_unknown.clear()
        self.runner.poll_window_reason.clear()
        self.next_trade = {condition: mono for condition in self.runner.markets}
        wait = [self.book_future] if self.book_future else []
        self.retiring.append((previous, wait))
        self.preparing, self.phase, self.pass_future = None, None, None
        if set(self.runner.active_tokens()) != self.socket_tokens:
            meta = receipt(self.wall, self.mono_ns)
            self.runner.evidence.incident(
                "active_token_set_changed", meta, tokens=self.socket_tokens
            )
            self.runner.gap(
                "ws_reconnect",
                "active_token_set_changed",
                evidence=dict(
                    self.runner.evidence.context(meta),
                    incident_ids=json.dumps(self.runner.evidence.ids()),
                ),
            )
            self.runner.stop_socket("active_token_set_changed", "planned")
            self.runner.events(full=True)
            self.runner.start_socket()
            self.socket_tokens = set(self.runner.active_tokens())
            self.runner.needs_resync = True
            self.next_book = mono

    def service(self):
        self.store.check()
        if self.runner.callback_error is not None:
            raise self.runner.callback_error
        self.runner.events()
        if self.book_future and self.book_future.done():
            self.runner.safe(
                lambda: self.runner.apply_books(self.book_future.result()), "books"
            )
            self.book_future = None
        for condition, (future, due) in list(self.pending.items()):
            if future.done():
                self.runner.safe(future.result, "trades")
                del self.pending[condition]
                self.next_trade[condition] = due + self.config["trade_seconds"]
                if self.next_trade[condition] <= self.clock():
                    self.runner.gap(
                        "missed_poll",
                        "trades_scheduler_overrun",
                        self.runner.markets[condition]["token_id"],
                    )
                    self.next_trade[condition] = (
                        self.clock() + self.config["trade_seconds"]
                    )
        for manifest, futures in list(self.retiring):
            if all(future.done() for future in futures):
                self.runner.events(full=True)
                self.seal(manifest)
                self.retiring.remove((manifest, futures))
        if self.clock() >= self.heartbeat:
            self.runner.socket.ping()
            self.heartbeat = self.clock() + 10
        if not self.runner.socket.connected and self.clock() >= self.reconnect:
            self.runner.stop_socket("reconnect_replacement", "planned")
            self.runner.events(full=True)
            self.runner.start_socket()
            self.runner.gap(
                "ws_reconnect",
                "public market channel",
                evidence=dict(
                    self.runner.evidence.context(),
                    incident_ids=json.dumps(self.runner.evidence.ids()),
                ),
            )
            self.runner.needs_resync = True
            self.next_book = self.clock()
            self.reconnect = self.clock() + 15

    def schedule(self):
        if self.clock() >= self.next_book and self.book_future is None:
            self.book_future = self.pool.submit(self.runner.fetch_books)
            cadence = (
                self.config["checkpoint_seconds"]
                if self.runner.socket.connected and not self.runner.needs_resync
                else self.config["fallback_seconds"]
            )
            self.next_book += cadence
            if self.next_book <= self.clock():
                self.runner.gap("missed_poll", "books_scheduler_overrun")
                self.next_book = self.clock() + cadence
        waiting_to_cut = self.phase == "start" and self.pass_future.done()
        if not waiting_to_cut:
            for condition, due in sorted(
                self.next_trade.items(), key=lambda item: item[1]
            ):
                if (
                    condition not in self.pending
                    and due <= self.clock()
                    and len(self.pending) < 4
                ):
                    self.pending[condition] = (
                        self.pool.submit(self.runner.trades, condition),
                        due,
                    )

    def run(self):
        failure = None
        try:
            self.runner.check_market_changes()
            self.admit(self.current)
            if self.store.state["raw_bytes"] >= self.store.cap:
                raise StopPilot("raw_size_cap_2GB")
            self.runner.gap(
                "planned_job_boundary",
                "duty_cycle_or_initial_boundary",
                start=self.store.state.get("last_job_end"),
                end=self.current["started_at"],
            )
            self.store.state["last_quotes"] = {}
            started = self.clock()
            self.runner.safe(lambda: self.runner.refresh("start"), "metadata_start")
            self.runner.lifecycle_by_run[self.current["run_id"]] = (
                self.runner.evidence.lifecycle
            )
            self.last_pair_duration = 2 * (self.clock() - started)
            if not self.runner.active_tokens() or self.clock() >= self.window:
                self.current["status"] = "completed"
                return self.current
            self.runner.start_socket()
            self.socket_tokens = set(self.runner.active_tokens())
            boundary_ns, boundary_wall, boundary_mono = (
                self.mono_ns(),
                self.wall(),
                self.clock(),
            )
            self.runner.boundaries.append(
                (boundary_ns, boundary_wall, self.current["run_id"])
            )
            self.mark_capture(
                self.current, stamp(boundary_wall), boundary_mono, boundary_ns
            )
            self.next_book = self.clock()
            self.next_trade = {
                condition: self.clock() for condition in self.runner.markets
            }
            self.reconnect, self.heartbeat = self.clock() + 15, self.clock() + 10
            while not self.ending:
                self.service()
                if self.clock() >= self.window:
                    raise Deadline
                if self.clock() - self.current["_capture_mono"] >= self.span:
                    raise Deadline
                usage = (
                    self.store.usage[self.current["run_id"]]
                    + self.store.run_queued[self.current["run_id"]]
                )
                capture_cap = self.config.get("job_capture_storage_bytes", 16000000)
                if usage >= capture_cap:
                    raise JobStorageLimit(
                        f"capture_output_target_bytes={capture_cap}; boundary_not_ready"
                    )
                if self.phase:
                    self.boundary()
                elif usage >= capture_cap * 0.8 or self.clock() >= self.current[
                    "_capture_mono"
                ] + max(0, self.span - max(60, 1.5 * self.last_pair_duration)):
                    self.start_boundary()
                if not self.ending:
                    self.schedule()
                    self.sleep(
                        min(
                            0.05,
                            max(0, self.window - self.clock()),
                            max(
                                0,
                                self.span
                                - (self.clock() - self.current["_capture_mono"]),
                            ),
                        )
                    )
        except StopPilot as exc:
            failure = exc
            self.runner.stop_acquisition(exc)
            reason = self.runner.global_stop_reason or str(exc)
            status = "stopped" if self.runner.global_stop_reason else "storage_limited"
            if (
                self.preparing is not None
                and self.boundary_stop
                and not isinstance(exc, JobStorageLimit)
            ):
                self.end_capture(self.current, stamp(self.wall()), self.clock())
                self.current["status"] = "completed"
                self.preparing.update(status=status, stop_reason=reason)
            else:
                self.current.update(status=status, stop_reason=reason)
            self.runner.gap(
                "planned_storage_budget"
                if isinstance(exc, JobStorageLimit)
                else "stop",
                str(exc),
            )
        except Deadline:
            self.current["status"] = "deadline"
            self.runner.gap(
                "job_deadline", "request stopped at capture/window boundary"
            )
        except Exception as exc:
            failure = exc
            self.current.update(status="failed", error_type=type(exc).__name__)
            self.runner.errors += 1
        finally:
            self.shutdown()
        if failure is not None and not isinstance(failure, StopPilot):
            raise failure
        return self.current

    def shutdown(self):
        boundary, mono = stamp(self.wall()), self.clock()
        if not self.current.get("capture_finished_at"):
            self.end_capture(self.current, boundary, mono)
        if self.current.get("capture_finished_at"):
            self.runner.capture_cutoff = (
                self.current["capture_finished_mono_ns"],
                utc_seconds(self.current["capture_finished_at"]),
            )
        if isinstance(self.runner.transport, PublicClient):
            self.runner.transport.stop(JobStorageLimit("continuous_session_shutdown"))
        self.settings_pool.shutdown(wait=True, cancel_futures=True)
        self.pool.shutdown(wait=True, cancel_futures=True)
        if (
            self.pass_future is not None
            and self.pass_future is not self.applied_future
            and not self.pass_future.cancelled()
            and self.store.error is None
        ):
            manifest = self.current if self.phase == "end" else self.preparing
            try:
                with self.runner.applying(
                    self.pass_future.result(), manifest["run_id"]
                ):
                    self.runner.safe(
                        lambda: self.runner.refresh(self.phase),
                        "metadata_" + self.phase,
                    )
            except Deadline:
                pass
            except StopPilot as exc:
                self.runner.stop_acquisition(exc)
                if not isinstance(exc, JobStorageLimit):
                    if self.current["status"] != "failed":
                        self.current["status"] = "completed"
                    self.preparing.update(
                        status="stopped",
                        stop_reason=self.runner.global_stop_reason or str(exc),
                    )
            except Exception as exc:
                self.current.update(status="failed", error_type=type(exc).__name__)
                self.cleanup_error = exc
        if isinstance(self.runner.transport, PublicClient):
            error = self.runner.transport.stop_error
            if error is not None and not isinstance(error, JobStorageLimit):
                self.runner.stop_acquisition(error)
                target = self.preparing if self.preparing is not None else self.current
                target.update(status="stopped", stop_reason=str(error))
        for future, _ in self.pending.values():
            if not future.cancelled():
                try:
                    future.result()
                except (StopPilot, Deadline):
                    pass
                except Exception as exc:
                    self.current.update(status="failed", error_type=type(exc).__name__)
                    self.cleanup_error = exc
        if self.runner.socket is not None:
            try:
                self.runner.stop_socket(
                    self.current.get(
                        "stop_reason",
                        "exit_at_boundary"
                        if self.exit_requested
                        else "capture_deadline",
                    ),
                    "planned",
                )
                self.runner.events(full=True)
            except StopPilot as exc:
                self.runner.stop_acquisition(exc)
            except Exception as exc:
                self.current.update(status="failed", error_type=type(exc).__name__)
                self.cleanup_error = exc
        if (
            self.book_future
            and self.book_future.done()
            and not self.book_future.cancelled()
        ):
            try:
                self.runner.apply_books(self.book_future.result())
            except (StopPilot, Deadline):
                pass
            except Exception as exc:
                self.current.update(status="failed", error_type=type(exc).__name__)
                self.cleanup_error = exc
        if self.runner.socket is not None:
            try:
                self.runner.evidence.finish()
            except StopPilot as exc:
                self.runner.stop_acquisition(exc)
        self.diagnostics["ntp"].extend(self.clock_sampler("end", wall=self.wall))
        self.current["clock_diagnostics"]["ntp"] = self.diagnostics["ntp"]
        self.store.state["last_job_end"] = stamp(self.wall())
        self.store.save()
        self.runner.gap(
            "planned_job_boundary",
            "exit_at_boundary; control_file_consumed"
            if self.exit_requested
            else "capture_ended; next_start_UNKNOWN",
            start=stamp(self.wall()),
        )
        for manifest, _ in self.retiring:
            self.seal(manifest)
        if self.preparing is not None:
            if self.preparing["status"] == "started":
                self.preparing["status"] = self.current["status"]
            self.seal(self.preparing)
        self.seal(self.current)
        self.store.close()
        if self.store.error is not None and not isinstance(self.store.error, StopPilot):
            raise self.store.error
        if self.cleanup_error is not None:
            raise self.cleanup_error
        if self.exit_requested:
            (self.root / "EXIT_AT_BOUNDARY").unlink(missing_ok=True)


def continuous(
    root="data",
    config_path=DEFAULT_CONFIG,
    minutes=30,
    client=None,
    socket_factory=None,
    clock=time.monotonic,
    wall=time.time,
    sleep=time.sleep,
    clock_sampler=sample_clock,
    mono_ns=time.monotonic_ns,
):
    config = load_config(config_path)
    if not math.isfinite(minutes) or not 0 < minutes <= 30:
        raise ValueError("Capture minutes must be in (0, 30]")
    if not active_window(wall(), config["start_utc"], config["end_utc"]):
        return dict(status="outside_approved_window")
    if (Path(root) / "STOP.json").exists():
        return dict(status="stopped", reason="existing_STOP_marker")
    if socket_factory is None:
        from .pilot_ws import MarketSocket

        socket_factory = MarketSocket
    return Session(
        root,
        config,
        minutes,
        client,
        socket_factory,
        clock,
        wall,
        sleep,
        clock_sampler,
        mono_ns,
    ).run()
