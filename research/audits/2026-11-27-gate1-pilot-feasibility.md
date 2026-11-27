# Gate 1 pilot feasibility audit — 2026-11-27

**Scope.** This audit evaluates only the original `public-20261121` 48-hour pilot against the three thresholds fixed in the [measurement-parameter decision](../decisions/2026-11-21-measurement-parameters.md). It reads immutable data-branch commit `7f926bf41ba95c566b5c196053b8b6a116b32c07`; roster SHA-256 `d6d220cb0f34dfa87d73e25efce809b9a9180fa9e487df7aebb3bde18afc8a04`. It uses timestamps, run coverage, trade keys, book validity and displayed share counts. It computes no spread, midpoint, markout, execution-cost or liquidity outcome values.

**Reproducibility.** The committed implementation is `pmliq/gate1_feasibility.py`. The machine-readable output is [`2026-11-27-gate1-pilot-feasibility.json`](2026-11-27-gate1-pilot-feasibility.json), SHA-256 `06af211f3598ec9c78cc09a97c7b6cdbe2e01d0758eda5f2f74db6aa881b3fe4`. The scanner read 394,083 pilot quote rows and the 11,684 distinct pilot fill keys previously established; 19,023 rows from runs without a pilot manifest remained excluded.

## Registered gate results

| Criterion | Result | Coverage evidence |
|---|---:|---|
| Matching: at least 30 of 60 markets with at least 50% of deduplicated fills having both the registered prevailing and horizon states | **FAIL** | 0 of 60 markets passed. Overall 3,423 of 11,684 fills had both states. |
| Cadence: median within-job REST interval at most 30 seconds for each collected token | **PASS** | 120 of 120 tokens covered; maximum within-job median was 20.719 seconds. |
| Executability: at least 30 of 60 markets with Q=100 fillable on displayed depth in at least 50% of valid book states | **PASS** | 57 of 60 markets passed under the literal either-side reading; the same 57 also passed the stricter both-sides sensitivity. Depth hidden by the pilot midpoint band was classified as unknown unless the band covered the side's full legal price range. |

**Gate 1 therefore fails exactly as registered.** The binding failure is matching.

## Failure decomposition

The pilot was duty-cycled: 33 run manifests are present (31 completed, one deadline, one stopped), with 15.214 capture-hours over a much longer calendar span. Of 11,684 distinct fills, 7,978 have trade times outside all manifest capture spans and 3,706 inside them. These outside-capture fills are real fills returned by trade backfill, but the pilot did not collect contemporaneous books through those planned gaps. They cannot satisfy the registered prevailing/horizon requirements and remain unmatched rather than being dropped.

A diagnostic restricted to fills inside capture spans is **not** the registered gate and does not change the result. It shows why the failure is specific to duty-cycled coverage rather than REST cadence: 3,423 of 3,706 inside-capture fills (92.4%) had both required states, and 55 of 58 markets with any inside-capture fills met the 50% diagnostic share. The remaining inside-capture misses include end-of-window horizon censoring (250 fills have a 120-second horizon extending past capture end), invalid books and intermittent collection gaps. This diagnostic must not be used to re-label Gate 1 as passed.

Other coverage facts relevant to feasibility:

- 20,536 of 394,083 quote rows were invalid for matching because they were missing, one-sided or crossed; they were counted, not repaired. Another 706 rows had empty retained sides only because midpoint-band trimming removed every level; their original best bid/ask showed valid two-sided books, so they remained valid states with unknown executable depth. Across all valid states, executable status was yes for 372,841 rows and unknown for 706 rows under the either-side reading. In the stricter both-sides diagnostic, 88 boundary-side rows with complete retained depth were confirmed insufficient, 812 remained unknown, and none were falsely classified as insufficient merely because midpoint-band retention was censored.
- Only 10 fills were clock-ambiguous under the one-clock-only diagnostic; the conservative two-clock prevailing rule was otherwise operational.
- Trade-poll coverage remained unknown for all 97,113 poll rows by design; 84 rows were possibly truncated. This is a completeness limitation for fill census, not a license to treat missing fills as zero activity.
- Three markets had zero valid two-sided book states in the scan, and one market had zero pilot fills. Zero-fill markets cannot demonstrate fill matching and were counted as not passing the market-level matching criterion.

## Interpretation boundary

The exact registered test fails because it evaluates all deduplicated pilot fills, including fills backfilled through planned no-book intervals. It would be a post-hoc weakening to redefine the gate around only inside-capture fills. The permissible use of the diagnostic is narrower: it supports the feasibility of fill-horizon measurement **inside future continuous capture windows**, while rejecting the 48-hour duty-cycled pilot as a primary fill-quality panel.

This audit does not inspect or report liquidity outcomes. It does not close Gate 0, does not evaluate treatment, and does not authorize use of the pilot for spread, cost or markout estimates.
