"""Opt-in logical-run rotation without an acquisition shutdown at healthy boundaries."""

import bisect
import copy
import json
import math
import threading
import time
from collections import Counter, defaultdict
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
    "rotated_from",
    "rotated_to",
    "settings_evidence_data_dir",
    "capture_span_overrun_seconds",
    "capture_span_overrun_reason",
    "boundary_gap_before_seconds",
    "boundary_gap_after_seconds",
    "boundary_gap_reason",
    "capture_finished_basis",
    "capture_end_observed_at",
    "capture_end_observed_mono_ns",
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
            observation = dict(
                at=timing.get("received_at") or stamp(self.runner.wall()),
                sha=timing.get("body_sha256"),
            )
            self.items.append(
                (url, params, value, error, dict(timing), dict(observation))
            )


class Replay(PublicClient):
    def __init__(self, recording, receiver):
        self.recording = recording
        self.receiver = receiver
        self.items = iter(recording.items)
        self.timing = {}
        self.error = None

    def get(self, url, **params):
        source, expected, value, error, self.timing, observation = next(self.items)
        if source != url or params != expected:
            raise RuntimeError("settings replay diverged from frozen-roster fetch")
        self.receiver.raw_observations[url] = dict(observation)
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
        self.capture_cutoffs = {}
        self.post_capture_rows = Counter()
        self.post_capture_by_run = defaultdict(Counter)
        self.unadmitted_fill_keys = defaultdict(set)
        self.destinations = {}
        self.raw_seen_by_run = {}
        self.receipt_owners = {}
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
        self.local.client, self.local.settings_run = Replay(recording, self), run_id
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
                run_id = self.receipt_run(row, table)
                cutoff = self.capture_cutoffs.get(run_id, self.capture_cutoff)
                if cutoff is not None and table in (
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
                        int(mono) >= cutoff[0]
                        if mono is not None
                        else utc_seconds(at or row["collected_at"]) >= cutoff[1]
                    )
                    if after:
                        self.post_capture_rows[table] += 1
                        self.post_capture_by_run[run_id][table] += 1
                        if table == "fills":
                            self.unadmitted_fill_keys[row["condition_id"]].add(
                                row["trade_key"]
                            )
                        continue
                row["run_id"] = run_id
                store = self.destinations.get(run_id, self.store)
                row["pilot_id"] = store.disk.pilot_id
                store.write(table, [row], run_id, control)
                if table == "trade_polls":
                    self.record_trade_poll(row)

    def receipt_run(self, row, table=None):
        forced = getattr(self.local, "settings_run", None)
        if forced is not None:
            return forced
        if not self.boundaries:
            return self.run_id
        mono = row.get("received_mono_ns", row.get("callback_received_mono_ns"))
        at = row.get("received_at") or row.get("callback_received_at")
        if table == "trade_polls" and isinstance(self.client, PublicClient):
            timing = self.client.response_timing()
            mono, at = timing.get("received_mono_ns"), timing.get("received_at")
        index = (
            bisect.bisect_right([b[0] for b in self.boundaries], int(mono)) - 1
            if mono is not None
            else bisect.bisect_right(
                [b[1] for b in self.boundaries], utc_seconds(at or row["collected_at"])
            )
            - 1
        )
        return self.boundaries[max(0, index)][2]

    def raw(self, source, content):
        try:
            with self.write_lock:
                timing = (
                    self.client.response_timing()
                    if isinstance(self.client, PublicClient)
                    else {}
                )
                run_id = self.receipt_run(
                    dict(self.base(), **self.http_context(timing))
                )
                previous = self.seen_http
                self.seen_http = self.raw_seen_by_run.setdefault(run_id, set())
                try:
                    super().raw(source, content)
                finally:
                    self.seen_http = previous
        except Exception as exc:
            self.callback_error = self.callback_error or exc

    def http_evidence(self, timing):
        try:
            super().http_evidence(timing)
        except Exception as exc:
            self.callback_error = self.callback_error or exc

    def book(self, book, source, at=None, meta=None):
        row = dict(self.base(at), **(meta or {}))
        owner = self.receipt_owners.get(self.receipt_run(row), self)
        return Pilot.book(owner, book, source, at, meta)

    def trades(self, condition):
        try:
            return super().trades(condition)
        finally:
            with self.write_lock:
                self.seen.difference_update(
                    self.unadmitted_fill_keys.pop(condition, set())
                )

    def start_socket(self):
        factory = getattr(
            self.socket_factory, "continuous_original", self.socket_factory
        )

        def fenced_factory(tokens):
            socket = factory(tokens)
            socket.receipt_lock = threading.RLock()

            def synchronize(method):
                def call(*args, **kwargs):
                    with socket.receipt_lock:
                        return method(*args, **kwargs)

                return call

            for name in ("message", "close", "error", "open", "subscribe", "emit"):
                setattr(socket, name, synchronize(getattr(socket, name)))
            return socket

        fenced_factory.continuous_original = factory
        self.socket_factory = fenced_factory
        return super().start_socket()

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
        self.store.owner = lambda runner=self.runner: getattr(
            runner.local, "settings_run", runner.run_id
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
        self.cold_pass_duration = 0
        self.paused_capture = False
        self.reconnect, self.heartbeat = clock() + 15, clock() + 10
        self.next_book = clock()
        self.next_trade = {
            condition: clock()
            for condition in self.runner.markets
            if self.config.get("trade_polling_enabled", True)
        }
        self.ending = False
        self.exit_requested = False
        self.boundary_stop = False
        self.applied_future = None
        self.cleanup_error = None
        self.active_context = dict(
            root=self.root,
            config=self.config,
            store=self.store,
            runner=self.runner,
            roster=self.roster,
            roster_hash=self.roster_hash,
            template=self.template,
        )
        self.contexts = {self.current["run_id"]: self.active_context}
        self.runner.destinations[self.current["run_id"]] = self.store
        self.runner.receipt_owners[self.current["run_id"]] = self.runner
        self.prepared_start = None
        self.stop_runner = None
        self.closing_stores = []
        self.created_stores = []
        self.staged_start = None

    def new_run(self, previous, context=None, run_id=None):
        config = context["config"] if context else self.config
        roster = context["roster"] if context else self.roster
        return dict(
            **(context["template"] if context else self.template),
            run_id=run_id or uid(),
            pilot_id=config["pilot_id"],
            logger_version=VERSION,
            started_at=stamp(self.wall()),
            finished_at=None,
            roster_sha256=context["roster_hash"] if context else self.roster_hash,
            upstream_hash=roster["sha256"],
            raw_snapshot_sha256=roster["raw_snapshot_sha256"],
            markets_subscribed=len(roster["selected"]),
            tokens_subscribed=len(outcome_tokens(roster["selected"])),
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

    def admit(self, manifest, context=None):
        context = context or self.active_context
        self.contexts[manifest["run_id"]] = context
        self.runner.destinations[manifest["run_id"]] = context["store"]
        self.runner.receipt_owners[manifest["run_id"]] = context["runner"]
        manifest.update(budget_used_minutes=self.used, budget_source=self.budget_source)
        if not allowed(
            self.used,
            self.config["budget_reserve_minutes"],
            self.config["budget_ceiling_minutes"],
        ):
            raise StopPilot("projected_Actions_use_exceeds_1800_minutes")
        manifest["budget_reserved_minutes"] = self.config["budget_reserve_minutes"]
        self.used += self.config["budget_reserve_minutes"]
        context["store"].write(
            "runs", [self.row(manifest)], manifest["run_id"], control=True
        )

    def mark_capture(self, manifest, boundary, mono, ns):
        manifest["capture_started_at"] = boundary
        manifest["capture_started_mono_ns"] = ns
        manifest["_capture_mono"] = mono
        seconds = max(0, self.capture_deadline(manifest) - mono)
        self.runner.capture_cutoffs[manifest["run_id"]] = (
            ns + round(seconds * 10**9),
            utc_seconds(boundary) + seconds,
        )

    def end_capture(self, manifest, boundary, mono, ns=None):
        if manifest.get("capture_started_at") is not None:
            limit = self.capture_deadline(manifest)
            if mono > limit:
                manifest.update(
                    capture_finished_basis="scheduled_admission_deadline",
                    capture_end_observed_at=boundary,
                    capture_end_observed_mono_ns=self.mono_ns() if ns is None else ns,
                )
                ns, at = self.runner.capture_cutoffs[manifest["run_id"]]
                boundary, mono = stamp(at), limit
            manifest["capture_finished_at"] = boundary
            manifest["capture_finished_mono_ns"] = self.mono_ns() if ns is None else ns
            manifest["capture_duration_seconds"] = mono - manifest["_capture_mono"]
            overrun = max(0, manifest["capture_duration_seconds"] - self.span)
            manifest["capture_span_overrun_seconds"] = overrun
            manifest["capture_span_overrun_reason"] = (
                "boundary_preparation_not_ready" if overrun else None
            )
            self.runner.capture_cutoffs[manifest["run_id"]] = (
                manifest["capture_finished_mono_ns"],
                utc_seconds(boundary),
            )

    def seal(self, manifest):
        context = self.contexts[manifest["run_id"]]
        runner, store = context["runner"], context["store"]
        if runner.roster_status.loaded and store.error is None:
            try:
                store.write(
                    "roster_status_state",
                    [
                        dict(
                            runner.base(),
                            run_id=manifest["run_id"],
                            state=runner.roster_status.checkpoint(manifest["run_id"]),
                        )
                    ],
                    manifest["run_id"],
                )
            except StopPilot as exc:
                runner.stop_acquisition(exc)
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
        manifest["post_capture_rows_not_emitted"] = dict(
            runner.post_capture_by_run[manifest["run_id"]]
        )
        manifest.update(
            finished_at=stamp(self.wall()),
            actual_duration_seconds=self.wall() - utc_seconds(manifest["started_at"]),
            errors=runner.error_counts[manifest["run_id"]],
            excluded_markets=copy.deepcopy(store.state["excluded"]),
        )
        manifest["clock_diagnostics"]["http_dates"] = self.dates.summary()
        store.finish(manifest, self.row(manifest), runner.tokens)
        self.results.append(manifest)

    def capture_pressure(self):
        return (
            self.store.usage[self.current["run_id"]]
            >= self.config.get("job_capture_storage_bytes", 16000000) * 0.8
        )

    def start_boundary(self):
        self.preparing = (
            None
            if self.window <= self.current["_capture_mono"] + self.span
            and not self.capture_pressure()
            else self.new_run(self.current["run_id"])
        )
        self.phase, self.pair_started = "end", self.clock()
        self.prepared_start = None
        if self.preparing is not None:
            self.contexts[self.preparing["run_id"]] = self.active_context
        self.pass_future = self.settings_pool.submit(self.runner.fetch_pass)

    def start_successor_pass(self):
        if self.preparing is None:
            self.preparing = self.new_run(self.current["run_id"])
            self.contexts[self.preparing["run_id"]] = self.active_context
        self.phase = "start"
        self.pass_future = self.settings_pool.submit(self.prepare_start)

    def prepare_start(self, recording=None):
        context, refusal = self.active_context, None
        control = self.root / "ROTATE_TO.json"
        store = None
        if control.exists() and not (self.root / "EXIT_AT_BOUNDARY").exists():
            try:
                request = json.loads(control.read_text())
                if set(request) != {"data_dir", "config"}:
                    raise ValueError("rotation requires data_dir and config")
                root, config_path = (
                    Path(request[key]) for key in ("data_dir", "config")
                )
                root = (root if root.is_absolute() else self.root / root).resolve(
                    strict=True
                )
                config_path = (
                    config_path
                    if config_path.is_absolute()
                    else self.root / config_path
                )
                config = load_config(config_path)
                if {k: v for k, v in config.items() if k != "pilot_id"} != {
                    k: v for k, v in self.config.items() if k != "pilot_id"
                }:
                    raise ValueError("rotation config differs beyond pilot_id")
                current = self.root.resolve()
                if (
                    root == current
                    or root in current.parents
                    or current in root.parents
                ):
                    raise ValueError("rotation directories must be disjoint")
                if config["pilot_id"] == self.config["pilot_id"]:
                    raise ValueError("rotation requires a new pilot_id")
                if (root / "STOP.json").exists():
                    raise ValueError("rotation destination has STOP.json")
                roster, roster_hash = frozen_roster(root, config["pilot_id"])
                store = ContinuousStore(
                    root,
                    config["pilot_id"],
                    config["raw_cap_bytes"],
                    config.get("job_total_storage_bytes"),
                )
                self.created_stores.append(store)
                runner = ContinuousPilot(
                    store,
                    roster,
                    config,
                    self.preparing["run_id"],
                    self.runner.transport,
                    self.clock,
                    self.wall,
                    self.sleep,
                    self.runner.socket_factory,
                    self.mono_ns,
                )
                runner.destinations = self.runner.destinations
                runner.raw_seen_by_run = self.runner.raw_seen_by_run
                runner.receipt_owners = self.runner.receipt_owners
                runner.boundaries = self.runner.boundaries
                runner.write_lock = self.runner.write_lock
                store.owner = lambda: getattr(
                    runner.local, "settings_run", runner.run_id
                )
                store.state["last_quotes"] = {}
                runner.roster_status.load()
                context = dict(
                    root=root,
                    config=config,
                    store=store,
                    runner=runner,
                    roster=roster,
                    roster_hash=roster_hash,
                    template=dict(
                        **provenance(dict(config, requested_minutes=self.minutes)),
                        **trigger_provenance(),
                    ),
                    control=control,
                    budget=budget_usage(
                        previous_rows(root, "runs"), stamp(self.wall())
                    ),
                )
            except (OSError, ValueError, KeyError, TypeError) as exc:
                if store is not None:
                    store.close()
                refusal = f"{type(exc).__name__}:{exc}"
        target = context["runner"]
        if (
            recording is None
            or list(target.markets) != list(recording.runner.markets)
            or [
                (token, market["condition_id"])
                for token, market in target.tokens.items()
            ]
            != [
                (token, market["condition_id"])
                for token, market in recording.runner.tokens.items()
            ]
        ):
            recording = target.fetch_pass()
        return context, recording, refusal

    def start_result(self):
        if self.prepared_start is None:
            context, recording, refusal = self.pass_future.result()
            self.prepared_start = context, recording
            if refusal is not None:
                self.runner.gap("rotation_refused", refusal)
                (self.root / "ROTATE_TO.json").unlink(missing_ok=True)
            started = self.preparing["started_at"]
            self.preparing.update(
                self.new_run(self.current["run_id"], context, self.preparing["run_id"])
            )
            self.preparing["started_at"] = started
            if context is not self.active_context:
                self.preparing["settings_evidence_data_dir"] = str(self.root.resolve())
                used, source = context["budget"]
                self.used = max(self.used, used)
                self.budget_source = "rotation_max_session_reserved_and_" + source
            self.contexts[self.preparing["run_id"]] = context
            self.runner.destinations[self.preparing["run_id"]] = context["store"]
            self.runner.receipt_owners[self.preparing["run_id"]] = context["runner"]
        return self.prepared_start

    def cancel_start(self):
        if self.staged_start is not None:
            context, presence = self.staged_start
            if context["store"].end_stage(False):
                context["runner"].roster_status.__dict__.update(presence)
            self.staged_start = None

    def commit_start(self):
        context, _ = self.staged_start
        try:
            self.admit(self.preparing, context)
        except StopPilot:
            self.boundary_stop, self.stop_runner = True, context["runner"]
            context["store"].end_stage(True)
            self.staged_start = None
            raise
        context["store"].end_stage(True)
        self.staged_start = None

    def check_boundary_deadline(self):
        now, limit = self.clock(), self.capture_deadline()
        if not self.paused_capture and limit < self.window and now >= limit:
            self.pause_capture()
        if now >= self.window:
            raise Deadline

    def capture_deadline(self, manifest=None):
        manifest = self.current if manifest is None else manifest
        return min(
            self.window, manifest["_capture_mono"] + min(self.span + 300, 30 * 60)
        )

    def boundary_lead(self):
        measured = self.last_pair_duration
        return (
            max(60, measured + max(30, measured * 0.5))
            if measured
            else max(60, 3 * self.cold_pass_duration + 30)
        )

    def pause_capture(self):
        self.current.update(
            capture_finished_basis="scheduled_admission_deadline",
            capture_end_observed_at=stamp(self.wall()),
            capture_end_observed_mono_ns=self.mono_ns(),
        )
        ns, at = self.runner.capture_cutoffs[self.current["run_id"]]
        at, mono = stamp(at), self.capture_deadline()
        self.end_capture(self.current, at, mono, ns)
        self.paused_capture = True
        self.pause_mono = mono
        self.current["boundary_gap_reason"] = "boundary_preparation_exceeded_grace"
        self.runner.gap(
            "planned_job_boundary",
            "boundary_grace_exhausted; capture_paused_until_START",
            start=at,
        )

    def apply_pass(self):
        context, recording = (
            self.start_result()
            if self.phase == "start"
            else (self.active_context, self.pass_future.result())
        )
        target = context["runner"]
        manifest = self.current if self.phase == "end" else self.preparing
        if self.phase == "start":
            self.check_boundary_deadline()
            presence = {
                key: copy.deepcopy(value)
                for key, value in target.roster_status.__dict__.items()
                if key not in ("emit", "tokens", "root")
            }
            context["store"].begin_stage(manifest["run_id"])
            self.staged_start = context, presence
        with target.applying(recording, manifest["run_id"]):
            try:
                if context is not self.active_context:
                    target.check_market_changes()
                    if context["store"].state["raw_bytes"] >= context["store"].cap:
                        raise StopPilot("raw_size_cap_2GB")
                target.safe(
                    lambda: target.refresh(self.phase), "metadata_" + self.phase
                )
            except StopPilot:
                self.boundary_stop, self.stop_runner = True, target
                if self.staged_start is not None:
                    self.commit_start()
                elif self.preparing is not None:
                    self.preparing["status"] = "stopped"
                    self.admit(self.preparing, context)
                raise
            finally:
                self.applied_future = self.pass_future

    def activate_rotation(self, context, boundary):
        old, new = self.runner, context["runner"]
        old_store = self.store
        new.store.flush()
        old_store.disk.discard_started_at.update(new.store.disk.discard_started_at)
        new.store.disk.discard_started_at = old_store.disk.discard_started_at
        old_store.state["last_job_end"] = boundary
        old_store.save()
        new.error_counts.update(old.error_counts)
        new._errors += old._errors
        new.lifecycle_by_run.update(old.lifecycle_by_run)
        old.seen.update(new.seen)
        new.seen = old.seen
        for name in (
            "socket",
            "evidence",
            "ws_resync_tokens",
            "ws_notices",
            "ws_sample_at",
            "ws_sample_skips",
            "ws_sample_frames_skipped",
            "ws_sample_gap_at",
            "event_context",
            "sampling_context",
            "loss_generation",
            "capture_cutoffs",
            "post_capture_by_run",
            "unadmitted_fill_keys",
        ):
            setattr(new, name, getattr(old, name))
        new.evidence.runner = new
        new.evidence.lifecycle = new.lifecycle_by_run.get(self.preparing["run_id"], {})
        self.runner, self.store = new, context["store"]
        self.root, self.config = context["root"], context["config"]
        self.roster, self.roster_hash = context["roster"], context["roster_hash"]
        self.template, self.active_context = context["template"], context
        if isinstance(new.transport, PublicClient):
            new.transport.raw, new.transport.evidence, new.transport.gap = (
                new.raw,
                new.http_evidence,
                new.gap,
            )
        self.current["rotated_to"] = dict(
            data_dir=str(self.root),
            pilot_id=self.config["pilot_id"],
            run_id=self.preparing["run_id"],
        )
        previous = self.contexts[self.current["run_id"]]
        self.preparing["rotated_from"] = dict(
            data_dir=str(previous["root"].resolve()),
            pilot_id=previous["config"]["pilot_id"],
            run_id=self.current["run_id"],
        )

    def boundary(self):
        if self.phase == "terminal_wait":
            if self.capture_pressure():
                self.start_successor_pass()
            return
        if not self.pass_future.done():
            return
        # Let already-running trade polls finish; no poll is split or relabelled.
        if self.phase == "start" and (self.pending or self.book_future is not None):
            return
        if self.phase == "start" and self.prepared_start is None:
            context, recording, refusal = self.pass_future.result()
            if (
                context is self.active_context
                and refusal is None
                and (self.root / "ROTATE_TO.json").exists()
                and not (self.root / "EXIT_AT_BOUNDARY").exists()
            ):
                self.runner.gap(
                    "rotation_reprepare",
                    "late_ROTATE_TO; prepare_destination; reuse_START_if_roster_matches",
                )
                self.pass_future = self.settings_pool.submit(
                    self.prepare_start, recording
                )
                return
        self.apply_pass()
        if self.phase == "end":
            if self.preparing is None and not self.capture_pressure():
                self.phase, self.pass_future = "terminal_wait", None
                return
            self.start_successor_pass()
            return
        self.runner.events(full=True)
        self.check_boundary_deadline()
        self.last_pair_duration = self.clock() - self.pair_started
        with self.runner.socket.receipt_lock, self.runner.write_lock:
            self.check_boundary_deadline()
            boundary_wall, boundary_ns, mono = self.wall(), self.mono_ns(), self.clock()
            boundary = stamp(boundary_wall)
            self.exit_requested = (self.root / "EXIT_AT_BOUNDARY").exists()
            self.commit_start()
            if not self.exit_requested:
                self.runner.boundaries.append(
                    (boundary_ns, boundary_wall, self.preparing["run_id"])
                )
        self.current["boundary_pair_duration_seconds"] = self.last_pair_duration
        if not self.paused_capture:
            self.end_capture(self.current, boundary, mono, boundary_ns)
        self.current["status"] = "completed"
        if self.exit_requested:
            self.preparing.update(status="completed", exit_at_boundary=True)
            self.current["exit_at_boundary"] = True
            self.ending = True
            return
        self.store.flush()
        previous = self.current
        context = self.contexts[self.preparing["run_id"]]
        if context is not self.active_context:
            self.activate_rotation(context, boundary)
        self.current = self.preparing
        with self.runner.write_lock:
            self.runner.run_id = self.current["run_id"]
            self.runner.seen_http.clear()
        self.mark_capture(self.current, boundary, mono, boundary_ns)
        if self.paused_capture:
            gap_seconds = mono - self.pause_mono
            previous["boundary_gap_after_seconds"] = gap_seconds
            self.current["boundary_gap_before_seconds"] = gap_seconds
            for manifest in (previous, self.current):
                manifest["boundary_gap_reason"] = "boundary_preparation_exceeded_grace"
            self.runner.gap(
                "planned_job_boundary",
                "boundary_grace_exhausted; capture_resumed",
                start=previous["capture_finished_at"],
                end=boundary,
            )
            self.runner.ws_resync_tokens.update(self.runner.active_tokens())
            self.runner.needs_resync = True
            self.next_book = mono
            self.paused_capture = False
        if self.config.get("trade_polling_enabled", True):
            incumbent = self.contexts[previous["run_id"]]["runner"]
            watermarks = (
                incumbent.trade_watermark_state(),
                self.runner.trade_watermark_state(),
            )
            for condition in self.runner.markets:
                successful = [
                    (history[condition], reasons[condition])
                    for history, reasons in watermarks
                    if condition in history
                ]
                if successful:
                    bound, reason = min(
                        successful, key=lambda item: utc_seconds(item[0])
                    )
                else:
                    restored = (
                        self.runner.previous_capture_ends.get(condition)
                        if "rotated_from" in self.current
                        else None
                    )
                    bound = restored or previous["capture_finished_at"]
                    reason = "previous_capture_end"
                self.runner.previous_capture_ends[condition] = bound
                self.runner.previous_capture_end_reasons[condition] = reason
            self.runner.last_poll.clear()
            self.runner.last_poll_started.clear()
            self.runner.poll_window_unknown.clear()
            self.runner.poll_window_reason.clear()
        elif "rotated_from" in self.current:
            incumbent = self.contexts[previous["run_id"]]["runner"]
            for condition, end in incumbent.previous_capture_ends.items():
                self.runner.previous_capture_ends.setdefault(condition, end)
                self.runner.previous_capture_end_reasons.setdefault(
                    condition,
                    incumbent.previous_capture_end_reasons.get(
                        condition, "previous_capture_end"
                    ),
                )
        seeds = [
            dict(
                **self.runner.base(boundary),
                condition_id=condition,
                watermark_end=end,
                watermark_reason=self.runner.previous_capture_end_reasons.get(
                    condition, "previous_capture_end"
                ),
            )
            for condition, end in self.runner.previous_capture_ends.items()
            if condition in self.runner.markets
        ]
        self.store.write(
            "trade_watermarks", seeds, self.current["run_id"], control=True
        )
        self.store.flush()
        self.runner.watermark_initial = {
            row["condition_id"]: row["watermark_end"] for row in seeds
        }
        self.runner.watermark_polls.clear()
        self.next_trade = {
            condition: mono
            for condition in self.runner.markets
            if self.config.get("trade_polling_enabled", True)
        }
        wait = [self.book_future] if self.book_future else []
        self.retiring.append((previous, wait))
        self.preparing, self.phase, self.pass_future = None, None, None
        if "rotated_from" in self.current:
            self.runner.gap(
                "data_dir_rotation",
                "boundary_with_recorded_gap; ROTATE_TO.json_consumed"
                if previous.get("boundary_gap_after_seconds")
                else "gap_free_boundary; ROTATE_TO.json_consumed",
                start=boundary,
                end=boundary,
            )
            context["control"].unlink(missing_ok=True)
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
            self.reconnect = self.clock() + 15
            self.socket_tokens = set(self.runner.active_tokens())
            self.runner.needs_resync = True
            self.next_book = mono

    def service(self):
        for context in list(self.contexts.values()):
            context["store"].check()
            if context["runner"].callback_error is not None:
                raise context["runner"].callback_error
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
                batch = []
                with self.runner.socket.receipt_lock:
                    while rows := self.runner.socket.drain():
                        batch.extend(rows)
                self.runner.process_events(batch)
                self.runner.sampling_gap()
                self.seal(manifest)
                self.runner.raw_seen_by_run.pop(manifest["run_id"], None)
                self.retiring.remove((manifest, futures))
                retired = self.contexts[manifest["run_id"]]["store"]
                if retired is not self.store:
                    self.closing_stores.append(self.pool.submit(retired.close))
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
        if self.paused_capture:
            return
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
        if self.config.get("trade_polling_enabled", True) and not waiting_to_cut:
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
            self.cold_pass_duration = self.clock() - started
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
                condition: self.clock()
                for condition in self.runner.markets
                if self.config.get("trade_polling_enabled", True)
            }
            self.reconnect, self.heartbeat = self.clock() + 15, self.clock() + 10
            while not self.ending:
                self.check_boundary_deadline()
                self.service()
                self.check_boundary_deadline()
                capture_cap = self.config.get("job_capture_storage_bytes", 16000000)
                usage = self.store.capture_usage(self.current["run_id"], capture_cap)
                if usage >= capture_cap:
                    raise JobStorageLimit(
                        f"capture_output_target_bytes={capture_cap}; boundary_not_ready"
                    )
                if self.phase:
                    self.boundary()
                elif (
                    usage >= capture_cap * 0.8
                    or self.clock()
                    >= min(self.window, self.current["_capture_mono"] + self.span)
                    - self.boundary_lead()
                ):
                    self.start_boundary()
                if not self.ending:
                    self.schedule()
                    self.sleep(
                        min(
                            0.05,
                            max(0, self.window - self.clock()),
                            max(
                                0,
                                (
                                    self.window
                                    if self.paused_capture
                                    else self.capture_deadline()
                                )
                                - self.clock(),
                            ),
                        )
                    )
        except StopPilot as exc:
            failure = exc
            owner = self.stop_runner or self.runner
            owner.stop_acquisition(exc)
            reason = owner.global_stop_reason or str(exc)
            status = "stopped" if owner.global_stop_reason else "storage_limited"
            if (
                self.preparing is not None
                and self.boundary_stop
                and not isinstance(exc, JobStorageLimit)
            ):
                if not self.current.get("capture_finished_at"):
                    self.end_capture(self.current, stamp(self.wall()), self.clock())
                self.current["status"] = "completed"
                self.preparing.update(status=status, stop_reason=reason)
            else:
                self.current.update(status=status, stop_reason=reason)
            owner.local.settings_run = (
                self.preparing["run_id"]
                if self.boundary_stop and self.preparing is not None
                else self.current["run_id"]
            )
            try:
                owner.gap(
                    "planned_storage_budget"
                    if isinstance(exc, JobStorageLimit)
                    else "stop",
                    str(exc),
                )
            finally:
                del owner.local.settings_run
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
        self.cancel_start()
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
            and self.phase == "end"
        ):
            try:
                self.apply_pass()
            except Deadline:
                pass
            except StopPilot as exc:
                owner = self.stop_runner or self.runner
                owner.stop_acquisition(exc)
                if not isinstance(exc, JobStorageLimit):
                    if (
                        self.preparing is not None
                        and self.current["status"] != "failed"
                    ):
                        self.current["status"] = "completed"
                    target = (
                        self.preparing if self.preparing is not None else self.current
                    )
                    target.update(
                        status="stopped",
                        stop_reason=owner.global_stop_reason or str(exc),
                    )
            except Exception as exc:
                self.current.update(status="failed", error_type=type(exc).__name__)
                self.cleanup_error = exc
        if isinstance(self.runner.transport, PublicClient):
            error = self.runner.transport.stop_error
            if error is not None and not isinstance(error, JobStorageLimit):
                (self.stop_runner or self.runner).stop_acquisition(error)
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
            except Exception as exc:
                self.current.update(status="failed", error_type=type(exc).__name__)
                self.cleanup_error = self.cleanup_error or exc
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
        if self.preparing is not None and (
            self.preparing["budget_reserved_minutes"]
            or self.preparing["status"] == "stopped"
        ):
            if self.preparing["status"] == "started":
                self.preparing["status"] = self.current["status"]
            self.seal(self.preparing)
        self.seal(self.current)
        stores = {
            id(context["store"]): context["store"] for context in self.contexts.values()
        }
        stores.update({id(store): store for store in self.created_stores})
        for store in stores.values():
            store.close()
        for store in stores.values():
            if store.error is not None and not isinstance(store.error, StopPilot):
                raise store.error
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
