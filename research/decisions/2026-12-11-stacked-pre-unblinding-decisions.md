# Stacked reward-change event study: pre-unblinding decisions — 2026-12-11

**Mode:** pre-outcome analysis decision record. Written on 11 December 2026 UTC, **before any reward-change event outcome data were opened**. No real capture, watcher book, trade, fill, receipt, markout or recovery data were read, loaded or summarized for this record or its code change. Its only inputs are the registered identification card, earlier decision and audit records, the estimator code and tests, synthetic dry-run outputs, operational capture metadata already recorded in this repository (window lengths and stop reasons), and the review thread of PR #26. Every number in this record is either a registered parameter, a design or simulation figure from an earlier audit, or a **SYNTHETIC / BLIND DRY RUN** value.

**Disposition:** the six rules below are owner choices, given in the task brief of 11 December 2026. This record states each one, the options considered, the rule as implemented, its rationale and the exact code and test change. Later the same day, after an adversarial review and still before any outcome data were opened, the owner made three amendments. Rule 1 was tightened. Suppressed resilience blocks were limited to window counts (rule 6). Then everything a suppressed or below-minimum direction prints was limited to its status, window counts, screen market counts and pre-change cost support (owner amendment A, after rule 6). All three are folded in and marked where they apply. Gate 0 and Gate 2 remain **OPEN**. This record authorizes no outcome read and makes no claim about Polymarket.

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
| 1 | Placebo threshold | The placebo passes only if the main 95% CI excludes zero and \|placebo\| is under both half the main CI half-width and half of \|main estimate\|. A zero or non-significant main makes it uninformative. Both ratios and the flag are reported. | `PLACEBO_RULE`, `placebo_check()`; `placebo_check` on every placebo cell and `placebo_status` on its main cell |
| 2 | Placebo sample | The placebo uses exactly the windows of the main contrast for the same direction and outcome. The synthetic run goes from 41 to 40 windows. | `run_study`: other windows get the reason `not_in_main_contrast` |
| 3 | Small-cluster correction | None is added. The registered percentile cluster bootstrap is kept. | none |
| 4 | Short windows | The 28–29 November windows (30 of 60 minutes) fail the 75% support rule. They are excluded and counted in sample accounting. | none (already implemented and tested) |
| 5 | Program-rule events | There is no separate estimate. Frozen rosters never include them. This is a stated limitation and a possible future study. | none (existing `program_rule` block) |
| 6 | Resilience minimum | The minimum applies per direction, each with its own comparator group. A suppressed direction prints screen counts only (amendment A). Resilience stays secondary and descriptive. | `_group_blocks`, `_resilience_block`; `resilience.directions` |
| A | Suppressed-direction output (owner amendment) | A suppressed or below-minimum direction prints only its status, window counts, screen market counts and pre-change cost support. | `_suppressed_cell`, `_screen_counts`; per-group `accounting.tokens` |

The pipeline version is bumped from `stacked-event-study-v1` to `stacked-event-study-v2` because rules 1, 2 and 6 and amendment A change estimator output.

## Rule 1 — placebo threshold

**Amendment.** The first draft of this rule, in PR #38 as opened, failed the placebo only when \|placebo\| exceeded the main CI half-width. The owner tightened it on 11 December 2026, after the adversarial review and still before any outcome data were opened. The rule below is the one in force; the first draft appears as option (d).

**Question.** The card says that if the pre-poll placebo "shows economically meaningful pre-existing divergence, the main contrast is downgraded to descriptive event-time evidence". It does not quantify "economically meaningful". The shipped code therefore labelled every placebo `requires_decision_record` (audit item 2).

**Options considered.**

- *(a) Significance:* the placebo fails if its own 95% CI excludes zero. Rejected. A placebo change between two single watcher snapshots can be estimated much more tightly than the main contrast. In the synthetic null, the placebo CI is about one-fifth the width of the main CI. Under that rule, a divergence far too small to move the main estimate would still fail the check.
- *(b) Absolute threshold in outcome units* (for example 0.1 cent of C(100)). Rejected. No outcome-blind variance source exists to calibrate it (power-simulation audit, "Limitations"). It would also need a separate number for each outcome's units: price, shares and shares of fills.
- *(c) Relative to the main point estimate alone* (for example \|placebo\| > ½ \|main\|). Not adopted on its own. A main estimate near zero would fail almost any placebo.
- *(d) Relative to the main interval alone* (the first draft: fail iff \|placebo\| > half-width). Not adopted on its own. It passes a placebo almost as large as a barely significant main estimate: about 0.9 × half-width, or about 90% of that estimate.
- *(e) Both margins, at half strength, for an informative main only* (chosen by the owner). This combines (c) and (d) so that each covers the other's weakness. A main estimate of zero, or one whose CI includes zero, makes the check uninformative rather than a pass or a fail.

**Rule.**

1. **Scope.** The check runs for each direction (cuts, increases) and each outcome (C(100), spread, fillable share, band depth). The placebo of (direction, outcome) is compared with the main estimate and main 95% CI of the same direction and outcome. The interior and excluding-legacy specifications have no placebo of their own.
2. **Quantities.**
   - `half_width = (ci_high − ci_low) / 2`;
   - `ratio = |placebo| / half_width`;
   - `ratio_to_estimate = |placebo| / |main estimate|`;
   - `main_significant` is true iff the main estimate is non-zero and the main CI excludes zero (`ci_low > 0` or `ci_high < 0`). A CI endpoint exactly at zero counts as including zero.
3. **Pass.** The placebo **passes iff `main_significant` and \|placebo\| < half_width / 2 and \|placebo\| < \|main estimate\| / 2**, that is, both ratios are below 0.5. The inequalities are strict, so equality fails.
4. **Fail.** The placebo fails iff `main_significant` and either margin is reached or exceeded.
5. **Uninformative.** If the main estimate is zero or its CI includes zero, the placebo is `uninformative` whatever its size. Both ratios are still reported where defined; `ratio_to_estimate` is undefined when the main estimate is zero. `passed` is null.
6. **Reported fields.** Every placebo cell reports `placebo_check` with `rule`, `main_ci_half_width`, `main_significant`, `ratio`, `ratio_to_estimate`, `passed` and `interpretation`. The interpretation is one of `pass`, `fail_main_downgraded_to_descriptive`, `uninformative` or `not_evaluable`. The main cell of the same direction and outcome carries the same value as `placebo_status`.
7. **Consequence of failure (card text, unchanged).** The main contrast of that direction and outcome is descriptive event-time evidence only. It cannot be read as even associational evidence of a reward response without a new decision record. No re-specification may be used to rescue it.
8. **Never a pass.**
   - *Not evaluable* (implementation reading made by this record; conservative): the check is `not_evaluable` when the placebo or the main cell is not activated, that is, below the registered minimum or suppressed behind an unactivated primary. The main contrast then gets no associational reading.
   - *Uninformative:* the main contrast is already non-significant. An uninformative placebo supports no reading of it in either direction. A non-significant main is reported with both placebo ratios beside it.
9. **Degenerate interval.** A zero-width main interval leaves `ratio` undefined and the CI margin at zero. A significant main then fails every placebo, including one of exactly zero.

**Reason.**

- The CI margin keeps the check tied to the main contrast's sampling precision and scale-free across outcomes.
- The estimate margin caps the tolerated pre-existing divergence at under half of the effect being checked. That closes the first draft's weakness.
- With no detectable main contrast, the estimate margin is near zero. A pass or a fail would then mostly reflect noise in the main estimate, so the check is reported as uninformative instead.

**Known limits.**

- A pass still allows a pre-existing divergence of up to just under half the main estimate, and up to just under a quarter of the main CI's width. Write-ups must report the placebo estimate beside the main estimate, not only the flag.
- The CI margin still widens as the main contrast gets noisier, but the estimate margin now caps it.
- An uninformative flag does not distinguish a negligible placebo from a large one; the ratios do. A large placebo beside a null main may mean that a pre-trend masks a response, and the flag alone will not say so.
- The rule ignores the placebo's own sampling noise. A true-null placebo could reach the threshold by chance, and the tighter margins raise that risk compared with the first draft. The risk is small only if the placebo's interval is much narrower than the main interval, as it is in the synthetic DGP. The real-data ratio of the two widths is **UNKNOWN**.
- Significance uses the registered percentile interval, which is mildly anti-conservative (rule 3). Borderline main contrasts are therefore classed as significant slightly more often than the nominal level implies.
- The placebo is a treated-minus-comparator contrast. It cannot detect group-specific divergences that offset each other; the synthetic pre-trend band-depth case below is an example.
- The eight checks (2 directions × 4 outcomes) are pre-specified screens, not a multiplicity-controlled family of tests. Interpretation centres on the primary cut-direction C(100) check.
- The placebo spans a single watcher poll interval (L−1 → L). That is a different horizon from the main contrast (L → the 60-minute post window), and it cannot detect a curved pre-trend.
- A failure downgrades only its own (direction, outcome). Other outcomes' main contrasts keep their reading, under their own placebo checks.

**Code.** `pmliq/stacked_event_study.py`:

- adds `PLACEBO_RULE` and `placebo_check(placebo, main)`;
- `run_study` attaches `result["placebo_check"]` to each placebo cell, replacing `placebo_interpretation = "requires_decision_record"`;
- the main cell of the same direction and outcome carries `placebo_status`, because the downgrade acts on the main contrast.

`scripts/render_event_study_tables.py`: the placebo/balance table gains *Ratio (CI)*, *Ratio (est.)* and *Placebo* (pass/fail/uninf./n/e) columns, and its caption states the rule. The main table gains a *Placebo* column on its main rows.

**Tests.**

- `test_placebo_needs_both_margins_and_an_informative_main`:
  - CI margin binding: \|placebo\| at exactly half_width / 2 fails (strict) and a smaller placebo passes;
  - estimate margin binding: \|placebo\| at exactly \|main\| / 2 fails although it is inside the CI margin, and a smaller placebo passes;
  - a significant negative main uses \|main\|;
  - `uninformative` when the main CI includes zero, touches zero or the estimate is zero, including for a placebo 20 times the main estimate, with both ratios reported;
  - `not_evaluable` without a placebo estimate or a main interval;
  - the zero-width-interval case.
- `test_placebo_flags_follow_the_synthetic_scenarios`: the cut-direction C(100) placebo is `uninformative` in the null scenario (main CI includes zero), passes in the effect scenario and fails in the injected pre-trend scenario. Both ratios match their definitions, and the main cell's `placebo_status` matches the check.
- `test_below_minimum_study_reports_counts_only`: the forbidden-key walk also requires `ratio`, `ratio_to_estimate`, `main_ci_half_width`, `main_significant` and `passed` to be null below the minimum, and the check is `not_evaluable`.
- Mutation checks (not committed) confirmed that each of these fails at least one test: a CI margin of half_width instead of half_width / 2, dropping the estimate margin, non-strict comparisons, and ignoring the main CI's significance.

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
2. **Primary gate first.** The direction's primary C(100) gate still applies first. If that primary contrast is not activated, both blocks are `suppressed_primary_below_registered_minimum` and print only `status`, `markets` and `windows`: the screen-derived counts of the group's eligible markets and of their windows. *(Amended by the owner on 11 December 2026: first to window counts only, then to the screen counts of amendment A.)* Episode, depletion, recovery, censoring and recovery-by-120 s counts are post-change outcomes. While the direction is accumulating, the [40-window decision](2026-12-02-stacked-target-40-windows.md) (consequence 2) allows only window counts, so these are blanked. The shipped code and the first draft of this PR still printed them.
3. **Minimum.** Otherwise, the treated group and the comparator group must each have at least 20 eligible depleted episodes across at least 8 distinct windows. If so, the pair is `activated` and gains:
   - window-equal depletion and censored shares;
   - interval-censored recovery-time quartiles.

   If not, the pair is `infeasible_descriptive_coverage_only`.
4. **Output.** The output is `resilience.directions.{cut,increase}.{status, treated, comparator}`. The former top-level `resilience.status` and `resilience.groups` are removed.
5. **Status unchanged.** Resilience stays a secondary post-change description, with no treated-minus-comparator contrast, no interval and no causal reading. Episode eligibility and observation-end rules are unchanged (audit item 15).

**Reason.** Cuts and increases are never pooled (card, sign separation), and comparators are defined within event windows. The comparator group that describes a direction is therefore the comparators observed alongside that direction's treated markets.

**Known limit.** In windows that hold both cuts and increases, the same comparators appear in both directions' comparator groups, so the two descriptions are not independent. The groups are also not restricted to windows that contribute to the primary contrast.

**Code.** `_group_blocks` evaluates `resilience_status` once per direction on `{treated, comparator}`. The new `_resilience_block` reports markets, windows, eligible episodes, windows with episodes and resilience counts for a reported direction, and only `status` and `windows` for a suppressed one. `_window_equal_means` is factored out and also used for the fill and receipt blocks. The unused `recovery_interval_seconds` on fill and receipt blocks is dropped.

**Tests.**

- `test_resilience_minimum_is_per_direction_with_own_comparators`:
  - cuts with 24 episodes in 8 windows activate for both their treated and comparator groups;
  - the comparator groups follow each direction's windows (8 vs 2 markets);
  - increases with 60 episodes in only 2 windows stay infeasible without vetoing cuts;
  - an unactivated increase primary suppresses only increases.
- `test_gated_groups_are_reported_when_primary_activated`: this is the PR #26 cut-only fixture. The cut pair is now `activated` with magnitudes, and the suppressed increase blocks are exactly `{status, markets: 0, windows: 0}`.
- `test_suppressed_resilience_prints_screen_counts_only`: with the cut primary suppressed, both cut blocks are exactly `{status, markets, windows}`. The same groups print their episode, recovered and recovery-by-120 s counts once the primary is activated.
- `test_below_minimum_study_reports_counts_only`: both direction pairs are suppressed. The exact suppressed keys are checked by amendment A's test.
- `test_resilience_activation_needs_twenty_episodes_in_eight_windows`: unchanged thresholds, now on a treated/comparator pair.

## Owner amendment A — what a suppressed direction prints

**Amendment.** Owner instruction of 11 December 2026, made still before any outcome data were opened. It closes the open item recorded in the second draft of this record.

**Question.** What may a direction print while it is suppressed or below the registered minimum, that is, while its primary C(100) contrast is not activated?

- The card says to "report collection and eligibility coverage only".
- During accumulation, the [40-window decision](2026-12-02-stacked-target-40-windows.md) (consequence 2) allows only counts of dispatched, skipped, failed-screen and contributing windows.
- A synthetic below-minimum study showed the output still printing trade and fill counts, receipt counts, per-checkpoint depth status counts, retained-exhaustion shares, post-change cost support, and per-window counts of markets with defined values.

**Options considered.**

- *(a) Keep every collection-coverage count* (the card's wording). Rejected: several of those counts are outcome-derived, such as depth status and defined-value counts.
- *(b) Window counts only.* Rejected: pre-change cost support feeds eligibility.
- *(c) Status, window counts, screen market counts and pre-change cost support* (chosen by the owner).

**Rule.**

1. **Scope.** The rule covers every output of a direction whose primary C(100) contrast is not activated. The primary cell's status is then `below_registered_minimum` and every other cell's is `suppressed_primary_below_registered_minimum`. Covered outputs:
   - the direction's 16 estimate cells;
   - its treated groups in the fill, receipt, resilience and token blocks;
   - its resilience comparator group;
   - while the cut primary is not activated, the comparator groups of the fill, receipt and token blocks (comparator descriptives follow the cut primary; audit item 5).

   A below-minimum cell inside an activated direction is unchanged, because that direction's outcomes are already being read.
2. **What prints.**
   - Each estimate cell prints `status`, `clusters` (contributing windows) and `meets_decision_target_40`. It also prints `window_contrasts` rows reduced to `window_id`, `contributing` and `reason`, and `conditional_cost_support` reduced to its pre-change periods: baseline, or prior and baseline for the placebo.
   - Each group block prints `status`, `markets` and `windows`: the count of screened-eligible markets the group holds and the count of their windows.
3. **What is blanked.**
   - trade and fill counts, including fills in unsupported token-windows;
   - receipt counts;
   - per-checkpoint depth status counts;
   - retained-exhaustion shares;
   - post-change cost support;
   - resilience counts;
   - token-window support counts;
   - every count of markets with a defined value: `treated_events`, `treated_families`, `comparator_events`, `comparators_per_window`, the per-window `n_treated` and `n_comparators`, and the activation values;
   - the placebo check, which is not evaluable anyway.
4. **Reading made by this record (conservative).** Only pre-change cost support was excepted. Baseline depth-status counts and baseline retained-exhaustion shares are therefore blanked too, although they are pre-change.
5. **Still printed: study-level fields, pooled across directions** *(reading made by this record; the owner may narrow it).*
   - window accounting;
   - each cell's contributing windows and non-contributing reasons;
   - market counts from the non-outcome screens (`accounting.markets`, program-rule counts);
   - baseline and prior snapshot availability (`baseline_status`, `prior_status`: missing, wrong poll, timing unknown or inconsistent, invalid state, ok);
   - baseline contamination timing;
   - whether receipt columns are present.

   These come from the screens or from snapshot metadata, or describe data availability. None is a post-change outcome. The baseline `invalid_state` count does read pre-change book validity. It is kept for the same reason as pre-change cost support: it is pre-change and feeds eligibility.
6. **Schema.**
   - Token accounting is now `accounting.tokens.{baseline_status, prior_status, groups.{cut_treated, increase_treated, comparator}}`.
   - Token-window support, depth status counts, retained-exhaustion shares and fills in unsupported token-windows move into the group blocks.
   - When suppressed, the fill, receipt, resilience and token group blocks all print the same three keys.

**Reason.**

- The rule follows the 2 December rule (window counts only while accumulating). It also keeps what the eligibility screens and pre-change cost support need.
- Counts of markets with defined values are not screen counts. For C(100), a market's value is undefined when post-change depth is insufficient, so those counts carry post-change information.

**Code.**

*`pmliq/stacked_event_study.py`*
- New helpers: `_groups`, `_gate` and `_screen_counts`.
- `_suppressed_cell` is applied to every cell of a suppressed direction once all its cells are evaluated, so the placebo restriction still reads the full main rows.
- `_group_blocks` adds counts and means only for reported groups. `_pick` and `_resilience_block` print screen counts when suppressed.
- `_token_accounting` and `_token_measures` work per group.

*`scripts/run_stacked_event_study.py`*
- Reads cells with `.get`.
- Sums group token support for the injection-plan check.

*`scripts/render_event_study_tables.py`*
- Suppressed rows show "---" for the defined-value counts.
- The accounting table lists token support and retained exhaustion per reported group.

**Test.** `test_suppressed_direction_prints_only_status_window_and_screen_counts` runs a three-window synthetic study with both directions below the minimum and checks that:

- every cell of both directions holds exactly the five keys above;
- every row holds exactly `window_id`, `contributing` and `reason`;
- cost support holds only its pre-change periods;
- every treated, comparator and resilience group holds exactly `status`, `markets` and `windows`;
- token accounting holds only pooled availability plus the groups;
- none of the blanked field names appears.

Mutation checks (not committed) confirmed that each of these fails the test: skipping the cell reduction, or printing token measures, fill/receipt counts or resilience counts for a suppressed group. Three existing tests were updated for the new schema:

- `test_below_minimum_study_reports_counts_only`;
- `test_gated_groups_are_reported_when_primary_activated`;
- `test_suppressed_resilience_prints_screen_counts_only`, renamed from `..._window_counts_only`.

## Other implementation readings in the dry-run audit

Each of the 20 "Decisions needed before unblinding" in the [dry-run audit](../audits/2026-12-08-stacked-estimator-blind-dry-run.md) is marked below.

| Audit item | Reading | Disposition |
|---|---|---|
| 1. Small-cluster inference | Percentile cluster bootstrap only. | **Confirmed as implemented** (rule 3). |
| 2. Placebo threshold | `requires_decision_record`. | **Changed by this record** (rule 1). |
| 3. Placebo sample | All stability-screened markets with defined L−1, L, in all dispatched windows. | **Changed by this record** (rule 2): main-contrast windows only. The within-window market set is confirmed as implemented. |
| 4. Per-outcome samples | The 8-comparator rule and activation minimums are evaluated per (direction, outcome, specification). Composition can differ across outcomes and is reported. | **Confirmed as implemented.** Rules 1 and 2 are also per outcome. |
| 5. Suppression below minimum | If a direction's primary C(100) contrast is below minimum, all of that direction's other estimates and descriptive magnitudes are suppressed. Comparator descriptives follow the cut primary. | **Confirmed as implemented** for estimates and for the fill and receipt blocks. **Changed by this record.** Each direction's resilience comparator group follows that direction's primary (rule 6), so increase-window comparator resilience can be described when the increase primary is activated and the cut primary is not. Under owner amendment A, a suppressed or below-minimum direction prints only its status, window counts, screen market counts and pre-change cost support. Comparator fill, receipt and token blocks still follow the cut primary. |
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

**What changed: the placebo check (rule 1, as amended).** Each cell shows ratio (CI) / ratio (est.) and the flag. A pass needs a significant main and both ratios below 0.5.

| Direction | Outcome | null | effect | pretrend |
|---|---|---|---|---|
| cut | C(100) | 0.12 / 0.23 uninf. | 0.12 / 0.02 pass | 2.80 / 1.29 **fail** |
| cut | spread | 0.07 / 0.16 uninf. | 0.07 / 0.01 pass | 2.77 / 1.23 **fail** |
| cut | fillable share | 0.19 / 0.56 uninf. | 0.19 / 0.56 uninf. | 0.19 / 0.56 uninf. |
| cut | band depth | 1.09 / 1.10 uninf. | 0.82 / 0.19 **fail** | 0.78 / 0.32 **fail** |
| increase | C(100) | 0.22 / 0.55 uninf. | 0.22 / 0.03 pass | 2.40 / 0.80 **fail** |
| increase | spread | 0.20 / 0.49 uninf. | 0.20 / 0.03 pass | 2.48 / 0.80 **fail** |
| increase | fillable share | 0.54 / 4.45 uninf. | 0.54 / 4.45 uninf. | 0.54 / 4.45 uninf. |
| increase | band depth | 1.19 / 0.99 **fail** | 0.85 / 0.19 **fail** | 0.38 / 0.14 pass |

Under the first draft, 14 of these 24 cells were different:

- the six null cells other than band depth, now `uninf.`, were `pass`;
- null cut band depth was `fail`;
- the four effect and pretrend fillable cells were `pass`;
- effect band depth (both directions) and pretrend cut band depth were `pass`.

**Reading the table.**

- In the null scenario every main contrast except increase band depth has a CI that includes zero, so those placebos are uninformative. Fillability is untouched by every injection, so its main contrast is non-significant, and its placebo uninformative, in all three scenarios.
- The injected pre-trend widens treated half-spreads by 2 ticks at L (and 4 at post). The check fails it for C(100) and spread in both directions, as intended. The effect scenario's C(100) and spread placebos pass by wide margins.
- **Every band-depth fail traces to a known artifact of the synthetic DGP; none is a misfire of the rule.** The mechanism can be checked in the committed DGP: the `comp_thin_baseline` tag in `scripts/run_stacked_event_study.py` (`snapshots`, `thin_book`). The figures in this item come from a synthetic-only diagnostic that is not committed. They are **SUPPORTED**, not reproducible from committed artifacts. To exercise retained-depth handling, the DGP gives 80 rostered comparators a thin, truncated *baseline* book. For the 43 of them with measurable band depth in contributing cut windows, baseline depth is about 230 shares below both L−1 and post. Dropping them moves the null cut band-depth placebo from 8.28 [3.95, 12.72] to 1.19 [−2.24, 4.75].
- Because of common random numbers, the artifact is present in every scenario and biases every band-depth main contrast. The amended rule fails it wherever the main contrast is significant (null increases, both effect directions and pretrend cuts), with one exception: pretrend increases, below. Null cut band depth (main −7.49 [−15.04, 0.12]) is uninformative only because its CI reaches zero.
- **Pretrend increase band depth passes (0.38 / 0.14) because two injected divergences offset each other.** The scenarios differ only in the treated shift, so the pretrend-minus-null placebo difference, −13.7 shares, is the treated pre-trend's effect on band depth. It cancels most of the null placebo of +9.75 shares, which the comparator artifact drives (shown above for cuts), and leaves a placebo of −3.94. This is the offsetting-divergence limit listed under rule 1.

**What changed: resilience (rule 6).** In the full dry run every synthetic window holds both cuts and increases, and every group already met the minimum under the joint rule. The synthetic resilience numbers are therefore unchanged:

- the treated blocks are identical;
- each direction's comparator group is all 1,487 eligible comparator market-windows, with 39,282 eligible episodes across 41 windows, identical to the former pooled block.

The rule's effect shows in the cut-only test fixture: the cut pair is now activated, where before the absent increase sample suppressed it.

**What changed: amendment A.** In the full dry run both directions are activated, so nothing is suppressed. Estimates, placebo checks, fills, receipts, resilience and the injection-plan check are unchanged. Token accounting is now reported per group, so the sample-accounting tables list token-window support and retained-depth exhaustion separately for cut treated, increase treated and comparator markets instead of pooled.

## Limits and review independence

- These rules settle implementation readings only. They do not close Gate 0 or Gate 2 and do not authorize unblinding. Lifecycle, news and interference screens, data rights and the builder's independent review are still required before any outcome read.
- The owner made the six choices. The agent wrote this record and the code in one session and also reviewed them, so independence is limited (AGENTS.md §1). A second agent instance in the same session, which did not write the code, ran a read-only adversarial review. It found no blocker. Its design objections to rules 1, 2 and 6 are recorded as known limits above, and its schema finding led to the main cell's `placebo_status`. That review is not an independent human review. An independent reviewer should check the rules against the card before the builder PR.
- **Resolved by owner amendment A:** a suppressed or below-minimum direction prints only its status, window counts, screen market counts and pre-change cost support. The pooled, non-outcome fields it leaves printed are listed in that amendment's item 5; the owner may narrow them.
- Rule 1's margins are calibrated to the main interval and main estimate, not to the placebo's own noise. Its false-failure rate under a true null is **UNKNOWN** for real data.
