"""Single-writer, bounded storage for continuous logical runs."""

import copy
import gzip
import io
import csv
import json
import queue
import threading
import time
from collections import Counter, defaultdict

from .pilot_io import JobStorageLimit, Store, StopPilot


class RunStore(Store):
    def __init__(self, root, pilot_id, cap, job_cap):
        super().__init__(root, pilot_id, cap, flush_seconds=120)
        self.run_cap = job_cap
        self.run_bytes = Counter()
        self.run_counts = defaultdict(Counter)
        self.run_covered = defaultdict(set)
        self.run_discarded = defaultdict(Counter)
        self.failed_run = None
        self.run_cap_errors = {}
        self.run_order = {}

    def write(self, table, rows, run_id, control=False):
        self.run_order.setdefault(run_id, len(self.run_order))
        if not control and run_id in self.run_cap_errors:
            self.note_discard(rows, run_id)
            self.discarded_counts[table] += len(rows)
            self.run_discarded[run_id][table] += len(rows)
            raise JobStorageLimit(str(self.run_cap_errors[run_id]))
        if self.cap_exceeded and not control:
            self.run_discarded[run_id][table] += len(rows)
        return super().write(table, rows, run_id, control)

    def flush(self, control_only=False):
        with self.lock:
            failure = None
            keys = sorted(
                self.pending,
                key=lambda key: (
                    self.run_order[key[2]],
                    key[0] not in ("raw_ws", "raw_http"),
                ),
            )
            for key in keys:
                if key not in self.pending:
                    continue
                table, day, run_id, fields, control = key
                if control_only and not control:
                    continue
                try:
                    self._write_part(
                        table, day, run_id, fields, self.pending[key], control
                    )
                except StopPilot as exc:
                    if isinstance(exc, JobStorageLimit):
                        self.run_cap_errors[run_id] = exc
                    else:
                        self.cap_exceeded, self.cap_error = True, exc
                    failure = failure or exc
                    for discarded in list(self.pending):
                        if not discarded[-1] and (
                            not isinstance(exc, JobStorageLimit)
                            or discarded[2] == run_id
                        ):
                            self.note_discard(self.pending[discarded], discarded[2])
                            count = len(self.pending.pop(discarded))
                            self.discarded_counts[discarded[0]] += count
                            self.run_discarded[discarded[2]][discarded[0]] += count
                            self.pending_bytes -= self.pending_sizes.pop(discarded)
                    continue
                del self.pending[key]
                self.pending_bytes -= self.pending_sizes.pop(key)
            if not control_only:
                self.last_flush = time.monotonic()
            if failure is not None:
                raise failure

    def _write_part(self, table, day, run_id, fields, part, control):
        if not control and self.run_cap is not None:
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=fields)
            writer.writeheader()
            writer.writerows(part)
            size = len(
                gzip.compress(buffer.getvalue().encode(), compresslevel=6, mtime=0)
            )
            size = ((size + 4095) // 4096) * 4096
            if self.run_bytes[run_id] + size > self.run_cap - 65536:
                self.failed_run = run_id
                raise JobStorageLimit(f"job_size_cap_bytes={self.run_cap}")
        before = self.state["raw_bytes"]
        try:
            super()._write_part(table, day, run_id, fields, part, control)
        except StopPilot:
            self.failed_run = run_id
            raise
        self.run_bytes[run_id] += self.state["raw_bytes"] - before
        self.run_counts[run_id][table] += len(part)
        if table == "quotes":
            self.run_covered[run_id].update(row["token_id"] for row in part)

    def discard_pending(self):
        for key in list(self.pending):
            if not key[-1]:
                self.note_discard(self.pending[key], key[2])
                count = len(self.pending.pop(key))
                self.discarded_counts[key[0]] += count
                self.run_discarded[key[2]][key[0]] += count
                self.pending_bytes -= self.pending_sizes.pop(key)


class ContinuousStore:
    """The collector owns metadata; the writer owns files and byte reservations."""

    queue_limit = 8 * 1024 * 1024

    def __init__(self, root, pilot_id, cap, job_cap):
        self.disk = RunStore(root, pilot_id, cap, job_cap)
        self.root, self.cap = self.disk.root, self.disk.cap
        self.state = copy.deepcopy(self.disk.state)
        self.counts, self.discarded_counts = (
            self.disk.counts,
            self.disk.discarded_counts,
        )
        self.covered_tokens = self.disk.covered_tokens
        self.initial_bytes = self.disk.initial_bytes
        self.queue = queue.Queue()
        self.lock = threading.RLock()
        self.queued_bytes = 0
        self.error = None
        self.closed_runs = set()
        self.run_queued = Counter()
        self.usage = Counter()
        self.flush_scheduled = False
        self.latest_state = None
        self.state_scheduled = False
        self.owner = lambda: None
        self.rejected = defaultdict(Counter)
        self.close_lock = threading.Lock()
        self.closed = False
        self.local = threading.local()
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    @property
    def cap_exceeded(self):
        return self.disk.cap_exceeded or isinstance(self.error, StopPilot)

    @property
    def pending_bytes(self):
        return self.queued_bytes + self.disk.pending_bytes

    def check(self):
        if self.error is not None:
            raise self.error

    def record_error(self, error):
        if (
            self.error is None
            or not isinstance(error, StopPilot)
            or (
                isinstance(self.error, JobStorageLimit)
                and not isinstance(error, JobStorageLimit)
            )
        ):
            self.error = error

    def submit(self, operation, size=0):
        with self.lock:
            if size and self.queued_bytes + size > self.queue_limit:
                self.error = self.error or JobStorageLimit(
                    "continuous_writer_buffer_limit"
                )
                raise self.error
            if self.queue.qsize() >= 2048:
                self.error = self.error or JobStorageLimit(
                    "continuous_writer_operation_limit"
                )
                if size:
                    raise self.error
            self.queued_bytes += size
            self.queue.put((operation, size))

    def _work(self):
        while True:
            operation, size = self.queue.get()
            try:
                if operation is None:
                    return
                operation()
            except Exception as exc:
                self.record_error(exc)
            finally:
                self.state["raw_bytes"] = self.disk.state["raw_bytes"]
                usage = self.disk.run_bytes.copy()
                self.usage = usage
                with self.lock:
                    self.queued_bytes -= size
                self.queue.task_done()

    def capture_usage(self, run_id, limit):
        with self.lock:
            pending = self.run_queued[run_id] + sum(
                size
                for key, size in list(self.disk.pending_sizes.items())
                if key[2] == run_id
            )
            estimated = self.usage[run_id] + pending
            if (
                pending >= limit * 0.05
                and estimated >= limit * 0.8
                and not self.flush_scheduled
            ):
                self.flush_scheduled = True

                def persist():
                    try:
                        self.disk.flush()
                    finally:
                        self.flush_scheduled = False

                self.submit(persist)
        return self.usage[run_id]

    def write(self, table, rows, run_id, control=False):
        if not rows:
            return
        if (
            getattr(self.local, "stage", None) is not None
            and self.local.stage["run_id"] == run_id
        ):
            stage = self.local.stage
            size = sum(len(str(row)) for row in rows)
            if stage["bytes"] + size > self.queue_limit:
                raise JobStorageLimit("continuous_staged_settings_limit")
            stage["bytes"] += size
            stage["rows"].append((table, copy.deepcopy(rows), run_id, control))
            return
        with self.lock:
            if run_id in self.closed_runs:
                raise RuntimeError("receipt arrived after its immutable run manifest")
            if not control:
                self.check()
            rows = copy.deepcopy(rows)
            size = sum(len(str(row)) for row in rows)
            self.run_queued[run_id] += size

            def persist():
                try:
                    if (
                        not control
                        and self.error is not None
                        and not isinstance(self.error, StopPilot)
                    ):
                        self.disk.note_discard(rows, run_id)
                        self.rejected[run_id][table] += len(rows)
                        return
                    self.disk.write(table, rows, run_id, control)
                finally:
                    with self.lock:
                        self.run_queued[run_id] -= size

            try:
                self.submit(persist, size=0 if control else size)
            except JobStorageLimit:
                self.disk.note_discard(rows, run_id)
                self.run_queued[run_id] -= size
                self.rejected[run_id][table] += len(rows)
                raise

    def save(self):
        if getattr(self.local, "stage", None) is not None:
            return
        snapshot = copy.deepcopy(
            {k: v for k, v in self.state.items() if k != "raw_bytes"}
        )
        with self.lock:
            self.latest_state = snapshot, self.owner()
            if self.state_scheduled:
                return
            self.state_scheduled = True

        def persist():
            with self.lock:
                (snapshot, run_id), self.latest_state = self.latest_state, None
                self.state_scheduled = False
            before = self.disk.state["raw_bytes"]
            self.disk.state.update(snapshot)
            self.disk.save()
            if run_id is not None:
                self.disk.run_bytes[run_id] += self.disk.state["raw_bytes"] - before

        self.submit(persist)

    def begin_stage(self, run_id):
        self.local.stage = dict(
            run_id=run_id, rows=[], bytes=0, state=copy.deepcopy(self.state)
        )

    def end_stage(self, commit):
        stage, self.local.stage = self.local.stage, None
        if stage is None:
            return False
        if commit:
            for args in stage["rows"]:
                self.write(*args)
            self.save()
        else:
            for key, value in stage["state"].items():
                if key == "raw_bytes":
                    continue
                if isinstance(value, dict) and isinstance(self.state.get(key), dict):
                    self.state[key].clear()
                    self.state[key].update(value)
                elif isinstance(value, list) and isinstance(self.state.get(key), list):
                    self.state[key][:] = value
                else:
                    self.state[key] = value
        return True

    def stop(self, reason):
        self.submit(lambda: self.disk.stop(reason))
        self.queue.join()

    def flush(self):
        self.submit(self.disk.flush)
        self.queue.join()
        self.check()

    def finish(self, manifest, final_row, tokens):
        run_id = manifest["run_id"]
        with self.lock:
            self.closed_runs.add(run_id)

        def persist():
            try:
                self.disk.flush()
            except Exception as exc:
                self.record_error(exc)
                if not isinstance(exc, StopPilot):
                    self.disk.discard_pending()
            if self.error is not None:
                marker = self.root / "STOP.json"
                if marker.exists() and self.disk.failed_run == run_id:
                    manifest.update(
                        status="stopped",
                        stop_reason=json.loads(marker.read_text())["reason"],
                    )
                elif (
                    isinstance(self.error, StopPilot) and self.disk.failed_run == run_id
                ):
                    manifest.update(
                        status="storage_limited", stop_reason=str(self.error)
                    )
                elif not isinstance(self.error, StopPilot):
                    manifest.update(
                        status="failed", error_type=type(self.error).__name__
                    )
            counts = self.disk.run_counts[run_id]
            covered = self.disk.run_covered[run_id]
            manifest.update(
                row_counts=dict(counts, runs=counts["runs"] + 1),
                discarded_row_counts=dict(
                    self.disk.run_discarded[run_id] + self.rejected[run_id]
                ),
                storage_discard_started_at=self.disk.first_discard_at,
                raw_bytes=self.disk.state["raw_bytes"],
                coverage_tokens_with_quotes=sorted(covered),
                coverage_tokens_without_quotes=sorted(set(tokens) - covered),
            )
            row = dict(
                final_row, **{k: v for k, v in manifest.items() if k in final_row}
            )
            for key in (
                "row_counts",
                "discarded_row_counts",
                "raw_bytes",
                "coverage_tokens_with_quotes",
                "coverage_tokens_without_quotes",
            ):
                row[key] = manifest[key]
            row["clock_diagnostics"] = json.dumps(
                manifest["clock_diagnostics"], sort_keys=True
            )
            self.disk.write("runs", [row], run_id, control=True)
            folder = self.root / "run_manifests"
            folder.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(manifest, sort_keys=True, indent=2)
            size = ((len(payload.encode()) + 4095) // 4096) * 4096
            self.disk.state["raw_bytes"] += size
            self.disk.run_bytes[run_id] += size
            self.disk.save()
            with (folder / f"{run_id}.json").open("x") as handle:
                handle.write(payload)

        self.submit(persist)

    def close(self):
        with self.close_lock:
            if self.closed:
                return
            self.submit(self.disk.flush)
            self.queue.join()
            self.submit(None)
            self.thread.join()
            self.closed = True
