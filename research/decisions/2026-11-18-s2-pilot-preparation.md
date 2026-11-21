# Study 2 pilot preparation · 18 November 2026

**Outcome: UNRESOLVED. The real-data pilot is unrun. Gate 0 is OPEN.** No dated Gate 0 pass or acquisition approval for a completed S2 scope is in the project record. The blocking inputs are written source rights and participant consent, a reviewed International market crosswalk and UTC tradable interval, and an approved acquisition scope tied to its final SHA-256. Historical provider coverage and the availability of an authoritative payout-to-earnings link are also unconfirmed. This entry records preparation and creates no new authorization.

## Work record

| Item | Record |
|---|---|
| Objective | Trace one paid quote-reward component to one passive fill by the same account, in the same International condition and earning interval. |
| Evidence needed | Independently reconcile the complete settlement to earning rows. Validate the account, condition, passive role and original match time. |
| Files read | `AGENTS.md` and `CLAUDE.md` in full. Then the S2 preflight, status, roadmap and proposal approval. Consulted the existing Gate 0 decision and review packet, D13 findings, coauthor review and manuscript, ledger, source registry, novelty memo, and baseline feasibility scope. |
| Proposed changes | Submit the [exact Phase 1 patch](../audits/2026-11-18-s2-phase1-proposed.patch) for review and the [one-payment scope](../audits/2026-11-18-s2-pilot-scope.md) for completion. Existing gate decisions and the approved planning proposal keep their original dates and records. |
| Provenance | Repository source reviews, primary documentation for earnings, trades, account activity, market identifiers, Terms and the November announcement, and checked archive pointers. No market, account, fill, payment, API or RPC data retrieval. |
| Acceptance checks | Check patch application in the workspace and a disposable copy, CSV integrity and source IDs, approved proposal hash, formula arithmetic and synthetic outcome rules. A future real-data result also needs a separate review of the source-to-result trace. |
| Outputs | Review patch, draft scope, [provider and participant outreach](../audits/2026-11-18-s2-pilot-outreach.md), and this disposition and coverage report. |
| Main risks | Payment aggregation, incomplete rows or pages, confusing quote rewards with fee rebates, wallet aliases, wrong contract or token, aggregate event read as a passive leg, chain timestamp read as the match time, and a false zero from incomplete history. |

## Phase 1 review disposition

The patch gives exact replacement text for the policy ledger, source registry, Gate 0 review packet and provisional novelty memo. Apply it after coauthor disposition. The historical D13 review is **CONCUR WITH CHANGES** with limited independence, and the November 18 coauthor report is AI-assisted. This preparation supplies a separate check pass by the same agent. A dated coauthor disposition on these exact edits is pending. Record acceptance, changes requested and residual objections. Phase 1 handoff acceptance and a Gate 0 pass are separate decisions.

| Issue | Proposed evidence treatment | Open evidence and consequence |
|---|---|---|
| G0-01, February scope and fee arithmetic | Keep the January 5 and February dates as stated. Record February 18 for new NCAAB and Serie A markets. Keep competing published fee formulas and remove unsupported effective-rate bases. | **Blocker for assigning fee exposure.** First charges, non-Sports March 30 activation, true fee base and applied formula are unknown. Incorrect fee assignment or units can bias estimates in either direction. Verify market settings and full receipts across price, side, asset and exchange versions. |
| G0-02 and G0-06, rebates | Record the January 100% and 20% periods, the January 16 and February 11 documentation changes and the conflicting January 19 weighting evidence. Show Sports candidates of 15%–20% on the later schedule and 15%–25% if version is unknown. | **Blocker for a separate rebate effect.** Need realized schedules, timing, eligibility and comparable markets with stable fees. Assigning one category rate can misclassify exposure in either direction. |
| G0-03/04/08, April and contract versions | Record reported go-live, order reset, and the announced $1 million budget. Keep charged fees, refunds, collateral and settled payouts distinct. Check all overlapping and possibly overlapping ledger rows. The November announcement stays prospective. | **Major for measurement and comparison.** Actual reopen, contract and token identity, assets and reopening payments remain unknown. Contract changes and concurrent incentives can move outcomes in either direction. Verify deployed code and emitters across the window. |
| G0-05, source rights and coverage | Carry unknown market coverage and document the written-permission route for the proposed exports. | **Blocker for acquisition.** Rights, terms, reviewed metadata and participant scope are pending. Poor coverage or a convenience sample can change which accounts and fills are observed. |
| G0-07/09, quote measures and novelty | Distinguish sampled quote scores, verified passive trading and executable cost. Add the November 17 wallet comparison to the provisional overlap review. | **Major for contribution and measure validity.** A rewarded score rewards the behavior used to construct it. Wallet-level overlap can include different markets and dates. Only direct settled attribution with repeatable coverage supports the proposed S2 contribution. |
| SRC-016, dated archive evidence | Separate stated dates, last checked captures lacking an entry, first checked captures with it, and production activation. | **Major for chronology.** The fresh checks for the redirected August captures received HTTP 429. The amended records use the D13 findings and exact archive pointers. Fresh August body fingerprints remain pending. A fresh February 24 archive-body hash is recorded in the proposed source entry. |

## Source-to-result trace and coverage at this checkpoint

| Step | Verified evidence | Coverage |
|---|---|---|
| Selection and lawful access | Candidate sources documented. No reviewed International crosswalk or authorized account. | No account, condition or UTC day selected. Tradable-interval denominator unknown. |
| Earnings | Schema accepts a day and describes per-market rows and pagination. No authorized export or completeness statement. | 0 pilot rows requested or read. Account-day population unknown. |
| Actual payout and batch | Official activity categories separate the payment types. No settled payout or batch-to-earnings evidence. | 0 batches selected, read or reconciled. No payout denominator. |
| Passive fills | Official trades documentation describes fields for matching and role. No approved trade export or match-path coverage evidence. | 0 pilot fills requested or read. No observed tradable segment. Qualifying fill count unknown. |

There are no pilot raw files or empirical hashes, no empirical join and no zero-fill finding. The planned coverage report must identify covered segments and gaps separately for both outcome tokens. A short observed interval with no fill remains unknown. A future verified link establishes feasibility for one case. It leaves the share of the broader payout population and all liquidity effects unmeasured.

## Checks completed

- `git apply --check --whitespace=error-all` and the cached apply check passed. Applied the proposed patch to a disposable copy of the baseline and checked 71 unique ledger rows, 28 unique source IDs, all ledger source references, affected implementation fields, archive pointers and open gate wording.
- `python -m pytest -q` passed all 10 existing tests. Verified the approved baseline planning proposal's SHA-256 using its Git blob. The proposed scope is still a draft.
- A local Python check passed ten synthetic classifications and four hand-computed fee checks. The test covered a linked same-wallet passive fill, duplicate legs, an incomplete batch, wrong wallet or condition, aggressive role, ambiguous or excluded boundary time, and empty short versus complete coverage. The synthetic 80 + 70 = 150-unit payout balances. The confirmed 80-unit share and unknown 70-unit share imply a range of 53.3%–100% in the example.

## Next decision

Review the Phase 1 patch and use the [ready-to-send drafts](../audits/2026-11-18-s2-pilot-outreach.md) to get a written capability and rights answer from Polymarket International and interest from an existing account participant. The response must establish the provider's historical coverage and whether it can tie a settled payout to the complete earning rows independently of fills. Complete and freeze the participant, reviewed market IDs and UTC interval from permitted evidence, then request explicit approval of the final scope SHA-256.

Hold expansion. If the single case links, expand only after a repeat match can be made with usable coverage and a clear sample of payouts. If market-level payout attribution turns out to be unavailable, a separate accrual-only analysis could add evidence about condition-day accruals and passive trading for a defined, auditable set of accounts. It would have to demonstrate complete earning coverage and a contribution beyond existing wallet comparisons. A generic wallet-level overlap adds little. In that case, return to Study 1 as a combined fee-and-rebate study, conditional on verified market-level schedules, defensible comparisons and measurable execution outcomes.
