# Phase 1 and Phase 2 coauthor review · 18 November 2026

For discussion: [incentive chronology](../../output/pdf/revision-incentivos-polymarket.pdf) and [S2 research proposal](../../output/pdf/propuesta-s2-recompensas-y-ejecuciones.pdf). Each Spanish brief is one page. Research status and provenance are recorded here in English.

The expanded 18 November edition contains the two revised briefs and the full evidence and methods annex in [one PDF](../../output/pdf/informe-incentivos-polymarket-2026.pdf). The [editable coauthor manuscript](2026-11-18-informe-diego.md) contains the source links. The review prioritizes 2026 through 18 November. The early history distinguishes pooled liquidity from resting CLOB orders.

### Evidence added in the expanded review

- **Q-001 and Q-002 differ in market structure.** The February 2022 archive and the March 2023 UMA governance proposal establish the AMM context. The first inspected CLOB manual with weekly resting-order rewards is dated 3 January 2023. The same documentation site still described weekly payments on 23 July 2024 and described daily payments by 4 August 2024. Both versions retained the weekly sample count. These are documentary bounds. See coauthor manuscript references 1, 34, 40, 51 and 52.
- **MR-001, MR-002 and G0-06 need a qualification.** Source text on 6 January 2026 already described a market-specific volume share. The 22 January version documents the 100% and 20% funding windows. A February capture dates fee-weighted allocation for 15-minute crypto from 19 January, while the January 22 page still described volume weighting. The February announcement alone cannot establish when per-market division first occurred. See references 35 and 41–43.
- **EX-001 has a concurrent quoting subsidy.** The venue announced a $1 million quote-reward allocation with the April reopening, split into $500,000 for the first two hours and $500,000 for the rest of the day. The amounts are announced budgets. See reference 48.
- **S2 novelty and attribution.** The 17 November practitioner note compares rewards and trading results for 41 wallets and discloses missing selection, time and attribution details. Wang uses a maker-volume allocation. The original academic and practitioner texts and their limits are cited on the literature page. For short-lived conditions, the proposed falsification uses comparable simultaneous contracts where available. A one-day shift outside a contract's life produces mechanical zeros.
- **Pilot measurement.** On the matched-order path, the aggregate OrderFilled can identify the aggressive order owner in the maker field. In V1 a separate fee module can refund an overcharge. The pinned source and official fixtures in references 27–29, 38–39 and 46–47 specify the tests for the future cleaner. No deployed bytecode, market receipt or payout was checked.

The source, microstructure and literature passes involved separate AI instances in the same project. The findings above are proposed amendments for review. No gate was passed and no historical market treatment was assigned.

### Additional archive fingerprints

SHA-256 values below identify the HTML bodies checked in the chronology pass. Each date has a corresponding archive URL in the editable manuscript.

- Legacy incentive documentation, 2022-02-18, ref. 34: `a60c16c2885360bc79126d7738ae7d9519916283f052e05ba7d29da085c2b183`.
- CLOB manual, 2023-01-03, ref. 40: `a4249942bd49236cc38bb83a66ef407c925851e27bc3b4eb9eaee376a27730c7`.
- Weekly to daily payment text, 2024-07-23 and 2024-08-04, refs. 51 and 52: `a3b39a76eea5df3adbdf1b5f9a0e146f5a0b3c2b40abd8d572bd463b3dcbc4f0` and `e41fbdc030b81f6789cc995b004376acea6e20041c149b502601279d545675b3`.
- Maker rebate rules, 2026-01-06, 2026-01-22 and 2026-02-20, refs. 41–43: `4146f79eabc9cca9261187dca6cc28821564b37f316075bfe2ded1cef35b26f1`, `e55e646327b74c982af3c10db85585742a581f943e95d73ff3856a6c91b05130` and `37617da4d60fdfa3ce64bc51178f93bc6dd30c07f80896f1bf473c95e88becb4`.

## Scope and checks

- **Objective and outputs.** Review the pushed main branch and produce a short policy review and a descriptive study proposal. Consider the feasibility of a later small Polygon pilot.
- **Scientific dependency.** Policy statements date published rules. Exposure requires historical market settings and a verified emitter. S2 requires a payment and its market-level earning record to be reconciled independently of fill volume.
- **Files reviewed.** AGENTS.md, CLAUDE.md, roadmap, status, Gate 0 and scope decisions, policy ledger and source registry, D13 objections, novelty memo, and Phase 2 feasibility packet.
- **Provenance.** Official documentation, including archived primary pages, public contract interfaces and the original Wang article. The source registry adds SRC-019 through SRC-021. No empirical run.
- **Change proposed.** Discuss S2 and test its join fields after approval. The original gate decision and the approved proposal remain historical records. The new policy evidence is submitted for coauthor review before any treatment coding.
- **Acceptance checks.** Compared HEAD with origin/main after fetch (both 9e848b4). Checked the Git blob of the Phase 2 packet against its approved SHA-256 (match). Its Windows checkout has CRLF line endings. Verified the two rendered PDF pages and their source links.

## Phase 1 findings

**VERIFIED at source level.** SRC-019 documents CLOB quoting rewards by March 2023. SRC-016 dates the 2026 rollouts. Q-003, Q-004 and Q-006 cover distinct incentive campaigns. The November announcement (SRC-020) is prospective. The first realized fee, the exact schedule and payout asset by market, and the date of first CLOB quote rewards remain UNKNOWN.

**MAJOR — assignment and confounding.** Market creation cohorts may differ in age, news, demand and time to expiry. March 30 scope is disputed. CLOB V2 cleared resting orders in April. The July sports announcement moved the fee coefficient and rebate share together. January's documented 100% to 20% split and October's NFL/NCAAF promotion are leads for differential variation. Establish stable fees or stable rebate terms, actual schedules and comparable markets before claiming a separate effect. Under the planned November tiers, past activity determines the rebate rate, so sorting across tiers can also mimic an effect. Direction of bias is uncertain. [D13 findings and conditions](2026-11-17-d13-independent-review.md)

**Archive verification.** Four original archive response bodies were reopened on 18 November. SHA-256 below refers to the received body before content decompression. These are evidence about the text as captured.

- SRC-004, [20 February fee schedule](https://web.archive.org/web/20260220174509id_/https://docs.polymarket.com/trading/fees), `bbae65b5b876abf42231f52b1d7febfabce5af60797d8bb95ad56d30ec405eb8`.
- SRC-005, [26 February rebate schedule](https://web.archive.org/web/20260226043000id_/https://help.polymarket.com/en/articles/13364471-maker-rebates-program), `01cc14dca722c059759fe525fd8d31184755a468c080ac0a94cd8e95cdcaf4dc`.
- SRC-007, [10 June fee guide](https://web.archive.org/web/20260610165840id_/https://help.polymarket.com/en/articles/13364478-trading-fees), `3a8c1dbae7d69de5dd089ef22dd2263c19abbbfaf0249e69c04a1a0596b1aa73`.
- SRC-002, [13 June World Cup schedule](https://web.archive.org/web/20260613094021id_/https://docs.polymarket.com/market-makers/liquidity-rewards), `4415d068e4b7e67b99e4322bc6729d5edc8cf848003f2d18a750bc4a2dbb3113`.

## Phase 2 findings

**BLOCKER for market-wide S2.** A dated user earnings schema exists (SRC-021). Population access, settlement reconciliation, and rights for the selected route remain UNKNOWN. Starting from trading wallets would omit paid wallets without fills and bias overlap upward. Start from reward records. Show unknown amounts separately. If only participants supply records, restrict inference to those accounts. [Wang's original reward allocation, p. 4](https://www.guangzhe-wang.com/assets/papers/twap-settlement-manipulation.pdf)

**MAJOR — incomplete days and economic roles.** The approved proposal's two 15-minute probes can establish positive links. Calling a missing link a zero would bias overlap downward. Use the complete eligible day to establish absence. Pair receipt logs by order hash and transaction, distinguish the aggressive order from passive legs, use the block header for settlement time, and reconcile amount and fee asset by side and emitter. Freeze reviewed market and token IDs before the first request. The two interfaces alone supply neither the market name nor the time of an off-chain match. The capped pilot does not test execution costs, quote persistence or resilience. Historical book coverage remains UNKNOWN. [Phase 2 scope and caps](phase2-feasibility-scope.md)

**Review independence.** A separate AI reviewer challenged January/July/November separation and S2's denominator, payout identity and time coverage. These objections are reflected in the briefs. This is limited AI independence. The earlier D13 review returned CONCUR WITH CHANGES. The dated Gate 0 decision is OPEN and Phase 2 is approved as a proposal only. No market API, RPC or authenticated account was accessed.
