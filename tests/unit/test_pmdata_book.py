import datetime as dt

import pytest

import json

from pmliq.pmdata import file_url, free_tier_ok, plan_requests, prior_records
from pmliq.pmdata_book import Book, replay, snapshot_measures, walk_cost

S = 1_000_000_000


def snap(ts, bids, asks):
    return {
        "timestamp": ts,
        "event_type": "book",
        "bid_prices": [p for p, _ in bids],
        "bid_sizes": [s for _, s in bids],
        "ask_prices": [p for p, _ in asks],
        "ask_sizes": [s for _, s in asks],
    }


def pc(ts, side, price, size, bb, ba):
    return {
        "timestamp": ts,
        "event_type": "price_change",
        "pc_side": side,
        "pc_price": price,
        "pc_size": size,
        "best_bid": bb,
        "best_ask": ba,
    }


def test_walk_cost_hand_computed():
    # 60 @ 0.50 + 40 @ 0.52 = 50.8 -> 0.508 avg
    assert walk_cost([(5000, 60.0), (5200, 50.0)], 100) == pytest.approx(0.508)
    assert walk_cost([(5000, 60.0)], 100) is None


def test_buy_cost_nondecreasing_in_size():
    lv = [(5000, 10.0), (5100, 30.0), (5300, 100.0)]
    costs = [walk_cost(lv, q) for q in (5, 10, 20, 40, 80, 140)]
    assert all(a <= b + 1e-12 for a, b in zip(costs, costs[1:]))


def test_snapshot_measures_and_band_depth():
    b = Book()
    b.reset([0.48, 0.45, 0.40], [50, 100, 500], [0.52, 0.55], [70, 200])
    m = snapshot_measures(b, q=100, band=0.05)
    assert m["mid"] == pytest.approx(0.50) and m["spread"] == pytest.approx(0.04)
    assert m["depth_bid_band"] == 150 and m["depth_ask_band"] == 270
    assert m["c_buy_q"] == pytest.approx((70 * 0.52 + 30 * 0.55) / 100 - 0.50)
    assert m["c_sell_q"] == pytest.approx(0.50 - (50 * 0.48 + 50 * 0.45) / 100)


def test_delete_level_recomputes_best_and_checkpoint_matches():
    b = Book()
    b.reset([0.40, 0.39], [10, 10], [0.45], [5])
    b.apply("BUY", 0.40, 0)
    assert b.matches(0.39, 0.45)
    b.apply("SELL", 0.45, 0)
    assert b.best_ask is None and b.matches(0.39, 1.0)


def test_replay_invalidates_on_mismatch_until_resync():
    rows = [
        snap(0, [(0.40, 10)], [(0.60, 10)]),
        pc(1 * S, "BUY", 0.41, 5, 0.41, 0.60),
        pc(12 * S, "BUY", 0.42, 5, 0.43, 0.60),  # exchange says 0.43: mismatch
        snap(25 * S, [(0.44, 10)], [(0.60, 10)]),
        pc(31 * S, "SELL", 0.59, 1, 0.44, 0.59),
    ]
    s, st = replay(rows, 10 * S)
    by_t = {r["t_ns"]: r for r in s}
    assert by_t[10 * S]["valid"] and by_t[10 * S]["best_bid"] == pytest.approx(0.41)
    assert not by_t[20 * S]["valid"]
    assert by_t[30 * S]["valid"] and by_t[30 * S]["best_bid"] == pytest.approx(0.44)
    assert st["mismatch"] == 1 and st["resync"] == 1 and st["checked"] == 3


def test_replay_deterministic_and_crossed_flagged():
    rows = [snap(0, [(0.50, 10)], [(0.55, 10)]), pc(2 * S, "BUY", 0.56, 1, 0.56, 0.55)]
    a, _ = replay(rows, S)
    b, st = replay(rows, S)
    assert a == b
    assert a[-1]["crossed"] and a[-1]["spread"] is None and st["crossed_states"] >= 1


def test_urls_and_embargo():
    d = dt.date(2026, 11, 5)
    assert file_url("l2", d, "x", "No").endswith("/l2/2026/11/05/x.parquet?outcome=No")
    assert "outcome" not in file_url("trades", d, "x")
    assert free_tier_ok(d, dt.date(2026, 11, 29)) and not free_tier_ok(
        d, dt.date(2026, 11, 20)
    )
    with pytest.raises(ValueError):
        file_url("book", d, "x")


def test_plan_counts():
    p = plan_requests(
        {
            "dates": ["2026-11-05", "2026-11-06"],
            "markets": [{"market_slug": "a"}, {"market_slug": "b"}],
        }
    )
    assert len(p) == 12 and sum(r["data_type"] == "trades" for r in p) == 4


def test_states_after_long_silence_are_stale():
    rows = [
        snap(0, [(0.40, 10)], [(0.60, 10)]),
        pc(800 * S, "BUY", 0.41, 5, 0.41, 0.60),
    ]
    s, st = replay(rows, 100 * S)
    by_t = {r["t_ns"]: r for r in s}
    assert not by_t[600 * S]["stale"] and by_t[700 * S]["stale"]
    assert st["row_gaps_over_600s"] == 1


def test_prior_records_keep_first_acquisition(tmp_path):
    rec = {
        "path": "l2/a.parquet",
        "status": "ok",
        "sha256": "x",
        "http_status": 200,
        "retrieved_at_utc": "2026-11-29T09:30:00+00:00",
    }
    later = rec | {"sha256": "y", "retrieved_at_utc": "2026-11-30T09:30:00+00:00"}
    # The rerun's timestamped name sorts before the original manifest.
    (tmp_path / "m-20261130T093000Z.json").write_text(json.dumps({"files": [later]}))
    (tmp_path / "m.json").write_text(json.dumps({"files": [rec]}))
    (tmp_path / "bad.json").write_text("not json")
    p = prior_records(tmp_path)
    assert (
        p["l2/a.parquet"]["sha256"] == "x" and p["l2/a.parquet"]["manifest"] == "m.json"
    )
