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

