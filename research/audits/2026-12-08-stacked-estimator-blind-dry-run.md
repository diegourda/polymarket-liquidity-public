# Stacked reward-change estimator: blind build and synthetic dry run — 2026-12-08

**Mode:** pre-outcome engineering record. No reward-change event outcome data (books, spreads, depths, book-walk costs, fills, markouts or recovery statistics) were opened, and no private raw data were read. Every number below comes from a synthetic data-generating process and is **SYNTHETIC / BLIND DRY RUN — NOT REAL RESULTS**. No registered parameter, threshold, roster rule or contamination rule changed. Gate 0 and Gate 2 remain **OPEN**. The [identification card of 27 November](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) controls; the code operationalizes it.

Review independence is limited: implementation and review were done within one agent session, with no independent reviewer (AGENTS.md §1).

## What was built

| File | Role |
|---|---|
| `pmliq/stacked_event_study.py` | Panel contract, non-outcome screens, book-state measures, token/market aggregation, window contrasts, activation rule, cluster bootstrap, post-only descriptive blocks, blinding guard |
| `scripts/run_stacked_event_study.py` | `--synthetic` dry run (DGP, recovery checks, Monte Carlo); `--capture-dir` refused without `--unblind-approved` |
| `scripts/render_event_study_tables.py` | Watermarked LaTeX tables and event-time figure, written only under the synthetic output directory |
| `tests/unit/test_stacked_event_study.py` | 28 tests |
| `output/stacked-event-study-synthetic-dryrun/` | `summary.json` (deterministic), `event_time.csv`, `window_contrasts.csv`, `run_manifest.json`, `tables/`, `figures/` |

## Registered rules implemented

- **Primary rate events:** present in both snapshots, positive prior rate, unchanged max spread and min size, |Δrate| ≥ $25/day and ≥ 20% (`event_roster.rate_event`, reused). Cuts primary; increases secondary and never pooled.
- **Comparators:** unchanged program rules, |Δrate| < $5/day (`event_roster.stable_reward_market`), not treated, family disjoint from every primary rate-event candidate's family.
- **Metadata:** active, non-closed binary YES/NO, known `feesEnabled`, 24-hour volume ≥ 5,000 (`event_roster.binary_meta`).
- **Contamination:** no material change (`reward_watch.material`: ≥ $5/day or any max-spread/min-size move) in the 24 hours before L or after t0.
- **Frozen roster caps:** ≤ 20 treated, ≤ 3 per family, ≤ 40 comparators. Violations raise. The synthetic rosters are frozen with the real `event_roster.build_event_roster`.
- **Baseline:** the watcher snapshot of poll L only, with no fallback. Missing timing fails completeness, and baseline contamination seconds are reported.
- **Post window:** `[capture_start, capture_start + 60 min)`. A token-window is supported only if ≥ 75% of the 240 scheduled 15-second checkpoints have a valid two-sided uncrossed state. Unsupported windows are missing, never zero.
- **Primary outcome:** market mean over both tokens of side-averaged C(100), in price units before fees. Insufficient retained depth is distinct from insufficient displayed depth, and conditional cost support is reported.
- **Secondary book outcomes:** quoted spread, Q=100 fillability share, and displayed depth in the frozen reward band when measurable.
- **Estimate:** the unweighted mean of window treated-minus-comparator contrasts. A window needs ≥ 1 treated and ≥ 8 comparators.
- **Activation:** ≥ 24 clusters, ≥ 60 treated events, ≥ 12 families, ≥ 8 comparators per window, and complete lifecycle screens. Below the minimum, no estimate or bootstrap is computed and per-window magnitudes are nulled.
- **Decision target:** the 2 December 40-window target is reported (`meets_decision_target_40`), not enforced.
- **Inference:** 95% percentile bootstrap over event-window clusters, 10,000 replicates, seed 20261127, numpy `linear` percentiles. No wild-cluster or permutation inference is registered, so none is implemented.
- **Falsification and robustness:** pre-poll placebo (L−1 → L); sign separation; interior-mid [0.05, 0.95] sensitivity; retained-depth exhaustion shares; legacy-roster exclusion; program-rule events reported separately.
- **Fill measures:** effective spread, realized spread and price impact (λ, the adverse-selection component) at 120 s (primary) and 900 s, using the two-clock prevailing rule, 30 s tolerance, censoring when coverage ends or a gap falls before the matched horizon state (or, with no match, within the tolerance), and unmatched and censored fills kept in denominators. They are post-change descriptive group levels only, with no contrast and no interval.
- **Receipts:** taker and maker fee per share and the fee-inclusive effective half-spread are computed only where receipt columns are present. Null fees are never coerced to zero.
- **Resilience:** fixed-old-price, depleted-side resilience is secondary and descriptive. It reports incidence, depletion and censored shares, recovery-interval quartiles and recovery by 120 s. A pooled description needs ≥ 20 eligible depleted episodes per group across ≥ 8 windows.
- **Blinding:** any real capture path raises `BlindingError` before filesystem access unless `--unblind-approved` is given; even then the raw capture → panel builder raises `NotImplementedError`.

## Synthetic verification (seed 20261208)

**Tier 1, full fidelity.** The synthetic run has 43 windows: 40 normal, one stopped at 30 minutes, one left with 7 comparators, and one skipped at freeze. Two are flagged legacy. Each normal window has 20 treated and 40 comparators, and the run measures about one million synthetic book states per scenario.

Rosters were frozen with the registered rule, and injected exclusions are recovered exactly. With common random numbers, the effect and pre-trend scenarios differ from the null only by known shifts:

| Check | Expected | Observed |
|---|---|---|
| effect − null, cuts, C(100) | 0.005 | 0.005 |
| effect − null, cuts, spread | 0.010 | 0.010 |
| effect − null, cuts, fillability | 0 | 0 |
| effect − null, increases, C(100) | 0.005 | 0.005 |
| pretrend − null, cuts, placebo C(100) | 0.002 | 0.002 |
| pretrend − null, cuts, main C(100) | 0.002 | 0.002 |
| accounting = injection plan | exact | exact (empty diff) |

All differences are within 1e-9. In the pre-trend scenario, the placebo (0.00208, 95% CI [0.00195, 0.00222]) flags the divergence that biases the main contrast.

**Tier 2, Monte Carlo.** The Monte Carlo uses 1,000 replications of 40 windows, with 14 treated in families of ≤ 3 and 38 comparators per window. It runs the registered 10,000-replicate bootstrap through the module's own estimator code. Acceptance bands were fixed before the run:

| δ (price units) | Bias | MC SE | Reject H0 | Coverage | Pass |
|---|---|---|---|---|---|
| 0 | 1.8e-5 | 1.2e-5 | 0.062 | 0.938 | yes |
| 0.001 | −1.3e-5 | 1.3e-5 | 0.721 | 0.945 | yes |
| 0.005 | 8.4e-6 | 1.2e-5 | 1.000 | 0.945 | yes |

The null rejection rate of 6.2% at 40 clusters is consistent with the [power study](2026-11-29-stacked-power-simulation.md). That study found the percentile interval mildly anti-conservative.

**Tests.** `pytest -q tests/unit/test_stacked_event_study.py` passes 28 of 28. On this Windows checkout the full suite reports 223 failed, 307 passed and 40 errors. The 223 failures and 40 errors also occur on the untouched tree and are Windows-specific (for example, `os.stat_result.st_blocks` in `pmliq/pilot_io.py`). `ruff check` and `ruff format --check` are clean on the four new files. TeX is not installed on this machine, so `paper/manuscript/main.tex` was not compiled; no manuscript file was changed.

## Decisions needed before unblinding

These are implementation readings where the card is silent or ambiguous. The code takes the conservative reading listed; each needs confirmation or a dated pre-outcome decision record.

1. **Small-cluster inference.** Only the percentile cluster bootstrap is registered. Any wild-cluster or randomization correction must be added pre-outcome.
2. **Placebo threshold.** "Economically meaningful" divergence is not quantified. The output says `requires_decision_record` rather than passing automatically.
3. **Placebo sample.** It is taken literally: all stability-screened eligible markets with defined L−1 and L values. That can include windows whose post capture is unsupported (synthetic: 41 placebo clusters against 40 main). The alternative is to restrict it to the main-contrast sample.
4. **Per-outcome samples.** The 8-comparator rule and the activation minimums are evaluated per (direction, outcome, specification) sample, so sample composition can differ across outcomes. It is reported.
5. **Suppression below minimum.** If a direction's primary C(100) contrast is below the minimum, all of that direction's other estimates and descriptive magnitudes are suppressed. Comparator descriptives follow the cut primary.
6. **Incomplete lifecycle screens.** An incomplete lifecycle/news screen on any rostered market of a contributing window blocks activation rather than silently excluding the market.
7. **Both tokens required.** A market value needs both tokens defined.
8. **Cost support.** There is no minimum conditional cost support per token-window: one defined checkpoint per side suffices. Support is reported alongside, over each estimate's own sample (interior markets for the interior cell) and polls (prior and baseline for the placebo).
9. **Checkpoint slots.** Receipts are binned into 15-second slots from `capture_start`, and the first valid state per slot is used. Locked books count as invalid.
10. **Fillability.** The share excludes walks that exhaust retained levels from its denominator (reported separately).
11. **Band depth.** Band depth is the mean of the bid and ask side means. Measurability ignores the tick grid (conservative).
12. **Contamination pairs.** Any poll pair overlapping a 24-hour window counts. Absence from the rewarded list counts as a material change. Short poll coverage leaves the screen incomplete, and the market is excluded.
13. **Interior sensitivity.** Every token's baseline mid must lie in [0.05, 0.95].
14. **Fill measures.** They are restricted to book-supported token-windows (the excluded fill count is reported). Near-boundary fills are counted but kept out of aggregates.
15. **Resilience observation end.** Observation ends at the next same-side fill, a gap or coverage end. Gap and unknown-retained censoring are ineligible. The 8-cluster rule is applied per group.
16. **Program-rule events.** `event_roster` never rosters them, so no separate estimate is possible from current captures.
17. **Stopped windows.** The two stopped windows of 28–29 November hold 30 of 60 minutes, so they fail the 75% support rule under the 60-minute denominator. Confirm this is intended.
18. **Legacy windows.** The legacy generic-roster windows enter only through a `legacy_generic_roster` flag. Their eligibility from frozen rosters is not assessed here.
19. **Contamination threshold.** Baseline contamination seconds are reported, but no threshold is registered.
20. **Panel builder.** The real capture/watcher → panel builder is not implemented. It must be written against the private formats and reviewed independently. It should also enforce the 40-window target decision, which is only reported now.
