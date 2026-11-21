# Phase 1 Gate 0 review packet

**Prepared:** 2026-11-17 UTC
**Gate status:** OPEN
**Review status:** D13 AI review returned CONCUR WITH CHANGES with limited independence. The source amendments and coauthor disposition are pending. No dated Gate 0 pass exists.

This packet is for an independent source review. It does not approve data collection or a treatment definition. Market-level metadata coverage is UNKNOWN under the user's 2026-11-16 decision. No market-data request was made.

## 1. Reviewer-first source reading

If a coauthor or independent reviewer becomes available, ask them to read these source records and save their own dated notes before reading Section 3 and later, including the draft synthesis and issue assessments. The D13 AI review is dated 2026-11-17. A coauthor disposition of the corrections is pending.

| Issue | Primary records to read first | Question for the reviewer |
|---|---|---|
| February fee scope | [SRC-004 February 20 archive](https://web.archive.org/web/20260220174509/https://docs.polymarket.com/trading/fees); [SRC-005 February 26 archive](https://web.archive.org/web/20260226043000/https://help.polymarket.com/en/articles/13364471-maker-rebates-program); [SRC-007 February 26 archive](https://web.archive.org/web/20260226150207/https://help.polymarket.com/en/articles/13364478-trading-fees) | Which market groups do these versions say were fee-enabled? Do they support a single effective date or only a group-level statement? |
| Sports maker rebates | [SRC-005 Maker Rebates Help Center](https://help.polymarket.com/en/articles/13364471-maker-rebates-program); [SRC-006 developer documentation](https://docs.polymarket.com/programs/maker-rebates); [SRC-007 Trading Fees Help Center](https://help.polymarket.com/en/articles/13364478-trading-fees); [SRC-013 Fees page](https://polymarket.com/fees) | Which Sports rates do the pages state, and can any rate be assigned to a named market and date without its own schedule? |
| Payout unit and April upgrade | [SRC-005](https://help.polymarket.com/en/articles/13364471-maker-rebates-program); [SRC-006](https://docs.polymarket.com/programs/maker-rebates); [SRC-009 April 28 upgrade article](https://help.polymarket.com/en/articles/14762452-polymarket-exchange-upgrade-april-28-2026) | Do the sources establish the rebate asset by date? Which parts of the planned contract and collateral transition are confirmed as completed? |
| Data rights | [SRC-015 Terms of Use](https://polymarket.com/tos); [SRC-008 Market Details](https://docs.polymarket.com/market-data/market-details); [Phase 1 scope proposal](phase1-metadata-scope.md) | Do the Terms and technical documentation together establish permission for this proposed automated metadata use? What written clarification is still needed? |
| Contract and venue identity | [SRC-009](https://help.polymarket.com/en/articles/14762452-polymarket-exchange-upgrade-april-28-2026); [SRC-013](https://polymarket.com/fees); [SRC-008](https://docs.polymarket.com/market-data/market-details) | What evidence is needed to link a named market and date to the International venue, contract version, and fee schedule? |
| Quote-reward mechanics | [SRC-001 legacy documentation](https://web.archive.org/web/20240315075850/https://legacy-docs.polymarket.com/liquidity-mining-and-trading-rewards); [SRC-002 current documentation](https://docs.polymarket.com/programs/liquidity-rewards); [SRC-003 Help Center](https://help.polymarket.com/en/articles/13364466-liquidity-rewards); [SRC-008](https://docs.polymarket.com/market-data/market-details) | Which statements describe configured scoring or allocations, and which, if any, establish continuous quoting, fills, or realized payments? |
| S2 novelty and payment links | [L02 article](https://doi.org/10.1016/j.econlet.2026.113297); [L02 author PDF](https://www.guangzhe-wang.com/assets/papers/twap-settlement-manipulation.pdf); [L30](https://polbots.com/guides/polymarket-rebates); [L31](https://polbots.com/guides/how-much-do-polymarket-market-makers-make); [novelty memo](../novelty_memo.md) | Which records show wallet-level payouts or maker labels, and do any show recipient, market, reward type, and earning period for the same payment-to-fill match? |

### Review record

- Reviewer and date: [D13 AI review, 2026-11-17](2026-11-17-d13-independent-review.md). Source-first review and comparison are recorded there. Independence is limited.
- Coauthor disposition of the proposed corrections: **PENDING**. Record the reviewer, date, acceptance, objections and residual issues.
- Gate 0 remains OPEN. Phase 1 handoff acceptance and a Gate 0 pass require separate decisions.

## 2. Context after the source-first review

Read this context only after recording source-only notes from Section 1.

- Venue scope: Polymarket International CLOB. Polymarket US is a separate entity and is not an automatic control group [SRC-013].

- Source details: [research/source_registry.md](../source_registry.md), SRC-001 through SRC-028.
- Prior findings: [2026-11-15 Gate 0 findings](2026-11-15-gate0-findings.md).
- Literature limits: [novelty memo](../novelty_memo.md) and [literature matrix](../literature_matrix.csv).
- Metadata disposition: [2026-11-16 decision to carry coverage as unknown](../decisions/2026-11-16-phase1-metadata-coverage-unknown.md).
- No market-policy crosswalk, metadata manifest, raw receipt, or market-coverage report exists. These are absent by the recorded decision, not empty datasets. No market counts or eligible denominator are available.

## 3. Draft synthesis for review after the source reading

The reviewed primary sources verify that Polymarket has offered quote rewards, taker fees, and execution-based maker rebates. They support separate program rules and show some changes by category and time. They do not establish a complete, verified market-by-date policy panel. The strongest unresolved policy conflicts are February fee eligibility, current Sports rebate rates, and the rebate payout unit. The planned April exchange change and unknown market links add version and concurrent-change risks.

The public sources establish program descriptions, not all realized payments or execution outcomes. The user chose to carry the Phase 1 market crosswalk and coverage as UNKNOWN rather than collect under unresolved rights. No count, denominator, market list, or market-specific setting should be inferred from that decision.

The broad S2 wallet-level contribution is not novel on the reviewed comparison. A more specific market-and-period payment match remains a data question. No treatment, comparison, or causal claim is approved while Gate 0 is OPEN.


## 4. Full policy ledger

After the source-only notes and draft synthesis are reviewed, use the [full policy ledger](../policy_ledger.csv). It retains each mechanism, source ID, supported date, and uncertainty as a separate row; do not treat the ledger as a market-by-date crosswalk.

## 5. Issues for independent review

### G0-01 — February fee eligibility conflict

**Severity:** BLOCKER for any market-level treatment definition.
**Evidence:** The February 20 fee-document archive lists 5-minute and 15-minute crypto fee markets and states that new NCAAB and Serie A markets had fees from February 18 [SRC-004]. The February 26 Help Center records say only 15-minute crypto markets had taker fees [SRC-005, SRC-007]. The Block's January 6 report is secondary evidence and does not settle the official first-fee date [SRC-014].
**Supported finding:** The changelog states January 5 for 15-minute fees and February 12 for the launch of 5-minute markets with fees. The developer fee archive states February 18 for new NCAAB and Serie A markets. February Help Center text appears to lag these documents. The first published 15-minute rebate period starts January 9. The source-level chronology and production activation have different evidence.
**Uncertainty:** Exact first charge, market schedules, and time zones remain UNKNOWN. Non-Sports activation under the March 30 structure is also UNKNOWN where the June Help Center conflicts with the changelog.
**Potential bias:** Incorrect market or date assignment would misclassify exposure. The direction is unknown and could distort a comparison.
**Effect on gate:** Gate 0 cannot approve a market-level fee treatment from these category summaries alone.
**Resolution plan:** Verify market creation and historical fee settings, then check the first charged transaction where rights permit. Keep announced/stated dates, archive evidence and observed timing apart. Reconcile fee formulas and denominators against gross fees, refunds and net fees by asset and exchange revision.

### G0-02 — Sports maker-rebate rate conflict

**Severity:** BLOCKER for assigning a single Sports rebate rate.
**Evidence:** The ledger records a 15% Sports rate on current developer and fee Help Center pages and 20% on the Maker Rebates Help Center page [SRC-005, SRC-006, SRC-007]. February fee documentation records 25% for new NCAAB and Serie A markets, but not a verified market-level rollout [SRC-004]. The official Fees page also lists more than one Sports fee version [SRC-013].
**Supported finding:** The July 10 entry, present by the August 10 archive, states 25% to 15% at midnight UTC, with a one-day ambiguity. Sources for the later schedule give 15%-20%, with 15% better supported. Sports v2 implies about 25%, giving a 15%-25% range of documented candidates when the schedule is unidentified.
**Uncertainty:** Assignment to Sports v2 or v3, change to pre-existing markets, actual payout and exact rollout time remain UNKNOWN. Source-level bounds do not measure realized rates.
**Potential bias:** Assigning one category rate could misclassify treatment and hide differences between new and existing markets; the direction is unknown.
**Effect on gate:** Do not define a Sports rebate treatment from category text alone.
**Resolution plan:** Require dated market-level `rebateRate` evidence or an authoritative dated schedule, with market and contract identity verified.

### G0-03 — Maker-rebate payout unit

**Severity:** MAJOR.
**Evidence:** The current Maker Rebates Help Center says payouts are in USDC [SRC-005]. Developer documentation describes pUSD payouts, while its example uses `rebatedFeesUsdc` and describes the value as USDC [SRC-006]. The April 28 upgrade article discusses pUSD collateral and fees charged in USDC; it does not by itself identify the rebate asset [SRC-009].
**Supported finding:** The reviewed documentation does not establish one rebate payout asset for all dates. The fee asset, trading collateral, and rebate payout unit must be kept separate.
**Uncertainty:** The actual asset paid for each period and the date of any payout-unit change.
**Potential bias:** A unit mismatch could create false changes in payout size or incorrect comparisons; the direction depends on the conversion and measurement used.
**Effect on gate:** Any outcome using rebate amounts needs a date-specific unit definition.
**Resolution plan:** Validate the fee asset, any same-transaction refund asset and the payout token and decimals separately. A maker-rebate API verification route requires rights clearance. SRC-006 documents asset_address, but its sample does not establish the payout token or the field semantics.

### G0-04 — April 28 exchange change and contract taxonomy

**Severity:** MAJOR.
**Evidence:** SRC-009 describes a planned cutover at about 11:00 UTC, an approximately one-hour pause, book clearing, new contract and book architecture, API migration, and fee handling changes. The cited archive was captured after the planned start; it does not establish actual completion or reopen time. SRC-013 says Polymarket International and Polymarket US are separate.
**Supported finding:** The venue stated a production go-live on April 28 and reported an order reset. It announced a $1 million reopening quote-reward budget, half for the first two hours and half for the rest of the day (SRC-025). Contract, fee, collateral, liquidity and order-book changes are concurrent.
**Uncertainty:** Actual cutover and reopen times, market-by-market contract version, and whether the planned sequence completed as described. No market IDs or deployment crosswalk were verified for this sample.
**Potential bias:** A post-upgrade change in fee, order-book, or execution outcomes could be attributed to the incentive when it reflects the migration or a changed sample. The direction is unknown.
**Effect on gate:** The upgrade must be an explicit chronology and version boundary; the date alone cannot classify a market.
**Resolution plan:** Verify exact market, venue, lifecycle, applicable deployed code and emitter for the whole study window. Check ExchangeV3 and PositionManager where relevant. SRC-009 and SRC-018 support continuity of pre-existing positions only. Exact reopen time, new token derivation, combo emitter and early Protocol V2 activity remain UNKNOWN.

### G0-05 — Data rights and unknown market-level coverage

**Severity:** BLOCKER for collection; market-coverage materiality remains for the reviewer.
**Evidence:** The Terms of Use page, re-opened 2026-11-17, lists automated scraping or data removal with crawlers and similar tools among prohibited conduct. A separate clause covers API and other Data access for specified Capital Market Clients and market-data distributors unless agreed in writing [SRC-015]. The public market-detail documentation describes fields, but does not settle rights for this research use [SRC-008]. The user's decision carries market-metadata coverage as UNKNOWN [coverage decision].
**Supported finding:** Rights are documented but unresolved for every data path. No collection route is confirmed. Market-level coverage and its denominator are UNKNOWN.
**Uncertainty:** Project/affiliate classification, Terms acceptance, historical Terms, provider-specific rights, replication redistribution and written permission for the exact path remain unconfirmed.
**Potential bias:** If only accessible markets or dates are later observed, coverage may be selected; direction is unknown. No denominator is available to calculate a share.
**Effect on gate:** The rights stop remains in force. The reviewer must decide whether unknown market-level coverage prevents a Gate 0 pass or can be bounded for a narrower research scope.
**Resolution plan:** Request written confirmation from the responsible provider and participant where applicable. Use a separate explicit approval tied to the completed scope hash before collection. If no path can be established, formally review the licensing stop in CLAUDE.md section 11.

### G0-06 — Taker fees and maker rebates are linked

**Severity:** BLOCKER for a separate causal claim about maker rebates without independent variation.
**Evidence:** Polymarket documents maker rebates as funded from taker fees in fee-enabled markets; filled resting maker orders qualify [SRC-005, SRC-006]. The ledger records the January crypto rebate periods and the linked fee class.
**Supported finding:** Fee-funded rebate amounts depend on fee-paying activity. The January 9-11 and 12-18 pool shares and the January 16 and February 11 distribution documentation are leads. The January 6 archive already described per-market volume weighting and the January 22 archive still did so. The February archive dates fee weighting to January 19. Sports v2 and the October NFL/NCAAF schedule also suggest possible differences at a printed coefficient of 0.03.
**Uncertainty:** Actual pool weighting and implementation, stable fees and eligibility, and comparable recurring markets are UNKNOWN. A source-level difference does not establish independent policy variation.
**Potential bias:** A separate rebate coefficient could absorb fee incidence, trading volume, or both. Direction is not identified.
**Effect on gate:** No separate maker-rebate treatment is approved. The candidate scope is a joint fee-and-rebate policy unless independent variation is documented.
**Resolution plan:** Map fee and rebate settings by market and date; test whether any variation is independent. If not, retain the bundled interpretation.

### G0-07 — Quote score is not continuous or executed liquidity

**Severity:** MAJOR for measure validity.
**Evidence:** Current quote-reward rules use a random order-book sample once per minute and score size and distance from the adjusted midpoint [SRC-002, SRC-003, SRC-008].
**Supported finding:** The program score describes eligibility and sampled quotes. It does not establish quote survival between samples, passive fill probability, or improved executable liquidity.
**Uncertainty:** Historical market allocations, quote histories, and realized payments by market and earning period.
**Potential bias:** Treating the rewarded score as an independent liquidity outcome would make the outcome mechanically reflect the reward rule. The size and direction of the resulting bias are unknown.
**Effect on gate:** Do not call the score continuous persistence, fill probability, or execution quality.
**Resolution plan:** Treat the quote score, realized passive trading and fixed-size executable cost as distinct measures. Verify the asset and paid amount for each quote-reward settlement. Use independently validated execution and book evidence for any liquidity-outcome claim.

### G0-08 — Other overlapping programs

**Severity:** MAJOR for the event chronology and any future comparison.
**Evidence:** The record includes legacy trader fee rewards [SRC-001], sponsored quote rewards [SRC-010], holding rewards that change from 4.00% in a February archive to 3.25% in June with unknown effective time [SRC-011], taker rebates documented as live from May 28 without a launch time [SRC-012], and temporary World Cup and crypto TWAP quote pools [SRC-002].
**Supported finding:** The documented programs overlap or could affect the same market environment. Their funding and eligibility differ and they must not be merged into one incentive.
**Uncertainty:** Complete start/end times, market eligibility, actual payouts, and any private market-maker terms.
**Potential bias:** Overlapping incentives and changing market composition could confound a single-policy interpretation; direction is unknown.
**Effect on gate:** The chronology must show these as separate events and retain unknown dates and exposure.
**Resolution plan:** Check every ledger row overlapping or possibly overlapping the final study window, including rules with UNKNOWN dates. Cover the reset and announced reopening subsidy, the planned November fee and rebate changes, and relevant order/API and venue changes. Record the basis for every applicable or excluded row.

### G0-09 — S2 novelty must stay narrow

**Severity:** MAJOR for the contribution claim; not a policy fact.
**Evidence:** L02 allocates a BTC amount from wallet-level receipts by maker-volume share. L30 and L31 relate payouts to wallet labels or activity. The November 17 Polytrading note compares rewards and trading outcomes in 41 wallets, with undocumented selection, timing and exact attribution. See the strict S2 comparison in the provisional novelty memo.
**Supported finding:** The broad wallet-level rewards-to-maker-activity link is preempted in the reviewed literature. The direct payment-to-fill match by recipient, market, reward type, and earning period remains unverified.
**Uncertainty:** Full texts for several literature records remain unread; the focused search result is not proof of novelty or proof the required data are absent.
**Potential bias:** A broad novelty claim would overstate what the present search and data establish.
**Effect on gate:** Keep the direct S2 proposition conditional. If the required fields are absent, drop it or narrow to a clearly labeled wallet-level descriptive analysis.
**Resolution plan:** Test settled reward-to-earning reconciliation and the same wallet, condition and earning period with independently verified passive role and match time. Assess repeatable coverage before any expansion. Ask the coauthor to review novelty and the exact limits of the nearest studies.

## 6. Policy chronology at source level

| Period or date | Source-level record | Status and limitation |
|---|---|---|
| February 2022 archive | Legacy AMM pool liquidity mining and separate trader rewards [SRC-001, SRC-022] | Archived rule; exact activation and first payout unknown. |
| January 2023 and summer 2024 archives | Weekly CLOB quote rules documented by January 3, 2023. July 23 and August 4, 2024 bracket the switch to daily payment text [SRC-019, SRC-022, SRC-023]. | Earning periods, actual transition and first payments unknown. |
| Jan 9–11, 2026 | 100% of taker fees allocated to eligible maker rebates [SRC-005] | Published rebate period; first fee time and actual payouts unknown. |
| Jan 12–18, 2026 | 20% maker rebate in listed 15-minute crypto markets [SRC-005] | Published period; later schedule and exact market activation unknown. |
| Feb 18, 2026 | New NCAAB and Serie A markets listed in fee docs [SRC-004] | Source date has no timezone; market IDs and actual activation unknown; conflicts with February Help Center scope. |
| Apr 28, 2026, planned about 11:00 UTC | Exchange architecture, contracts, API, collateral, and fee-handling transition [SRC-009] | Planned chronology only; actual completion and market-specific version unknown. |
| April 28, 2026 | The venue reported CLOB V2 go-live and announced a $1 million reopening quote-reward budget, split evenly across the first two hours and the rest of the day [SRC-016, SRC-025]. | Exact reopening, applied market configuration and actual payout unknown. |
| May 28, 2026 | Taker rebate program says it goes live [SRC-012] | Published date; exact time, first payout, and funding source unknown. |
| Jun–Jul 2026 | World Cup quote-reward pool [SRC-002] | Published window; timezone and actual payments unknown. |
| Aug 2026 | Temporary crypto TWAP quote-reward pool [SRC-002] | Month-level window and allocation published; exact start/end and market-day exposure unknown. |
| 2026 current pages | Sports rebate pages show differing rates; holding reward page shows 3.25% after a February 4.00% archive [SRC-005, SRC-006, SRC-007, SRC-011, SRC-013] | Effective dates and market-specific applicability unknown. |
| November 20, 2026, 23:59 UTC (announced) | Personal maker tiers, revised taker fees and taker rebates. Quote-reward rules continue as stated [SRC-020]. | Announcement only at the November 18 cutoff. |

## 7. Gate questions for the reviewer

1. Can the February fee conflict be resolved from the primary records, or only bounded to source-level claims?
2. Do the Sports rebate and payout-unit conflicts block a pass, or can a narrower scope make them immaterial?
3. Is UNKNOWN market-level coverage material to Gate 0, given that no market IDs or denominator exist?
4. Does the April exchange transition prevent a credible market or time comparison without market-level version evidence?
5. Can the proposed research use proceed under written rights, and what limits would that permission need to state?
6. Does any source support separate maker-rebate variation from the linked taker fee? If not, is a joint policy scope defensible?

## 8. Requested Gate 0 disposition

Record **OPEN** unless and until the D13 independent review is complete and the reviewer finds that consequential conflicts and unknowns are resolved or defensibly bounded. Do not define or construct treatment while the gate remains open. A later Phase 2 feasibility step is separate and requires its own user approval. Even a Phase 2 scope approval does not remove the written-rights and collection stops.
