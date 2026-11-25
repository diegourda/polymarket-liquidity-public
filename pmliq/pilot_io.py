"""Pilot controls: immutable gzip CSV parts, bounded transport and durable stop."""

import csv
import hashlib
import gzip
import io
import json
import os
import time
import threading
import uuid
from collections import Counter
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

from .collect import now
from .pilot_clock import HTTPDates
from .pilot_evidence import CLOCK_ID, uid, utc

RAW_CAP = 2_000_000_000


class StopPilot(Exception):
    pass


class Deadline(Exception):
    pass


class JobStorageLimit(StopPilot):
    pass


def utc_seconds(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("UTC window requires explicit timezone")
    return dt.timestamp()


def active_window(wall, start, end):
    return utc_seconds(start) <= wall < utc_seconds(end)


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temporary.open("x") as f:
        json.dump(value, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)


class Store:
    def __init__(self, root, pilot_id, cap=RAW_CAP, flush_seconds=0, job_cap=None):
        self.root, self.pilot_id, self.cap = Path(root), pilot_id, cap
        self.path = self.root / "pilot_state" / f"{pilot_id}.json"
        if self.path.exists():
            self.state = json.loads(self.path.read_text())
        else:
            self.state = dict(
                raw_bytes=0,
                baseline={},
                excluded={},
                rule_changes=[],
                last_quotes={},
            )
        self.sequence = 0
        self.lock = threading.RLock()
        self.flush_seconds, self.last_flush = flush_seconds, time.monotonic()
        self.pending, self.pending_sizes, self.pending_bytes = {}, {}, 0
        self.counts, self.discarded_counts = Counter(), Counter()
        self.covered_tokens = set()
        self.cap_exceeded = False
        self.discard_started_at = {}
        self.cap_error = StopPilot("raw_size_cap_2GB")
        self.state["raw_bytes"] = sum(
            max(p.stat().st_size, p.stat().st_blocks * 512)
            for p in self.root.rglob("*")
            if p.is_file()
        )
        self.initial_bytes = self.state["raw_bytes"]
        self.job_cap = job_cap

    def save(self):
        with self.lock:
            old = (
                max(self.path.stat().st_size, self.path.stat().st_blocks * 512)
                if self.path.exists()
                else 0
            )
            atomic_json(self.path, self.state)
            new = max(self.path.stat().st_size, self.path.stat().st_blocks * 512)
            if new != old:
                self.state["raw_bytes"] += new - old
                atomic_json(self.path, self.state)

    def stop(self, reason):
        with self.lock:
            path = self.root / "STOP.json"
            if not path.exists():
                atomic_json(
                    path, dict(pilot_id=self.pilot_id, stopped_at=now(), reason=reason)
                )
                self.state["raw_bytes"] += max(
                    path.stat().st_size, path.stat().st_blocks * 512
                )
                self.save()

    def write(self, table, rows, run_id, control=False):
        with self.lock:
            self._buffer(table, rows, run_id, control)

    @property
    def first_discard_at(self):
        with self.lock:
            return min(
                list(self.discard_started_at.values()), key=utc_seconds, default=None
            )

    def note_discard(self, rows, run_id):
        with self.lock:
            times = [
                row["collected_at"] + "T00:00:00Z"
                if len(row["collected_at"]) == 10
                else row["collected_at"]
                for row in rows
            ]
            if run_id in self.discard_started_at:
                times.append(self.discard_started_at[run_id])
            if times:
                self.discard_started_at[run_id] = min(times, key=utc_seconds)

    def _buffer(self, table, rows, run_id, control):
        if not rows:
            return
        if self.cap_exceeded and not control:
            self.note_discard(rows, run_id)
            raise type(self.cap_error)(str(self.cap_error))
        partitions = {}
        for row in rows:
            partitions.setdefault(row["collected_at"][:10], []).append(row)
        for day, part in partitions.items():
            key = (table, day, run_id, tuple(part[0]), control)
            self.pending.setdefault(key, []).extend(part)
            size = sum(len(str(row)) for row in part)
            self.pending_sizes[key] = self.pending_sizes.get(key, 0) + size
            self.pending_bytes += size
        if control:
            self.flush(control_only=True)
        elif (
            not self.flush_seconds
            or self.pending_bytes >= 8 * 1024 * 1024
            or time.monotonic() - self.last_flush >= self.flush_seconds
        ):
            self.flush()

    def flush(self, control_only=False):
        with self.lock:
            for key in sorted(
                self.pending, key=lambda k: k[0] not in ("raw_ws", "raw_http")
            ):
                table, day, run_id, fields, control = key
                if control_only and not control:
                    continue
                part = self.pending[key]
                try:
                    self._write_part(table, day, run_id, fields, part, control)
                except StopPilot as exc:
                    self.cap_exceeded = True
                    self.cap_error = exc
                    for discarded in list(self.pending):
                        if not discarded[-1]:
                            self.note_discard(self.pending[discarded], discarded[2])
                            self.discarded_counts[discarded[0]] += len(
                                self.pending.pop(discarded)
                            )
                            self.pending_bytes -= self.pending_sizes.pop(discarded)
                    raise
                del self.pending[key]
                self.pending_bytes -= self.pending_sizes.pop(key)
            if not control_only:
                self.last_flush = time.monotonic()

    def _write_part(self, table, day, run_id, fields, part, control):
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows(part)
        raw = buffer.getvalue().encode()
        compressed = gzip.compress(raw, compresslevel=6, mtime=0)
        disk_bytes = ((len(compressed) + 4095) // 4096) * 4096
        if not control and self.state["raw_bytes"] + disk_bytes > self.cap:
            self.stop("raw_size_cap_2GB")
            raise StopPilot("raw_size_cap_2GB")
        if (
            not control
            and self.job_cap is not None
            and self.state["raw_bytes"] + disk_bytes - self.initial_bytes
            > self.job_cap - 65536
        ):
            raise JobStorageLimit(f"job_size_cap_bytes={self.job_cap}")
        # Reserve before writing: a crash may overcount, never undercount.
        self.state["raw_bytes"] += disk_bytes
        self.save()
        self.sequence += 1
        folder = self.root / table / f"date={day}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{run_id}-{self.sequence:08d}-{uuid.uuid4().hex[:8]}.csv.gz"
        with path.open("xb") as f:
            f.write(compressed)
        self.counts[table] += len(part)
        if table == "quotes":
            self.covered_tokens.update(row["token_id"] for row in part)


class PublicClient:
    def __init__(
        self,
        deadline,
        end,
        gap,
        clock=time.monotonic,
        wall=time.time,
        sleep=time.sleep,
        raw=None,
        http_dates=None,
        evidence=None,
        mono_ns=time.monotonic_ns,
    ):
        self.deadline, self.end = deadline, utc_seconds(end)
        self.clock, self.wall, self.sleep, self.gap = clock, wall, sleep, gap
        self.raw = raw
        self.evidence, self.mono_ns = evidence, mono_ns
        self.http_dates = http_dates if http_dates is not None else HTTPDates()
        self.session = requests.Session()
        self.next_request = {}
        self.rate_lock = threading.Lock()
        self.local = threading.local()
        self.stop_event = threading.Event()
        self.stop_lock = threading.Lock()
        self.stop_reason = None
        self.stop_error = None

    def stop(self, reason):
        error = reason if isinstance(reason, StopPilot) else StopPilot(reason)
        with self.stop_lock:
            if not self.stop_event.is_set() or (
                isinstance(self.stop_error, JobStorageLimit)
                and not isinstance(error, JobStorageLimit)
            ):
                self.stop_reason = str(error)
                self.stop_error = error
                self.stop_event.set()

    def check_stop(self):
        if self.stop_event.is_set():
            raise type(self.stop_error)(str(self.stop_error))

    def remaining(self):
        return min(self.deadline - self.clock(), self.end - self.wall())

    def pause(self, delay):
        self.check_stop()
        if self.remaining() <= delay:
            raise Deadline
        if self.sleep is time.sleep:
            self.stop_event.wait(max(0, delay))
        else:
            self.sleep(max(0, delay))
        self.check_stop()

    def request(self, method, url, **kwargs):
        try:
            return self._request(method, url, **kwargs)
        except StopPilot as exc:
            self.stop(exc)
            raise

    def _request(self, method, url, **kwargs):
        host = url.split("/")[2]
        if host not in {
            "gamma-api.polymarket.com",
            "clob.polymarket.com",
            "data-api.polymarket.com",
        }:
            raise StopPilot("unapproved_endpoint")
        self.check_stop()
        notice_count = 0
        operation_id = uid()
        for attempt in range(3):
            with self.rate_lock:
                self.pause(max(0, self.next_request.get(host, 0) - self.clock()))
                self.next_request[host] = self.clock() + 0.2
            request_id = uid()
            timing = None
            try:
                session = self.session
                if threading.current_thread() is not threading.main_thread():
                    if not hasattr(self.local, "session"):
                        self.local.session = requests.Session()
                    session = self.local.session
                self.check_stop()
                sent, mono = self.wall(), self.clock()
                timing = dict(
                    request_id=request_id,
                    operation_id=operation_id,
                    attempt=attempt + 1,
                    method=method,
                    endpoint=url,
                    sent_at=utc(sent),
                    sent_mono_ns=self.mono_ns(),
                    clock_id=CLOCK_ID,
                )
                try:
                    r = session.request(
                        method,
                        url,
                        timeout=min(5, self.remaining()),
                        allow_redirects=False,
                        **kwargs,
                    )
                except requests.RequestException as exc:
                    timing.update(
                        received_at=None,
                        received_mono_ns=None,
                        received_at_unknown=True,
                        received_mono_ns_unknown=True,
                        finished_at=utc(self.wall()),
                        finished_mono_ns=self.mono_ns(),
                        status_code=None,
                        status_code_unknown=True,
                        error_type=type(exc).__name__,
                        date_header_values=None,
                        date_state="no_response",
                        date_header_unknown=True,
                        body_sha256=None,
                        body_sha256_unknown=True,
                    )
                    self.record_timing(timing)
                    raise
                received, received_mono = self.wall(), self.mono_ns()
                elapsed = self.clock() - mono
                self.http_dates.observe(
                    url, getattr(r, "headers", {}), sent, received, elapsed
                )
                headers = getattr(r, "headers", {}) or {}
                raw_headers = getattr(getattr(r, "raw", None), "headers", None)
                dates = (
                    list(raw_headers.getlist("Date"))
                    if hasattr(raw_headers, "getlist")
                    else [headers.get("Date", headers.get("date"))]
                )
                dates = [d for d in dates if d is not None]
                date_state = "missing"
                if dates:
                    try:
                        if any(parsedate_to_datetime(d).tzinfo is None for d in dates):
                            raise ValueError("timezone_unknown")
                        date_state = "valid"
                    except (ValueError, TypeError, OverflowError):
                        date_state = "invalid"
                content = getattr(r, "content", None)
                timing.update(
                    received_at=utc(received),
                    received_mono_ns=received_mono,
                    received_at_unknown=False,
                    received_mono_ns_unknown=False,
                    finished_at=utc(received),
                    finished_mono_ns=received_mono,
                    status_code=r.status_code,
                    status_code_unknown=False,
                    error_type=None,
                    date_header_values=json.dumps(dates),
                    date_state=date_state,
                    date_header_unknown=not dates,
                    body_sha256=hashlib.sha256(content).hexdigest()
                    if content is not None
                    else None,
                    body_sha256_unknown=content is None,
                )
                self.record_timing(timing)
                if self.raw:
                    self.raw(url, r.content)
                if r.status_code in (401, 403):
                    raise StopPilot(f"endpoint_requires_auth_or_forbidden:{host}")
                if 300 <= r.status_code < 400:
                    raise StopPilot(f"endpoint_redirect_requires_review:{host}")
                terms = r.status_code >= 400 and (
                    "terms" in r.text.lower() or r.status_code == 451
                )
                if r.status_code == 429 or terms:
                    notice_count += 1
                    self.gap(
                        "rate_limit" if r.status_code == 429 else "terms_notice", host
                    )
                    if notice_count >= 2:
                        raise StopPilot(f"repeated_rate_limit_or_terms_notice:{host}")
                    try:
                        delay = max(2, float(r.headers.get("Retry-After", 2)))
                    except ValueError:
                        delay = 2
                    self.pause(delay)
                    continue
                r.raise_for_status()
                return r.json()
            except requests.RequestException as exc:
                if (
                    isinstance(exc, requests.HTTPError)
                    and exc.response is not None
                    and exc.response.status_code < 500
                ):
                    raise
                if attempt == 2:
                    raise
                self.pause(2**attempt)
        raise StopPilot("repeated_notice")

    def record_timing(self, timing):
        self.local.timing = timing
        if self.evidence:
            self.evidence(timing)

    def response_timing(self):
        return getattr(self.local, "timing", {})

    def get(self, url, **params):
        return self.request("GET", url, params=params)

    def books(self, tokens):
        return self.request(
            "POST",
            "https://clob.polymarket.com/books",
            json=[{"token_id": t} for t in tokens],
        )
