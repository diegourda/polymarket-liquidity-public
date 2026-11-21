"""Diagnostic clock observations only; never adjust acquisition timestamps."""

import math
import queue
import socket
import statistics
import struct
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

NTP_SERVERS = ("time.google.com", "pool.ntp.org")
NTP_EPOCH = 2_208_988_800
NTP_ERA = 2**32
CLOCK_STEP_TOLERANCE_SECONDS = 0.1


def utc(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def unknown_sample(server, started, error=None):
    return dict(
        server=server,
        server_address=None,
        server_address_unknown=True,
        request_hex=None,
        response_hex=None,
        query_started_at=utc(started),
        query_finished_at=None,
        local_send_at=None,
        local_receive_at=None,
        server_receive_at=None,
        server_transmit_at=None,
        offset_seconds=None,
        round_trip_delay_seconds=None,
        offset_unknown=True,
        round_trip_delay_unknown=True,
        stratum=None,
        stratum_unknown=True,
        error=error,
    )


def ntp_seconds(raw, reference):
    seconds, fraction = struct.unpack("!II", raw)
    value = seconds - NTP_EPOCH + fraction / NTP_ERA
    return value + round((reference - value) / NTP_ERA) * NTP_ERA


def query_ntp(server, timeout=2.0, wall=time.time, clock=time.monotonic, progress=None):
    result = unknown_sample(server, wall())
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.connect((server, 123))
            result.update(
                server_address=list(sock.getpeername()), server_address_unknown=False
            )
            if progress:
                progress(dict(result))
            sent = wall()
            mono = clock()
            result["local_send_at"] = utc(sent)
            request = bytearray(48)
            request[0] = 0x23
            request[40:48] = struct.pack(
                "!II", (int(sent) + NTP_EPOCH) % NTP_ERA, int(sent % 1 * NTP_ERA)
            )
            result["request_hex"] = request.hex()
            sock.send(request)
            if progress:
                progress(dict(result))
            response = sock.recv(512)
            received = wall()
            elapsed = clock() - mono
            result["local_receive_at"] = utc(received)
            result["response_hex"] = response.hex()
            if progress:
                progress(dict(result))
        if len(response) < 48:
            raise ValueError("short_NTP_response")
        result.update(stratum=response[1], stratum_unknown=False)
        if response[0] & 7 != 4 or (response[0] >> 3) & 7 not in (3, 4):
            raise ValueError("invalid_NTP_mode_or_version")
        if response[0] >> 6 == 3 or not 1 <= response[1] <= 15:
            raise ValueError("unsynchronized_or_kiss_of_death")
        if response[24:32] != request[40:48]:
            raise ValueError("NTP_originate_mismatch")
        if response[32:40] == bytes(8) or response[40:48] == bytes(8):
            raise ValueError("missing_NTP_server_timestamp")
        t2 = ntp_seconds(response[32:40], sent)
        t3 = ntp_seconds(response[40:48], sent)
        if abs(received - sent - elapsed) > CLOCK_STEP_TOLERANCE_SECONDS:
            raise ValueError("local_clock_step_during_query")
        delay = received - sent - (t3 - t2)
        if t3 < t2 or delay < 0:
            raise ValueError("invalid_NTP_time_order_or_delay")
        result.update(
            server_receive_at=utc(t2),
            server_transmit_at=utc(t3),
            offset_seconds=((t2 - sent) + (t3 - received)) / 2,
            round_trip_delay_seconds=delay,
            offset_unknown=False,
            round_trip_delay_unknown=False,
        )
    except (OSError, ValueError, OverflowError, struct.error) as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["query_finished_at"] = utc(wall())
    return result


def sample_clock(phase, wall=time.time, timeout=2.0, query=query_ntp):
    """Bound DNS as well as UDP waits; late daemon results cannot alter output."""
    started, results, partial, replies = wall(), {}, {}, queue.Queue()

    def worker(index, server):
        try:
            result = query(
                server,
                timeout=timeout,
                wall=wall,
                progress=lambda sample: replies.put((index, False, sample)),
            )
        except Exception as exc:
            result = unknown_sample(server, started, f"{type(exc).__name__}: {exc}")
        replies.put((index, True, result))

    deadline = time.monotonic() + timeout
    for index, server in enumerate(NTP_SERVERS):
        try:
            threading.Thread(target=worker, args=(index, server), daemon=True).start()
        except RuntimeError as exc:
            results[index] = unknown_sample(
                server, started, f"{type(exc).__name__}: {exc}"
            )
    while len(results) < len(NTP_SERVERS):
        try:
            index, complete, result = replies.get(
                timeout=max(0, deadline - time.monotonic())
            )
        except queue.Empty:
            break
        if complete:
            results[index] = result
        else:
            partial[index] = result
    samples = []
    for index, server in enumerate(NTP_SERVERS):
        result = results.get(index)
        if result is None:
            result = dict(
                partial.get(index) or unknown_sample(server, started),
                error="TimeoutError: bounded NTP query",
            )
        if result["query_finished_at"] is None:
            result["query_finished_at"] = utc(wall())
        samples.append(dict(result, phase=phase))
    return samples


class HTTPDates:
    def __init__(self):
        self.lock = threading.Lock()
        self.groups = {
            name: dict(
                count=0,
                missing_date_count=0,
                invalid_date_count=0,
                local_clock_step_count=0,
                offsets=[],
            )
            for name in ("gamma", "clob_books", "data_trades")
        }

    def observe(self, url, headers, sent, received, elapsed):
        parsed = urlsplit(url)
        group = (
            "gamma"
            if parsed.hostname == "gamma-api.polymarket.com"
            else "clob_books"
            if parsed.hostname == "clob.polymarket.com" and parsed.path == "/books"
            else "data_trades"
            if parsed.hostname == "data-api.polymarket.com"
            and parsed.path == "/v2/trades"
            else None
        )
        if group is None:
            return
        headers = headers or {}
        value = headers.get("Date", headers.get("date"))
        with self.lock:
            state = self.groups[group]
            state["count"] += 1
            if not value:
                state["missing_date_count"] += 1
                return
            try:
                date = parsedate_to_datetime(value)
                if date.tzinfo is None:
                    raise ValueError("HTTP Date timezone unknown")
                offset = date.timestamp() - (sent + received) / 2
                if not math.isfinite(offset):
                    raise ValueError("nonfinite HTTP Date offset")
            except (TypeError, ValueError, OverflowError):
                state["invalid_date_count"] += 1
                return
            if (
                received < sent
                or abs(received - sent - elapsed) > CLOCK_STEP_TOLERANCE_SECONDS
            ):
                state["local_clock_step_count"] += 1
                return
            state["offsets"].append(offset)

    def summary(self):
        with self.lock:
            return {
                name: dict(
                    **{key: value for key, value in state.items() if key != "offsets"},
                    valid_count=len(state["offsets"]),
                    offset_unknown=not state["offsets"],
                    offset_seconds=dict(
                        min=min(state["offsets"]) if state["offsets"] else None,
                        median=statistics.median(state["offsets"])
                        if state["offsets"]
                        else None,
                        max=max(state["offsets"]) if state["offsets"] else None,
                    ),
                )
                for name, state in self.groups.items()
            }
