# PMData exploratory microstructure read, 5–6 November 2026

**Exploratory, not preregistered.** No reward or fee causal claim; fee groups are sampling frames (Gamma flag on 2026-11-29); trade side is an aggressor proxy. Sample, source checks and limits: `research/decisions/2026-11-29-pmdata-exploratory-pipeline.md`.

Reproduce (raw from the private release `pmdata-exploratory-20261105-raw`):

```
pip install -r requirements-analysis.txt
python -m pmliq.pmdata configs/pmdata/exploratory-20261105.json --root RAW --manifest RAW/manifest.json   # needs PMDATA_API_KEY; skips cached files
PYTHONPATH=. python scripts/pmdata_explore.py configs/pmdata/exploratory-20261105.json --raw RAW --processed PROC --out output/pmdata-exploratory-20261105
```

## What it shows (descriptive)

- Reconstruction: 97.2% of 10-second states valid; 0.034% of 2.1M top-of-book checks mismatched and were invalidated until resync; no crossed states; 0.4% of states are stale (over 600 s since the last L2 row) and are not used for trade matching.
- 19 of 24 markets have two-sided Yes books; 5 long shots sit at the 0.001 floor with no bids.
- Most fee-frame markets quote at one tick (median spread 0.1¢, Q=100 cost 0.05¢); the no-fee frame (mostly geopolitics) is wider and more dispersed (median 0.1–1.2¢ by market).
- Market-equal means: effective spread 0.12¢ (fee frame, 8 markets with matched trades) vs 0.48¢ (no-fee frame, 11); 60 s price impact 0.03¢ vs 0.08¢, so most of the effective spread is realized by the liquidity provider at 10–300 s horizons in both frames.
- One fee-frame market (UCL Shakhtar Donetsk) has 99% of all trades (168,518 in two days at a one-tick spread).
- These frames differ in category, price level and tick size, so the contrast is not a fee comparison.

Figures: `figures/spread_by_market.png`, `figures/intraday_spread_depth.png`, `figures/cost_q100_vs_mid.png`, `figures/realized_vs_impact.png`.
