# Identification card: stacked reward-change event study — 2026-11-27

**Status:** Registered on 2026-11-27 before any reward-change event outcome data (spreads, depths, costs, markouts or recovery statistics) were opened. Reward settings logs, roster metadata, capture coverage and operational counts may be used for eligibility and feasibility decisions. This card does **not** close Gate 0 or Gate 2 and does not by itself authorize an outcome read.

**Relationship to earlier work.** The registered 2026-11-23 to 2026-11-25 reward-change study remains closed to outcome reads and its events are excluded here. The two generic-roster capture windows already collected on 2026-11-26 and 2026-11-27 are not repaired or recaptured; they may enter this design only if their frozen rosters satisfy the eligibility rules below, assessed from settings and roster metadata rather than outcomes. Otherwise they remain instrumentation pilots.

## Question and estimand

Question: after a large reduction or increase in a market's displayed daily quote-reward rate, does displayed executable liquidity during the first continuous post-detection capture hour differ from its last pre-change watcher snapshot, relative to contemporaneous rewarded markets whose terms are comparatively stable?

The primary estimand is descriptive and associational, not yet causal:

1. For each eligible market-event, compute the change in the primary book-walk cost measure from the last pre-change watcher snapshot to the continuous post-detection capture window.
2. Within each event-window cluster, average changes separately across treated markets and comparator markets, then subtract the comparator mean from the treated mean.
3. Average these window contrasts equally across event-window clusters.

No treatment effect is claimed without the institutional, lifecycle/news, shared-support, pre-trend and cluster checks required by Gates 0 and 2. Even when those checks pass, reward allocations may be endogenous to attention and liquidity; the design estimates a short-run association unless a later Gate 2 record supports a stronger interpretation.

## Event definition

An event is market-by-poll-bracket `(c, L, t0)`, where `L` is the last watcher poll showing old reward terms and `t0` is the first watcher poll showing new terms. The effective change time is unknown inside `(L, t0]`. The whole bracket `[L, t0]` is excluded from outcome measurement. Event-time zero is `t0`, an observation time, never an activation time.

A **primary rate event** requires all of the following:

- the market is present in both reward snapshots; additions to and removals from the rewarded list are excluded from primary rate events;
- the pre-event `rate_per_day` is positive;
- `rewards_max_spread` and `rewards_min_size` are unchanged;
- the absolute change in `rate_per_day` is at least **$25 per day** and at least **20% of the pre-event rate**;
- the market is an active, non-closed binary YES/NO market with known `feesEnabled` and 24-hour volume of at least 5,000 in the frozen roster metadata;
- the market has no material reward change (rate move of at least $5/day or any max-spread/min-size move) in the 24 hours before `L` or the 24 hours after `t0`, once those polls exist.

Cuts (`rate_per_day` falls) are the primary direction. Increases are a secondary sign-symmetry analysis and are never pooled with cuts by flipping signs. Events with unchanged rate but changed max spread or minimum size are program-rule events and are secondary, separately reported. Markets whose rate moves by $5/day to less than $25/day, or by less than 20%, belong neither to the treated nor comparator group.

The frozen capture roster selects at most 20 treated markets per window, ranked by descending absolute rate change with ties by `condition_id`, with at most 3 treated markets from one Gamma event family (the first embedded Gamma event id, or the condition id when no event is embedded). If fewer than 20 qualify under that cap, the smaller set is kept rather than filling the roster with additional same-family markets. Selection does not use any post-change outcome. A capture dispatch is skipped when the frozen roster has no treated market or fewer than 8 eligible comparators, because that window cannot enter the primary contrast.

## Comparator definition

A comparator market for the same poll bracket must:

- be present in both reward snapshots and satisfy the same active, non-closed, binary, fee-flag and volume eligibility rules;
- have unchanged `rewards_max_spread` and `rewards_min_size`;
- have absolute `rate_per_day` movement strictly below $5/day in the bracket;
- have no material reward change in the surrounding 24-hour exclusion windows once those polls exist;
- not be a treated market in the same bracket;
- not share a Gamma event family with any primary rate-event candidate in that bracket, whether or not that candidate fit in the frozen capture roster.

The frozen capture roster selects up to 40 comparators without using post-change outcomes. Comparator slots are allocated across treated-market fee-status/category groups in proportion to the number of treated markets in the group, then filled from the global eligible comparator pool if a group is short. Within a group, candidates are ranked by closeness of log comparator reward rate to the treated group's median pre-event log reward rate, then by descending 24-hour volume and `condition_id`; global fill uses the same log-rate closeness ranking against the median across all selected treated markets before volume. Category means the explicit Gamma market category when present, otherwise the sorted event-tag labels used by the existing roster rule; unknown remains unknown. Fee-enabled and zero-fee markets are sampling frames and controls only; no fee-versus-no-fee treatment interpretation is constructed.

The primary analysis uses all eligible captured comparators in the same event window, equally weighted within the window. A window is insufficient for a contrast if it has fewer than 8 eligible comparators. Later matched or regression-adjusted comparisons are robustness checks, not substitutes for the primary stacked window contrast.

## Window and measurement

- Continuous capture windows are **60 minutes**. `capture_start` is the configured window start in the frozen capture config; setup lag before the first collected state is missing coverage, not a reason to move the window after the fact. The primary post-detection measurement window is `[capture_start, capture_start + 60 minutes)`. Longer legacy captures are truncated at 60 minutes for the primary contrast.
- No capture budget is assigned to pre-change continuous windows. The baseline is the watcher book snapshot collected in the same poll as `L` for the same token, with no fallback to an earlier poll. Watcher snapshots are single states, not continuous pre-change data; because the reward table is fetched before the books in a poll, the seconds between those fetches are a residual baseline-contamination window and must be reported. If the timing fields needed for that report are absent, the contamination window is unknown and the baseline fails the completeness screen rather than being treated as uncontaminated.
- Both outcome tokens of a binary market are measured. YES and NO books are never summed as independent liquidity. Market-level values average token-level quantities within the same market and state.
- A token-window is book-supported only if at least 75% of scheduled 15-second REST checkpoints in the 60-minute window have a valid two-sided uncrossed state. Unsupported token-windows are missing, not zero and not forward-filled.
- The primary outcome is the market average of side-specific book-walk costs `C_buy(Q)` and `C_sell(Q)` at the registered reference size `Q = 100` shares, in price units and before fees. Insufficient retained depth is reported separately; the conditional-cost support rate must accompany every estimate. Cost values are not imputed when depth is insufficient.
- Secondary book outcomes are quoted spread, the fillability share at `Q = 100`, and displayed depth in the frozen reward band when that band is measurable. Near-boundary states with mid below 0.05 or above 0.95 are a sensitivity exclusion, not a primary exclusion.
- Fill-based effective/realized spread and price impact are post-change descriptive measures only, because there is no continuous pre-change fill baseline. They use only fills whose exchange time and registered prevailing/horizon states lie inside continuous capture coverage. Unmatched and censored fills remain in the denominator.
- Market lifecycle, resolution, close, news or event interference screens required by Gate 0 must be completed before any outcome read. No outcome estimate may be recovered by relaxing those screens.

## Resilience decision

Resilience is **adopted as a secondary post-change descriptive measure**, using the candidate fixed-old-price, depleted-side definition in the manuscript definitions. It is not a primary outcome and carries no causal interpretation in this design because no continuous pre-change resilience baseline is collected.

A resilience episode is eligible only inside continuous capture coverage, with no gap before the first recovery or censoring point. Report incidence, depletion share, censored share, interval-censored recovery times and recovery by 120 seconds separately. A pooled treated/comparator resilience description is activated only with at least 20 eligible depleted episodes in each group across at least 8 independent event-window clusters. Otherwise resilience is reported as infeasible or purely descriptive coverage, not with a weaker proxy.

## Minimum sample and clusters

The primary pooled window contrast is activated only when all of the following hold for the direction being estimated:

1. at least **24 independent event-window clusters**;
2. at least **60 eligible treated market-events**;
3. treated markets span at least **12 market-family clusters**, where the family is the Gamma event id when available and otherwise the condition id;
4. every contributing window has at least 8 eligible comparator markets; and
5. lifecycle/news/interference screens are complete for every contributing market.

One event-window cluster is one poll bracket dispatched as a capture window; simultaneous market-events in that bracket are not independent clusters. If the minimum is not reached, report collection and eligibility coverage only. Do not present a smaller pooled estimate as preliminary evidence.

## Aggregation, inference and falsification

For each window, construct one treated-minus-comparator contrast as described above. The primary estimate is the unweighted mean of window contrasts. The uncertainty interval is a 95% percentile bootstrap interval over event-window clusters, resampling clusters with replacement for 10,000 replicates with a fixed seed recorded in the run manifest. This interval describes sampling uncertainty across windows; it does not establish causality or correct for few-cluster inference.

Pre-registered falsification and robustness checks:

- pre-poll placebo: repeat the same treated/comparator contrast from the second-last pre-event watcher snapshot to the last pre-event watcher snapshot for markets satisfying the stability screen;
- sign separation: report increases separately from cuts and never use increases as evidence for the sign of cuts;
- interior-price sensitivity: exclude baseline mids outside `[0.05, 0.95]`;
- retained-depth sensitivity: report the share of baseline and post states in which the Q=100 walk exhausts retained levels;
- program-rule events: report max-spread/min-size changes separately, never as pure rate events;
- legacy-roster sensitivity: report whether any conclusion depends on the two generic-roster instrumentation windows.

If the placebo contrast shows economically meaningful pre-existing divergence, the main contrast is downgraded to descriptive event-time evidence and cannot be interpreted as even associational evidence of a reward response without a new decision record.

## Clarifications — 11 December 2026 UTC

*Appended after registration; the registered text above is unchanged.* The [pre-unblinding decision record](../decisions/2026-12-11-stacked-pre-unblinding-decisions.md) settles readings this card leaves open. It was written before any outcome data were opened and changes no registered parameter. That record controls the details:

1. **Placebo threshold.** The placebo passes only if the main 95% CI of the same direction and outcome excludes zero and |placebo estimate| is under both half the main CI half-width and half of |main estimate|. If the main CI excludes zero and either margin is reached or exceeded, it fails: the pre-existing divergence is "economically meaningful" and the main contrast is downgraded. If the main estimate is zero or its CI includes zero, the placebo is uninformative, whatever its size. Both ratios and the flag are reported. Neither an uninformative nor a non-evaluable check is ever a pass.
2. **Placebo sample.** The pre-poll placebo uses exactly the event-window clusters that contribute to the main contrast of the same direction and outcome.
3. **Inference.** No small-cluster correction is added; the registered percentile cluster bootstrap is the only interval.
4. **Short windows.** Windows that stopped after 30 of 60 minutes fail the 75% checkpoint-support rule under the 60-minute denominator. They are excluded and counted in sample accounting.
5. **Program-rule events.** Frozen rosters never include them, so this study reports no separate program-rule estimate. That gap is a stated limitation.
6. **Resilience minimum.** The 20-episode / 8-window minimum applies per direction, each direction with its own comparator group: the eligible comparators in that direction's windows. While suppressed it prints only its screen counts (item 7). Resilience stays secondary and descriptive.
7. **Below-minimum reporting.** While a direction's primary contrast is not activated, the direction prints only its status, window counts, market counts from the screens and pre-change cost support. Every post-change measure is blanked.

Gate 0 and Gate 2 remain open.

## Clarifications — 11 December 2026 UTC, sample close, inference, exclusions and stop rule

*Appended after registration; the registered text above is unchanged.* Three further records of this date were written before any outcome data were opened and change no registered parameter. They control the details:

1. **Sample close and inference.** The [sample-close and inference record](../decisions/2026-12-11-stacked-sample-close-and-inference.md) counts progress in contributing windows only. It sets the first read at 40 contributing cut windows on at least 20 UTC days. It adds a 95% interval clustered by UTC day as co-primary with the registered interval, and a contrast is called different from zero only when both exclude zero. The placebo margin of clarification 1 above uses the day-clustered interval. A sign-flip check is a labelled secondary report. Clarification 3 above no longer holds: the registered interval is still reported, but it is not the only interval.
2. **Excluded windows.** The [owner decisions record](../decisions/2026-12-11-owner-decisions-collection-and-design.md) excludes the windows of 30 November 09:55 UTC and 4 December 08:45 UTC, and every window whose bracket shows the total displayed rate over all rewarded markets changing by 25% or more. The named windows are listed in `configs/stacked/window_exclusions.json`.
3. **Stop rule.** The [stop rule](../decisions/2026-12-11-stacked-stop-rule.md) ends collection for this study on 5 February 2027 unless it then holds at least 24 contributing cut windows, on at least 12 UTC days, in at least 8 Gamma event families. An interim check on 8 January 2027 stops it early below 8 windows or 5 days.

Gate 0 and Gate 2 remain open.
