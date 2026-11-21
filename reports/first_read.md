# First read: fees and liquidity

Rows: fees=400, quotes=400, fills=19023; deduplicated fills=4887.
Collection runs: 4.

| Regime | Markets | Valid quotes | Mean spread | Mean depth ±1c (shares) | Unique trades | Mean size (shares) |
|---|---:|---:|---:|---:|---:|---:|
| fee-enabled | 44 | 320 | 0.004891 | 338554.121969 | 4286 | 1897.974008 |
| zero-fee | 6 | 48 | 0.005667 | 118163.167500 | 601 | 543.696460 |

## Signed trade/mid proxies (2-minute horizon)

| Regime | Pre-mid matches | Effective half-spread | Forward matches | Realized half-spread | Signed impact |
|---|---:|---:|---:|---:|---:|
| fee-enabled | 114 | 0.000643 | 92 | 0.000602 | 0.000076 |
| zero-fee | 1 | 0.005000 | 0 | NA | NA |

## Interpretation and limitations

Observed CLOB (maker base, taker base, token base) bps tuples: [('0', '0', '0'), ('1000', '1000', '1000')].
These are advertised base parameters, NOT measured charges. Gamma feesEnabled defines regimes; missing is unknown, not zero. Preserve feeSchedule: takerOnly, rate, exponent and rebates can override naive interpretation of identical maker/taker base fields.

Prices/spreads/impact are probability-price units (0–1), not bps. Depth is shares within absolute distance of mid, both sides summed above. Means are snapshot-weighted, not market-balanced. Two outcome books are correlated.

Sign is +1 BUY, −1 SELL, interpreted as trade direction, not proven aggressor identity. Effective = sign*(price−pre_mid); realized = sign*(price−future_mid); impact = sign*(future_mid−pre_mid). These are half-spreads, exclude fees/rebates, and effective = realized + impact on matched trades. Pre-mid must be observed at/before trade within 180 seconds. Forward mid is first observed at/after horizon within 180 seconds. Sparse snapshots are NOT tick-level prevailing quotes; no backwards-looking fill of missing mids.

Recent-trade windows are capped at the configured limit per market/run, not full history or a common time interval; trade counts are not activity rates. Repeated windows are deduplicated by composite hash; identical executions can collapse. No trade pagination or completeness claim. A short, high-volume-selected observational sample cannot identify causal effects of fees. Category, price, volatility, time-to-resolution and market selection confound comparisons. If only one regime or no forward matches exists, no between-regime or realized-spread conclusion is possible. Longer collection and controls are required. Fee regime uses collection time, not historical trade-time configuration. Failed endpoints produce missing observations.
