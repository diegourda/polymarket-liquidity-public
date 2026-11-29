"""Monte Carlo power study for the stacked reward-change event study.

Synthetic data only. The design follows the 2026-11-27 identification card:
one treated-minus-comparator contrast per event-window cluster, the primary
estimate is the unweighted mean of window contrasts, and inference is a 95%
percentile bootstrap over clusters. No event outcome data are read.

Outcomes are in standardized units: the total standard deviation of one
market's baseline-to-post change in the Q=100 book-walk cost is 1, and the ICCs
split that unit variance into shared and idiosyncratic parts. Every noise
parameter is a labeled assumption, not an estimate from outcome data.
"""

import argparse
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "audits" / "stacked_power"
SEED = 20261129

# Registered minimums for the primary pooled contrast (identification card).
CARD_MIN_CLUSTERS = 24
CARD_MIN_TREATED = 60
CARD_MIN_FAMILIES = 12
CARD_MIN_COMPARATORS = 8


@dataclass(frozen=True)
class Scenario:
    """Labeled design and noise assumptions for one simulation cell.

    treated_mean: mean number of captured cut-direction treated markets per
        window before screening (the two targeted rosters froze 4 and 7 cuts).
    comparators: comparators frozen per window (card cap 40; both rosters 40).
    eligible: probability a frozen market survives book-support, Q=100 cost
        support, baseline completeness and lifecycle screens (assumption).
    icc_window: share of a market change's variance from a shock common to one
        group (treated or comparator) within one window; it does not cancel in
        the contrast.
    icc_family: share of variance from a shock common to treated markets in the
        same Gamma event family within a window (at most 3 per family).
    het: SD of the window-level true effect as a multiple of the mean effect.
    tails: "normal" or "t3" (Student t, 3 df, scaled to unit variance).
    """

    name: str
    treated_mean: float = 5.5
    comparators: int = 40
    eligible: float = 0.8
    icc_window: float = 0.05
    icc_family: float = 0.10
    het: float = 0.0
    tails: str = "normal"


def idiosyncratic(rng, shape, tails):
    if tails == "normal":
        return rng.standard_normal(shape)
    if tails == "t3":
        return rng.standard_t(3, shape) / np.sqrt(3.0)
    raise ValueError(tails)


def simulate_windows(rng, s: Scenario, clusters: int, reps: int):
    """Return per-window noise contrasts, effect weights and sample counts.

    The window contrast is delta * (1 + het * z_w) + noise_w, so the noise
    part and z_w are simulated once and any effect size is added afterwards
    (common random numbers across the effect grid).
    """

    total = 1.0
    var_e = total * (1 - s.icc_window - s.icc_family)
    sd_e, sd_w, sd_f = np.sqrt(var_e), np.sqrt(s.icc_window), np.sqrt(s.icc_family)
    # Comparators share no family with treated candidates (card rule) and are
    # spread over many families, so their family variance is folded into an
    # independent term to keep each comparator's total variance at 1.
    sd_ce = np.sqrt(var_e + s.icc_family)
    noise = np.full((reps, clusters), np.nan)
    z = rng.standard_normal((reps, clusters))
    n_treated = np.zeros((reps, clusters), dtype=int)
    n_families = np.zeros((reps, clusters), dtype=int)
    frozen = 1 + rng.poisson(max(s.treated_mean - 1, 0), (reps, clusters))
    for r in range(reps):
        for k in range(clusters):
            nt = int(frozen[r, k])
            fam = np.arange(nt) // 3  # family cap: at most 3 treated per family
            keep_t = rng.random(nt) < s.eligible
            keep_c = rng.random(s.comparators) < s.eligible
            if not keep_t.any() or keep_c.sum() < CARD_MIN_COMPARATORS:
                continue  # window cannot enter the primary contrast
            fam_shock = sd_f * rng.standard_normal(fam.max() + 1)[fam]
            treated = (
                sd_w * rng.standard_normal()
                + fam_shock
                + sd_e * idiosyncratic(rng, nt, s.tails)
            )
            comp = sd_w * rng.standard_normal() + sd_ce * idiosyncratic(
                rng, s.comparators, s.tails
            )
            noise[r, k] = treated[keep_t].mean() - comp[keep_c].mean()
            n_treated[r, k] = keep_t.sum()
            n_families[r, k] = len(set(fam[keep_t]))
    return noise, z, n_treated, n_families


def bootstrap_means(rng, values, boot):
    """Bootstrap means over clusters for each rep; NaN windows are dropped."""

    reps = values.shape[0]
    out = np.full((reps, boot), np.nan)
    for r in range(reps):
        v = values[r][~np.isnan(values[r])]
        if len(v) == 0:
            continue
        idx = rng.integers(0, len(v), (boot, len(v)))
        out[r] = v[idx].mean(axis=1)
    return out


def power_curve(rng, s, clusters, reps, boot, deltas):
    noise, z, n_t, n_f = simulate_windows(rng, s, clusters, reps)
    valid = ~np.isnan(noise)
    # Same bootstrap indices for the noise and the heterogeneity term.
    seed = int(rng.integers(2**63 - 1))
    bn = bootstrap_means(np.random.default_rng(seed), noise, boot)
    bz = bootstrap_means(np.random.default_rng(seed), np.where(valid, z, np.nan), boot)
    windows = valid.sum(axis=1)
    rows = []
    ok = windows > 0
    if s.het == 0:
        base_lo, base_hi = np.full(reps, np.nan), np.full(reps, np.nan)
        base_lo[ok], base_hi[ok] = np.percentile(bn[ok], [2.5, 97.5], axis=1)
    for d in deltas:
        lo, hi = np.full(reps, np.nan), np.full(reps, np.nan)
        if s.het == 0:
            lo, hi = base_lo + d, base_hi + d
        else:
            draws = d * (1 + s.het * bz[ok]) + bn[ok]
            lo[ok], hi[ok] = np.percentile(draws, [2.5, 97.5], axis=1)
        reject = ok & ((lo > 0) | (hi < 0))
        correct = ok & ((lo > 0) if d > 0 else (lo > 0) | (hi < 0))
        rows.append(
            {
                "delta": round(float(d), 4),
                "reject_any": float(reject.mean()),
                "power": float(correct.mean()),
            }
        )
    treated_events = n_t.sum(axis=1)
    families = n_f.sum(axis=1)  # upper bound: families can recur across windows
    meets = (
        (windows >= CARD_MIN_CLUSTERS)
        & (treated_events >= CARD_MIN_TREATED)
        & (families >= CARD_MIN_FAMILIES)
    )
    return {
        "scenario": asdict(s),
        "clusters_dispatched": clusters,
        "reps": reps,
        "boot": boot,
        "mean_contributing_windows": float(windows.mean()),
        "mean_eligible_treated_events": float(treated_events.mean()),
        "p10_eligible_treated_events": float(np.percentile(treated_events, 10)),
        "share_meeting_card_minimums": float(meets.mean()),
        "curve": rows,
    }


def mde(curve, target=0.8):
    """Smallest effect on the grid with correct-sign power >= target."""

    for row in curve:
        if row["delta"] > 0 and row["power"] >= target:
            return row["delta"]
    return None


BASE = Scenario("baseline")
SCENARIOS = [
    BASE,
    replace(BASE, name="no_window_shock", icc_window=0.0, icc_family=0.0),
    replace(BASE, name="window_icc_0.10", icc_window=0.10),
    replace(BASE, name="window_icc_0.20", icc_window=0.20),
    replace(BASE, name="family_icc_0.30", icc_family=0.30),
    replace(BASE, name="few_treated_3", treated_mean=3.0),
    replace(BASE, name="many_treated_9", treated_mean=9.0),
    replace(BASE, name="eligible_0.6", eligible=0.6),
    replace(BASE, name="heterogeneous_effect", het=1.0),
    replace(BASE, name="heavy_tails_t3", tails="t3"),
    replace(
        BASE,
        name="pessimistic",
        treated_mean=3.0,
        eligible=0.6,
        icc_window=0.20,
        icc_family=0.30,
        het=1.0,
        tails="t3",
    ),
]
CLUSTERS = [8, 12, 16, 20, 24, 32, 40, 48, 64]
DELTAS = np.round(np.arange(0.0, 1.0001, 0.02), 4)


def run(reps, boot, seed=SEED, scenarios=SCENARIOS, clusters=CLUSTERS):
    rng = np.random.default_rng(seed)
    cells = []
    for s in scenarios:
        for k in clusters:
            cell = power_curve(rng, s, k, reps, boot, DELTAS)
            cell["size_at_zero"] = cell["curve"][0]["reject_any"]
            cell["mde80"] = mde(cell["curve"])
            cells.append(cell)
    return cells


def calendar(clusters, per_month, complete):
    """Months of collection to dispatch `clusters` complete windows."""

    return clusters / (per_month * complete)


def charts(cells, out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def pick(name):
        return [c for c in cells if c["scenario"]["name"] == name]

    note = (
        "Synthetic data only; units = total SD of one market's change in "
        "C(100). scripts/stacked_power_sim.py"
    )

    fig, ax = plt.subplots(figsize=(7, 4.5))
    base = pick("baseline")
    for d in (0.2, 0.3, 0.4, 0.5):
        ys = [next(r["power"] for r in c["curve"] if r["delta"] == d) for c in base]
        ax.plot(CLUSTERS, ys, marker="o", label=f"effect {d} SD")
    ax.axvline(CARD_MIN_CLUSTERS, color="grey", ls="--", lw=1)
    ax.axhline(0.8, color="grey", ls=":", lw=1)
    ax.text(CARD_MIN_CLUSTERS + 0.5, 0.05, "card minimum: 24 clusters", fontsize=8)
    ax.set_xlabel("event-window clusters dispatched")
    ax.set_ylabel("power (95% cluster bootstrap CI excludes 0, correct sign)")
    ax.set_title("Power by clusters, baseline assumptions")
    ax.set_ylim(0, 1)
    ax.legend(fontsize=8)
    fig.text(0.01, 0.01, note, fontsize=6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "power_by_clusters.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for name in (
        "no_window_shock",
        "baseline",
        "window_icc_0.10",
        "window_icc_0.20",
        "heterogeneous_effect",
        "pessimistic",
    ):
        rows = pick(name)
        ys = [c["mde80"] if c["mde80"] is not None else np.nan for c in rows]
        ax.plot(CLUSTERS, ys, marker="o", label=name)
    ax.axvline(CARD_MIN_CLUSTERS, color="grey", ls="--", lw=1)
    ax.set_xlabel("event-window clusters dispatched")
    ax.set_ylabel("80%-power detectable effect (SD units)")
    ax.set_title("Detectable effect by clusters and clustering assumptions")
    ax.legend(fontsize=8)
    fig.text(0.01, 0.01, note + "; missing points: MDE above 1 SD", fontsize=6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "mde_by_clusters.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for name in ("baseline", "window_icc_0.20", "heavy_tails_t3", "pessimistic"):
        rows = pick(name)
        ax.plot(CLUSTERS, [c["size_at_zero"] for c in rows], marker="o", label=name)
    ax.axhline(0.05, color="grey", ls=":", lw=1)
    ax.axvline(CARD_MIN_CLUSTERS, color="grey", ls="--", lw=1)
    ax.set_xlabel("event-window clusters dispatched")
    ax.set_ylabel("false-positive rate at zero effect (nominal 0.05)")
    ax.set_title("Percentile bootstrap size with few clusters")
    ax.legend(fontsize=8)
    fig.text(0.01, 0.01, note, fontsize=6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "size_by_clusters.png", dpi=150)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reps", type=int, default=1000)
    p.add_argument("--boot", type=int, default=2000)
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    cells = run(a.reps, a.boot)
    result = {
        "seed": SEED,
        "reps": a.reps,
        "boot": a.boot,
        "card_minimums": {
            "clusters": CARD_MIN_CLUSTERS,
            "treated_events": CARD_MIN_TREATED,
            "families": CARD_MIN_FAMILIES,
            "comparators_per_window": CARD_MIN_COMPARATORS,
        },
        "calendar_months": {
            f"{k}_clusters": {
                f"{m}_per_month_complete_{c}": round(calendar(k, m, c), 2)
                for m in (8, 15)
                for c in (1.0, 0.75, 0.5)
            }
            for k in (24, 32, 40, 48)
        },
        "cells": cells,
    }
    (a.out / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    charts(cells, a.out)
    for c in cells:
        print(
            c["scenario"]["name"],
            c["clusters_dispatched"],
            "size",
            round(c["size_at_zero"], 3),
            "mde80",
            c["mde80"],
            "events",
            round(c["mean_eligible_treated_events"], 1),
            "meets",
            round(c["share_meeting_card_minimums"], 2),
        )


if __name__ == "__main__":
    main()
