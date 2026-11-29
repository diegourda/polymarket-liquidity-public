import numpy as np
import pytest

pytest.importorskip("numpy")

from scripts import stacked_power_sim as sim  # noqa: E402


def cell(s, clusters, reps=300, boot=400, seed=1):
    rng = np.random.default_rng(seed)
    return sim.power_curve(rng, s, clusters, reps, boot, sim.DELTAS)


def at(c, delta):
    return next(r["power"] for r in c["curve"] if r["delta"] == delta)


def test_reproducible_with_fixed_seed():
    s = sim.BASE
    assert cell(s, 12, reps=50, boot=100) == cell(s, 12, reps=50, boot=100)


def test_null_size_near_nominal_with_many_clusters():
    c = cell(sim.replace(sim.BASE, icc_window=0.0, icc_family=0.0), 64)
    assert c["curve"][0]["reject_any"] < 0.10


def test_power_rises_with_effect_and_clusters():
    small, large = cell(sim.BASE, 12), cell(sim.BASE, 48)
    assert at(large, 0.4) > at(small, 0.4)
    assert at(large, 0.6) >= at(large, 0.2)


def test_window_shock_costs_power():
    calm = cell(sim.replace(sim.BASE, icc_window=0.0), 32)
    shocked = cell(sim.replace(sim.BASE, icc_window=0.3), 32)
    assert at(calm, 0.3) > at(shocked, 0.3)


def test_windows_without_eligible_treated_are_dropped():
    c = cell(sim.replace(sim.BASE, treated_mean=1.0, eligible=0.5), 24, reps=50)
    assert c["mean_contributing_windows"] < 24
    assert c["share_meeting_card_minimums"] == 0.0


def test_mde_reads_first_grid_point_over_target():
    curve = [
        {"delta": 0.0, "power": 0.05},
        {"delta": 0.1, "power": 0.7},
        {"delta": 0.2, "power": 0.85},
    ]
    assert sim.mde(curve) == 0.2
    assert sim.mde(curve[:2]) is None
