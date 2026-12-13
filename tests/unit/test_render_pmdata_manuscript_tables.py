import pytest

from scripts import render_pmdata_manuscript_tables as render


def test_manuscript_tables_render_deterministically():
    before = {
        name: (render.TABLES / name).read_text()
        for name in ("pmdata_book_summary.tex", "pmdata_trade_summary.tex")
    }
    render.main()
    after = {
        name: (render.TABLES / name).read_text()
        for name in ("pmdata_book_summary.tex", "pmdata_trade_summary.tex")
    }
    assert after == before
    assert (
        "Fee-enabled frame & 12 & 11 & 8 & 169{,}061"
        in after["pmdata_trade_summary.tex"]
    )
    assert "No-fee frame & 12 & 178{,}616 & 0.0020" in after["pmdata_book_summary.tex"]
    assert "\\begin{tabular}{@{}lrrrrrr@{}}" in after["pmdata_book_summary.tex"]
    assert "\\begin{tabular}{@{}lrrrrrrr@{}}" in after["pmdata_trade_summary.tex"]
    assert "full-spread measures" in after["pmdata_trade_summary.tex"]
    assert "2e_i" in after["pmdata_trade_summary.tex"]


def test_60s_decomposition_uses_one_trade_sample():
    rows = render.rows_csv(render.OUT / "trade_summary_market_equal.csv")
    for row in rows:
        total = float(row["realized_60s"]) + float(row["impact_60s"])
        assert float(row["eff_spread_60s"]) == pytest.approx(total)
