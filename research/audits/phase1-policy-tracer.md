# Phase 1 policy source tracer — 2026-11-16

## Scope and method

This is an offline trace of the February fee-scope disagreement and the named policy changes. I reviewed the source records already archived in `research/source_registry.md`, the dated February findings in `research/audits/2026-11-15-gate0-findings.md`, and the corresponding rows in `research/policy_ledger.csv`. I also re-opened the current official Polymarket pages on 2026-11-16. The archived February pages were not independently fetched again in this pass; their archived capture URLs and capture timestamps remain the source locators. No market metadata, transaction, order book, payout, or market-ID crosswalk was collected.

Capture/publication time is not the same as a policy effective time. Any date-only policy boundary whose source omits a timezone has an unknown exact UTC boundary. Group/category-level documentation does not establish an individual market's settings.

## Traced February claim

| Source ID | Source and source time | What it supports | What it does not establish |
|---|---|---|---|
| SRC-004 | Polymarket fee documentation; Wayback capture `2026-02-20 17:45:09 UTC` | At capture, the document listed 5-minute and 15-minute crypto fee markets, and said new NCAAB and Serie A markets started on **February 18, 2026**. It printed crypto `rate=0.25`, `exponent=2`; NCAAB/Serie A `rate=0.0175`, `exponent=1`. | The capture timestamp is not the effective time. The February 18 date has no stated timezone. It does not identify individual market IDs or confirm their fee flags, observed activation, or first charged trade. |
| SRC-005 | Polymarket Maker Rebates Help Center; Wayback capture `2026-02-26 04:30:00 UTC` | The article said fees funding the maker rebate were collected in 15-minute crypto markets; it documented January rebate periods of `100%` then `20%`. | It conflicts in scope with SRC-004's February 20 fee docs. It does not prove SRC-004's newer categories were inactive, nor does it resolve the conflict by individual market. |
| SRC-007 | Polymarket Trading Fees Help Center; Wayback capture `2026-02-26 15:02:07 UTC` | The article said only 15-minute crypto markets had taker fees. | It repeats the narrower Help Center description, not an individual-market fee schedule or observed charge. |

**Date-scoped conclusion — February 18, 2026 (reported boundary only):** SRC-004 is primary documentation captured February 20 that reports new NCAAB and Serie A markets starting February 18. Its displayed formula strings preserve `0.0175` and exponent `1`; the crypto row preserves `0.25` and exponent `2`. SRC-005 and SRC-007 are later captures (February 26) of official Help Center articles that describe a narrower 15-minute-crypto scope. Thus the sources disagree about the documented group-level scope. The dates of capture do not settle when any named market actually changed. The February 18 effective-time timezone is unspecified, and the covered individual market IDs remain unknown. Ledger rows TF-002 through TF-004 retain this uncertainty and do not encode verified market eligibility.

**Interpretation and bias risk:** treating SRC-004 as a complete rollout list could falsely assign fee exposure to 5-minute crypto, NCAAB, or Serie A markets. Treating SRC-005/SRC-007 as a complete list could omit exposed markets. Either error could misclassify the sample and bias later before/after or cross-market comparisons in an unknown direction, especially if category inclusion follows popularity or trading activity. The sources do not justify Gate 0 passage or a treatment/comparison definition.

## Verification record — tracer task

- Command: `rg -n -e 'SRC-004|SRC-005|SRC-007' research/audits/phase1-policy-tracer.md`
- Expected check: all three source IDs appear in the audit trace.
- Result: PASSED on 2026-11-16; all three IDs are present in the source trace.

## Phase 1 chronology review

The dispositions below reconcile the named changes to source records. A source statement about a date or a published rule is not evidence that every market used it, nor a record of a transaction or reward payout.

| Ledger entry | Source disposition | Date and precision | Scope, uncertainty, and possible bias |
|---|---|---|---|
| EX-001 — April 28 exchange upgrade | SRC-009 is Polymarket's primary upgrade article. It states a planned cutover on April 28, 2026 at about 11:00 UTC, an approximately one-hour pause and book clearing, new exchange contracts/order-book architecture, pUSD collateral, match-time fee handling, and API migration. The article is dated July 17 on the live page; a Wayback capture at 11:13:46 UTC on April 28 is preserved in the registry. | **Published/current page date:** July 17, 2026. **Archive capture:** April 28, 2026 11:13:46 UTC. **Stated cutover:** April 28 about 11:00 UTC. The source provides a timezone for the planned time but the cited capture was made after the stated cutover began. Actual completion/reopen time has not been independently observed. | This is a concurrent technology and contract change, not an incentive. Book clearing and changed order handling can affect measured liquidity around the same date as fees or markets using new settings. A before/after estimate could attribute migration effects to an incentive; direction is unknown. No market-level upgrade crosswalk was checked. |
| OTH-004 — taker rebate program | SRC-012, the official program page, states the launch date and program rules. SRC-007 is a separate trading-fees Help Center source and does not establish the launch date. | **Stated launch:** May 28, 2026 (“goes live on Thursday, May 28, 2026”). The official page has an archived capture dated August 7, 2026 18:31:39 UTC; page launch time/timezone and first actual payout are unknown. | Taker rebates change takers' net costs on qualifying trades and overlap fee-enabled markets. The page says pUSD and rules for weighted volume; funding source is unstated. Ignoring this could misstate net taker cost and demand after launch; direction of liquidity bias is unknown. This is distinct from fill-based maker rebates and quote rewards. |
| OTH-002 / OTH-003 — holding reward rate | SRC-011 has a February 21 archive with `4.00%` annualized and a later June 13 archive/current article with `3.25%`; the live Help Center article is printed June 1, 2026 and was re-opened November 16. The archived and current texts establish two published terms, not an effective transition date or observed payout. | **Capture:** February 21, 2026 20:55:59 UTC (`4.00%`); June 13, 2026 09:02:37 UTC (`3.25%`). The current article is dated June 1. Effective date/time and timezone of the rate change remain UNKNOWN. | Holding rewards concern eligible positions rather than quote provision or fills, but can change holding demand and the set of markets with rewarded positions. Unknown eligible market dates can confound price and liquidity trends; direction is unknown. Keep the 4.00% and 3.25% rows separate and do not interpolate an effective date. |
| Q-005 — sponsored quote rewards | SRC-010 is a primary Help Center article; its saved archive is February 18, 2026 15:03:00 UTC, while the live article is printed March 12, 2026 and was re-opened November 16. Both versions describe sponsor-funded quote rewards; cancellation/refund terms differ between the captures. | **Earliest listed capture:** February 18, 2026 15:03:00 UTC. **Printed article date:** March 12, 2026. Neither establishes the first sponsorship or first reward distribution. Current distribution begins on the next 00:00 UTC cycle after confirmation; do not apply that current operational detail retrospectively. | The sponsor chooses the market, so funded quote rewards may select markets based on expected liquidity or importance. Treating sponsorship as random or as the start of a venue-wide program could create selection and timing bias. Reward budgets and actual payments were not checked by market. Keep it distinct from venue-funded quote rewards and fee-funded maker rebates. |

### Overall disposition

The ledger keeps the named policies separate and links each row to the source IDs. The February conflict remains open, market-level fee/rebate and reward settings remain unverified, several policy transitions have unknown exact effective times, and cited category/group documentation is not upgraded to an individual-market fact. The April upgrade is a concurrent technology change; the May taker rebate is a separate taker-side incentive; holding rewards and sponsored quote rewards are separate overlays. **Gate 0 remains open. No treatment or comparison definition is constructed.**

### Verification record — chronology review task

- Command: `rg --crlf -n -e '^## Phase 1 chronology review$' research/audits/phase1-policy-tracer.md`
- Expected check: exact chronology section header appears.
- Result: PASSED on 2026-11-16; exact section header found.

