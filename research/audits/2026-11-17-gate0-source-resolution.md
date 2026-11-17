# Gate 0 source resolution — 2026-11-17

**Author:** Claude (Cursor agent), the same project team that produced the earlier audit. This document is not independent review.
**Purpose:** Resolve or bound the issues in the [Gate 0 review packet](phase1-gate0-review-packet.md) using primary sources found on 2026-11-17, and propose a Gate 0 disposition for the D13 reviewer and the user.
**New sources:** SRC-016 (Predictions Changelog), SRC-017 (Protocol V2 rollout), SRC-018 (contract addresses), and new captures for SRC-005, SRC-006, SRC-007. See [source registry](../source_registry.md).
**Collection:** No Polymarket API request was made. All evidence comes from public documentation pages and Internet Archive captures. Five Internet Archive captures were requested through the public Save Page Now service so that the live pages are citable.

## 1. Main finding

The official developer changelog (SRC-016) gives dated records for most of the disputed policy events. Its entries for January 5, February 11, February 12, March 1, March 17, March 30, March 31, April 17, and April 28 appear in Internet Archive captures from 2026-02-20 or 2026-05-15, so they were published at that time and were not added later. The Help Center articles lag the changelog and the developer documentation. That lag explains G0-01 and most of G0-02.

The sources also show a design-relevant rule: fees apply only to markets created on or after a category's activation date (SRC-005 2026-07-14 capture; SRC-016 March 1 entry). Within one category and one calendar period, fee-enabled and fee-free markets can coexist. Such markets differ by creation date. This is cross-market variation of the kind D10 asks for. It is a HYPOTHESIS for identification, because creation date can be correlated with market type, popularity, and time to resolution.

## 2. Issue dispositions (proposed)

| Issue | Proposed disposition | Basis |
|---|---|---|
| G0-01 February fee scope | RESOLVED at date and market-type level | Changelog: 15-minute crypto from 2026-01-05; 5-minute crypto launched with fees 2026-02-12; NCAAB and Serie A from 2026-02-18 (announced 2026-02-11). The 2026-02-26 Help Center text ("only 15-minute crypto") is stale. Exact times and market IDs remain UNKNOWN. |
| G0-02 Sports rebate rate | BOUNDED | Dated sequence: 25% for new NCAAB/Serie A markets from 2026-02-18; 25% with feeRate 0.03 for Sports under Fee Structure V2 (2026-07-14 Help capture, page last updated before 2026-07-10); 15% with feeRate 0.05 from 2026-07-10 per changelog, developer docs, and 2026-07-14 Trading Fees capture. One unexplained source says 20% (Help Center Maker Rebates page dated 2026-07-21). The bound: the Sports rate after 2026-07-10 is 15% or 20%. A category rate must not define Sports treatment; per-market `rebateRate` and realized rebate rows are required. |
| G0-03 Payout unit | BOUNDED; downgrade to MINOR for Gate 0 | Before 2026-04-28 the collateral was USDC.e (SRC-018) and rebates were described as USDC (SRC-016). After the cutover the developer docs say pUSD, which is "backed by USDC, backing enforced onchain" (SRC-016 April 17 entry). The dollar value per unit is the same by design. Token identity matters only for on-chain tracing. The rebate read endpoint returns `asset_address` per row (SRC-006), so Gate 1 can verify the token by date. |
| G0-04 April 28 migration and taxonomy | RESOLVED at date level; exact reopen time BOUNDED | Changelog entry dated 2026-04-28: "CLOB V2 is live on production"; resting orders were not migrated (captured 2026-05-15). Exact reopen time is UNKNOWN; the bound is to exclude the UTC day 2026-04-28 from any window and to classify fills by emitting exchange contract (Section 3). |
| G0-05 Data rights and coverage | OPEN for collection; scope-bounded for Gate 0 | See Section 4. No written permission exists. The user's affiliation fact (Capital Market Client or not) is unknown to the project. |
| G0-06 Fee and rebate linkage | CONFIRMED; scope bound | Every documented rebate change coincides with a fee change or fee eligibility (2026-01-05, 2026-02-12, 2026-02-18, 2026-03-06, 2026-03-30, 2026-07-10). The fee holiday rule switches both off together (SRC-006). No source shows rebate variation independent of the fee. S1 must be a joint fee-and-rebate study (D11). The January 9–11 (100%) to January 12–18 (20%) rebate-share change at a constant fee is the one documented rebate-only change; it is short and early. It is a HYPOTHESIS for a narrow test. |
| G0-07 Quote score validity | Unchanged (MAJOR for measurement) | Not a Gate 0 institutional fact. Carried to Gate 3. The March 17 entry adds a 3.5-second minimum resting time for the March Madness pool. |
| G0-08 Overlapping programs | BOUNDED by chronology | New dated concurrent events added to the ledger: March Madness pool (Q-006), crypto taker-delay changes (OTH-005), TWAP resolution (OTH-006), latency change (OTH-007), World Cup tick change (OTH-008), fee holiday (OTH-009). Remaining unknown start and end times stay UNKNOWN. Any window must list the overlapping events from the ledger. |
| G0-09 S2 novelty | Unchanged | Not an institutional fact. The public rebate endpoint (SRC-006) returns maker, condition ID, and date for maker rebates (not quote rewards). That is a data lead for Gate 1, not evidence of novelty. |
| G0-10 Protocol V2 (new) | BOUNDED by window | A third contract generation starts for new markets on 2026-11-23 08:30 ET, phased by category through 2026-12-01 (SRC-017). The bound: end the CTF study window at 2026-11-22 23:59 UTC, or identify version per market. |

## 3. Contract and venue taxonomy

| Generation | Exchange contracts (Polygon, chain 137) | Collateral | Period | Source |
|---|---|---|---|---|
| CTF Exchange (V1) | `0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E`; Neg Risk `0xC5d563A36AE78145C45a50134d48A1215220f80a` | USDC.e `0x2791…4174` | Until the 2026-04-28 cutover | SRC-018 (2026-03-29 capture) |
| CTF Exchange V2 ("CLOB V2") | `0xE111180000d2663C0091e4f400237545B87B996B`; Neg Risk `0xe2222d279d744050d28e00520010520000310F59` | pUSD `0xC011…2DFB` | From 2026-04-28 | SRC-016, SRC-018 |
| Polymarket Protocol V2 | ExchangeV3 `0xe3333700cA9d93003F00f0F71f8515005F6c00Aa`; PositionManager | pUSD | New markets from 2026-11-23 (planned) | SRC-017, SRC-018 |

- Venue: Polymarket International CLOB only. Polymarket US is a separate entity and out of scope (SRC-013).
- Conditional Tokens (`0x4D97…6045`) is the same for the first two generations, so market and token IDs continue across the April cutover (SRC-016; a secondary source, polynode, says the same).
- Market classes in the fee rules: category (ten fee categories plus fee-free geopolitics), market type within crypto (5-minute, 15-minute, 1H, 4H, daily, weekly), creation date relative to the activation date, and combos.
- Not verified: deployment blocks, ABIs, and whether each address emitted fills in the stated period. That is a Gate 1 data check (H5).

## 4. Data rights by data path

No legal determination is made. These are facts from SRC-015 and the project record.

| Data path | Relevant Terms clauses | Status |
|---|---|---|
| Gamma or CLOB public API (market metadata, `feeSchedule`, rebate rows) | Anti-scraping clause covers the Site, Interfaces, and Features. Capital Market Client and distributor clause covers API and on-chain Data. | STOPPED. Project decision of 2026-11-16 requires written clarification and separate user approval. |
| Polygon on-chain logs through a third-party node or indexer | "Features" includes the Protocol, and "Data" includes on-chain data. The Capital Market Client clause applies only if a project member is a Capital Market Client or affiliate, or a distributor. | UNRESOLVED. Depends on (a) the user's affiliation facts and (b) whether the anti-scraping clause reaches public chain data read from a non-Polymarket node. Needs user decision or written clarification. |
| Public documentation and Internet Archive captures | Used for Gate 0 only; no bulk download. | In use, consistent with earlier phases. |

**Effect on Gate 0.** Gate 0 needs data rights to be documented. It does not need collection. The rights status is documented above, and every collection path stays stopped until its condition is met. Gate 1 cannot pass without a rights resolution for at least one data path.

## 5. Market-level coverage

Market-level coverage remains UNKNOWN (2026-11-16 decision). The new sources reduce what coverage must deliver. Gate 0 now verifies the assignment rule for each fee-class change (market type or category, creation date relative to a dated activation). Market-level coverage is needed to check that markets followed the rule (`feesEnabled`, `feeSchedule`, creation date). That check is a data question for Gate 1, not a missing institutional fact. A treatment rule can be written from the ledger. Treatment cannot be constructed for specific markets until the Gate 1 data check is done.

## 6. Proposed Gate 0 disposition

**PASS WITH CONDITIONS**, only if the D13 reviewer agrees and the user accepts. The conditions:

1. Scope: Polymarket International CLOB, CTF markets, window ending no later than 2026-11-22 23:59 UTC unless market version is identified.
2. S1 is a joint taker-fee-and-maker-rebate study. No separate maker-rebate causal claim unless the reviewer accepts the January rebate-share change as a valid narrow test.
3. Treatment rules may be written from the ledger at market-type or category, creation-date, and activation-date level. Assignment to named markets requires per-market `feesEnabled`, `feeSchedule`, and creation dates verified at Gate 1.
4. Sports rebate amounts after 2026-07-10 must use per-market `rebateRate` or realized rebate rows; the category rate is bounded to 15% or 20%.
5. Exclude the UTC day of 2026-04-28 and treat it as a structural break. Classify fills by emitting exchange contract.
6. Every comparison window must list the overlapping events in the ledger (Q-003, Q-004, Q-006, OTH-004 to OTH-009, EX-001, EX-002).
7. No data collection until a rights path is resolved (Section 4) and the user approves the exact scope.

If the reviewer or the user rejects any condition, Gate 0 stays OPEN.
