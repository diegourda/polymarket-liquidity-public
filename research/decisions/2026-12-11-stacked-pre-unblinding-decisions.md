# Stacked reward-change event study: pre-unblinding decisions — 2026-12-11

**Mode:** pre-outcome analysis decision record. Written on 11 December 2026 UTC, **before any reward-change event outcome data were opened**. No real capture, watcher book, trade, fill, receipt, markout or recovery data were read, loaded or summarized for this record or its code change. Its only inputs are the registered identification card, earlier decision and audit records, the estimator code and tests, synthetic dry-run outputs, operational capture metadata already recorded in this repository (window lengths and stop reasons), and the review thread of PR #26. Every number in this record is either a registered parameter, a design or simulation figure from an earlier audit, or a **SYNTHETIC / BLIND DRY RUN** value.

**Disposition:** the six rules below are owner choices, given in the task brief of 11 December 2026. This record states each one, the options considered, the rule as implemented, its rationale and the exact code and test change. Gate 0 and Gate 2 remain **OPEN**. This record authorizes no outcome read and makes no claim about Polymarket.

**Registered parameters are unchanged.** These stay as registered in the [27 November identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) and the [40-window target decision](2026-12-02-stacked-target-40-windows.md):

- the $25/day and 20% large-rate thresholds;
- the 60-minute capture window;
- the 24-window minimum and 40-window target;
- Q = 100;
- the 95% percentile cluster bootstrap with 10,000 replicates and seed 20261127;
- 75% checkpoint support;
- every roster, comparator, contamination and activation rule.

No rule below changes a registered number. Rules 1, 2 and 6 settle readings the card leaves open. Rules 3, 4 and 5 confirm the conservative readings already implemented.

**Inputs read.** The task brief listed these inputs:

- [identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md);
- [blind dry-run audit](../audits/2026-12-08-stacked-estimator-blind-dry-run.md);
- [power simulation](../audits/2026-11-29-stacked-power-simulation.md);
- [40-window target decision](2026-12-02-stacked-target-40-windows.md);
- [capture global-stop decision](2026-11-29-capture-global-change-stop.md);
- `pmliq/stacked_event_study.py`, `scripts/run_stacked_event_study.py` and `tests/unit/test_stacked_event_study.py`;
- `research/STATUS.md`;
- the escalated Devin Review thread on PR #26 (comment 4847348574).

The brief also listed `research/decisions/2026-11-27-stacked-reward-change-event-study.md`, but **that file does not exist** in this repository at `main` (98c1c52). The card's companion records are the 2 December and 29 November decisions above.

## Summary

| # | Question | Rule | Code change |
|---|---|---|---|
| 1 | Placebo threshold | The placebo fails if \|placebo estimate\| > half the width of the main 95% CI for the same direction and outcome. The ratio and a pass/fail flag are reported. | `PLACEBO_RULE`, `placebo_check()`; `placebo_check` on every placebo cell and `placebo_status` on its main cell |
| 2 | Placebo sample | The placebo uses exactly the windows of the main contrast for the same direction and outcome. The synthetic run goes from 41 to 40 windows. | `run_study`: other windows get the reason `not_in_main_contrast` |
| 3 | Small-cluster correction | None is added. The registered percentile cluster bootstrap is kept. | none |
| 4 | Short windows | The 28–29 November windows (30 of 60 minutes) fail the 75% support rule. They are excluded and counted in sample accounting. | none (already implemented and tested) |
| 5 | Program-rule events | There is no separate estimate. Frozen rosters never include them. This is a stated limitation and a possible future study. | none (existing `program_rule` block) |
| 6 | Resilience minimum | The minimum applies per direction, each with its own comparator group. Resilience stays secondary and descriptive. | `_group_blocks`, `_resilience_block`; `resilience.directions` |

The pipeline version is bumped from `stacked-event-study-v1` to `stacked-event-study-v2` because rules 1, 2 and 6 change estimator output.

## Rule 1 — placebo threshold

**Question.** The card says that if the pre-poll placebo "shows economically meaningful pre-existing divergence, the main contrast is downgraded to descriptive event-time evidence". It does not quantify "economically meaningful". The shipped code therefore labelled every placebo `requires_decision_record` (audit item 2).

**Options considered.**

- *(a) Significance:* the placebo fails if its own 95% CI excludes zero. Rejected. A placebo change between two single watcher snapshots can be estimated much more tightly than the main contrast. In the synthetic null, the placebo CI is about one-fifth the width of the main CI. Under that rule, a divergence far too small to move the main estimate would still fail the check.
- *(b) Absolute threshold in outcome units* (for example 0.1 cent of C(100)). Rejected. No outcome-blind variance source exists to calibrate it (power-simulation audit, "Limitations"). It would also need a separate number for each outcome's units: price, shares and shares of fills.
- *(c) Relative to the main point estimate* (for example \|placebo\| > ½ \|main\|). Rejected. It ties the falsification check to the value it is meant to check. A main estimate near zero would fail any placebo, and a large main estimate would make the check lax.
- *(d) Relative to the main interval* (chosen). The placebo fails if its absolute estimate exceeds half the width of the main 95% CI.

**Rule.**

1. **Scope.** The check runs for each direction (cuts, increases) and each outcome (C(100), spread, fillable share, band depth). The placebo of (direction, outcome) is compared with the main 95% CI of the same direction and outcome. The interior and excluding-legacy specifications have no placebo of their own.
2. **Formula.** `half_width = (ci_high − ci_low) / 2` and `ratio = |placebo estimate| / half_width`. The placebo **fails iff \|placebo\| > half_width** (ratio > 1); equality passes. Every placebo cell reports `placebo_check` with `rule`, `main_ci_half_width`, `ratio`, `passed` and `interpretation`. The interpretation is one of `pass`, `fail_main_downgraded_to_descriptive` or `not_evaluable`.
3. **Consequence of failure (card text, unchanged).** The main contrast of that direction and outcome is descriptive event-time evidence only. It cannot be read as even associational evidence of a reward response without a new decision record. No re-specification may be used to rescue it.
4. **Not evaluable** *(implementation reading made by this record; conservative)*. The check is `not_evaluable` when the placebo or the main cell is not activated: below the registered minimum, or suppressed behind an unactivated primary. A `not_evaluable` check is **never a pass**: the main contrast then gets no associational reading either.
5. **Degenerate interval.** A zero-width main interval leaves the ratio undefined (`None`). The flag still comes from the direct comparison, so only a placebo of exactly zero passes.

**Reason.** The rule is scale-free across outcomes. It depends on the precision of the main contrast, not on its sign or size. In words, the placebo fails when the pre-existing divergence alone is larger than the main estimate's 95% margin of sampling error.

**Known limits.**

- The threshold widens as the main contrast gets noisier, so a noisy main contrast tolerates a larger absolute divergence.
- The rule ignores the placebo's own sampling noise. A true-null placebo could exceed the threshold by chance. That risk is small only if the placebo's interval is much narrower than the main interval, as it is in the synthetic DGP. The real-data ratio of the two widths is **UNKNOWN**.
- The eight checks (2 directions × 4 outcomes) are pre-specified screens, not a multiplicity-controlled family of tests. Interpretation centres on the primary cut-direction C(100) check.
- **A pass does not show that the main contrast is free of pre-trend.** Take a barely significant main estimate, about equal to its CI half-width. A placebo of 0.9 × half-width passes, yet it is about 90% of that estimate. Any write-up must report the placebo estimate beside the main estimate, not only the flag.
- The placebo spans a single watcher poll interval (L−1 → L). That is a different horizon from the main contrast (L → the 60-minute post window), and it cannot detect a curved pre-trend.
- A failure downgrades only its own (direction, outcome). Other outcomes' main contrasts keep their reading, under their own placebo checks.

**Code.** `pmliq/stacked_event_study.py`:

- adds `PLACEBO_RULE` and `placebo_check(placebo, main)`;
- `run_study` attaches `result["placebo_check"]` to each placebo cell, replacing `placebo_interpretation = "requires_decision_record"`;
- the main cell of the same direction and outcome carries `placebo_status`, the same interpretation, because the downgrade acts on the main contrast.

`scripts/render_event_study_tables.py`: the placebo/balance table gains *Ratio* and *Placebo* (pass/fail/n/e) columns, and its caption now states the rule. The main table gains a *Placebo* column on its main rows.

**Tests.**

- `test_placebo_threshold_is_half_the_main_ci_width`:
  - exact pass at ratio 1.0 for both signs;
  - fail at half-width + 1e-12 and at ratio 1.5;
  - `not_evaluable` without a placebo estimate or a main interval;
  - the degenerate-interval case.
- `test_placebo_flags_follow_the_synthetic_scenarios`: the cut-direction C(100) placebo passes in the null and effect scenarios and fails in the injected pre-trend scenario. The reported ratio equals \|placebo\| / half-width, and the main cell's `placebo_status` matches the check.
- `test_below_minimum_study_reports_counts_only`: the forbidden-key walk now also requires `ratio`, `main_ci_half_width` and `passed` to be null below the minimum, and the check is `not_evaluable`.

## Rule 2 — placebo sample

**Question.** The shipped placebo used every stability-screened eligible market with defined L−1 and L values, in every dispatched window (audit item 3). That set includes windows whose post-change capture is unsupported. In the synthetic run this gave 41 placebo windows against 40 main windows. The extra window is the one stopped at 30 minutes.

**Options considered.**

- *(a) Literal reading* (as shipped). Rejected. The falsification evidence would then come partly from windows that contribute nothing to the estimate it is meant to check.
- *(b) Exactly the main-contrast windows* (chosen).
- *(c) Exactly the main-contrast markets* (markets with a defined post-change value). Not chosen. The owner choice restricts clusters, not markets. Inside a retained window, the card's own placebo text ("markets satisfying the stability screen") governs.

**Rule.**

1. For each direction and outcome, the placebo cell is built only from the windows that contribute to the main contrast of the **same direction and outcome**. Every other dispatched window is non-contributing with reason `not_in_main_contrast`. Non-dispatched windows keep `not_dispatched`.
2. Inside a retained window, the placebo market set is unchanged. It is every screened-eligible market with defined L−1 and L values, whether or not its post-change value is defined. This reading is confirmed as implemented.
3. Placebo windows are therefore a subset of main windows. A main window that cannot form a placebo contrast is reported by reason, for example fewer than 8 comparators with a defined L−1 value. The main sample is never re-sampled to match the placebo.
4. The placebo cell still needs the registered activation minimums: 24 clusters, 60 treated events, 12 families, 8 comparators per window and complete lifecycle screens. Otherwise rule 1 makes the check `not_evaluable`.

**Reason.** The placebo exists to falsify the main contrast, so it should test pre-existing divergence in the clusters that make up that contrast. Rule 1 compares the placebo with the main interval, and that comparison is like-for-like only on the same clusters.

**Known limit.** The window set is conditioned on which windows contribute to the main contrast, and that depends on post-change measurability. The placebo therefore inherits any selection into the main sample. That is the intent here, a check of the sample actually estimated, but it is not a test of the full dispatched sample.

**Code.** `run_study` collects the main cell's contributing windows before evaluating the placebo. The main cell is always evaluated first in its evaluation order. Windows outside that set get `WindowCell(..., forced_reason="not_in_main_contrast")`. Conditional cost support follows automatically, because it is computed over the placebo cell's contributing windows.

**Tests.** `test_placebo_uses_exactly_the_main_contrast_windows` checks four things:

- for every outcome, the cut placebo's contributing windows equal the main cell's, with equal cluster counts;
- the non-contributing reasons are `not_dispatched: 1` and `not_in_main_contrast: 2` (the stopped window and the 7-comparator window);
- the stopped window still has defined L−1 → L changes for at least one treated market and at least 8 comparators, so only the restriction removes it;
- with the restriction disabled, the test fails (checked by mutation, not committed).

## Rule 3 — small-cluster correction

**Question.** Only the 95% percentile cluster bootstrap is registered (audit item 1). Should a wild-cluster, randomization or small-sample-corrected interval be added before unblinding?

**Options considered.**

- *(a) Keep only the registered percentile cluster bootstrap* (chosen).
- *(b) Add a wild cluster bootstrap* (Rademacher or Webb weights) on the window contrasts.
- *(c) Add randomization or permutation inference over windows.*
- *(d) Add a t-based interval with a CR2 / Bell–McCaffrey small-sample correction.*

**Rule.** No correction is added. The registered interval is the only interval reported for the pooled window contrast.

**Reason.**

- At the planned read size of about 40 contributing windows, the evidence supports the registered interval.
- In the [power simulation](../audits/2026-11-29-stacked-power-simulation.md), the percentile interval rejects 5% to 9% of the time under the null at 24 or more clusters (nominal 5%).
- At 24 clusters it has 80% power only for effects of about 0.4 SD. Detecting 0.3 SD at 80% power needs about 40 to 48 clusters.
- The [40-window decision](2026-12-02-stacked-target-40-windows.md) therefore sets the first read at about 40 contributing windows.
- The [blind dry-run](../audits/2026-12-08-stacked-estimator-blind-dry-run.md) Monte Carlo has 1,000 replications at 40 clusters with the registered 10,000-draw bootstrap. It gives:

| δ (price units) | Null rejection | Coverage |
|---|---|---|
| 0 | 6.2% | 93.8% |
| 0.001 | — | 94.5% |
| 0.005 | — | 94.5% |

A second inferential procedure would add a forking path without a measured need at that cluster count.

**Stated caveat.** The interval is mildly anti-conservative. The 6.2% null rejection is about 1.7 Monte Carlo standard errors above the nominal 5%. The standard error is about 0.69 points at a true 5% with 1,000 replications. Below about 20 clusters it is clearly anti-conservative: 10% to 13% rejection at 8 clusters in the power simulation. Any write-up must call it the registered percentile interval with simulated near-nominal coverage at about 40 clusters, not an exact interval. If the read happens with materially fewer than 40 contributing windows, this rule must be revisited by a new pre-outcome record.

**Code / tests.** None. `cluster_bootstrap_ci` and `test_bootstrap_matches_manual_and_is_deterministic` are unchanged.

## Rule 4 — short windows

**Question.** The two treated/comparator capture windows of 28 and 29 November stopped after 30 of their 60 minutes on the collector's former global change stop: `rwc-20261128T0857Z` and `rwc-20261129T0851Z` ([decision](2026-11-29-capture-global-change-stop.md); operational metadata only). Do they fail the 75% support rule (audit item 17)?

**Options considered.**

- *(a) Confirm exclusion under the registered 60-minute denominator* (chosen).
- *(b) Prorate support to the captured 30 minutes.* Rejected: this would change the registered 60-minute window after the fact and make those post windows non-comparable with the rest.
- *(c) Use the windows in a 30-minute sensitivity analysis.* Rejected: not registered.

**Rule (confirmed as implemented).**

1. Support is measured against the 240 scheduled 15-second checkpoints of `[capture_start, capture_start + 60 min)`. A window with coverage ending at 30 minutes can have at most 120 supported slots (50% < 75%), so every token-window in it is unsupported.
2. Unsupported token-windows are missing: never zero, never forward-filled. These windows contribute no market value to any main book contrast. Under rule 2 they cannot enter any placebo, and they add no fill or resilience description, both of which are restricted to supported token-windows.
3. They count as dispatched but non-contributing windows and do not count toward the 40-window target. Sample accounting shows them in:
   - the cell reasons;
   - `accounting.tokens.post.unsupported`;
   - `fills_in_unsupported_token_windows`.

**Requirement on the real-data builder (next PR).** It must take `coverage_end` from the recorded stop time of each window (STOP.json / run manifest), never from the configured `end_utc`. It must also list both windows by id, with their stop reason, in the window accounting.

**Code / tests.** None. `test_support_threshold_and_ignored_states` already pins the case: a window with `coverage_end = capture_start + 1800 s` and a valid state in every reachable slot has 120 supported slots and is unsupported.

## Rule 5 — program-rule events

**Question.** The card calls rate-unchanged max-spread or min-size changes program-rule events, "secondary, separately reported". It lists "program-rule events: report max-spread/min-size changes separately" among its robustness checks. The frozen roster rule (`pmliq.event_roster.build_event_roster`) selects only primary rate-event treated markets and stable comparators. Program-rule events are therefore never rostered and never receive a continuous post-change capture (audit item 16).

**Options considered.**

- *(a) No separate estimate in this study; record the gap as a limitation* (chosen).
- *(b) Change the roster rule to capture program-rule events.* Rejected for this study: it would change the capture design during collection and spend capture budget on an estimand without its own identification card.
- *(c) Estimate from watcher snapshots alone.* Rejected: there is no continuous post-change window, which the card's measurement section requires.

**Rule.**

1. This study produces no program-rule estimate. The output reports the gap explicitly: `accounting.program_rule.status = "not_in_frozen_rosters"`, `count = 0`, plus the number of rostered markets whose max spread or min size moved. Those markets are excluded from treated and comparator groups by the existing screens.
2. Any max-spread or min-size move inside the ±24-hour windows remains a material-change contamination exclusion, unchanged.
3. Every write-up must state that the study says nothing about max-spread or min-size changes. Program-rule events are a possible future study that would need its own identification card and roster rule. This is a stated limitation, not a silent omission.

**Code / tests.** None. The existing `program_rule` accounting block is unchanged. Its status is asserted in `test_placebo_flags_follow_the_synthetic_scenarios`.

## Rule 6 — resilience minimum

**Question.** The card activates "a pooled treated/comparator resilience description … only with at least 20 eligible depleted episodes in each group across at least 8 independent event-window clusters". The shipped code tested that minimum jointly over three groups: cut treated, increase treated and all comparators. An absent or sparse increase sample therefore vetoed a qualifying cut/comparator description. The PR #26 review escalated this reading (comment 4847348574): "whether 'each group' … means all three groups jointly … or each treated direction with its comparator".

**Options considered.**

- *(a) Joint minimum over all three groups* (as shipped). Rejected. It only ever over-suppresses, but it lets the secondary increase sample control the primary cut description. That contradicts the card's sign-separation rule.
- *(b) Per direction, sharing one comparator group pooled over all windows.* Rejected. The comparators would not be contemporaneous with the treated markets they describe.
- *(c) Per direction, each with its own comparator group* (chosen).

**Rule.**

1. **Groups.** For each direction separately, the treated group is the eligible treated markets of that direction. Its comparator group is the eligible comparators in the windows that hold at least one eligible treated market of that direction. Resilience groups are not restricted to windows that contribute to the primary contrast; that matches the shipped treated-group definition.
2. **Primary gate first.** The direction's primary C(100) gate still applies first. If that primary contrast is not activated, both blocks are `suppressed_primary_below_registered_minimum` and carry coverage counts only.
3. **Minimum.** Otherwise, the treated group and the comparator group must each have at least 20 eligible depleted episodes across at least 8 distinct windows. If so, the pair is `activated` and gains:
   - window-equal depletion and censored shares;
   - interval-censored recovery-time quartiles.

   If not, the pair is `infeasible_descriptive_coverage_only`.
4. **Output.** The output is `resilience.directions.{cut,increase}.{status, treated, comparator}`. The former top-level `resilience.status` and `resilience.groups` are removed.
5. **Status unchanged.** Resilience stays a secondary post-change description, with no treated-minus-comparator contrast, no interval and no causal reading. Episode eligibility and observation-end rules are unchanged (audit item 15).

**Reason.** Cuts and increases are never pooled (card, sign separation), and comparators are defined within event windows. The comparator group that describes a direction is therefore the comparators observed alongside that direction's treated markets.

**Known limit.** In windows that hold both cuts and increases, the same comparators appear in both directions' comparator groups, so the two descriptions are not independent. The groups are also not restricted to windows that contribute to the primary contrast.

**Code.** `_group_blocks` evaluates `resilience_status` once per direction on `{treated, comparator}`. The new `_resilience_block` reports markets, windows, eligible episodes, windows with episodes and resilience counts. `_window_equal_means` is factored out and also used for the fill and receipt blocks. The unused `recovery_interval_seconds` on fill and receipt blocks is dropped.

**Tests.**

- `test_resilience_minimum_is_per_direction_with_own_comparators`:
  - cuts with 24 episodes in 8 windows activate for both their treated and comparator groups;
  - the comparator groups follow each direction's windows (8 vs 2 markets);
  - increases with 60 episodes in only 2 windows stay infeasible without vetoing cuts;
  - an unactivated increase primary suppresses only increases.
- `test_gated_groups_are_reported_when_primary_activated`: this is the PR #26 cut-only fixture. The cut pair is now `activated` with magnitudes, and increases are suppressed.
- `test_below_minimum_study_reports_counts_only`: both direction pairs are suppressed with no magnitudes.
- `test_resilience_activation_needs_twenty_episodes_in_eight_windows`: unchanged thresholds, now on a treated/comparator pair.

## Other implementation readings in the dry-run audit

Each of the 20 "Decisions needed before unblinding" in the [dry-run audit](../audits/2026-12-08-stacked-estimator-blind-dry-run.md) is marked below.

| Audit item | Reading | Disposition |
|---|---|---|
| 1. Small-cluster inference | Percentile cluster bootstrap only. | **Confirmed as implemented** (rule 3). |
| 2. Placebo threshold | `requires_decision_record`. | **Changed by this record** (rule 1). |
| 3. Placebo sample | All stability-screened markets with defined L−1, L, in all dispatched windows. | **Changed by this record** (rule 2): main-contrast windows only. The within-window market set is confirmed as implemented. |
| 4. Per-outcome samples | The 8-comparator rule and activation minimums are evaluated per (direction, outcome, specification). Composition can differ across outcomes and is reported. | **Confirmed as implemented.** Rules 1 and 2 are also per outcome. |
| 5. Suppression below minimum | If a direction's primary C(100) contrast is below minimum, all of that direction's other estimates and descriptive magnitudes are suppressed. Comparator descriptives follow the cut primary. | **Confirmed as implemented** for estimates and for the fill and receipt blocks. **Changed by this record** for resilience only: each direction's comparator group follows that direction's primary (rule 6). Increase-window comparator resilience can therefore be described when the increase primary is activated and the cut primary is not. **Flagged, not changed:** suppressed resilience blocks still emit resilience outcome counts (see Limits). |
| 6. Incomplete lifecycle screens | An incomplete screen on any rostered market blocks activation of every cell that window contributes to. | **Confirmed as implemented.** |
| 7. Both tokens required | A market value needs both tokens defined. | **Confirmed as implemented.** |
| 8. Cost support | No minimum conditional cost support per token-window; one defined checkpoint per side suffices. Support is reported per cell over that cell's own sample. | **Confirmed as implemented.** |
| 9. Checkpoint slots | Receipt times are binned into 15-second slots from `capture_start`; the first valid state per slot is used; locked books are invalid. | **Confirmed as implemented.** |
| 10. Fillability | Walks that exhaust retained levels are excluded from the denominator and reported separately. | **Confirmed as implemented.** |
| 11. Band depth | Mean of the bid- and ask-side means; measurability ignores the tick grid. | **Confirmed as implemented.** |
| 12. Contamination pairs | Any poll pair overlapping a 24-hour window counts. Absence from the rewarded list is a material change. Short poll coverage leaves the screen incomplete and excludes the market. | **Confirmed as implemented.** |
| 13. Interior sensitivity | Every token's baseline mid must lie in [0.05, 0.95]. | **Confirmed as implemented.** |
| 14. Fill measures | Restricted to book-supported token-windows, with the excluded fill count reported. Near-boundary fills are counted but kept out of aggregates. | **Confirmed as implemented.** |
| 15. Resilience observation end | Ends at the next same-side fill, a gap or coverage end. Gap and unknown-retained censoring are ineligible. The 8-cluster rule applies per group. | Observation-end and eligibility rules **confirmed as implemented**. The grouping is **changed by this record** (rule 6: per direction, own comparators). |
| 16. Program-rule events | Never rostered; no separate estimate. | **Confirmed as implemented** (rule 5), now a stated limitation. |
| 17. Stopped windows | 30 of 60 minutes fail the 75% rule under the 60-minute denominator. | **Confirmed as implemented** (rule 4). |
| 18. Legacy windows | The 26–27 November generic-roster windows enter only through `legacy_generic_roster`, with an excluding-legacy sensitivity. Their eligibility from frozen rosters is not assessed by the estimator. | **Confirmed as implemented.** The builder must assess them from settings and roster metadata only, before any outcome read. |
| 19. Contamination threshold | Baseline contamination seconds are reported, with no exclusion threshold. Missing timing fails completeness. | **Confirmed as implemented** (report only, as the card requires). |
| 20. Panel builder | The real capture/watcher → panel builder is not implemented and is guarded by `BlindingError` / `NotImplementedError`. The 40-window target is reported, not enforced. | **Confirmed as implemented.** The builder is out of scope here. It is the next PR, needs independent review, and must enforce the 40-window target. |

## Synthetic dry run: before and after

All values below are **SYNTHETIC / BLIND DRY RUN — NOT REAL RESULTS** (default seed 20261208).

**Headline recovery is unchanged.** These are the exact-recovery checks of the full dry run: 43 windows, 40 of them normal, with common random numbers across scenarios.

| Check | Expected | Before (v1, 8 Dec) | After (v2) |
|---|---|---|---|
| effect − null, cuts, C(100) | 0.005 | 0.005 | 0.005 |
| effect − null, cuts, spread | 0.010 | 0.010 | 0.010 |
| effect − null, cuts, fillability | 0 | 0 | 0 |
| effect − null, increases, C(100) | 0.005 | 0.005 | 0.005 |
| pretrend − null, cuts, placebo C(100) | 0.002 | 0.002 | 0.002 |
| pretrend − null, cuts, main C(100) | 0.002 | 0.002 | 0.002 |
| accounting = injection plan | exact | exact | exact |

Every absolute error is 0, within the 1e-9 tolerance. The Tier 2 Monte Carlo block is identical, because it calls `evaluate_cell` directly. The following are also identical:

- every main, interior and excluding-legacy estimate, interval and cluster count;
- the balance, fill and receipt blocks;
- all non-placebo accounting.

**What changed: the placebo sample (rule 2).**

- Placebo clusters drop from 41 to 40 in every scenario, direction and outcome, and now equal the main contrast's 40. The stopped window (`SYN-W40`) and the 7-comparator window (`SYN-W41`) are now `not_in_main_contrast`; the latter was previously `fewer_than_8_comparators`.
- Placebo estimates move slightly. The cut-direction C(100) placebo is 8.01e-5 → 8.81e-5 in the null scenario. In the pre-trend scenario it is 0.00208 [0.00195, 0.00222] → 0.00209 [0.00195, 0.00223].
- The placebo's conditional cost support moves from prior 0.9908 / baseline 0.9391 to 0.9905 / 0.9374.
- In `window_contrasts.csv`, 48 rows differ from a rerun of `main` in the same environment: the placebo rows of `SYN-W40` and `SYN-W41` (3 scenarios × 2 directions × 4 outcomes × 2 windows). Nothing else differs.
- The git diff against the checked-in 8 December file also shows 65 rows that differ by at most 1e-12. That is pre-existing floating-point drift between the environment that produced the 8 December file and the pinned `.venv` (numpy 2.1.3) used here. A rerun of `main` in this environment reproduces `summary.json` and `event_time.csv` byte for byte (after LF normalization) and shows the same 65-row drift.

**What changed: the placebo check (rule 1).** Each cell shows the ratio and flag (ratio > 1 fails).

| Direction | Outcome | null | effect | pretrend |
|---|---|---|---|---|
| cut | C(100) | 0.12 pass | 0.12 pass | 2.80 **fail** |
| cut | spread | 0.07 pass | 0.07 pass | 2.77 **fail** |
| cut | fillable share | 0.19 pass | 0.19 pass | 0.19 pass |
| cut | band depth | 1.09 **fail** | 0.82 pass | 0.78 pass |
| increase | C(100) | 0.22 pass | 0.22 pass | 2.40 **fail** |
| increase | spread | 0.20 pass | 0.20 pass | 2.48 **fail** |
| increase | fillable share | 0.54 pass | 0.54 pass | 0.54 pass |
| increase | band depth | 1.19 **fail** | 0.85 pass | 0.38 pass |

**Reading the table.**

- The injected pre-trend widens treated half-spreads by 2 ticks at L (and 4 at post). The check flags it for C(100) and spread in both directions, as intended. The shift does not touch fillability by design.
- **The null-scenario band-depth failures are a known artifact of the synthetic DGP, not a misfire of the rule.** The mechanism can be checked in the committed DGP: the `comp_thin_baseline` tag in `scripts/run_stacked_event_study.py` (`snapshots`, `thin_book`). The figures in the rest of this item come from a synthetic-only diagnostic that is not committed. They are **SUPPORTED**, not reproducible from committed artifacts. To exercise retained-depth handling, the DGP gives 80 rostered comparators a thin, truncated *baseline* book (`comp_thin_baseline`). For the 43 of them with measurable band depth in contributing cut windows, baseline depth is about 230 shares below both L−1 and post. Dropping them moves the null cut band-depth placebo from 8.28 [3.95, 12.72] to 1.19 [−2.24, 4.75].
- The same baseline-only artifact biases the null main band-depth contrast: cut −7.49 [−15.04, 0.12]. Flagging it is therefore the correct outcome.
- In the effect scenario the same placebo passes (ratio 0.82). That is only because the effect widens the main band-depth interval (half-width 10.04 against 7.58). This illustrates rule 1's stated limit: a noisier main contrast tolerates a larger absolute divergence.

**What changed: resilience (rule 6).** In the full dry run every synthetic window holds both cuts and increases, and every group already met the minimum under the joint rule. The synthetic resilience numbers are therefore unchanged:

- the treated blocks are identical;
- each direction's comparator group is all 1,487 eligible comparator market-windows, with 39,282 eligible episodes across 41 windows, identical to the former pooled block.

The rule's effect shows in the cut-only test fixture: the cut pair is now activated, where before the absent increase sample suppressed it.

## Limits and review independence

- These rules settle implementation readings only. They do not close Gate 0 or Gate 2 and do not authorize unblinding. Lifecycle, news and interference screens, data rights and the builder's independent review are still required before any outcome read.
- The owner made the six choices. The agent wrote this record and the code in one session and also reviewed them, so independence is limited (AGENTS.md §1). A second agent instance in the same session, which did not write the code, ran a read-only adversarial review. It found no blocker. Its design objections to rules 1, 2 and 6 are recorded as known limits above, and its schema finding led to the main cell's `placebo_status`. That review is not an independent human review. An independent reviewer should check the rules against the card before the builder PR.
- **Open item for the owner, not changed here** (pre-existing, outside the six rules). When a direction is suppressed or below its minimum, `_resilience_block` still emits that group's resilience outcome counts. These include recovered, not-depleted and censored episodes and recovery-by-120 s yes/no counts, as the shipped code did. They describe more than collection coverage. During accumulation, the [40-window decision](2026-12-02-stacked-target-40-windows.md) (consequence 2) allows only counts of dispatched, skipped, failed-screen and contributing windows. A dated pre-outcome decision should restrict suppressed resilience blocks to coverage counts before the real-data builder runs on captures.
- Rule 1's threshold is calibrated to the main interval's width, not to the placebo's own noise. Its false-failure rate under a true null is **UNKNOWN** for real data.
