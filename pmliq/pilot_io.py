"""Pilot controls: immutable gzip CSV parts, bounded transport and durable stop."""

import csv
import gzip
import io
import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests

from .collect import now

RAW_CAP = 2_000_000_000


class StopPilot(Exception):
    pass


class Deadline(Exception):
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
    def __init__(self, root, pilot_id, cap=RAW_CAP):
        self.root, self.pilot_id, self.cap = Path(root), pilot_id, cap
        self.path = self.root / "pilot_state" / f"{pilot_id}.json"
        if self.path.exists():
            self.state = json.loads(self.path.read_text())
        else:
            # gzip ISIZE is exact for our individual parts (<2GB); existing legacy
            # files count too. Reserve CSV bytes, not compressed bytes, for the cap.
            total = 0
            for path in self.root.rglob("*.gz"):
                with path.open("rb") as f:
                    f.seek(-4, 2)
                    total += int.from_bytes(f.read(4), "little")
            self.state = dict(
                raw_bytes=total,
                baseline={},
                excluded={},
                rule_changes=[],
                last_quotes={},
            )
        self.sequence = 0

    def save(self):
        atomic_json(self.path, self.state)

    def stop(self, reason):
        path = self.root / "STOP.json"
        if not path.exists():
            atomic_json(
                path, dict(pilot_id=self.pilot_id, stopped_at=now(), reason=reason)
            )

    def write(self, table, rows, run_id, control=False):
        if not rows:
            return
        partitions = {}
        for row in rows:
            partitions.setdefault(row["collected_at"][:10], []).append(row)
        for day, part in partitions.items():
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=list(part[0]))
            writer.writeheader()
            writer.writerows(part)
            raw = buffer.getvalue().encode()
            if not control and self.state["raw_bytes"] + len(raw) > self.cap:
                self.stop("raw_size_cap_2GB")
                raise StopPilot("raw_size_cap_2GB")
            # Reserve before writing: a crash may overcount, never undercount.
            self.state["raw_bytes"] += len(raw)
            self.save()
            self.sequence += 1
            folder = self.root / table / f"date={day}"
            folder.mkdir(parents=True, exist_ok=True)
            path = (
                folder / f"{run_id}-{self.sequence:08d}-{uuid.uuid4().hex[:8]}.csv.gz"
            )
            with path.open("xb") as f:
                f.write(gzip.compress(raw, mtime=0))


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
    ):
        self.deadline, self.end = deadline, utc_seconds(end)
        self.clock, self.wall, self.sleep, self.gap = clock, wall, sleep, gap
        self.raw = raw
        self.session = requests.Session()
        self.next_request = {}

    def remaining(self):
        return min(self.deadline - self.clock(), self.end - self.wall())

    def pause(self, delay):
        if self.remaining() <= delay:
            raise Deadline
        self.sleep(max(0, delay))

    def request(self, method, url, **kwargs):
        host = url.split("/")[2]
        if host not in {
            "gamma-api.polymarket.com",
            "clob.polymarket.com",
            "data-api.polymarket.com",
        }:
            raise StopPilot("unapproved_endpoint")
        notice_count = 0
        for attempt in range(3):
            self.pause(max(0, self.next_request.get(host, 0) - self.clock()))
            self.next_request[host] = self.clock() + (
                0.5 if host == "data-api.polymarket.com" else 0.2
            )
            try:
                r = self.session.request(
                    method,
                    url,
                    timeout=min(5, self.remaining()),
                    allow_redirects=False,
                    **kwargs,
                )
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
                if self.raw:
                    self.raw(url, r.content)
                return r.json()
            except requests.RequestException:
                if attempt == 2:
                    raise
                self.pause(2**attempt)
        raise StopPilot("repeated_notice")

    def get(self, url, **params):
        return self.request("GET", url, params=params)

    def books(self, tokens):
        return self.request(
            "POST",
            "https://clob.polymarket.com/books",
            json=[{"token_id": t} for t in tokens],
        )
