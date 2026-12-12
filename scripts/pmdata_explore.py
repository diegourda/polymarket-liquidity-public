"""Exploratory microstructure read of the frozen PMData sample (not preregistered).

Reads raw PMData files (outside git), replays each L2 file into a 10-second
book-state panel, matches WebSocket trades to the prevailing same-outcome book
and writes summary tables and figures. Descriptive only: no reward or fee causal
claim; fee flags are sampling frames; trade side is PMData's aggressor field,
a proxy, and public data show no per-fill fees or maker/taker identities.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

from pmliq.pmdata_book import replay  # noqa: E402

GRID_NS = 10_000_000_000
Q = 100.0
HORIZONS_S = (10, 60, 300)


def l2_rows(path):
    t = pq.read_table(path)
    cols = [
        "timestamp",
        "event_type",
        "bid_prices",
        "bid_sizes",
        "ask_prices",
        "ask_sizes",
        "pc_price",
        "pc_size",
        "pc_side",
        "best_bid",
        "best_ask",
    ]
    ts = t.column("timestamp").cast("int64").to_numpy() * 1000  # us -> ns
    data = {c: t.column(c).to_pylist() for c in cols[1:]}
    for i in range(t.num_rows):
        yield {"timestamp": int(ts[i]), **{c: data[c][i] for c in cols[1:]}}


def build_states(raw, sample):
    states, stats = [], []
    for day in sample["dates"]:
        for m in sample["markets"]:
            for outcome in ("Yes", "No"):
                p = raw / "l2" / f"date={day}" / f"{m['market_slug']}_{outcome}.parquet"
                if not p.exists():
                    stats.append(
                        {
                            "market_slug": m["market_slug"],
                            "date": day,
                            "outcome": outcome,
                            "file": False,
                        }
                    )
                    continue
                s, st = replay(l2_rows(p), GRID_NS, Q)
                df = pd.DataFrame(s)
                df["market_slug"], df["date"], df["outcome"] = (
                    m["market_slug"],
                    day,
                    outcome,
                )
                states.append(df)
                stats.append(
                    {
                        "market_slug": m["market_slug"],
                        "date": day,
                        "outcome": outcome,
                        "file": True,
                        "grid_points": len(df),
                        "valid_share": float(df.valid.mean()) if len(df) else 0.0,
                        **st,
                    }
                )
    return pd.concat(states, ignore_index=True), pd.DataFrame(stats)


def trade_measures(raw, sample, states):
    """Effective spread, realized spread and price impact for each trade.

    Prevailing state: last 10 s grid state strictly before the trade's
    exchange time (look-back <= 10 s), from the same outcome's book. Horizon
    state m_h: first grid state at or after trade time + h (up to 10 s later). PMData
    trade files spell outcomes in lower case ("yes"/"no"); they are
    normalised to the L2 file names. d = +1 for BUY aggressor, -1 for SELL.
    effective = 2 d (p - m0); impact_h = 2 d (m_h - m0); realized_h = 2 d (p - m_h).
    The prevailing and horizon states must be valid, not stale (no L2 row for
    over 600 s) and two-sided, and every 10 s grid step between them must be
    valid and not stale within the same day's replay; otherwise the measure is
    missing (censored), never zero.
    """
    frames = []
    for day in sample["dates"]:
        for m in sample["markets"]:
            p = raw / "trades" / f"date={day}" / f"{m['market_slug']}.parquet"
            if not p.exists():
                continue
            tr = pd.read_parquet(p)
            if tr.empty:
                continue
            tr["date"] = day
            tr["fees_enabled"] = m["fees_enabled_gamma_20261129"]
            frames.append(tr)
    if not frames:
        return pd.DataFrame()
    tr = pd.concat(frames, ignore_index=True)
    tr["outcome_raw"] = tr.outcome
    tr["outcome"] = tr.outcome.str.capitalize()
    tr["t_ns"] = tr.timestamp.astype("datetime64[ns]").astype("int64")
    g0 = (tr.t_ns // GRID_NS) * GRID_NS
    tr["g0"] = np.where(g0 == tr.t_ns, g0 - GRID_NS, g0)
    d = np.where(tr.side == "BUY", 1.0, -1.0)
    key_cols = (
        ["market_slug", "outcome", "date"]
        if "date" in states.columns
        else ["market_slug", "outcome"]
    )
    fresh = states[states.valid & ~states.stale][key_cols + ["t_ns", "mid"]].sort_values(
        key_cols + ["t_ns"]
    )
    fresh["pos"] = fresh.groupby(key_cols, sort=False).cumcount()
    indexed = fresh.set_index(key_cols + ["t_ns"])
    mid = indexed["mid"]
    pos = indexed["pos"]

    def look(series, grid_ns):
        idx = pd.MultiIndex.from_arrays([tr[c] for c in key_cols] + [grid_ns])
        return series.reindex(idx).to_numpy()

    tr["m0"] = look(mid, tr.g0)
    pos0 = look(pos, tr.g0)
    tr["eff_spread"] = 2 * d * (tr.price - tr.m0)
    for h in HORIZONS_S:
        # Horizon clock starts at the trade: first grid state at or after t + h.
        gh = -((-(tr.t_ns + h * 1_000_000_000)) // GRID_NS) * GRID_NS
        mh = look(mid, gh)
        posh = look(pos, gh)
        expected_steps = (gh - tr.g0).to_numpy() // GRID_NS
        contiguous = (posh - pos0) == expected_steps
        # Both states required with unbroken valid non-stale grid coverage
        # between g0 and gh, so realized and impact share one sample and never
        # bridge an invalid, stale, missing or cross-day break.
        both = tr.m0.notna().to_numpy() & ~np.isnan(mh) & contiguous
        tr[f"impact_{h}s"] = np.where(both, 2 * d * (mh - tr.m0), np.nan)
        tr[f"realized_{h}s"] = np.where(both, 2 * d * (tr.price - mh), np.nan)
        # Same-sample effective spread for the exact decomposition at horizon h.
        tr[f"eff_spread_{h}s"] = np.where(both, tr.eff_spread, np.nan)
    keep = [
        "market_slug",
        "date",
        "outcome",
        "outcome_raw",
        "t_ns",
        "price",
        "size",
        "side",
        "trade_id",
        "fees_enabled",
        "m0",
        "eff_spread",
    ] + [f"{k}_{h}s" for h in HORIZONS_S for k in ("impact", "realized", "eff_spread")]
    return tr[keep]


TRADE_COLS = ["eff_spread"] + [
    f"{k}_{h}s" for h in HORIZONS_S for k in ("realized", "impact", "eff_spread")
]


def market_means(trades):
    """Per-market means of matched trade measures, so one hyperactive market cannot dominate."""
    g = trades.groupby(["market_slug", "fees_enabled"])
    per = g[TRADE_COLS].mean()
    per["trades"] = g.size()
    per["matched_share"] = g.eff_spread.apply(lambda s: s.notna().mean())
    return per.reset_index()


def figures(states, trades, sample, outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    fee = {
        m["market_slug"]: m["fees_enabled_gamma_20261129"] for m in sample["markets"]
    }
    v = states[
        states.valid & ~states.stale & states.spread.notna() & (states.outcome == "Yes")
    ].copy()
    v["fees"] = v.market_slug.map(fee)
    v["hour"] = pd.to_datetime(v.t_ns).dt.hour
    lab = {True: "feesEnabled=true frame", False: "feesEnabled=false frame"}
    files = []

    order = v.groupby("market_slug").spread.median().sort_values().index
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.boxplot(
        [v[v.market_slug == s].spread * 100 for s in order],
        vert=False,
        showfliers=False,
    )
    ax.set_yticks(range(1, len(order) + 1), [s[:45] for s in order], fontsize=6)
    ax.set_xlabel("quoted spread (cents), Yes book, 10 s states")
    ax.set_title("Exploratory: quoted spread by market, 5-6 Nov 2026 (PMData)")
    fig.tight_layout()
    files.append(outdir / "spread_by_market.png")
    fig.savefig(files[-1], dpi=130)
    plt.close(fig)

    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for f in (True, False):
        h = v[v.fees == f].groupby("hour")
        axs[0].plot(h.spread.median() * 100, label=lab[f])
        axs[1].plot(
            (h.depth_bid_band.median() + h.depth_ask_band.median()), label=lab[f]
        )
    axs[0].set(
        xlabel="UTC hour",
        ylabel="median spread (cents)",
        title="Intraday quoted spread",
    )
    axs[1].set(
        xlabel="UTC hour",
        ylabel="median shares within +-5c of mid",
        title="Intraday displayed depth",
        yscale="log",
    )
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    files.append(outdir / "intraday_spread_depth.png")
    fig.savefig(files[-1], dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4.5))
    c = v.dropna(subset=["c_buy_q", "c_sell_q"])
    agg = c.groupby("market_slug").agg(
        mid=("mid", "median"), cost=("c_buy_q", "median"), cs=("c_sell_q", "median")
    )
    agg["fees"] = agg.index.map(fee)
    for f in (True, False):
        a = agg[agg.fees == f]
        ax.scatter(a.mid, (a.cost + a.cs) / 2 * 100, label=lab[f], s=18)
    ax.set(
        xlabel="median mid (Yes)",
        ylabel="median book-walk cost at Q=100 (cents)",
        title="Cost of 100 shares vs price level",
        yscale="log",
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    files.append(outdir / "cost_q100_vs_mid.png")
    fig.savefig(files[-1], dpi=130)
    plt.close(fig)

    if not trades.empty:
        t = trades.dropna(subset=["eff_spread"])
        fig, ax = plt.subplots(figsize=(7, 4))
        x = np.arange(len(HORIZONS_S))
        per = market_means(t)
        for i, f in enumerate((True, False)):
            tt = per[per.fees_enabled == f]
            ax.bar(
                x + i * 0.2 - 0.3,
                [tt[f"realized_{h}s"].mean() * 100 for h in HORIZONS_S],
                0.2,
                label=f"realized, {lab[f]}",
            )
            ax.bar(
                x + i * 0.2 + 0.1,
                [tt[f"impact_{h}s"].mean() * 100 for h in HORIZONS_S],
                0.2,
                label=f"impact, {lab[f]}",
            )
        ax.set_xticks(x, [f"{h}s" for h in HORIZONS_S])
        ax.axhline(0, color="k", lw=0.5)
        ax.set(
            ylabel="market-equal mean, cents",
            title="Realized spread and price impact by horizon (each market weighted equally)",
        )
        ax.legend(fontsize=6)
        fig.tight_layout()
        files.append(outdir / "realized_vs_impact.png")
        fig.savefig(files[-1], dpi=130)
        plt.close(fig)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sample")
    ap.add_argument("--raw", required=True)
    ap.add_argument(
        "--processed", required=True, help="processed parquet dir (outside git)"
    )
    ap.add_argument("--out", required=True, help="figure/table dir")
    a = ap.parse_args(argv)
    sample = json.loads(pathlib.Path(a.sample).read_text())
    raw, proc, out = pathlib.Path(a.raw), pathlib.Path(a.processed), pathlib.Path(a.out)
    proc.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    states, stats = build_states(raw, sample)
    states.to_parquet(proc / "book_states_10s.parquet", index=False)
    stats.to_csv(out / "replay_validation.csv", index=False)
    trades = trade_measures(raw, sample, states)
    trades.to_parquet(proc / "trade_measures.parquet", index=False)
    figs = figures(states, trades, sample, out / "figures")
    v = states[states.valid & ~states.stale & states.spread.notna()]
    fee = {
        m["market_slug"]: m["fees_enabled_gamma_20261129"] for m in sample["markets"]
    }
    summ = (
        v.assign(fees=v.market_slug.map(fee))
        .groupby(["fees", "outcome"])
        .agg(
            states=("spread", "size"),
            spread_median=("spread", "median"),
            c_buy_q_median=("c_buy_q", "median"),
            c_sell_q_median=("c_sell_q", "median"),
            fillable_buy_q=("c_buy_q", lambda s: s.notna().mean()),
            fillable_sell_q=("c_sell_q", lambda s: s.notna().mean()),
        )
    )
    summ.to_csv(out / "book_summary.csv")
    cov = states.groupby(["market_slug", "outcome"]).agg(
        grid_points=("valid", "size"),
        valid_share=("valid", "mean"),
        two_sided_share=("spread", lambda s: s.notna().mean()),
        spread_median=("spread", "median"),
        c_buy_q_median=("c_buy_q", "median"),
        c_sell_q_median=("c_sell_q", "median"),
    )
    cov["fees_enabled"] = cov.index.get_level_values(0).map(fee)
    cov.to_csv(out / "book_by_market.csv")
    if not trades.empty:
        per = market_means(trades)
        per.to_csv(out / "trade_by_market.csv", index=False)
        ts = per.groupby("fees_enabled").agg(
            markets=("market_slug", "size"),
            trades=("trades", "sum"),
            **{c: (c, "mean") for c in TRADE_COLS},
        )
        ts.to_csv(out / "trade_summary_market_equal.csv")
    manifest = {
        "run": "pmdata-exploratory-20261105",
        "mode": "exploratory",
        "sample_sha256": hashlib.sha256(
            pathlib.Path(a.sample).read_bytes()
        ).hexdigest(),
        "grid_seconds": GRID_NS // 1_000_000_000,
        "q_shares": Q,
        "horizons_s": list(HORIZONS_S),
        "state_rows": len(states),
        "valid_state_share": float(states.valid.mean()),
        "trade_rows": len(trades),
        "figures": [str(f) for f in figs],
        "processed_sha256": {
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(proc.glob("*.parquet"))
        },
    }
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(
        json.dumps(
            {k: manifest[k] for k in ("state_rows", "valid_state_share", "trade_rows")}
        )
    )


if __name__ == "__main__":
    main()
