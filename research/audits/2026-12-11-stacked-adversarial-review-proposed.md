# Stacked reward-change study: adversarial referee review — 2026-12-11 (PROPOSED)

**Status: PROPOSED.** This is a review for the owner. It decides nothing and closes no gate. It changes no registered parameter and no registered text.

**Mode:** outcome-blind, written on 11 December 2026 UTC. **No reward-change event outcome data were opened.** Inputs:

- the [27 November card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) with its 11 December clarifications;
- the decisions of [25 November](../decisions/2026-11-25-gate0-reward-change.md), [27 November](../decisions/2026-11-27-gate1-pilot.md), [2 December](../decisions/2026-12-02-stacked-target-40-windows.md) and [11 December](../decisions/2026-12-11-stacked-pre-unblinding-decisions.md);
- the [power audit](2026-11-29-stacked-power-simulation.md), the [dry-run audit](2026-12-08-stacked-estimator-blind-dry-run.md) and the [citation audit](2026-12-11-stacked-design-citation-audit.md);
- the manuscript draft of 7 December;
- `pmliq/stacked_event_study.py`, `pmliq/event_roster.py`, `pmliq/reward_watch.py`, `pmliq/pilot_collect.py` (`top_book`), the capture config and the two workflows;
- the committed synthetic outputs and the committed PMData exploratory outputs;
- the [collection accounting audit](2026-12-11-stacked-collection-accounting.md) of the same date ("the accounting audit" below). It read private roster and reward-settings metadata under the owner's approval.

**Form.** CLAUDE.md §9 asks for three critiques: causal identification (A), microstructure (B), data and reproducibility (C). Each objection gives a severity, the evidence, the likely direction of bias, a test, and whether a fix needs a pre-outcome decision record.

**Independence.** One agent wrote this review and the accounting audit it relies on. It wrote none of the design, the card or the code. This is not a human review and not the Gate 0 independent review. Independence is limited (AGENTS.md §1).

## Verdict

1. **The registered design cannot reach its registered read on the current collection path (BLOCKER, A1).** The upper bound today is 2 contributing cut windows and 21 eligible cut events against minimums of 24 and 60. Twenty events are one batch in one product line.
2. **No read is possible today in any case (BLOCKER, C1).** There is no panel builder and no written lifecycle, news and interference screen. The code blocks activation without that screen.
3. **The primary outcome does not separate displayed from executable liquidity (MAJOR, B1).** At 100 shares the walk cost is close to the quoted half-spread, which the reward formula pays for directly. This is a BLOCKER for any claim about executable as against displayed liquidity.
4. **The other risks can be narrowed before unblinding.** Most fixes are registrations, not new data. They are legitimate only before outcomes are opened.

Count: 2 BLOCKER, 22 MAJOR, 8 MINOR. B9 is counted as MINOR, its rating for the design.

## Where the eight required items are answered

| Required item | Objections |
|---|---|
| Baseline is one snapshot; the post value is a 60-minute mean later in the day | A3, B4 |
| Allocation may react to liquidity, volume or news; the exposure is a displayed rate | A2, A4 |
| Makers may move capital from cut markets to comparators | A5 |
| Selection: the band, capture caps, the cap of 20, the 8-comparator rule | A6, A7 |
| Cost undefined when depth is short; unsupported token-windows dropped; bounds | B3 |
| Depth inside the reward band is mechanically rewarded | B2, B1 |
| Equal window weights, dose, multiplicity | A8, A11 |
| Placebo rule calibration; 6.2% null rejection at 40 clusters | A10, A9 |
| Written procedure for the lifecycle, news and interference screen | C1 and the section after Referee C |

## Blind checks run for this review

All use settings, roster metadata, code or committed outputs. Details are in the accounting audit.

| Check | Result |
|---|---|
| Registered ±24 h screen on every rostered market | 21 clean cuts in 2 usable windows; 0 clean increases |
| Same screen on every large-rate move, 6–10 December | 0.7% clean in band, 9.2% out of band |
| How often rostered markets move | Treated: median 37% of poll pairs. Clean comparators: 2% |
| What the registered rate is | The native daily rate in every row. 74% of large moves keep the allocation start date |
| Future-dated allocations (anticipation through the API) | 0 of 679,730 configs in 77 stored tables |
| Reallocation within the hour | Gross cuts $3,687 and gross increases $2,976 a day per hourly bracket; net is a median 11% of gross |
| Comparator category match | 91 of 880 comparators share stratum and category label with a treated market of their window |
| Reward minimum size against Q = 100 | 26 of 64 rostered treated markets have a minimum size of 100 shares or more |
| C(100) against the half-spread, PMData sample (committed medians) | Equal in 16 of 19 markets |
| Size of the registered interval with few clusters | 18.8% at 4, 10.9% at 8, 8.1% at 14, 6.0% at 40 (analytic); simulated values agree |

## Referee A — causal identification

### A1. The eligible sample is one batch in one product line — BLOCKER

- **Objection.** Under the registered rules the study has almost no sample. What it has is one event.
- **Evidence.** Accounting audit §3. Upper bound: 2 contributing cut windows, 21 eligible cut events, 9 Gamma families, no increase. The 30 November window holds 20 events. All 20 are recurring GPU-price markets in 8 Gamma families, cut from $640 or $960 a day to $285 or $15. On 6–11 December, 1 of 25 rostered cuts passes the screen. The minimums are 24 windows, 60 events and 12 families (card, "Minimum sample and clusters").
- **Likely bias.** None of sign. The pooled number would be one batch plus one political market at equal weight. An interval over 2 windows means nothing.
- **Test.** Blind: repeat the eligibility count weekly. It needs settings and rosters only.
- **Decision record needed.** Yes. See ranked items 1 to 4.

### A2. The rate may respond to the market's own state — MAJOR

- **Objection.** A rate that moves in 37% of poll intervals is set by a rule or by frequent tuning. If that rule uses liquidity, volume or volatility, a rate change is a result of market conditions.
- **Evidence.** Accounting audit §4.2 to §4.4. The ledger gives the scoring formula but no rule for the market-level rate, and says "Native pool source is not stated" (`policy_ledger.csv`, Q-002). The card itself says allocations "may be endogenous to attention and liquidity".
- **Likely bias.** It depends on the rule (UNKNOWN). If rewards are cut where books are deep, the baseline catches unusually good liquidity. Reversion then looks like harm from the cut. If rewards are cut where interest fades, decline was already under way. Both push a cut estimate toward "cuts raise cost". The mirror case pushes increases toward "increases lower cost".
- **Test.** Blind: establish at Gate 0 how the native rate is set. After unblinding: baseline levels of treated against comparators at `L`, and a pre-path over the eight polls before `L` from watcher snapshots. Both must be registered now.
- **Decision record needed.** Yes, for the pre-path and the balance rule.

### A3. The baseline is one snapshot and the post value is a later 60-minute mean — MAJOR

- **Objection.** The two sides of the change are different objects, measured at different times of day.
  1. One state is noisier than a mean of up to 240 states. At one-tick spreads a single state takes few values. Most of the variance of the change comes from the snapshot.
  2. The gap varies. The capture starts 61 minutes after `L` for three windows a day and 181 minutes after `L` for the first. For the five targeted windows before 6 December the bracket is 72 to 1,082 minutes.
  3. For the window with 20 of the 21 events, the snapshot is from 21:47 on 29 November and the capture ran from 09:55 the next morning. Most of the eligible sample is an evening state against a morning hour.
  4. Time-of-day patterns cancel only if treated and comparator markets share them. They are different kinds of market (A7).
- **Evidence.** Card, "Window and measurement". Accounting audit §2 and §3. `_process_market` sets `change = post − baseline` (`pmliq/stacked_event_study.py`).
- **Likely bias.** Unknown sign. Under the selection of A2 it leans toward "harm".
- **Test.** Blind: none on outcomes. After unblinding, if registered now:
  1. the mean comparator change by bracket type, which should be near zero;
  2. placebo windows: 13 of the 14 completed windows of 6–10 December hold no eligible treated market but 7 to 34 clean comparators each; random splits of comparators give the null distribution of the window contrast under the same measurement;
  3. a snapshot-to-snapshot contrast from the watcher snapshot at `L` to the one at `t0` and later polls.
- **Decision record needed.** Yes.

### A4. The exposure is a displayed native rate that mostly moves in place — MAJOR

- **Objection.** The paper defines the exposure as a replacement of the allocation. Most rostered events are not replacements. Whether a brief move in the displayed rate changes any payment is unknown.
- **Evidence.** Accounting audit §4.1 and §4.2. The registered rate equals `native_daily_rate` in every row. The config `id` has one value. 74% of large moves since 6 December keep the allocation start date. Of 25 rostered cuts, 18 change materially again in the poll pairs that overlap the capture hour. The 25 November decision calls the exposure "a replacement of the market's reward allocation accompanied by a new displayed daily quote-reward rate" and "not a verified payment change". `definitions.tex` repeats this.
- **Likely bias.** Toward zero, if makers ignore moves that do not last.
- **Test.** Blind: document at Gate 0 how the daily payout uses the rate. Classify each event as a replacement (new start date) or an in-place move. Report how long the new rate holds. After unblinding: report replacements separately.
- **Decision record needed.** Yes: the exposure definition for this study.

### A5. Rewards are reallocated, and the large window is a venue-wide cut — MAJOR

- **Objection.** Makers share a pool in proportion to their scores (`policy_ledger.csv`, Q-002). A cut in one market sends quoting capital elsewhere. Comparators with stable terms are then treated indirectly.
- **Evidence.** In hourly brackets gross cuts and gross increases are of similar size (accounting audit §4.3). In the 30 November bracket there were 257 large cuts, 75 large increases and 206 markets with rule changes. The total displayed native rate was $139 thousand to $203 thousand a day at the six polls before it and $99 thousand to $109 thousand at the four after it. No market on the venue was outside that event. Four clean comparators of that window carry the tag NVIDIA, as all 20 treated markets do.
- **Likely bias.** If freed capital moves into comparators, their costs fall and the contrast overstates the effect of a cut. If makers pull back across the venue, comparator costs rise and the contrast understates it. The sign is unknown. It may be large on 30 November.
- **Test.** Blind: record gross cut, gross increase and total per bracket as a covariate (done for all 76 poll pairs). After unblinding: comparator changes against that covariate; comparators that share tags with cut markets against the rest.
- **Decision record needed.** Yes: a rule for venue-wide brackets and a registered interference check.

### A6. Selection into the sample — MAJOR

- **Objection and evidence.**
  1. **Band.** 96% of clean large cuts on 6–10 December lie outside the band (accounting audit §4.6). The band rests on a note of 25 November and is "a scheduling default" (`docs/ACTIONS.md`; `configs/event/reward-change.json`, `capture_band_source`).
  2. **Cap of 20.** On 30 November 104 candidates qualified. The roster kept the 20 largest dollar cuts, at most 3 per family (card, "Event definition"). Those are the venue's highest-rate markets. The other 84 were not captured.
  3. **Freeze after `t0`.** Eligibility uses Gamma fields read at freeze: 24-hour volume, active and closed flags, tags. With a 12-hour bracket, up to half of the 24-hour volume window may lie after the change.
  4. **Post-24 h rule.** It keeps markets the venue did not touch again for a day. If the venue restores rewards where depth falls, those markets leave the sample.
  5. **Skips and comparators.** All 7 skips are for lack of an eligible treated market. Clean comparators range from 7 to 34 per window.
  6. **Capture caps.** None since 1 December (`docs/ACTIONS.md`). They are not a selection channel now.
- **Likely bias.** Items 1 and 2 limit what the estimate describes: large-dollar batch cuts in captured brackets. Item 4 pushes toward zero under the stated behaviour, which is a HYPOTHESIS.
- **Test.** Blind: compare kept and dropped events on settings fixed before `t0` (prior rate, size of cut, replacement flag). After unblinding: nothing recovers markets that were not captured. Watcher snapshots can (ranked item 2).
- **Decision record needed.** Yes.

### A7. Comparators are a different kind of market — MAJOR

- **Objection.** "Stable terms" selects markets the venue leaves alone. Treated markets are those it manages. Parallel short-run paths between the two are assumed, not shown.
- **Evidence.** Clean comparators move materially in 2% of poll pairs, treated markets in 37%. Only 10.3% of comparators share the fee stratum and category label of a treated market in their window, and 9 of 22 windows have none. The label is the full sorted tag string, so the card's category allocation rarely binds. On 30 November treated rates were $640 to $960 and clean comparator rates had a median of $150.
- **Likely bias.** Unknown.
- **Test.** Blind: a balance table from roster metadata and settings (rate, terms, stratum, tags, how often the rate moves). After unblinding: baseline levels and the pre-path of A2.
- **Decision record needed.** Yes if the comparator rule changes. Otherwise disclose.

### A8. Equal window weights and uneven doses — MAJOR

- **Objection.** A window with one treated market weighs as much as a window with twenty. Dollar cuts differ by a factor of ten across events. The estimand is an average over windows of very different content.
- **Evidence.** Card, "Aggregation". Rostered cuts per completed window on 6–11 December: 0 to 3, median 1. The two contributing windows hold 20 and 1 events. Synthetic cells: 0.46 SD detectable at 40 windows with one treated market each, against 0.28 SD under the audit's assumption (accounting audit §7).
- **Likely bias.** None of sign. Variance is driven by single-market windows.
- **Test.** None needed blind.
- **Decision record needed.** Yes: register an event-weighted mean and a dose-response per log change in rate as labelled secondary results.

### A9. Clusters are venue decisions and families are themes — MAJOR

- **Objection.** One decision by the venue can span several brackets and many Gamma families. The bootstrap treats brackets as independent and the activation rule counts Gamma ids.
- **Evidence.** Batches appear at consecutive polls (9 December 19:15 and 10 December 01:15). The 30 November batch has 8 Gamma families in one product line. The 23 November card grouped linked markets into one cluster "even though the Gamma event IDs differ" and required semantic links to be frozen before outcomes were opened. The stacked card dropped that.
- **Likely bias.** Intervals too narrow. The 12-family minimum can be met by one theme.
- **Test.** Blind: group rostered treated markets by shared tags from roster metadata. Merge adjacent brackets into episodes and count them.
- **Decision record needed.** Yes, in the record for owner decision 1.

### A10. The placebo and the interval — MAJOR

- **Objection.**
  1. The placebo compares two snapshots one poll apart: 60 minutes, 180 minutes, or 240 minutes for the first window of a day. The main contrast compares a snapshot with a 60-minute mean. The placebo cannot see the problems of A3.
  2. Rule 1 calls the main contrast significant from "the main 95% CI". With a co-primary day-clustered interval the rule no longer says which interval it means.
  3. The rule ignores the placebo's own noise. Its false-failure rate is UNKNOWN (11 December record, "Known limits").
  4. The 6.2% null rejection holds at 40 clusters only. Analytic values are 18.8% at 4, 10.9% at 8, 8.1% at 14 and 6.8% at 24. That flag feeds the placebo rule.
  5. With few windows the placebo cell is below the minimum and is not evaluable.
- **Evidence.** 11 December record, rules 1 to 3. Accounting audit §6 and §7.
- **Likely bias.** Over-rejection of a true null with few clusters. More pass and fail flags than the nominal level implies.
- **Test.** Blind: simulate the false-failure rate of rule 1 on synthetic data over a grid of placebo-to-main noise ratios and cluster counts.
- **Decision record needed.** Yes, in the record for owner decision 1.

### A11. Multiplicity — MAJOR

- **Objection.** The code evaluates 2 directions × 4 outcomes × 4 specifications, 8 placebo screens, and fill, receipt and resilience blocks. One cell is primary. The title question needs displayed and executable outcomes read together. No rule says how.
- **Evidence.** `DIRECTIONS`, `OUTCOMES`, `SPECS` in `pmliq/stacked_event_study.py`. The 11 December record says the eight placebo checks are "not a multiplicity-controlled family".
- **Likely bias.** A referee will discount any secondary cell.
- **Test.** None.
- **Decision record needed.** Yes: one primary, a short list of secondary tests with a stated correction, the rest descriptive.

### A12. Anticipation — MINOR

- **Evidence.** No stored reward table shows an allocation dated in the future (0 of 679,730 configs). The API does not pre-announce changes. Other channels are UNKNOWN.
- **Test.** The news screen should cover venue announcements of batch changes.
- **Decision record needed.** No. It belongs in the screen procedure.

### A13. One hour is a short horizon — MINOR

- **Objection.** Makers may adjust over a day. A null in the first hour says little.
- **Test.** Watcher snapshots at later polls give longer horizons under the same ±24 h rule.
- **Decision record needed.** Yes if registered.

## Referee B — microstructure

### B1. At 100 shares the walk cost is close to the half-spread — MAJOR (BLOCKER for claims about executable liquidity)

- **Objection.** The primary outcome mostly measures the touch. It cannot show that depth behind the touch changed.
- **Evidence.**
  1. Committed PMData medians: in 16 of 19 markets the median C(100) equals half the median spread. The fillable share is 1.000 in both frames (`output/pmdata-exploratory-20261105/`).
  2. Reward minimum size is 100 shares or more in 26 of 64 rostered treated markets and 200 in 21. One qualifying order then fills the whole reference order.
  3. The reference size was fixed on 21 November, before the stacked design existed.
- **Likely bias.** None. This is construct validity. The title asks about real liquidity. The primary outcome answers for quoted liquidity.
- **Test.** Blind: on the private PMData states, the share of states where C(100) differs from the half-spread, and the same at larger sizes. This needs the owner's approval.
- **Decision record needed.** Yes: register larger sizes as secondary outcomes, for example multiples of the market's reward minimum size. Keep Q = 100 as the primary.

### B2. Spread and band depth are what the formula pays for — MAJOR

- **Objection.** The score is `((v − s)/v)² × b` inside the maximum spread and zero outside (`policy_ledger.csv`, Q-002). Size near the midpoint is the rewarded object. A fall in band depth after a cut is the first stage of the incentive. It is not evidence about real liquidity. This is red flag 10 of AGENTS.md §12.
- **Evidence.** Card, "Window and measurement": spread and "displayed depth in the frozen reward band" are secondary outcomes. Fill-based measures are "post-change descriptive measures only".
- **Likely bias.** Not a bias of the estimate. A reader would take a mechanical response for a liquidity effect.
- **Test.** After unblinding, if registered now: depth outside the band, and proxies built from public trade prices and volume. Trade history can be backfilled, so those proxies have a pre-change baseline. Any named proxy needs a verified citation first.
- **Decision record needed.** Yes: label band depth as a first-stage check and register one outcome that the formula does not reward.

### B3. Books that thin out leave the sample — MAJOR

- **Objection.**
  1. The post cost is a mean over states where the walk fills. States that cannot fill 100 shares drop out of the mean (`_book_outcomes`).
  2. A token-window counts only if 75% of slots hold a valid two-sided state. A book that is one-sided for more than a quarter of the hour is "unsupported" and missing (`post_token_window`).
  3. A market needs both tokens (`_process_market`). A market needs a valid, fillable baseline state.
  The worst outcomes are removed from every measure.
- **Evidence.** Card: "Unsupported token-windows are missing, not zero and not forward-filled"; "Cost values are not imputed when depth is insufficient". The power audit: "Informative support loss ... would bias the estimate ... and is not modeled".
- **Likely bias.** Toward zero for cuts, if cut markets thin.
- **Is a bounds analysis needed?** Yes. The card forbids imputation in the primary, so bounds must be a registered sensitivity:
  1. report the treated-minus-comparator contrast in book support, fillable share and cost support beside every cost estimate;
  2. state a limit on that contrast above which the cost estimate is not interpreted;
  3. add trimming bounds, or a cost capped at the retention limit, as a labelled sensitivity.
- **Test.** Blind: none on outcomes. Synthetic: inject thinning into the dry-run generator and check that the bounds cover the truth.
- **Decision record needed.** Yes.

### B4. Baseline and post books are truncated differently — MAJOR

- **Objection.** The watcher keeps the top 20 levels per side (`reward_watch.trim`). The capture keeps every level within 0.10 of the midpoint (`pilot_collect.top_book` with `depth_band_dollars` "0.10"). A walk more than 0.10 from the midpoint can fill at baseline and never after. A walk needing more than 20 levels can fill after and never at baseline. Band depth at baseline is measurable only when the band ends inside 20 levels, which favours thin books.
- **Evidence.** Code as cited. The synthetic band-depth placebo failed for a truncation artefact of the same family (11 December record, "Synthetic dry run").
- **Likely bias.** Unknown sign. It differs between groups if their books differ in density.
- **Test.** Blind: a synthetic fixture with deep and sparse books through the builder.
- **Decision record needed.** Yes: one retention rule applied to both sides, fixed in the builder design note.

### B5. Tick size and price level — MAJOR

- **Objection.** The outcome is in price units. The minimum cost is half a tick, and markets differ in tick size. A pooled contrast in price units is driven by the markets with the larger tick.
- **Evidence.** PMData committed medians: 0.0005 in every fee-frame market, 0.0005 to 0.0070 in the no-fee frame. The Gamma objects carry a tick-size field (`orderPriceMinTickSize`, name only read).
- **Likely bias.** Unknown. Heavy tails in window contrasts.
- **Test.** Blind: tabulate tick size by role from roster metadata with a whitelisted read.
- **Decision record needed.** Yes: report in ticks as well as price units.

### B6. Before fees, in markets that all charge fees — MAJOR

- **Objection.** All 44 treated markets of 6–11 December and all 21 eligible events are in the fee stratum. The primary cost is before fees. A change of a fraction of a tick may be small beside the taker fee. Maker rebates, paid from those fees, also reward fills and are not observed.
- **Evidence.** Accounting audit §6. `definitions.tex` (fee formula "supported for the printed tables only"; rebates unobserved).
- **Likely bias.** None on the estimate. Economic meaning is at risk (CLAUDE.md §8).
- **Test.** After unblinding: charged fees from settlement receipts for fills in the window, as a scale.
- **Decision record needed.** No. State it as a limit.

### B7. Both tokens are required, yet the books mirror each other — MINOR

- **Evidence.** PMData: the No book equals the mirrored Yes book in every jointly valid state (29 November decision). `_process_market` returns no value if either token is missing.
- **Likely bias.** None expected. Sample loss.
- **Test.** Report how many markets drop for one missing token only.
- **Decision record needed.** No.

### B8. The first minutes of the window are empty — MINOR

- **Evidence.** The window starts at the dispatch minute. The capture step ran 58.2 to 59.1 minutes. In two windows the window start is 14 to 15 seconds before the `t0` poll time.
- **Test.** Builder: clip the window at `t0` and report the first supported slot.
- **Decision record needed.** No.

### B9. Fill and resilience measures have no baseline — MINOR for the design, MAJOR for the paper

- **Objection.** They are post-only and descriptive (card). The abstract and introduction still promise evidence "after adverse selection".
- **Decision record needed.** No. The manuscript should narrow the promise.

## Referee C — data and reproducibility

### C1. Nothing can be read today — BLOCKER

- **Evidence.** `load_real_panel` raises `NotImplementedError`. `_screen_details` returns `lifecycle_incomplete` when `lifecycle_screen` is `None`, and one such market blocks every cell its window contributes to. No screen procedure exists (next section).
- **Decision record needed.** Yes, for the screen. The builder needs an approved design note and an independent reviewer.

### C2. "Metadata" files carry outcome-like values — MAJOR

- **Evidence.** Accounting audit §1. Roster manifests embed Gamma objects with `bestBid`, `bestAsk`, `spread` and liquidity fields read after `t0`. `Market.gamma` passes the object into the panel, and `_process_market` reads `volume24hr` from it. The 29 November power audit read "roster JSON only" for sizes. One PMData sample market is now a clean comparator. The 4 December window's fills were read for receipt checks.
- **Likely bias.** None if no one looks. The claim "no outcome was opened" becomes harder to defend.
- **Test.** Blind: a unit test that the builder's roster reader drops every key outside a whitelist.
- **Decision record needed.** Yes: define outcome-adjacent fields and disclose earlier reads.

### C3. The registration is not timestamped by a third party — MAJOR

- **Evidence.** The public repository was created on 1 December from an exported history (1 December decision). Commit times are set by the author. The card's registered part has SHA-256 `c13efbd7…2688cd` and the whole file `7203f5c2…7528b8` (computed 11 December; the second is in the dry-run manifest).
- **Test.** Record both hashes in the next decision record and deposit them with an external timestamp service before any read.
- **Decision record needed.** Yes, short.

### C4. The poll history is uneven and the screen has blind spots — MAJOR

- **Evidence.**
  1. From 25 November to 5 December there are 1 to 5 polls a day. Three polls on 1 December lie within four minutes.
  2. The screen counts any poll pair that overlaps a 24-hour window. Poll times vary by seconds, so the pair that ends about 24 hours before `L` is counted or not on that margin. The screen reaches back 24 to 28 hours in regular windows and 36 hours in one usable early window.
  3. `reward_watch.material` looks at the native rate and the two rule fields. In 11 cases since 6 December the total daily rate moved by $25 and 20% while the native rate did not. Sponsor rewards can change on a comparator unseen.
  4. The first six stored tables lack fetch-time fields, so their baselines fail completeness.
- **Likely bias.** Small. Over-exclusion before 6 December.
- **Decision record needed.** Yes, minor: whether a sponsor-rate move is a material change.

### C5. No test workflow, no lock file, no compiled paper — MAJOR

- **Evidence.** No workflow runs tests. The full suite fails on Windows (dry-run audit). The stacked tests pass here: 35 passed with the one real-path test deselected. Requirements are pinned without hashes. No record shows the paper compiled.
- **Decision record needed.** No. Engineering work.

### C6. Key checks are not reproducible from committed code — MAJOR

- **Evidence.** The citation audit's derivations, the mutation checks of the 11 December record and the scripts behind the accounting audit are not committed.
- **Decision record needed.** No. Commit them with tests.

### C7. A storage cap can silently stop captures — MAJOR if polling grows

- **Evidence.** `reward-watch.yml` dispatches a capture only when `steps.store.outputs.stored == 'true'`. When the monthly release reaches `raw_cap_bytes` (2 GB), baselines are not stored and no capture is dispatched. December stands at 291 MB after 62 polls. Hourly polls all day would need about 3.4 GB a month.
- **Decision record needed.** Operational. Raise the cap before any change of cadence.

### C8. The record and the manuscript disagree with the data — MINOR

- **Evidence.** `data.tex` and claim WATCH-03 still state a 1,200-minute cap. `data.tex` and `pmdata-results.tex` say the PMData sample is separate from every registered market. `definitions.tex` defines the exposure as an allocation replacement. STATUS.md does not record the 30 November window.
- **Decision record needed.** No. Consistency work.

### C9. Public issues carry reward rows — MINOR

- **Evidence.** 26 open issues labelled `reward-change` hold 2,315 table rows of condition ids with reward terms before and after.
- **Decision record needed.** In the data-rights record.

### C10. One window has twice the usual number of files — MINOR

- **Evidence.** The 9 December 10:16 shard holds 905 files. Other completed windows hold 452 to 568. Cause not examined.
- **Test.** Builder: gap and reconnect accounting for that window.
- **Decision record needed.** No.

## The lifecycle, news and interference screen

**Finding (VERIFIED by search on 11 December).** No written procedure exists.

- The stacked card says only that the screens "must be completed before any outcome read" and that complete screens are an activation condition.
- No file under `research/`, `docs/`, `pmliq/`, `scripts/` or `configs/` has "lifecycle", "news", "screen" or "interference" in its name.
- The closest text is in the 23 November card, which governs the closed study: use "timestamped venue notices and primary announcements", record events "while blinded to outcomes", "Do not infer news from a price move", and group linked markets into one cluster.
- No source list, no classifier, no pass or fail rule, and no rule for UMA `proposed` or `disputed` states exists. The 25 November review named that last gap.

**What a procedure must fix (PROPOSED outline, not a decision).**

| Element | Minimum content |
|---|---|
| Sources | `market_lifecycle` rows of the capture; Gamma active, closed and accepting-orders flags; venue announcements; the resolution source named in each market's rules |
| Window | From 24 hours before `L` to the end of the capture |
| Fail rules | Closed, halted or resolved; UMA `proposed` or `disputed`; a rule or fee change; a scheduled resolution event inside the window; a venue announcement that names the market or its program |
| Interference | Treated markets that share tags or a series form one cluster; comparators that share them are excluded |
| Who classifies | A rule in code for lifecycle fields. For news, a second reader who has no access to outcomes, with a dated log |
| Blinding | The classifier sees identifiers, titles, rules and timestamps only |
| Output | `pass`, `fail` or `incomplete` per market, with the source row |

## Ranked candidate pre-outcome decisions

All are for the owner. None is applied. "Why now" says what is lost if the decision waits until after unblinding.

| Rank | Decision | Options | Recommendation and reason | Why now |
|---|---|---|---|---|
| 1 | What the study is, given A1 | (a) keep the card and wait; (b) keep the card and capture more hours; (c) add a second registered design on watcher snapshots; (d) weaken the ±24 h rule; (e) stop and pivot to a measurement paper | (b) and (c) together, keep the ±24 h rule, and write stop criteria. The rule is what makes an event clean. Weakening it buys few events (accounting audit §3). | Every option is legitimate only while outcomes are closed |
| 2 | A watcher-snapshot design (new identification card) | (a) none; (b) secondary to the capture design; (c) primary, with captures as a high-resolution subsample | (b) at least. The watcher stores a book snapshot for almost every rewarded token at every poll, in band or not. Clean events outside the band, including the batches of 6 to 10 December, have snapshots before and after. Pre and post are measured the same way, and eight polls a day give a pre-path. Limits: single states, top 20 levels, change time known to 1 to 6 hours. | Watcher books are unopened. A card can still be registered |
| 3 | Capture band and poll times (operational) | (a) keep; (b) hourly polls and captures through the afternoon and evening UTC; (c) all day | (b), after raising the storage cap (C7). The loss is running now. The band is not a registered parameter. | Missed brackets cannot be recaptured |
| 4 | Stop and pivot criteria | Dates and counts | Write them. Suggested form: by a fixed date, at least N contributing windows on D days in M themes, else pivot. | CLAUDE.md §11 requires written criteria before large collection |
| 5 | Record for owner decision 1: clusters, intervals, sample close | Cluster as bracket, UTC day, or episode; interval as percentile, *t* with G − 1 df, or sign-flip | Cluster on the UTC day of `t0` and merge adjacent batch brackets into one episode. Keep the registered point estimate. Report the registered interval and a day-clustered interval, and add a *t* or sign-flip interval as a labelled check. State which interval rule 1 uses; the wider is the safe choice. Close the sample by a rule in contributing windows and days. | Intervals chosen after seeing estimates are exploratory |
| 6 | Family definition | Gamma event id; shared tags or series | Shared tags or series, frozen before outcomes, as the earlier card required | The 12-family minimum can be met by one theme today |
| 7 | Venue-wide brackets and interference | Keep; flag and report apart; exclude | Flag by a threshold on the share of the total rate that moved, and report those windows apart | The largest window is such a bracket |
| 8 | Exposure definition | Any large rate move; allocation replacements only | Report both. Say in the paper which one the primary is | 74% of moves are in place |
| 9 | Outcome additions | Larger sizes; depth outside the band; a trade-based proxy; ticks | Register larger sizes and one outcome the formula does not pay for. Label band depth as first stage | B1, B2 |
| 10 | Missing-data rule | None; support contrast; bounds | Support contrast beside every estimate, a stated limit, and bounds as sensitivity | B3 |
| 11 | Measurement harmonisation | Leave to the builder; decide now | One retention rule for baseline and post, in the builder design note | B4 |
| 12 | Falsification additions | None; pre-path; comparator-only placebo windows; baseline balance | All three. They use data already collected | A2, A3, A10 |
| 13 | Weights and dose | Window-equal only; add event-weighted and dose-response | Add both as labelled secondary results | A8 |
| 14 | Screen procedure | Rule-based; manual; defer | Rule-based for lifecycle, second reader for news | C1 |
| 15 | Blinding scope | As is; whitelist rule and disclosure | Define outcome-adjacent fields, add the whitelist test, disclose earlier roster reads | C2 |
| 16 | Roster rule going forward | As is; screen candidates on pre-`L` history at freeze | Screen treated and comparator candidates on settings before `L` only. It wastes fewer slots and uses no post-change information | A6, A7 |
| 17 | Windows before 6 December | Keep; report apart; exclude | Report apart by bracket width. The 30 November window has a 12-hour bracket | A3 |
| 18 | Multiplicity | None; hierarchy | One primary, few secondary tests with a correction, the rest descriptive | A11 |
| 19 | Timestamp of the record | None; external deposit of hashes | Deposit | C3 |
| 20 | Variance in real units | PMData floor; label-blind pooled SD; wait | PMData floor now; decide the pooled SD in the record of item 5 | Accounting audit §8 |

## Limits of this review

- It rests on six days of regular polling and on upper bounds.
- It did not read any book, fill or Gamma value, so no objection is tested on outcomes.
- Directions of bias are reasoned, not estimated. Several rest on hypotheses that are marked.
- No literature was searched or cited. Named methods in the ranked list need verified citations before they enter a decision record or the manuscript.
- The same agent wrote the accounting audit. A reviewer who wrote neither should check both.

## Addendum — 11 December 2026, the owner's decisions on this review

*Appended on 11 December 2026 UTC. The text above is unchanged from the version the owner decided on.* The decisions are in the [owner decisions record](../decisions/2026-12-11-owner-decisions-collection-and-design.md). No outcome data were opened.

| Ranked item | Decision | Where |
|---|---|---|
| 1. What the study is | Keep the stacked card and the ±24 h rule. Capture at all hours. Draft a second design. Write a stop rule. | Rows below |
| 2. Watcher-snapshot design | A draft card, not registered. Watcher books stay closed. | [Draft card](../identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md) |
| 3. Capture band and poll times | Polls and captures at every hour, all day UTC, with storage raised first | Pull request #40 |
| 4. Stop and pivot criteria | Stop date 5 February 2027 at 24 contributing windows, 12 UTC days and 8 Gamma event families. Interim check 8 January 2027. | [Stop rule](../decisions/2026-12-11-stacked-stop-rule.md) |
| 5. Clusters, intervals, sample close | UTC-day clusters. The registered and the day-clustered interval are co-primary, and both must exclude zero. A sign-flip check is a labelled secondary report. The read needs 40 windows on 20 days. The placebo margin uses the day-clustered interval. Adjacent brackets are not merged into episodes. | [Sample-close and inference record](../decisions/2026-12-11-stacked-sample-close-and-inference.md) |
| 6. Family definition | The registered Gamma event family is kept. | Objection A9 stands as a stated limit. |
| 7. Venue-wide brackets | Excluded when the total displayed rate changes by 25% or more, up or down. The 30 November window is excluded. | Owner decisions record |
| 20. Variance in real units | "PMData variance. Skip it." | Nothing done |
| 8 to 19 | Not decided | They stay candidate decisions. Each is legitimate only before outcomes are opened. |

### What the decisions do to the objections

- **A1** (the eligible sample is one batch). The batch is now excluded. The upper bound is one contributing cut window with one event. The blocker stands until all-day capture adds windows.
- **A5** (venue-wide cut). Answered for brackets that meet the 25% rule. Reallocation inside smaller brackets is not addressed.
- **A6, item 1** (the band). Answered by all-day capture, once pull request #40 is merged.
- **A9** (clusters and families). Answered in part: days are clusters. Families are unchanged.
- **A10** (placebo and interval). Answered in part: the rule now names its interval. Its false-failure rate is still unknown.
- **C1** (nothing can be read). Unchanged. No builder and no screen procedure exist.
- **C2** (metadata files carry outcome-like values). The committed fetch keeps whitelisted fields only, and its tests fail if a Gamma value survives. Earlier roster reads are not yet disclosed in a record.
- **C6** (checks not reproducible). The accounting and power scripts are now committed with tests. Three figures of this review are still not recomputed by a committed script: the reward minimum sizes behind B1, the terms comparison behind A7 and the file counts behind C10.

### Corrections

- The table "Blind checks run for this review" gives 9.2% clean out of band. With poll pairs admitted by coverage alone it is 9.8% (accounting audit, addendum A2). The in-band figure of 0.7% does not change.
- The inputs list links to the citation audit of 11 December. That file is uncommitted work in a shared checkout and is not in the repository (round 1, decision 4 of the owner decisions record).

### Independence

Unchanged. One agent wrote the accounting audit, this review, the records of the owner's decisions and the draft card. No reviewer who wrote none of them has checked any of them.
