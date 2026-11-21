import copy
import queue
import struct
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import format_datetime
from types import SimpleNamespace

import pytest

from pmliq.pilot_clock import (
    HTTPDates,
    NTP_EPOCH,
    NTP_ERA,
    NTP_SERVERS,
    ntp_seconds,
    query_ntp,
    sample_clock,
)
from pmliq.pilot_io import PublicClient

EPOCH = 1_795_298_000.0
TRADES = "https://data-api.polymarket.com/v2/trades"


def encode(value):
    return struct.pack(
        "!II", (int(value) + NTP_EPOCH) % NTP_ERA, int(value % 1 * NTP_ERA)
    )


def mock_ntp(monkeypatch, change=None, receive_error=None, clock_step=0):
    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def settimeout(self, value):
            assert value == 2

        def connect(self, target):
            assert target == ("fixture", 123)

        def getpeername(self):
            return ("192.0.2.1", 123)

        def send(self, packet):
            self.request = bytes(packet)

        def recv(self, limit):
            if receive_error:
                raise receive_error
            packet = bytearray(48)
            packet[0:2] = bytes([0x24, 2])
            packet[24:32] = self.request[40:48]
            packet[32:40], packet[40:48] = encode(EPOCH + 1.10), encode(EPOCH + 1.12)
            return bytes(change(packet) if change else packet)

    monkeypatch.setattr("pmliq.pilot_clock.socket.socket", lambda *args: Socket())
    wall = iter([EPOCH, EPOCH, EPOCH + 0.22 + clock_step, EPOCH + 0.22 + clock_step])
    mono = iter([0.0, 0.22])
    return query_ntp("fixture", wall=lambda: next(wall), clock=lambda: next(mono))


def test_ntp_four_timestamp_offset_and_delay(monkeypatch):
    result = mock_ntp(monkeypatch)
    assert result["offset_seconds"] == pytest.approx(1.0, abs=1e-6)
    assert result["round_trip_delay_seconds"] == pytest.approx(0.2, abs=1e-6)
    assert result["stratum"] == 2 and not result["stratum_unknown"]
    assert result["error"] is None and not result["offset_unknown"]
    assert not result["round_trip_delay_unknown"]
    assert result["query_started_at"] == result["local_send_at"]
    assert result["query_finished_at"] == result["local_receive_at"]
    assert result["server_address"] == ["192.0.2.1", 123]
    assert not result["server_address_unknown"]
    assert len(bytes.fromhex(result["request_hex"])) == 48
    assert len(bytes.fromhex(result["response_hex"])) == 48


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda p: p[:10], "short_NTP"),
        (lambda p: bytes([0x23]) + p[1:], "mode_or_version"),
        (lambda p: bytes([0x14]) + p[1:], "mode_or_version"),
        (lambda p: bytes([0xE4]) + p[1:], "unsynchronized"),
        (lambda p: p[:1] + bytes([0]) + p[2:], "kiss_of_death"),
        (lambda p: p[:1] + bytes([16]) + p[2:], "unsynchronized"),
        (lambda p: p[:24] + bytes(8) + p[32:], "originate_mismatch"),
        (lambda p: p[:32] + bytes(8) + p[40:], "missing_NTP"),
        (lambda p: p[:40] + encode(EPOCH + 1.09), "time_order_or_delay"),
        (lambda p: p[:40] + encode(EPOCH + 1.40), "time_order_or_delay"),
    ],
)
def test_invalid_ntp_never_manufactures_zero_offset(monkeypatch, change, reason):
    result = mock_ntp(monkeypatch, change=change)
    assert reason in result["error"]
    assert result["offset_seconds"] is None and result["offset_unknown"]
    assert (
        result["round_trip_delay_seconds"] is None
        and result["round_trip_delay_unknown"]
    )


def test_ntp_timeout_and_local_clock_step(monkeypatch):
    timeout = mock_ntp(monkeypatch, receive_error=TimeoutError("no response"))
    assert timeout["stratum"] is None and timeout["stratum_unknown"]
    assert timeout["offset_seconds"] is None and "TimeoutError" in timeout["error"]
    stepped = mock_ntp(monkeypatch, clock_step=1)
    assert stepped["offset_unknown"] and "local_clock_step" in stepped["error"]


def test_ntp_era_unfolding_after_2036():
    value = 2_200_000_000.25
    assert ntp_seconds(encode(value), value) == value


def test_phase_sampling_records_both_server_errors_without_raising():
    def fail(*args, **kwargs):
        raise OSError("UDP blocked")

    samples = sample_clock("end", query=fail)
    assert [row["server"] for row in samples] == list(NTP_SERVERS)
    assert all(
        row["phase"] == "end" and "UDP blocked" in row["error"] for row in samples
    )
    assert all(
        row["offset_seconds"] is None and row["offset_unknown"] for row in samples
    )


def test_ntp_thread_start_failure_is_nonfatal(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("thread unavailable")

    monkeypatch.setattr("pmliq.pilot_clock.threading.Thread.start", fail)
    samples = sample_clock("start")
    assert all(
        row["offset_unknown"] and "thread unavailable" in row["error"]
        for row in samples
    )


def test_slow_dns_or_query_is_bounded_and_late_results_do_not_mutate_samples():
    release = threading.Event()

    def slow(*args, **kwargs):
        release.wait()
        return {"query_finished_at": None}

    try:
        samples = sample_clock("start", timeout=0.02, query=slow)
        assert len(samples) == 2
        assert all(
            row["offset_unknown"] and "TimeoutError" in row["error"] for row in samples
        )
    finally:
        release.set()
    assert all(row["offset_seconds"] is None for row in samples)


def test_phase_timeout_preserves_sent_query_evidence_and_ignores_late_result(
    monkeypatch,
):
    release, finished, sent = threading.Event(), queue.Queue(), []

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def settimeout(self, value):
            pass

        def connect(self, target):
            pass

        def getpeername(self):
            return ("192.0.2.1", 123)

        def send(self, request):
            sent.append(bytes(request).hex())

        def recv(self, limit):
            release.wait()
            raise TimeoutError("no reply")

    def query(*args, **kwargs):
        try:
            return query_ntp(*args, **kwargs)
        finally:
            finished.put(True)

    monkeypatch.setattr("pmliq.pilot_clock.socket.socket", lambda *args: Socket())
    try:
        samples = sample_clock("end", timeout=0.2, query=query)
        snapshot = copy.deepcopy(samples)
        assert len(samples) == len(sent) == 2
        for row in samples:
            assert row["server_address"] == ["192.0.2.1", 123]
            assert not row["server_address_unknown"]
            assert row["request_hex"] in sent and row["local_send_at"] is not None
            assert row["local_receive_at"] is row["response_hex"] is None
            assert row["server_receive_at"] is row["server_transmit_at"] is None
            assert row["stratum"] is None and row["stratum_unknown"]
            assert row["offset_seconds"] is None and row["offset_unknown"]
            assert (
                row["round_trip_delay_seconds"] is None
                and row["round_trip_delay_unknown"]
            )
            assert "TimeoutError" in row["error"]
    finally:
        release.set()
    for _ in samples:
        finished.get(timeout=1)
    assert samples == snapshot


def date(value):
    return format_datetime(datetime.fromtimestamp(value, timezone.utc), usegmt=True)


@pytest.mark.parametrize(
    "url,name",
    [
        ("https://gamma-api.polymarket.com/markets", "gamma"),
        ("https://clob.polymarket.com/books", "clob_books"),
        (TRADES, "data_trades"),
    ],
)
def test_http_date_summary_has_exact_count_min_median_max(url, name):
    dates = HTTPDates()
    for delta in (5, 1, 3):
        dates.observe(url, {"Date": date(EPOCH + delta)}, EPOCH - 0.1, EPOCH + 0.1, 0.2)
    row = dates.summary()[name]
    assert row["count"] == row["valid_count"] == 3
    assert row["offset_seconds"] == {"min": 1, "median": 3, "max": 5}
    assert not row["offset_unknown"]


def test_empty_missing_invalid_and_clock_step_dates_remain_explicit():
    dates = HTTPDates()
    empty = dates.summary()["data_trades"]
    assert empty["count"] == 0 and empty["offset_unknown"]
    assert empty["offset_seconds"] == dict(min=None, median=None, max=None)
    dates.observe(TRADES, {}, EPOCH, EPOCH, 0)
    dates.observe(TRADES, {"Date": "bad date"}, EPOCH, EPOCH, 0)
    dates.observe(TRADES, {"Date": "Sat, 21 Nov 2026 12:00:00"}, EPOCH, EPOCH, 0)
    dates.observe(TRADES, {"Date": date(EPOCH)}, EPOCH, EPOCH + 2, 0.2)
    row = dates.summary()["data_trades"]
    assert row["count"] == 4 and row["valid_count"] == 0
    assert row["missing_date_count"] == 1 and row["invalid_date_count"] == 2
    assert row["local_clock_step_count"] == 1 and row["offset_unknown"]


def test_http_dates_aggregate_safely_across_four_workers():
    dates = HTTPDates()
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(
            workers.map(
                lambda _: dates.observe(TRADES, {"Date": date(EPOCH)}, EPOCH, EPOCH, 0),
                range(100),
            )
        )
    row = dates.summary()["data_trades"]
    assert row["count"] == row["valid_count"] == 100
    assert row["offset_seconds"]["median"] == 0 and not row["offset_unknown"]


def test_public_client_captures_existing_response_dates_including_429_before_raw():
    dates, raw_counts = HTTPDates(), []
    responses = iter(
        SimpleNamespace(
            status_code=status,
            headers={"Date": date(EPOCH + 1)},
            content=b"{}",
            text="rate limited" if status == 429 else "{}",
            json=lambda: {},
            raise_for_status=lambda: None,
        )
        for status in (429, 200)
    )
    client = PublicClient(
        10,
        "2030-01-01T00:00:00Z",
        lambda *args: None,
        clock=lambda: 0,
        wall=lambda: EPOCH,
        sleep=lambda delay: None,
        raw=lambda *args: raw_counts.append(dates.summary()["data_trades"]["count"]),
        http_dates=dates,
    )
    client.session = SimpleNamespace(request=lambda *args, **kwargs: next(responses))
    assert client.get(TRADES) == {}
    assert raw_counts == [1, 2]
    row = dates.summary()["data_trades"]
    assert row["count"] == row["valid_count"] == 2
    assert row["offset_seconds"] == dict(min=1, median=1, max=1)
