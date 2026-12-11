# STATUS

## 11 December 2026 UTC — post-merge owner decisions and synthetic inference

The [post-merge decision](decisions/2026-12-11-post-all-day-capture-owner-decisions.md)
confirms the four inference readings and the 8-week stop package (24 contributing
cut windows, 12 UTC days, 8 registered Gamma event families). Hourly windows
are primary in the stacked study; report the old eight-poll period separately
and pool it only in a labelled sensitivity. The draft watcher-snapshot design
uses only the hourly sample, does not pool the observed batches, and whitelists
the Gamma event/series ID for theme assignment (first tag as fallback).

The stacked estimator now reports both co-primary intervals, the day-based
placebo margin and the secondary sign-flip check in the synthetic dry run.
New public capture-dispatch issues contain aggregate counts only. No outcome
data were opened, the manuscript is unchanged, and Gate 0 and Gate 2 remain
**OPEN**. The real panel builder and independent review remain outstanding.

## 11 December 2026 UTC — collection accounting, owner decisions, sample close and stop rule

A blind [collection accounting audit](audits/2026-12-11-stacked-collection-accounting.md) and an [adversarial review](audits/2026-12-11-stacked-adversarial-review-proposed.md) read private metadata only: reward tables, roster manifests, shard manifests and, by a later approval, five fields of the Gamma archives. No outcome data were opened and no registered parameter changed.

- **Finding.** Captures completed at about three a day on 6–11 December, but under the registered ±24 h settings screen almost no rostered treated market qualifies. On 6–10 December, 201 of 209 clean large cuts fell outside the 08:00–12:30 UTC capture band.
- **Owner decisions**, logged in the [owner decisions record](decisions/2026-12-11-owner-decisions-collection-and-design.md):
  1. Poll and capture at every hour, all day UTC (pull request #40).
  2. Exclude the windows of 30 November 09:55 and 4 December 08:45 UTC, and any window whose bracket shows the total displayed rate changing by 25% or more. After the exclusions the upper bound is 1 contributing cut window with 1 event.
  3. [Sample close and inference](decisions/2026-12-11-stacked-sample-close-and-inference.md): the first read needs 40 contributing cut windows on 20 UTC days. A day-clustered interval is co-primary with the registered interval, and both must exclude zero. The placebo margin uses the day-clustered interval. A sign-flip check is a labelled secondary report.
  4. [Stop rule](decisions/2026-12-11-stacked-stop-rule.md): interim check on 8 January 2027 (8 windows, 5 days) and stop date 5 February 2027 (24 windows, 12 days, 8 Gamma event families).
  5. The stacked card and its ±24 h rule are kept. A [watcher-snapshot card](identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md) is drafted and not registered. No watcher book has been opened for a price, size, spread, depth or cost.
  6. The stacked study is the working design, and S1 to S3 are parked. This is a direction, not a Gate 2 decision.
- **Code.** `scripts/blind_metadata_fetch.py`, `scripts/blind_collection_accounting.py` and `scripts/stacked_power_roster_cells.py`, with unit tests, recompute the audit's main tables.
- **Not done.** The estimator does not yet compute the day-clustered interval or the sign-flip check. No panel builder, no lifecycle, news and interference procedure and no independent review exist. The manuscript is not updated.

Gate 0 and Gate 2 remain **OPEN**.

## 11 December 2026 UTC — stacked study pre-unblinding decisions

The [pre-unblinding decision record](decisions/2026-12-11-stacked-pre-unblinding-decisions.md) was written before any outcome data were opened. It settles the open readings from the [blind dry-run audit](audits/2026-12-08-stacked-estimator-blind-dry-run.md) with six owner choices:

1. The pre-poll placebo passes only if the main 95% CI of the same direction and outcome excludes zero and |placebo| is under both half the main CI half-width and half of |main estimate|. A zero or non-significant main makes it uninformative. Both ratios and the flag are reported, and neither an uninformative nor a non-evaluable check is ever a pass.
2. The placebo uses exactly the main contrast's windows. The synthetic run goes from 41 to 40 windows.
3. No small-cluster correction is added.
4. The 30-of-60-minute windows of 28–29 November fail the 75% support rule and are counted as non-contributing.
5. Program-rule events get no estimate, which is recorded as a stated limitation.
6. The resilience minimum applies per direction, each direction with its own comparator group.

A further owner amendment covers suppression. While a direction is suppressed or below the minimum, it prints only its status, window counts, screen market counts and pre-change cost support. Fill, receipt, depth-status, retained-exhaustion, post-change cost-support and resilience counts are blanked.

Each of the audit's 20 items is marked confirmed or changed. `pmliq/stacked_event_study.py` (now `stacked-event-study-v2`), the renderer and the tests implement rules 1, 2 and 6. The identification card gains an appended, dated clarifications section; no registered text or parameter changed. The regenerated synthetic dry run keeps the headline recovery unchanged (0.005 on C(100), 0.010 on spread) and flags the injected pre-trend. The real-data panel builder is the next step and needs independent review. Gate 0 and Gate 2 remain **OPEN**.

## 8 December 2026 UTC — blind stacked estimator and synthetic dry run

The stacked reward-change estimator (`pmliq/stacked_event_study.py`), synthetic runner (`scripts/run_stacked_event_study.py`) and watermarked table/figure renderer (`scripts/render_event_study_tables.py`) implement the 27 November identification card and are verified on synthetic data only: exact recovery of injected effects, pre-trends and exclusions, and a 1,000-replication Monte Carlo with calibrated null size (6.2% at 40 clusters) and 94–95% coverage. All outputs in `output/stacked-event-study-synthetic-dryrun/` are labelled SYNTHETIC / BLIND DRY RUN. Real capture paths are refused without `--unblind-approved`, and the raw capture → panel builder is not yet written. No outcome data were opened and no registered parameter changed. Twenty implementation readings that need confirmation before unblinding are listed in the [audit](audits/2026-12-08-stacked-estimator-blind-dry-run.md). Gate 0 and Gate 2 remain **OPEN**.

## 7 December 2026 UTC — manuscript: on-chain roles and charged fees

The manuscript data, definitions, methods, limitations, introduction and abstract now describe Polygon settlement-receipt matching (`pmliq.polygon_fills`, [`docs/POLYGON_FILLS.md`](../docs/POLYGON_FILLS.md)): verified maker/taker roles and per-order charged fees for exactly matched public trades, validated 1,244/1,244 on one held 4 December 2026 sample. Claim rows OBS-06 and OBS-07 record the evidence and caveats (operator-supplied charged fees are not schedule proof; maker rebates are unobserved; ExchangeV3 PositionManager token ids; identical simultaneous fills can remain ambiguous). No outcome data were opened and no registered parameter changed. Gate 0 and Gate 2 remain **OPEN**.

## 2 December 2026 UTC — pre-outcome 40-window target and exploratory manuscript sections

The [40-window target decision](decisions/2026-12-02-stacked-target-40-windows.md) is recorded before any reward-change event outcome data are opened: the first pooled cut-direction read targets 40 contributing independent event-window clusters, with about 45 dispatches as planning allowance; the registered 24-cluster floor remains a minimum, not the target. The manuscript now has an abstract, exploratory PMData results and limitations sections. PMData results are descriptive measurement validation only and make no fee or reward effect claim. Gate 0 and Gate 2 remain **OPEN**.

## 1 December 2026 UTC — public code / private raw-data split

Diego approved making the code repository public so public-repository Actions minutes do not constrain reward-change captures. The existing private `diegourda/polymarket-liquidity` repository keeps its name and the raw release assets, pilot `data` branch, PMData files and widened-roster census branch; a fresh public `diegourda/polymarket-liquidity-public` receives only audited code/research history. Public workflows use a least-privilege `DATA_REPO_TOKEN` only for the private data repository. No registered research parameter, eligibility rule, capture window, roster size, threshold or outcome definition changes.

## 29 November 2026 UTC — PMData historical-book pipeline (exploratory)

An exploratory PMData pipeline downloads a frozen 24-market, two-day sample (5–6 November 2026, off every registered study market and window), keeps raw files in a private release with SHA-256 manifests, replays L2 into validated 10-second book states and matches trades to prevailing books. Source checks, sample rule and limits are in the [decision record](decisions/2026-11-29-pmdata-exploratory-pipeline.md); outputs are in `output/pmdata-exploratory-20261105/`. Exploratory only: no reward or fee causal claim, and Gate 0 and Gate 2 remain **OPEN**.

## 29 November 2026 UTC — capture windows no longer halt on the pilot's global change stop

Both treated/comparator capture windows (28 and 29 November) stopped after 30 minutes with `rule_fee_reward_change_over_20_percent`: 11 of 50 and 24 of 56 roster markets received further reward-allocation replacements during the window. The [decision](decisions/2026-11-29-capture-global-change-stop.md) disables only that global stop in the event template; per-market exclusions and the card's stability screens are unchanged. No registered parameter changed and no outcomes were opened. Gate 0 and Gate 2 remain **OPEN**.

## 27 November 2026 UTC — Gate 1 failed exactly; stacked card registered

Gate 1 on the original 48-hour pilot is **FAILED** exactly as registered: cadence and Q=100 displayed-depth executability pass, but the all-fills matching criterion fails because duty-cycle backfill returns fills from intervals without contemporaneous books. See the [audit](audits/2026-11-27-gate1-pilot-feasibility.md) and [decision](decisions/2026-11-27-gate1-pilot.md). The inside-capture diagnostic supports continuous-window feasibility but is not a gate pass. The executable-liquidity measurement scope is revised: the pilot is not a primary fill-quality panel, and future fill measures are restricted to verified continuous coverage.

The [stacked reward-change identification card](identification_cards/2026-11-27-stacked-reward-change-event-study.md) is registered before opening event outcomes. It fixes large rate-event thresholds, 60-minute post-detection captures, comparator and contamination rules, minimum event/cluster counts, and adopts resilience only as a secondary post-change descriptive measure. Collection is being retargeted accordingly: captures now use treated/stable-comparator rosters rather than the legacy generic top-volume roster. Gate 0 and Gate 2 remain **OPEN**; no event outcome read is authorized.

## 26 November 2026 UTC — manuscript data, measurement and methods draft

The [manuscript draft](../paper/manuscript/) now has a data section (48-hour pilot, post-change capture, live reward watcher, gaps and storage), revised definitions (reward-change exposure, timestamp and poll-bound rules, scheduled 13:30 UTC boundary, resilience candidate, public-data limits) and revised methods (Gate 0 on the 23–25 November reward changes and an unregistered plan for a stacked event study over watcher-detected changes). Factual statements map to rows in `claim_evidence.csv`, and eight references from the literature matrix were checked against Crossref or arXiv. Diego's review of PR #36 settled the open questions: the 11,684 pilot fill rows are also 11,684 distinct trade keys across jobs ([`pilot_fill_dedup.py`](../scripts/pilot_fill_dedup.py)); the two post-change directories share 469 trade keys, leaving 12,285 distinct fills of 12,754 rows ([`postchange_fill_overlap.py`](../scripts/postchange_fill_overlap.py)); the 23–25 November changes stay out of the stacked sample; no capture budget goes to pre-change windows; stacked thresholds and the resilience definition are fixed in the identification card before any event data are opened. No outcomes are reported; Gate 0 remains **OPEN**. **Next step after merge:** evaluate Gate 1 on the pilot data.

## 25 November 2026 UTC — reward-change Gate 0 decision

Poke decided under Diego's delegation that Gate 0 remains **OPEN** for the reward-change event study. The [Gate 0 decision and pre-outcome amendments](decisions/2026-11-25-gate0-reward-change.md) adopt the [independent review](audits/2026-11-25-gate0-independent-review-reward-change.md): no outcome read is authorized. Event 1 does not meet the registered three-cut coverage minimum; Event 2 is contaminated by further reward changes inside `[6,24h)`; data rights remain owner-scoped internal use, not permission. The amendments define exposure as a reward-allocation replacement with a new displayed rate and relabel the 13:30 UTC boundary as a scheduled boundary, not an observed rollout.

## 24 November 2026 UTC — post-change pilot-ID split

The [split deviation](decisions/2026-11-23-reward-change-event-study.md#24-november-2026-utc--pilot-id-split-and-eligibility-carry-forward) records the logger-reported 3.794 s WS/book gap and reconnect error, and carries forward all 14 old-pilot exclusions despite the new pilot's state reset. Gate 0 remains **OPEN**; coverage only.

## 24 November 2026 UTC — second reward change, conditional registration

The [24 November deviation and amendment](decisions/2026-11-23-reward-change-event-study.md#24-november-2026-utc--second-reward-change-and-collection-deviation) record six further changes, the Event 1 cutoff and the logger halt (resumed capture from `2026-11-24T11:22:00.388Z`, logger-reported). Event 2 is secondary only, never pooled with Event 1, and the 50 → 350 raise is an unpooled single-market descriptive case. No outcomes were opened; Gate 0 remains **OPEN** and work is limited to coverage.

## 23 November 2026 UTC — reward-rate event-study pre-registration

The [version 1.1 protocol](identification_cards/2026-11-23-reward-change-event-study.md) fixes a pre-ExchangeV3 comparison for five reward-rate cuts, a separate descriptive raise case, and a secondary across-rollout comparison. The [same-day amendment](decisions/2026-11-23-reward-change-event-study.md) records comparator eligibility, the reported late start and the storage deviation. No post-change outcomes were opened. Gate 0 remains **OPEN**; no comparison or outcome analysis is authorized by this record.

## 22 November 2026 UTC — scoped Geo forward-roster feasibility record

Under the unchanged Geopolitics clause rules (the v2 builder), no fee/zero pair forms among the coded markets across all 167 CLOB-positive Geopolitics conditions (8 inside the 626 cohort, 159 outside). The committed aggregate summaries at [71d39a4](https://github.com/diegourda/polymarket-liquidity/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/README.md) cover the completed outside159 pass: 159 → 4 clause-complete → 2 agreed fees → 0 mapped, with zero edges/pairs and no canary. Clause coverage remains limited: 70 of 347 prior annotations pass compatibility; 155 of 159 outside conditions are unresolved, including 130 insufficient outcome referents. This limits the rules, not semantic overlap. The summary reports 141 earlier freeze files hash-identical and no new requests. Separately, original v1 and v2 have zero final pairs, Geo v1/v2 zero pairs, and non-Geo v3 one pair retained only as a finished approximately 600 s smoke test, not recurring collection. V1 remains unchanged; later passes are exploratory. No independent replay, fee-effect, liquidity-outcome or general category-matching failure is asserted. The [rule-iteration agreement](decisions/2026-11-22-forward-roster-matching-rules.md) is unchanged; see the [updated audit](audits/2026-11-22-forward-roster-feasibility.md) for labeled denominators and separate passes. Gate 0 remains **OPEN**.

## 22 November 2026 UTC — job 11 clock-offset measurement verified

The [measurement-status update](decisions/2026-11-21-measurement-parameters.md#two-clock-prevailing-state-eligibility) replaces planned NTP measurement with verified start/end samples from job 11's pinned data-branch records. Jobs 1–10 lack measured offsets; HTTP Date remains a coarse one-second check, not the offset measure. Endpoint samples do not establish continuous drift bounds or agreement of exchange clocks. The primary two-clock rule is unchanged for all jobs; no pilot outcome numbers or timestamp corrections are introduced. Gate 0 remains **OPEN** on independent review and final pilot coverage.

## 21 November 2026 UTC — October policy and settlement appendix

October is retained in the manuscript only as a policy and settlement audit, with no liquidity comparison (including descriptive outcomes) or fill-quality conclusions; PMData remains on hold. The [consolidated audit](audits/2026-11-21-october-fee-flip-verification.md) preserves the supplied public-source and logger checks, including four one-sided post-start receipts and the unsuccessful bounded pregame-isolation follow-up. Same-condition debit switches, exact activation, pregame exposure, interior-price NHL curves and historical quote-term stability remain unverified. Gate 0 remains **OPEN** on independent review and final pilot coverage.

## 21 November 2026 UTC — post-pilot raw-data storage

Poke decided under Diego's delegation that raw post-pilot data stay out of git, including the `data` branch: historical pulls go on the logger's VM and forward-roster shards to this repository's private GitHub release assets, both with SHA-256 manifests; a private Hugging Face dataset is the backup. Nothing is redistributed. No REPRO-01 exception is needed; see the [storage decision](decisions/2026-11-21-post-pilot-raw-data-storage.md). Gate 0 remains **OPEN** on independent review and final pilot coverage.

## 21 November 2026 UTC — SRC-015 scope widening

Diego selected "Widen, include PMData free" on the sign-off card, as relayed by Poke. The [decision](decisions/2026-11-21-src015-scope-widening.md) widens scope to public read-only historical Polymarket trades around vetted policy changes, a larger category-matched forward roster and PMData's free historical-book tier. It remains free and internal-analysis only, with no credentials beyond a PMData free account and no raw-data redistribution; derived results may be published as PMData's license allows. The card's personal-research, not company, license basis is not independently verified. Post-pilot storage is governed by the separate [storage decision](decisions/2026-11-21-post-pilot-raw-data-storage.md); the raw-data storage exception remains pilot-only. No rate-limit or terms relaxation is granted. Gate 0 remains **OPEN** on independent review and final pilot coverage.

## 21 November 2026 UTC — clock diagnostics amendment

Owner requested bounded, non-fatal per-job SNTP start/end observations and
summaries of existing HTTP Date headers; diagnostic only, no timestamp
correction. Effective from the first job after this amendment merges; see the
[pilot decision](decisions/2026-11-21-public-api-collection-pilot.md).
Nine historical backfill annotations were additively committed to `data` in
`9435f91b72e15550dcb264a06af6dbd338b7144d`; rerun found 0 new / 9 existing.

## 21 November 2026 UTC — manuscript definitions and methods draft

A LaTeX draft of the definitions and methods sections is in [`paper/manuscript/`](../paper/manuscript/). It fixes vocabulary, units and measurement procedures only and reports no estimates or comparisons; Gate 0 remains OPEN. Measurement parameters were fixed before outcomes were inspected ([decision](decisions/2026-11-21-measurement-parameters.md)), including the Gate 1 feasibility thresholds. Raw pilot data may stay on the `data` branch for the 48-hour pilot only ([exception](decisions/2026-11-21-pilot-raw-data-storage-exception.md)). On 21 November Diego approved the Phase 1 source corrections and the November ledger entries (SRC-020 verified as published, rollout not verified) and the narrow SRC-015 scope ([sign-offs](decisions/2026-11-21-gate0-owner-signoffs.md)). Gate 0 stays OPEN on the independent review and final pilot coverage only.

## 21 November 2026 UTC — Gate 0 independent-review outreach

Diego sent the Gate 0 independent-review ask to Philipp Dubach on 21 November 2026. The review has not yet been received. Gate 0 remains **OPEN** on independent review and final pilot coverage ([record](decisions/2026-11-21-gate0-owner-signoffs.md#3-independent-review-outreach)).

## 21 November 2026 UTC — public read-only collection pilot

The user approved a small, free collection pilot on Polymarket's public read-only APIs, recorded in the [pilot decision](decisions/2026-11-21-public-api-collection-pilot.md). It covers 48 hours, 21–23 November, with a frozen roster of up to 60 markets. It is a Gate 1 data-feasibility check only. **Gate 0 remains OPEN**, and no treatment or comparison is constructed. SRC-015 (Terms of Use) is cleared for this pilot's public read-only access and internal analysis only ([sign-offs](decisions/2026-11-21-gate0-owner-signoffs.md)). Raw pilot data on the `data` branch are allowed for this pilot only ([exception](decisions/2026-11-21-pilot-raw-data-storage-exception.md)).

## Current handoff | 19 November 2026 UTC

**Phase 1 complete. Gate 0 open.** The [accepted Phase 1 handoff](decisions/2026-11-19-phase1-handoff.md) carries forward unknown market coverage, the proposed policy corrections, and the approvals needed for a Phase 2 pilot.

The [two-page decision brief](../output/pdf/coauthor-decisions-current.pdf) records observed execution opportunities and the limits of the available comparisons. Gate 0 remains open. Three records would change the next decision.

- An ordered credit register and independently itemized settlement would identify the first eligible quote payment before inspecting fills.
- Time-stamped rules, effective fees and an unaffected comparison would support a market-level test using the same 100-share order.
- A prelisted November account-market roster, including inactive pairs, and independently dated scores and rebates would permit a check of the announced maker threshold. At the time of review the announced November 20 cutover was still ahead. The proposed material difference of 100 extra passive shares per pair over 24 hours awaits coauthor judgment.

### 19 November clarification on the July settlement

The July calculation concerns one transaction selected from a published paper. The local scope called for explicit approval before querying Polygon. The subsequent audit records that a general instruction to continue was interpreted as approval. The team made two read-only calls, one for the chain ID and one for the receipt. The record does not establish explicit approval of that exception. See the [dated scope](audits/2026-11-19-one-receipt-scope.md) and the [execution audit](audits/2026-11-19-observed-mint.md). The observed debit of 26.3027 pUSD includes a 0.9873 pUSD fee. This check establishes the cost of that transaction only. The [existing acquisition decision](decisions/2026-11-17-phase2-scope-proposal-approval.md) governs any further collection.

<details>
<summary>Earlier research entries from 19 November, in chronological context</summary>

## Earlier work on 19 November

The [August reward-cap check](audits/2026-11-19-august-reward-cap-check.md) bounds the part of a published payment-date total that could have come from the special BTC allocation. Under the configured cap, at least $24,311 of $324,311 required another source. Individual earning markets remain unresolved. A $15,056 group payment is a dated lead without a recipient-level settlement statement.

The [competing paper designs](identification_cards/2026-11-19-competing-paper-designs.md) compare a paid-account trace, the November maker cutoff, an August market-wide interruption, and an optional quote-size study. Wang's supplement reports 38 recipients without maker fills in its queried August histories and identifies a second two-hour change in BTC reward settings. Neither fact identifies earned money for a given BTC condition. The reviewed 21 July manual does not support the dating claim in Q-004. Use the 7 August manual as the verified capture pending coauthor disposition.

**Current decision brief.** Diego's [current two-page decision sheet](../output/pdf/coauthor-decisions-current.pdf) and [editable text](audits/coauthor-decisions-current.md) cover the payment, November and book decisions. The [activity export check](audits/2026-11-19-activity-export-projection.md) proves the official TypeScript client drops the condition on a reward row. The [historical settlement audit](audits/2026-11-19-earning-day-settlement-clock.md) distinguishes dated accruals from cash settlement. The issuer's ordered register and itemized settlement remain missing. No first eligible credit, market allocation or execution overlap can yet be reported. The inquiry stays unsent.

The [publication and credit-register audit](audits/2026-11-19-published-payout-registers.md) identifies a program-coded transfer index as a possible future cross-check. A participant describes 28 nights of combined quote and fill incentives. Its public figures lack the allocation needed for the pilot. Historical wallet-level coverage and use rights remain open.

The [anonymous-book audit](audits/2026-11-19-anonymous-book-reward-shares.md) identifies a frozen one-day snapshot release for a possible displayed-cost check. Even at an actual scoring draw with complete eligible side totals, unknown maker ownership can change an account's normalized share. The release has no payment or account records. A larger book extraction would leave the payment-selection gate open.

The [November score check](identification_cards/2026-11-19-maker-score-from-aggregates.md) shows when a pre-period aggregate can assign the first cutoff. Equal shares and equal cash turnover can conceal opposite tiers. Independent issuer scores and actual credits remain unavailable.

The [November pool-versus-tier test](identification_cards/2026-11-19-november-pool-versus-tier.md) shows how two reconciled accruals from one market-day could reject the former common pool without a census of makers. The scheduled first cutoff can leave both makers earning less than under the old schedule. Before follow-up, the version 1 comparison still needs a fixed roster. A later statement can verify a payment even if that roster deadline is missed.

The [pre-reform candidate frame](identification_cards/2026-11-19-november-candidate-frame-by-reference.md) fixes a source revision and three 10 November partitions by reference. The candidate population is pairs with a verified passive execution on that date. No rows have been obtained or roster validated. The release ends too early to assign launch tiers. The venue's cumulative sponsored-income field also includes yield and referral income. It cannot attribute a sponsored quote payment. Diego's brief gives an explicit candidate economic effect for review.

The [settlement and coverage check](audits/2026-11-19-matched-principal-and-fill-coverage.md) distinguishes matched principal from tendered funds on mints and merges. Both decoder versions reproduce July's net cost in a [clean local replay](../data/manifests/settlement-principal-20261119T013329334280Z.json). A taker-only export cannot establish absence of passive fills.

The [July fee audit](audits/2026-11-19-july-fee-validation.md) shows that two different schedules reproduce the 0.9873 pUSD charge. The deployed contract bounds a positive fee cap below by 390 basis points and also permits a disabled cap. Its receipt supplies no maker-level split of the taker's fee. A second taker price under the same verified schedule would distinguish the two candidate formulas.

The [fixed-share book audit](audits/2026-11-19-fixed-share-opportunities.md) implements the proposed 100-share cost and old-price depth checks on synthetic books. It records how gaps, partial depth and intermittent snapshots limit fillability and first-recovery claims. The [offline run](../data/manifests/displayed-liquidity-20261119T014258670417Z.json) records the independent checks. No historical book has passed validation.

The separate [July condition replay](../data/manifests/july-condition-20261119T010405646262Z.json) links the two filled position IDs to one condition and binary partition. The [continuation record](decisions/2026-11-19-payment-evidence-continuation.md) explains the deployed adapter's Yes/No convention. A named International event and incentive status still require independent historical evidence. The [November amendment](identification_cards/2026-11-19-november-tier-evidence-amendment.md) identifies a possible overlap with signer capacity and a scoring ambiguity for fee-paying Combos. The version 1 protocols remain frozen. No roster or empirical treatment has been constructed.

Two public-source checks now have concrete results. The venue's [six-order scoring example](audits/2026-11-19-quote-score-side-discrepancy.md) groups two complementary orders differently from its own equations, yielding 111.11 versus 91.67 illustrative points. The [epoch 56 archive catalog](audits/2026-11-19-epoch56-source-test.md) identifies a configuration capture from April 2023. Neither source establishes a settled payment.

### Earlier handoff on 19 November

**Coauthor review.** Start with the [two-page decision sheet in English](../output/pdf/coauthor-decisions-2026-11-19.pdf) or its [editable text](audits/2026-11-19-coauthor-decisions.md). For Phase 1 inspect the [proposed corrections](audits/2026-11-18-s2-phase1-proposed.patch) and the [issue-by-issue rationale](decisions/2026-11-18-s2-pilot-preparation.md). For Phase 2 use the [reward selection rule](audits/2026-11-19-reward-pilot-selection.md), the [November maker protocol](identification_cards/2026-11-19-november-prospective-protocol.md) and the [optional resilience amendment](audits/2026-11-19-resilience-review.md). The [outreach draft](audits/2026-11-18-s2-pilot-outreach.md) now asks whether the first eligible payment can be documented regardless of its complexity. It has not been sent.

Phase 3 requires a coauthor choice among these designs after feasibility evidence. Phase 4 requires frozen outcomes, units, coverage, exclusions and inference. Phase 5 requires independent exposure, support and falsification. Phase 6 requires independently reproduced results and permitted replication materials. The [roadmap](../.planning/ROADMAP.md) gives the acceptance criteria. The only observed pilot here is the published July trade. A second reader reproduced its cash flows directly from the local raw receipt.

The [prospective feasibility record](decisions/2026-11-19-prospective-feasibility-record.md) preserves the two local protocol versions before the announced November reform. S1 specifies a common pre-trade observation time and a check on actual rebates. S2 selects a credit before examining trades and reports monetary bounds for signed earning adjustments. The two published earnings endpoints use different sponsored-filter semantics. Historical evidence and coauthor disposition remain pending.

One [published mint reproduced from its Polygon receipt](audits/2026-11-19-observed-mint.md) reconciles all three participants’ cash and share transfers. The taker paid 26.3027 pUSD for 115.07 shares, including a 0.9873 pUSD fee. Against the midpoint reported by the paper, the signed effective spread moves from −2.000 to −0.284 cents per share when that fee is included. Both passive orders record zero execution fees. Historical rewards and the market crosswalk are still unverified.

The [offline batch checker](../scripts/reconcile_quote_batch.py) compares the independent statement inventory with normalized earning components and the settled amount. It distinguishes an exact market allocation from a balanced payout with an unassigned adjustment. The [worked example and input contract](identification_cards/s2-paid-quote-reward-overlap.md#when-the-exact-split-is-missing) use synthetic records only.

The [one-page note for Diego](../output/pdf/nota-diego-2026-11-19.pdf) summarizes the new fee evidence, the proposed wallet study and the one-receipt request as it stood before acquisition. [Editable rendering source](../scripts/render_pilot_update_20261119.py)

The [February fee-unit check](identification_cards/s1-fees-and-maker-rebates.md#february-fee-units-a-check-on-all-published-rows) reproduces all 42 cash amounts and effective rates in the two venue tables. The printed expression multiplied by price matches the cash column. Reading the expression directly as cash matches four displayed amounts. The capture documents units and table arithmetic. Production debits and refunds remain unverified.

The [order-timing check](audits/2026-11-19-post-payout-follow-up.md#did-the-maker-submit-a-new-order-after-payment) distinguishes passive fills on pre-existing orders from orders first accepted after a credit. A previous execution of the same order hash can prove earlier acceptance. An authenticated placement record can support later acceptance once its time and identity are verified. A receipt alone does not establish the maker's response to payment.

The [V2 receipt regression](audits/2026-11-19-v2-settlement.md#reading-one-complete-local-receipt) caught a missing leading maker execution despite contiguous log indices. The local reader now reconciles gross taker receipts for mixed and complementary-token matches, with synthetic buy and sell cases. The published mint now also passes the real-receipt check.

The [public release review](audits/2026-11-19-post-payout-follow-up.md#public-releases-checked-for-a-reward-first-sample) identifies a July participant study with per-market earnings and fills. Its public report lacks a trace to a settled transfer. The reviewed daily category series allocates some payments using maker volume. Neither can validate the pilot. Google's former shared Polygon listing stopped updating after October, which matters for November follow-up.

The [follow-up audit](audits/2026-11-19-post-payout-follow-up.md) distinguishes a redemption event from a positive credit to a final wallet. The [S2 card](identification_cards/s2-paid-quote-reward-overlap.md) identifies two candidate distributors with different verified reward tokens, USDC.e and pUSD. The indexer config tracks the pUSD address and omits a sponsor-refund event. Historical activity and issuer coverage for both remain unknown.

The [conditional S2 design card](identification_cards/s2-paid-quote-reward-overlap.md) defines the share of settled quote payments associated with an earning-period passive execution. Its worked examples distinguish exact market payouts, funding ceilings and gaps in fill coverage. A verified candidate sponsorship contract records the market on funding. Its payment call records recipient and amount. The venue describes refunds of unearned rewards. Actual payout coverage and attribution remain unknown.

The [conditional S1 design card](identification_cards/s1-fees-and-maker-rebates.md) identifies the calendar limitation of the January rebate change and the first-stage and sorting checks for the announced November maker tier. A stable gross fee can coexist with a change in net taker costs. A tier comparison within a market could address maker behavior. A market-wide liquidity effect needs separate evidence. Gate 0 remains open. The single-receipt check is complete.

The [one-receipt request scope](audits/2026-11-19-one-receipt-scope.md) freezes a single published transaction, one RPC provider, two calls and byte limits for a local validation of the V2 reader. The two calls were made on 19 November under the interpretation recorded in the observed-mint audit. The [post-payout audit](audits/2026-11-19-post-payout-follow-up.md) also documents a third-party, reward-first sampling route. Its program labels, population coverage and use terms still need validation.

The [V2 settlement benchmark](audits/2026-11-19-v2-settlement.md) reproduces a published signed-spread example and checks the fee-event ABI against two verified Polygon deployments. A fee event identifies the receiver. The offline one-match receipt reader preserves the passive legs, aggressor and fee amounts separately. Its inputs in the test suite are synthetic. One real receipt now passes. Independent market mapping remains pending.

The [historical reward attribution audit](audits/2026-11-19-historical-reward-attribution.md) traces versioned Polymarket code from market scores to aggregate claims. It identifies two distinct addresses in a redirected claim and an unpaid-balance carryover. The archived file inventory covers 89 numbered epochs for each of two tokens. Actual payments, market-specific inputs and their availability remain unverified. The audit gives a numerical counterexample showing why even complete wallet and market totals can leave same-market reward-to-fill overlap unidentified.

The [post-payment follow-up audit](audits/2026-11-19-post-payout-follow-up.md) adds an offline test of time to a recipient's next passive execution. It treats incomplete follow-up as censored and reports bounds when an earlier execution could be missing. The public trade feed applies a minimum size even when the requested minimum is zero. Coverage of smaller fills and the relation between original match time and payout time remain untested on real records. The existing S2 pilot still tests trading during the earning period. This work concerns subsequent activity. Gate 0 remains open.

</details>

## Previous handoff and research record

Last update: 2026-11-18
Current gate: Gate 0 (Institutional truth). In progress and open.
Language: ASD-STE100 Simplified Technical English.

## Current handoff — 2026-11-18

Gate 0 is OPEN. The 17 November D13 AI review exists and returned **CONCUR WITH CHANGES**. Earlier entries below describe the checkpoint before that review. Its requested corrections and the coauthors' disposition remain open. The Phase 2 scope is a planning proposal. Market IDs, written support for the data route, and approval of the final request scope are still pending.

The [phase review](audits/2026-11-18-coauthor-review.md) links the two one-page coauthor briefs, new source evidence and the limits of the proposed pilot. The decision for discussion is whether direct, reconciled reward-to-fill attribution merits a feasibility test.

The expanded [coauthor report](../output/pdf/informe-incentivos-polymarket-2026.pdf) covers the January source conflict, the April reopening subsidy, the announced November rule and the limits of passive-fill attribution. The [audit](audits/2026-11-18-coauthor-review.md) records proposed qualifications to the policy ledger for review.

The [reward-to-fill pilot preflight](audits/2026-11-18-s2-pilot-preflight.md) lists the proposed Phase 1 corrections and specifies a one-payment Phase 2 test. It records the evidence needed for a confirmed link, the conditions for a confirmed absence, and the results that would support continuing S2 or revisiting S1. The policy corrections await review. No real-data pilot has run.

The [Study 2 pilot disposition](decisions/2026-11-18-s2-pilot-preparation.md) records **UNRESOLVED**. The [Phase 1 patch](audits/2026-11-18-s2-phase1-proposed.patch) is ready for coauthor review. The [draft acquisition scope](audits/2026-11-18-s2-pilot-scope.md) uses one account's provider-approved earnings, settlement and trade exports. The [outreach drafts](audits/2026-11-18-s2-pilot-outreach.md) request written rights and confirmation that the provider can link a full batch to its earning rows. An authorized account, reviewed International market and tradable UTC interval, and approval of the completed scope's SHA-256 are pending. Gate 0 remains **OPEN**.

## 1. Research question

Working title: "Does paying for quotes or paying for fills buy real liquidity in prediction markets?"

Question: When a market pays liquidity providers for displayed quotes, or for executed fills, what changes in the quantity, quality, resilience, and economic value of the liquidity? Which mechanisms cause these changes?

Priority: Novelty is the first priority. Novelty must agree with the rules in `CLAUDE.md` and `AGENTS.md`. A novelty claim is a HYPOTHESIS until the literature review supports it.

## 2. Decisions

Status: decided by the user on 2026-11-15.

| ID | Subject | Decision |
|---|---|---|
| D1 | Goal | A paper for a top finance or economics journal. More than 6 months is acceptable to make the paper stronger. |
| D2 | Venue | Polymarket only. Kalshi is not included now. Kalshi is not an automatic control group. |
| D3 | Study order | S1: fill side (taker fees and maker rebates), from on-chain fills. S2: who receives the quote-reward money, and whether these addresses also supply fills. S3 (optional): bunching at the limits of the reward formula. S3 needs order-book data. |
| D4 | Separate mechanisms | Quote-based rewards, execution-based maker rebates, and taker fees are three separate mechanisms. We verify and record each mechanism separately. A change to the fee policy does NOT identify the causal effect of maker rebates. |
| D5 | Descriptive result | A descriptive measurement paper is possibly acceptable. It depends on the result. |
| D6 | Infrastructure | Do not deploy cloud infrastructure without approval from the user. |
| D7 | Data downloads | Ask the user before large downloads. |
| D8 | Work method | Show the plan before work. Stop after each step for review by the user. Use approval gates and kill criteria. |
| D9 | Rebate funding | Record the funding source of the maker rebates. If taker fees fund the rebates, the rebate quantity depends on taker volume. Then the rebate is not an independent treatment, and its quantity is endogenous. |
| D10 | Two types of independence | Examine independence in time (different dates) AND across markets (different eligible markets). Independence in time only is weaker, because other events can occur on the same dates. |
| D11 | Bundled mechanisms | If the mechanisms are bundled, the scope can change. Example title: "Paying for quotes versus charging for trades." This is a scope change, not a failure. |
| D12 | Novelty memo timing | `research/novelty_memo.md` stays a draft until Gate 0 is complete. Search recent Polymarket work (SSRN, arXiv, NBER) and DeFi liquidity-mining work first. Older maker-taker work is a lower novelty risk. |
| D13 | Review independence | Disclosure: Step 2 and Step 4 are done by AI agents in the same project. The agents are separate instances, but the review is not fully independent. A coauthor or a separate review agent must review the results before Gate 0 is marked as passed. |

## 3. Facts

### VERIFIED

- The repository contains `CLAUDE.md` and `AGENTS.md` (directly inspected, 2026-11-15).
- The repository contains a preliminary policy audit, source registry, ledger, and literature matrix. The audit reports primary-source evidence and unresolved conflicts. Its policy conclusions await independent review.

### HYPOTHESES (not verified)

Gate 0 and the data test must verify or disprove each hypothesis.

| ID | Hypothesis | Test |
|---|---|---|
| H1 | Polymarket pays quote-based rewards for resting orders. The formula uses the distance from the midpoint, a maximum eligible spread, and a minimum size. | Gate 0: archived primary documentation |
| H2 | Polymarket applied taker fees to some markets and not to others. | Gate 0 |
| H3 | Polymarket pays execution-based maker rebates on some markets. | Gate 0 |
| H4 | The taker fees, the maker rebates, and the quote rewards changed at different times or in different markets. Thus, their effects are possibly separable. | Gate 0: compare the dates and the eligible markets of each mechanism |
| H5 | On-chain fill records show the maker address, the taker address, and the fee. | Data test (Step 3) |
| H6 | Quote-reward payments are visible on-chain and can be connected to maker addresses. | Data test (Step 3) |
| H7 | The Polymarket API supplies only the current order book, not historical order books. | Data test (Step 3) |
| H8 | Polymarket data and Polygon blockchain data are free to download. | Data test (Step 3) |
| H9 | The broad wallet-level connection between quote-reward receipts and fills is not novel (L02, L30, L31). A direct payment-to-fill match by recipient, market ID, reward type, and earning period remains an unverified data-feasibility question. | Data test (Step 3); independent review before Gate 0 |

## 4. Unknowns

- The dates, the eligibility conditions, the formulas, and the applicable markets of each mechanism.
- Whether other changes occurred at the same time (API, matching engine, products, market access).
- Whether an archive of historical Polymarket order books exists.
- The resolution of the free price-history data.
- The roles of the coauthors.
- Whether the team will use a cloud server for order-book collection.

## 5. Blockers

| ID | Blocker | Severity | Effect |
|---|---|---|---|
| B1 | Policy conflicts, historical coverage, and the independent review remain open. | BLOCKER | Treatment definition and construction require a documented Gate 0 pass. |
| B2 | No source of historical order-book data is known. | MAJOR | S3 and quote-side measures are at risk. |
| B3 | The cloud server decision is open. | MINOR | Order-book collection cannot start. Each day without collection is lost data. |

## 6. Kill criteria

If a criterion occurs, stop. Tell the user. Select a new direction together.

| Study | Kill criterion |
|---|---|
| S1 | Polymarket did not apply fees or rebates to some markets and not to others. Thus, there is no comparison group in Polymarket. |
| S1 | The change to the maker rebates cannot be separated from the change to the taker fees. Then, S1 can study the bundled policy only. It cannot make a claim about maker rebates alone. |
| S1 | On-chain fills do not show the fee or the maker and taker roles. |
| S2 | If records do not jointly identify recipient, market ID, reward type, and earning period, drop the direct payment-to-fill claim or narrow S2 to a clearly labelled wallet-level description. Maker-volume-share allocation is not a substitute for these fields. |
| S3 | No order-book data is available (no archive, and no approved collector). |
| All | The kill criteria in `CLAUDE.md` section 11. |

## 7. Plan

| Step | Task | Status |
|---|---|---|
| 1 | Write `research/STATUS.md`. | Done (2026-11-15). Reviewed by the user. |
| 2 | Gate 0. Verify quote rewards, maker rebates, and taker fees as separate mechanisms. Record the dates, eligibility conditions, formulas, and applicable markets of each mechanism. Find out whether the mechanisms changed independently. Output: `research/source_registry.md`, `research/policy_ledger.csv`. | Started 2026-11-15 (agent: Codex GPT-6 Luna, max effort). |
| 4 | Literature review. Starts at the same time as Step 2. Find what research has established about liquidity incentives. Find what new economic knowledge our paper can supply. Output: `research/literature_matrix.csv`, `research/novelty_memo.md` (draft only, see D12). | Started 2026-11-15 (agent: Codex GPT-6 Luna, max effort). |
| 3 | Data test. Download only. No cloud server. Test H5 to H8. | Not started |
| 5 | Identification cards for S1 and S2, with kill criteria. Output: `research/identification_cards/`. | Not started |
| 6 | Order-book pilot for 1 week. Only if the user approves a cloud server. | Waiting for decision |

## 8. Next decision

The Phase 1 metadata pull did not occur. The [November 16 decision](decisions/2026-11-16-phase1-metadata-coverage-unknown.md) carries market-metadata coverage as UNKNOWN. The user accepted Phase 1 on November 19. The next Phase 2 decision is whether to approve an exact, bounded pilot once reviewed identifiers and written rights support are available. The existing approval covers the proposal only.

## Phase 1 Gate 0 disposition

Gate 0 remains **OPEN**. The [November 19 decision](decisions/2026-11-19-phase1-handoff.md) records Phase 1 acceptance and updates the [original Gate 0 checkpoint](decisions/2026-11-17-gate0.md). The [D13 AI review](audits/2026-11-17-d13-independent-review.md) returned **CONCUR WITH CHANGES** and disclosed limited independence. Coauthor disposition of the [proposed corrections](decisions/2026-11-18-s2-pilot-preparation.md#phase-1-review-disposition) is pending. Treatment and comparison construction require a Gate 0 pass.

- The February fee-scope conflict, Sports rebate rate, payout unit, April contract migration, and full market-by-date policy history remain unresolved or unverified.
- Market-level metadata coverage and its denominator are UNKNOWN. The user selected this limitation because the rights stop prevented the metadata pull. No market list, crosswalk, raw receipt, or coverage counts exist.
- Polymarket's current Terms were re-opened on 2026-11-17 and recorded as SRC-015. No written clarification or permission for this research use is in the project record. No collection is authorized.
- The user approved the [Phase 2 feasibility scope proposal](audits/phase2-feasibility-scope.md), SHA-256 `3af2f72f7dc3f0205d689cb820ddfd118bc940c6cf8187724c54a2193126bc57`, as proposal only on 2026-11-17. It remains non-executable; the decision [is recorded here](decisions/2026-11-17-phase2-scope-proposal-approval.md). It does not authorize data requests while IDs and rights remain unresolved.
- Gate 0 remains OPEN pending disposition of the review and resolution or defensible bounds for the consequential issues.

## 9. Change log

- 2026-11-19: The user accepted the Phase 1 handoff. Gate 0 remains OPEN. Phase 2 retains proposal-only approval.
- 2026-11-17: Prepared the Phase 1 Gate 0 review packet and recorded an OPEN decision. The user asked how to close Gate 0; Phase 1 acceptance and D13 remain pending. Re-opened the current Terms page and added it as SRC-015.
- 2026-11-17: The user approved the Phase 2 feasibility scope as a proposal only. Phase 1 acceptance remains pending, Gate 0 remains OPEN, and no acquisition is authorized.
- 2026-11-16: Plan 01-04 revised by the user. No metadata was collected because of the data-rights stop. Market-metadata coverage and the market-policy crosswalk are UNKNOWN and go to Gate 0 as an open item. See `research/decisions/2026-11-16-phase1-metadata-coverage-unknown.md`.
- 2026-11-16: Updated the roadmap after the Astra advisory review. Gate 1 now checks direct reward-to-fill links and feasible measures. Gate 2 selects one main contribution or a stop or pivot. An independent design and measurement review precedes Gate 3. See `research/decisions/2026-11-16-roadmap-advisory-revisions.md`.
- 2026-11-15: File created. Decisions D1 to D8 recorded from the discussion with the user.
- 2026-11-15: User approved additions D9 to D13. Decision record `research/decisions/2026-11-15-session-1-direction.md` written. Step 2 and Step 4 started in parallel. Agent briefs: `research/agent_briefs/`.
