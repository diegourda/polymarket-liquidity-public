import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import stacked_power_roster_cells as roster_cells  # noqa: E402


def test_t_quantiles_match_published_tables():
    assert roster_cells.t_quantile(0.975, 3) == pytest.approx(3.1824, abs=1e-4)
    assert roster_cells.t_quantile(0.975, 13) == pytest.approx(2.1604, abs=1e-4)
    assert roster_cells.t_quantile(0.975, 39) == pytest.approx(2.0227, abs=1e-4)
    assert roster_cells.t_upper_tail(0.0, 7) == pytest.approx(0.5)
    assert roster_cells.t_upper_tail(-2.0, 7) == pytest.approx(
        1 - roster_cells.t_upper_tail(2.0, 7)
    )


def test_percentile_bootstrap_over_rejects_with_few_clusters():
    size = {
        g: roster_cells.percentile_bootstrap_size(g) for g in (4, 8, 14, 24, 40, 4000)
    }

    assert size[4] == pytest.approx(0.188, abs=0.001)
    assert size[8] == pytest.approx(0.109, abs=0.001)
    assert size[14] == pytest.approx(0.081, abs=0.001)
    assert size[40] == pytest.approx(0.060, abs=0.001)
    assert size[4000] == pytest.approx(0.05, abs=0.001)
    assert size[4] > size[8] > size[14] > size[24] > size[40]
    assert roster_cells.t_interval_extra_width(40) == pytest.approx(0.045, abs=0.001)
    assert roster_cells.t_interval_extra_width(4) == pytest.approx(0.875, abs=0.001)


def test_cells_are_reproducible_and_cover_every_scenario():
    small = dict(reps=30, boot=100, clusters=(4, 24))
    first = roster_cells.cells(**small)

    assert first == roster_cells.cells(**small)
    assert len(first) == len(roster_cells.SCENARIOS) * 2
    assert {row["scenario"] for row in first} == {
        s.name for s in roster_cells.SCENARIOS
    }
    batch = next(
        r
        for r in first
        if r["scenario"] == "batch_20_treated_20_comp" and r["clusters"] == 24
    )
    single = next(
        r
        for r in first
        if r["scenario"] == "one_treated_20_comp" and r["clusters"] == 24
    )
    assert batch["treated_events"] > 20 * single["treated_events"] * 0.9
    assert all(0 <= row["size"] <= 1 for row in first)
