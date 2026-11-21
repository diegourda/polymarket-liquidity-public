# Measurement parameters for the manuscript and Gate 1 — 2026-11-21

**Disposition:** Decided by Poke under Diego's delegation ("do what you think is best"), 2026-11-21. Fixed before any pilot outcome (spread, mid, markout, cost) was computed or inspected. Recorded in [PR #10](https://github.com/diegourda/polymarket-liquidity/pull/10).
**Scope:** Measurement definitions only. Gate 0 remains OPEN; this record constructs no treatment or comparison and authorizes no result.

| Parameter | Primary | Secondary / robustness | Basis |
|---|---|---|---|
| Prevailing-book tolerance Δmax | 30 s | 180 s (legacy `docs/LOG_FORMAT.md` contract) | Two 15 s REST checkpoint intervals (post-job-2 pilot amendment); the [pilot red-flags audit](../audits/2026-11-21-pilot-red-flags.md) plans pre-trade mid coverage at 5/15/30 s |
| Markout horizon h | 120 s | 15 min | Legacy contract default |
| Horizon tolerance Δh | 30 s | — | Same cadence argument as Δmax; chosen by the drafting session, not in the delegated instruction |
| Reference order size Q | 100 shares | — | Earlier fixed-share designs ([fixed-share audit](../audits/2026-11-19-fixed-share-opportunities.md)) |

No future quote is used as a prevailing state. Unmatched fills stay null and are counted.

**Not decided here:** numeric Gate 1 feasibility thresholds (methods §Feasibility criteria). They remain open pending a dated decision before outcomes are inspected.
