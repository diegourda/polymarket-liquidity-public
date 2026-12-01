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

**22 November 2026 measurement-status update:** Start/end NTP measurement is now VERIFIED for job 11, run `4b43ebb31c5e4e22ba8e7dd0eacf5f71`, on logger commit `cccb1afde2948e79b6a4b90e362ab098d384859b`. See its [immutable data-branch manifest](https://github.com/diegourda/polymarket-liquidity-data/blob/5c8be50f8e1064b5b6a751b04c4ec80f4196c9fd/data/run_manifests/4b43ebb31c5e4e22ba8e7dd0eacf5f71.json), `clock_diagnostics`, corroborated by the [start runs record](https://github.com/diegourda/polymarket-liquidity-data/blob/5c8be50f8e1064b5b6a751b04c4ec80f4196c9fd/data/runs/date=2026-11-22/4b43ebb31c5e4e22ba8e7dd0eacf5f71-00000001-8f4d2e48.csv.gz) and [final runs record](https://github.com/diegourda/polymarket-liquidity-data/blob/5c8be50f8e1064b5b6a751b04c4ec80f4196c9fd/data/runs/date=2026-11-22/4b43ebb31c5e4e22ba8e7dd0eacf5f71-00000597-11803b8a.csv.gz). Manifest SHA-256: `1b8f6c27ecd225949d1713ce74e1123cc9e1545832329895824d39e4f80486f2`. Records were read with `git ls-tree`/`git show`, without checking out data or recomputing pilot outcomes. Claims CLK-01 through CLK-04 in `research/claim_evidence.csv` map the offsets and limitations.

Jobs 1–10 have no measured offset. From job 11 onward, NTP endpoints are reported and may help bound ambiguity; HTTP Date headers are coarse one-second checks, not the offset measure. Truncation alone has expected mean bias about −0.5 s under uniform subsecond phase, not a measured correction. Only two points per job are observed, so intra-job excursions are not ruled out. The two-clock conservative rule remains primary for **all jobs**; offsets do not replace it or correct timestamps. Agreement between the Data API and CLOB clocks remains an unverified assumption: NTP estimates local offset against time servers, not exchange-clock agreement, and unauthenticated NTP and asymmetric paths limit interpretation.

## Gate 1 feasibility thresholds

Gate 1 passes only if all three hold:

1. **Matching:** in at least 30 of 60 roster markets, at least 50% of deduplicated fills have both a prevailing state within Δmax = 30 s and a horizon state at h = 120 s within Δh = 30 s.
2. **Cadence:** the median within-job interval between REST snapshots is at most 30 s for each collected token.
3. **Executability:** in at least 30 of 60 roster markets, an order of Q = 100 shares is fillable on displayed depth in at least 50% of valid book states.

If any fails, the executable-liquidity question is revised rather than measured with weaker proxies.
