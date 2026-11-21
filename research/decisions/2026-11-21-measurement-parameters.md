# Measurement parameters for the manuscript and Gate 1 — 2026-11-21

**Disposition:** Decided by Poke under Diego's delegation ("do what you think is best"), 2026-11-21. Fixed before any pilot outcome (spread, mid, markout, cost) was computed or inspected. Recorded in [PR #10](https://github.com/diegourda/polymarket-liquidity/pull/10).
**Scope:** Measurement definitions only. Gate 0 remains OPEN; this record constructs no treatment or comparison and authorizes no result.

| Parameter | Primary | Secondary / robustness | Basis |
|---|---|---|---|
| Prevailing-book tolerance Δmax | 30 s | 180 s (legacy `docs/LOG_FORMAT.md` contract) | Two 15 s REST checkpoint intervals (post-job-2 pilot amendment); the [pilot red-flags audit](../audits/2026-11-21-pilot-red-flags.md) plans pre-trade mid coverage at 5/15/30 s |
| Markout horizon h | 120 s | 15 min | Legacy contract default |
| Horizon tolerance Δh | 30 s | — | Same cadence argument as Δmax; chosen by the drafting session, not in the delegated instruction |
| Reference order size Q | 100 shares | — | Earlier fixed-share designs ([fixed-share audit](../audits/2026-11-19-fixed-share-opportunities.md)). Below the 1,000-share cap from Quant Research's cap-deviation check on job 1 quotes: with 10 retained levels, at most 1.5% of hypothetical walks at 1,000 shares lose depth, against 12% to 17% at 2,500 to 5,000 shares. This is an analysis check, not a repository rule. |

No future quote is used as a prevailing state. Unmatched fills stay null and are counted.

## Two-clock prevailing-state eligibility

**Disposition:** Decided by Poke under Diego's delegation on parameters, 2026-11-21: "Approved: adopt the clock rule as drafted. A book counts as pre-trade only if it precedes the trade on both the local and the exchange clock, and ambiguous matches are reported."

A prevailing state must satisfy both t_rx ≤ τ and t_bk < ⌊τ⌋, in addition to the validity and Δmax requirements. Here τ is the Data API trade time in whole seconds, t_rx is local receipt time, and t_bk is the CLOB book timestamp. Matches that pass on one clock but not the other are counted and reported as clock-ambiguous. Matching on either clock alone is a robustness check, not the primary rule.

Direct measurement of the collector's clock offset from pilot job 11 or 12 is planned, not done. Agreement between the Data API and CLOB clocks remains an unverified assumption; approval of the eligibility rule does not verify clock alignment.

## Gate 1 feasibility thresholds

Gate 1 passes only if all three hold:

1. **Matching:** in at least 30 of 60 roster markets, at least 50% of deduplicated fills have both a prevailing state within Δmax = 30 s and a horizon state at h = 120 s within Δh = 30 s.
2. **Cadence:** the median within-job interval between REST snapshots is at most 30 s for each collected token.
3. **Executability:** in at least 30 of 60 roster markets, an order of Q = 100 shares is fillable on displayed depth in at least 50% of valid book states.

If any fails, the executable-liquidity question is revised rather than measured with weaker proxies.
