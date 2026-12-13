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


def test_band_depth_half_tick_midpoints_exclude_outside_ticks_symmetrically():
    # Even-odd pair: mid = 0.50005, distance 0.05005 at 0.4500 and 0.5501 must be excluded.
    b_even = Book()
    b_even.reset(
        [0.5000, 0.4501, 0.4500],
        [10, 20, 500],
        [0.5001, 0.5500, 0.5501],
        [15, 25, 500],
    )
    m_even = snapshot_measures(b_even, q=10, band=0.05)
    assert m_even["depth_bid_band"] == 30
    assert m_even["depth_ask_band"] == 40

    # Odd-even pair: mid = 0.50015, distance 0.05005 at 0.4501 and 0.5502 must be excluded.
    b_odd = Book()
    b_odd.reset(
        [0.5001, 0.4502, 0.4501],
        [10, 20, 500],
        [0.5002, 0.5501, 0.5502],
        [15, 25, 500],
    )
    m_odd = snapshot_measures(b_odd, q=10, band=0.05)
    assert m_odd["depth_bid_band"] == 30
    assert m_odd["depth_ask_band"] == 40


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


def test_pmdata_explore_trade_measures_censors_intermediate_breaks(tmp_path):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    from scripts import pmdata_explore as pe

    slug = "mkt-a"
    day1, day2 = "2026-11-05", "2026-11-06"
    base = int(pd.Timestamp("2026-11-05T00:00:00").value)
    midnight = int(pd.Timestamp("2026-11-06T00:00:00").value)
    sample = {
        "dates": [day1, day2],
        "markets": [{"market_slug": slug, "fees_enabled_gamma_20261129": True}],
    }

    # Build four isolated blocks on day1 plus a day1->day2 midnight block:
    # 1. Clean block: 0..100s (trade at 15s -> g0=10s, gh10=30s, gh60=80s all unbroken)
    # 2. Invalid gap: 1000..1100s with valid=False at 1050s (trade at 1015s -> 10s ok, 60s censored)
    # 3. Stale gap: 2000..2100s with stale=True at 2050s (trade at 2015s -> 10s ok, 60s censored)
    # 4. Missing grid step: 3000..3100s omitting 3050s (trade at 3015s -> 10s ok, 60s censored)
    # 5. Day boundary: day1 23:59:30..23:59:50 and day2 00:00:00..00:01:20 (even with no missing 10s step!)
    rows = []

    def add_state(t_ns, date, mid, valid=True, stale=False):
        rows.append(
            {
                "market_slug": slug,
                "date": date,
                "outcome": "Yes",
                "t_ns": t_ns,
                "valid": valid,
                "stale": stale,
                "mid": mid,
                "spread": 0.02 if mid is not None else float("nan"),
            }
        )

    for offset in (0, 1000, 2000, 3000):
        for step in range(0, 110, 10):
            if offset == 3000 and step == 50:
                continue  # missing grid point
            add_state(
                base + (offset + step) * S,
                day1,
                0.50 if step < 30 else 0.52,
                valid=not (offset == 1000 and step == 50),
                stale=(offset == 2000 and step == 50),
            )
    for step in (-30, -20, -10):
        add_state(midnight + step * S, day1, 0.50)
    for step in range(0, 90, 10):
        add_state(midnight + step * S, day2, 0.52)
    states = pd.DataFrame(rows)

    trades_day1 = pd.DataFrame(
        [
            {
                "market_slug": slug,
                "outcome": "yes",
                "timestamp": pd.Timestamp(base + 15 * S),
                "price": 0.51,
                "size": 10.0,
                "side": "BUY",
                "trade_id": "clean",
            },
            {
                "market_slug": slug,
                "outcome": "yes",
                "timestamp": pd.Timestamp(base + 1015 * S),
                "price": 0.51,
                "size": 10.0,
                "side": "BUY",
                "trade_id": "invalid_mid",
            },
            {
                "market_slug": slug,
                "outcome": "yes",
                "timestamp": pd.Timestamp(base + 2015 * S),
                "price": 0.51,
                "size": 10.0,
                "side": "BUY",
                "trade_id": "stale_mid",
            },
            {
                "market_slug": slug,
                "outcome": "yes",
                "timestamp": pd.Timestamp(base + 3015 * S),
                "price": 0.51,
                "size": 10.0,
                "side": "BUY",
                "trade_id": "missing_mid",
            },
            {
                "market_slug": slug,
                "outcome": "yes",
                "timestamp": pd.Timestamp(midnight - 15 * S),
                "price": 0.51,
                "size": 10.0,
                "side": "BUY",
                "trade_id": "day_break",
            },
        ]
    )
    tdir = tmp_path / "trades" / f"date={day1}"
    tdir.mkdir(parents=True)
    trades_day1.to_parquet(tdir / f"{slug}.parquet", index=False)

    res = pe.trade_measures(tmp_path, sample, states).set_index("trade_id")
    # Clean block matches both 10s and 60s with exact decomposition.
    assert res.loc["clean", "eff_spread_60s"] == pytest.approx(0.02)
    assert res.loc["clean", "impact_60s"] == pytest.approx(0.04)
    assert res.loc["clean", "realized_60s"] == pytest.approx(-0.02)
    assert res.loc["clean", "eff_spread_60s"] == pytest.approx(
        res.loc["clean", "realized_60s"] + res.loc["clean", "impact_60s"]
    )
    # Invalid, stale and missing intermediate steps allow 10s (before the break)
    # but censor 60s (which would bridge the break).
    for tid in ("invalid_mid", "stale_mid", "missing_mid"):
        assert pd.notna(res.loc[tid, "impact_10s"])
        assert pd.isna(res.loc[tid, "impact_60s"])
        assert pd.isna(res.loc[tid, "realized_60s"])
        assert pd.isna(res.loc[tid, "eff_spread_60s"])
    # Cross-day horizon is censored even when day2 starts at 00:00:00.
    assert pd.notna(res.loc["day_break", "eff_spread"])
    assert pd.isna(res.loc["day_break", "impact_60s"])

    # All-stale state table yields all-NaN measures without error.
    all_stale = states.assign(stale=True)
    empty_res = pe.trade_measures(tmp_path, sample, all_stale)
    assert empty_res["m0"].isna().all()
    assert empty_res["impact_60s"].isna().all()


def test_pmdata_explore_excludes_stale_states_from_book_summary_and_figures(tmp_path):
    pd = pytest.importorskip("pandas")
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    pytest.importorskip("matplotlib")
    from scripts import pmdata_explore as pe

    slug = "mkt-stale"
    day = "2026-11-05"
    sample = {
        "dates": [day],
        "markets": [{"market_slug": slug, "fees_enabled_gamma_20261129": True}],
    }
    sample_path = tmp_path / "sample.json"
    sample_path.write_text(json.dumps(sample), encoding="utf-8")

    # 100 fresh states at spread 0.02 (t=10..1000s, refreshed at t=500s), then
    # book switches to spread 0.20 at t=1000s and goes silent until t=2500s
    # (60 fresh states at 0.20 + 89 stale states at 0.20 + 1 fresh at t=2500s).
    # Including stale states would flip median spread from 0.02 to 0.20.
    t0 = pd.Timestamp("2026-11-05T00:00:00")

    def book_row(sec, bid, ask):
        return {
            "timestamp": t0 + pd.Timedelta(seconds=sec),
            "event_type": "book",
            "bid_prices": [bid],
            "bid_sizes": [200.0],
            "ask_prices": [ask],
            "ask_sizes": [200.0],
            "pc_price": None,
            "pc_size": None,
            "pc_side": None,
            "best_bid": None,
            "best_ask": None,
        }

    l2_records = [
        book_row(0, 0.49, 0.51),
        book_row(500, 0.49, 0.51),
        book_row(1000, 0.40, 0.60),
        book_row(2500, 0.40, 0.60),
    ]
    schema = pa.schema(
        [
            ("timestamp", pa.timestamp("us")),
            ("event_type", pa.string()),
            ("bid_prices", pa.list_(pa.float64())),
            ("bid_sizes", pa.list_(pa.float64())),
            ("ask_prices", pa.list_(pa.float64())),
            ("ask_sizes", pa.list_(pa.float64())),
            ("pc_price", pa.float64()),
            ("pc_size", pa.float64()),
            ("pc_side", pa.string()),
            ("best_bid", pa.float64()),
            ("best_ask", pa.float64()),
        ]
    )
    raw, proc, out = tmp_path / "raw", tmp_path / "proc", tmp_path / "out"
    l2_dir = raw / "l2" / f"date={day}"
    l2_dir.mkdir(parents=True)
    pq.write_table(
        pa.Table.from_pylist(l2_records, schema=schema),
        l2_dir / f"{slug}_Yes.parquet",
    )

    pe.main(
        [str(sample_path), "--raw", str(raw), "--processed", str(proc), "--out", str(out)]
    )
    states = pd.read_parquet(proc / "book_states_10s.parquet")
    summary = pd.read_csv(out / "book_summary.csv")
    fresh_count = int((states.valid & ~states.stale & states.spread.notna()).sum())
    stale_count = int((states.valid & states.stale & states.spread.notna()).sum())
    assert stale_count == 89
    assert int(summary.loc[0, "states"]) == fresh_count
    assert float(summary.loc[0, "spread_median"]) == pytest.approx(0.02)
    assert (out / "figures" / "spread_by_market.png").exists()
