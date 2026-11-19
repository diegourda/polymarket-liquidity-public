# STATUS

## Current handoff | 19 November 2026 UTC

The [two-page decision brief](../output/pdf/coauthor-decisions-current.pdf) records observed execution opportunities and the limits of the available comparisons. Gate 0 remains open. Three records would change the next decision.

- An ordered credit register and independently itemized settlement would identify the first eligible quote payment before inspecting fills.
- Time-stamped rules, effective fees and an unaffected comparison would support a market-level test using the same 100-share order.
- A prelisted November account-market roster, including inactive pairs, and independently dated scores and rebates would permit a check of the announced maker threshold. At the time of review the announced November 20 cutover was still ahead. The proposed material difference of 100 extra passive shares per pair over 24 hours awaits coauthor judgment.

### 19 November clarification on the July settlement

The July calculation concerns one transaction selected from a published paper. The local scope called for explicit approval before querying Polygon. The subsequent audit records that a general instruction to continue was interpreted as approval. The team made two read-only calls, one for the chain ID and one for the receipt. The record does not establish explicit approval of that exception. The original scope and audit are retained locally. The observed debit of 26.3027 pUSD includes a 0.9873 pUSD fee. This check establishes the cost of that transaction only. The [existing acquisition decision](decisions/2026-11-17-phase2-scope-proposal-approval.md) governs any further collection.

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

The Phase 1 metadata pull did not occur. The user decided on 2026-11-16 to carry market-metadata coverage as UNKNOWN to Gate 0 (`research/decisions/2026-11-16-phase1-metadata-coverage-unknown.md`). The Gate 0 packet and OPEN decision are prepared. The user asked how to close Gate 0; Phase 1 acceptance and D13 review remain pending. The user approved the Phase 2 scope as a proposal only; it is not executable. No Phase 2 data request, account, subscription, cloud setup, or spending is authorized. Any collection still requires written rights support and separate user approval.

## Phase 1 Gate 0 disposition

Gate 0 remains **OPEN**. See the [November 17 decision](decisions/2026-11-17-gate0.md) and [review packet](audits/phase1-gate0-review-packet.md). The user reviewed the packet and asked how to close Gate 0. Acceptance of Phase 1 outputs is pending. The later [D13 AI review](audits/2026-11-17-d13-independent-review.md) returned **CONCUR WITH CHANGES** and disclosed limited independence. Disposition of the findings and the coauthor review of the corrected records are pending. Do not define or construct treatment while Gate 0 is open.

- The February fee-scope conflict, Sports rebate rate, payout unit, April contract migration, and full market-by-date policy history remain unresolved or unverified.
- Market-level metadata coverage and its denominator are UNKNOWN. The user selected this limitation because the rights stop prevented the metadata pull. No market list, crosswalk, raw receipt, or coverage counts exist.
- Polymarket's current Terms were re-opened on 2026-11-17 and recorded as SRC-015. No written clarification or permission for this research use is in the project record. No collection is authorized.
- The user approved the [Phase 2 feasibility scope proposal](audits/phase2-feasibility-scope.md), SHA-256 `3af2f72f7dc3f0205d689cb820ddfd118bc940c6cf8187724c54a2193126bc57`, as proposal only on 2026-11-17. It remains non-executable; the decision [is recorded here](decisions/2026-11-17-phase2-scope-proposal-approval.md). It does not authorize data requests while IDs and rights remain unresolved.
- Phase 1 completion is pending the user's acceptance or revision request. Gate 0 remains OPEN unless a separate independent review resolves or defensibly bounds the consequential issues.

## 9. Change log

- 2026-11-17: Prepared the Phase 1 Gate 0 review packet and recorded an OPEN decision. The user asked how to close Gate 0; Phase 1 acceptance and D13 remain pending. Re-opened the current Terms page and added it as SRC-015.
- 2026-11-17: The user approved the Phase 2 feasibility scope as a proposal only. Phase 1 acceptance remains pending, Gate 0 remains OPEN, and no acquisition is authorized.
- 2026-11-16: Plan 01-04 revised by the user. No metadata was collected because of the data-rights stop. Market-metadata coverage and the market-policy crosswalk are UNKNOWN and go to Gate 0 as an open item. See `research/decisions/2026-11-16-phase1-metadata-coverage-unknown.md`.
- 2026-11-16: Updated the roadmap after the Astra advisory review. Gate 1 now checks direct reward-to-fill links and feasible measures. Gate 2 selects one main contribution or a stop or pivot. An independent design and measurement review precedes Gate 3. See `research/decisions/2026-11-16-roadmap-advisory-revisions.md`.
- 2026-11-15: File created. Decisions D1 to D8 recorded from the discussion with the user.
- 2026-11-15: User approved additions D9 to D13. Decision record `research/decisions/2026-11-15-session-1-direction.md` written. Step 2 and Step 4 started in parallel. Agent briefs: `research/agent_briefs/`.
