import csv
import gzip
import inspect
import json

import pytest
import requests

from pmliq.analyze import analyze, load, proxies, regime
from pmliq.collect import (
    Client,
    book_metrics,
    collect,
    market_category,
    parse_trade,
    write_rows,
)
from pmliq.history import EXPECTED_SECONDS, gaps, previous_rows


@pytest.fixture
def book():
    return json.loads(
        '{"bids":[{"price":"0.48","size":"20"},'
        '{"price":"0.49","size":"10"}],'
        '"asks":[{"price":"0.52","size":"40"},'
        '{"price":"0.51","size":"30"}]}'
    )


def test_book(book):
    m = book_metrics(book)
    assert m["mid"] == 0.5
    assert m["spread"] == pytest.approx(0.02)
    assert m["bid_depth_1c"] == 10
    assert m["ask_depth_2c"] == 70


def test_empty_crossed_malformed(book):
    assert book_metrics({})["mid"] is None
    book["bids"][0]["price"] = ".9"
    assert book_metrics(book)["mid"] is None
    with pytest.raises(ValueError):
        book_metrics({"bids": [{"price": "invalid", "size": "1"}]})


def test_trade_key():
    t = dict(
        condition_id="c",
        token_id="t",
        side="BUY",
        size=4,
        price=0.4,
        timestamp=100,
        transaction_hash="hash",
        proxy_wallet="wallet",
    )
    assert (
        parse_trade(t)["trade_key"]
        == parse_trade(dict(reversed(list(t.items()))))["trade_key"]
    )
    assert parse_trade(t)["trade_key"] != parse_trade(dict(t, size=5))["trade_key"]


def test_proxy():
    quotes = [dict(time=90, mid=0.5), dict(time=220, mid=0.52)]
    result = proxies(dict(timestamp=100, price=0.53, side="BUY"), quotes)
    assert result == pytest.approx((0.03, 0.01, 0.02))
    assert proxies(
        dict(timestamp=100, price=0.53, side="SELL"), quotes
    ) == pytest.approx((-0.03, -0.01, -0.02))
    assert proxies(dict(timestamp=80, price=0.53, side="BUY"), quotes) is None
    assert proxies(dict(timestamp=1000, price=0.53, side="BUY"), quotes) is None
    assert proxies(dict(timestamp=100, price=0.53, side="UNKNOWN"), quotes) is None


def test_storage_and_empty_analysis(tmp_path):
    rows = [dict(collected_at="2026-01-01T00:00:00+00:00", value=1)]
    write_rows(tmp_path, "example", rows, "one")
    write_rows(tmp_path, "example", [], "two")
    with gzip.open(next(tmp_path.rglob("*.gz")), "rt") as f:
        assert list(csv.DictReader(f))[0]["value"] == "1"
    with pytest.raises(FileExistsError):
        write_rows(tmp_path, "example", rows, "one")
    output = tmp_path / "report.md"
    analyze(tmp_path, output)
    assert "deduplicated fills=0" in output.read_text(encoding="utf-8")
    assert regime({}) == "unknown"


def test_retries(monkeypatch):
    client = Client(0)
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise requests.Timeout("offline")

    monkeypatch.setattr(client.session, "get", fail)
    monkeypatch.setattr("pmliq.collect.time.sleep", lambda _: None)
    with pytest.raises(requests.Timeout):
        client.get("https://example.org")
    assert len(calls) == 3


def test_regimes_and_gaps():
    from pmliq.history import changes, gaps

    row = dict(
        run_id="r",
        collected_at="2026-01-01T00:31:00+00:00",
        condition_id="c",
        token_id="t",
        fees_enabled=True,
    )
    initial = changes([row], [])
    assert len(initial) == 1
    assert changes([row], initial) == []
    switched = changes([dict(row, fees_enabled=False)], initial)
    assert switched[0]["previous_config"] == initial[0]["new_config"]
    assert gaps([row], [], 1800) == []
    previous = [dict(row, collected_at="2026-01-01T00:00:00+00:00")]
    assert gaps([row], previous, 1800)[0]["gap_seconds"] == 1860
    assert gaps([row], previous, 1900) == []


def test_midnight_partition(tmp_path):
    rows = [dict(collected_at=f"2026-01-0{day}T00:00:00+00:00") for day in (1, 2)]
    write_rows(tmp_path, "quotes", rows, "run")
    assert len(list(tmp_path.rglob("*.csv.gz"))) == 2


def test_analysis_join_and_dedup(tmp_path):
    common = dict(
        run_id="one",
        collected_at="2026-01-01T00:00:00+00:00",
        condition_id="market",
        token_id="token",
    )
    write_rows(
        tmp_path,
        "fees",
        [
            dict(
                common,
                fees_enabled=True,
                maker_base_bps=1000,
                taker_base_bps=1000,
                token_base_bps=1000,
            )
        ],
        "one",
    )
    write_rows(
        tmp_path,
        "quotes",
        [dict(common, mid=0.5, spread=0.02, bid_depth_1c=10, ask_depth_1c=20)],
        "one",
    )
    trade = dict(
        common, trade_key="key", timestamp=1767225601, side="BUY", price=0.51, size=5
    )
    write_rows(tmp_path, "fills", [trade, trade], "one")
    output = tmp_path / "report.md"
    analyze(tmp_path, output)
    report = output.read_text(encoding="utf-8")
    assert "deduplicated fills=1" in report
    assert "| fee-enabled | 1 | 1 | 0.020000 | 30.000000 | 1 | 5.000000 |" in report
    assert "| fee-enabled | 1 | 0.010000 | 0 | NA | NA |" in report


def test_optional_auth_skip(monkeypatch):
    from pmliq.auth import own_trades

    monkeypatch.delenv("POLY_API_KEY", raising=False)
    assert own_trades(Client(0)) is None


@pytest.mark.parametrize("reader", [previous_rows, load])
def test_large_book_field(tmp_path, reader):
    bids = json.dumps([{"price": "0.49", "size": "100"}] * 5000)
    assert len(bids) > 131072
    rows = [dict(collected_at="2026-01-01T00:00:00+00:00", bids=bids)]
    write_rows(tmp_path, "quotes", rows, "large")
    assert reader(tmp_path, "quotes") == rows


@pytest.fixture
def tagged_market():
    return {
        "events": [
            {"tags": [{"label": "Politics"}, {"label": "Economy"}]},
            {"tags": [{"label": "Economy"}, {"label": " "}, {"slug": "no-label"}]},
        ]
    }


def test_market_category(tagged_market):
    assert market_category(tagged_market) == "Economy; Politics"
    assert market_category(dict(tagged_market, category="Macro")) == "Macro"
    assert market_category({}) is None
    assert market_category({"events": [{"tags": None}]}) is None
    assert market_category({"events": [{"tags": ["Sports", None, 1]}]}) == "Sports"


def test_pilot_gap_threshold():
    assert EXPECTED_SECONDS == 100
    assert (
        inspect.signature(collect).parameters["expected_seconds"].default
        == EXPECTED_SECONDS
    )
    common = dict(run_id="r", condition_id="c", token_id="t")
    previous = [dict(common, collected_at="2026-01-01T00:00:00+00:00")]
    on_time = dict(common, collected_at="2026-01-01T00:01:40+00:00")
    late = dict(common, collected_at="2026-01-01T00:01:41+00:00")
    assert gaps([on_time], previous, EXPECTED_SECONDS) == []
    assert gaps([late], previous, EXPECTED_SECONDS)[0]["gap_seconds"] == 101
    assert gaps([late], previous, 120) == []
    assert gaps([late], [], EXPECTED_SECONDS) == []
