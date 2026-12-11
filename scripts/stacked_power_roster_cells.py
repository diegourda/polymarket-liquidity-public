"""Synthetic power cells for the roster structure seen in collection.

Synthetic data only. The committed simulator ``scripts/stacked_power_sim.py``
runs unchanged with other roster sizes, and the size of a percentile bootstrap
of a mean with few independent normal clusters is computed in closed form. No
outcome data are read. Units are the SD of one market's change in C(100), as in
the 29 November power audit.

    python scripts/stacked_power_roster_cells.py --out FILE
"""

import argparse
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stacked_power_sim as sim  # noqa: E402

SEED = 20261211
CLUSTERS = (4, 8, 12, 16, 24, 40)
NORMAL_975 = 1.959963984540054
SCENARIOS = (
    replace(sim.BASE, name="registered_assumption_5.5_treated_40_comp", eligible=1.0),
    replace(
        sim.BASE,
        name="one_treated_20_comp",
        treated_mean=1.0,
        comparators=20,
        eligible=1.0,
    ),
    replace(
        sim.BASE,
        name="two_treated_20_comp",
        treated_mean=2.0,
        comparators=20,
        eligible=1.0,
    ),
    replace(
        sim.BASE,
        name="batch_20_treated_20_comp",
        treated_mean=20.0,
        comparators=20,
        eligible=1.0,
    ),
    replace(
        sim.BASE,
        name="batch_20_treated_window_icc_0.20",
        treated_mean=20.0,
        comparators=20,
        eligible=1.0,
        icc_window=0.20,
    ),
    replace(
        sim.BASE,
        name="one_treated_20_comp_t3",
        treated_mean=1.0,
        comparators=20,
        eligible=1.0,
        tails="t3",
    ),
)


def cells(reps=1000, boot=2000, seed=SEED, scenarios=SCENARIOS, clusters=CLUSTERS):
    rows = []
    for cell in sim.run(
        reps, boot, seed=seed, scenarios=list(scenarios), clusters=list(clusters)
    ):
        power = {row["delta"]: row["power"] for row in cell["curve"]}
        rows.append(
            dict(
                scenario=cell["scenario"]["name"],
                clusters=cell["clusters_dispatched"],
                size=cell["size_at_zero"],
                mde80=cell["mde80"],
                power_0_3=power[0.3],
                power_0_5=power[0.5],
                treated_events=cell["mean_eligible_treated_events"],
                meets_minimums=cell["share_meeting_card_minimums"],
            )
        )
    return rows


def _continued_fraction(a, b, x):
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1.0)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        for numerator in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1.0 + numerator * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + numerator / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1.0) < 1e-15:
            break
    return h


def incomplete_beta(a, b, x):
    """Regularised incomplete beta function I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1 - x)
    )
    if x < (a + 1) / (a + b + 2):
        return front * _continued_fraction(a, b, x) / a
    return 1 - front * _continued_fraction(b, a, 1 - x) / b


def t_upper_tail(t, df):
    tail = 0.5 * incomplete_beta(df / 2, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1 - tail


def t_quantile(p, df):
    low, high = 0.0, 1000.0
    for _ in range(200):
        middle = (low + high) / 2
        low, high = (
            (middle, high) if t_upper_tail(middle, df) > 1 - p else (low, middle)
        )
    return (low + high) / 2


def percentile_bootstrap_size(clusters):
    """Null rejection of a nominal 95% percentile bootstrap of a mean of normal clusters.

    The bootstrap spread of the mean uses the variance with divisor G, so the
    interval rejects when |t| exceeds z * sqrt((G - 1) / G) with G - 1 degrees
    of freedom.
    """
    return 2 * t_upper_tail(
        NORMAL_975 * math.sqrt((clusters - 1) / clusters), clusters - 1
    )


def t_interval_extra_width(clusters):
    """Width of a t interval with G - 1 df relative to the percentile interval, minus one."""
    ratio = t_quantile(0.975, clusters - 1) * math.sqrt(clusters / (clusters - 1))
    return ratio / NORMAL_975 - 1


def analytic_table(clusters=(4, 8, 12, 14, 16, 24, 40)):
    return [
        dict(
            clusters=g,
            null_rejection=percentile_bootstrap_size(g),
            t_interval_extra_width=t_interval_extra_width(g),
        )
        for g in clusters
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reps", type=int, default=1000)
    parser.add_argument("--boot", type=int, default=2000)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = dict(
        seed=SEED,
        reps=args.reps,
        boot=args.boot,
        cells=cells(args.reps, args.boot),
        analytic=analytic_table(),
    )
    with args.out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, indent=1) + "\n")
    return result


if __name__ == "__main__":
    main()
