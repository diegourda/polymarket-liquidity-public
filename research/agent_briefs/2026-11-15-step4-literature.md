# Agent brief: Step 4, literature review and draft novelty memo

Date: 2026-11-15 (UTC). Agent: Codex GPT-6 Luna, max effort. Approved by the user.

You work in the research repository `D:/Coding/M5 Research/polymarket-market-liquidity-incentives` (Windows, PowerShell). It is NOT a git repo.

FIRST: read `AGENTS.md`, `CLAUDE.md`, `research/STATUS.md`, and `research/decisions/2026-11-15-session-1-direction.md` in full. Follow them. Write ALL outputs in ASD-STE100 Simplified Technical English (short sentences, one topic per sentence).

## Task

Step 4 of the plan = literature review.

- Paper: "Does paying for quotes or paying for fills buy real liquidity in prediction markets?"
- Venue: Polymarket only.
- S1: fill side (taker fees, maker rebates), from on-chain fills.
- S2: address-level link between who receives quote-reward money and who supplies fills. This is the main novelty hypothesis (H9).
- S3 (optional): bunching at the reward-formula limits (maximum eligible spread, minimum size).

## Search priority (decision D12)

FIRST, the largest novelty risks:

1. Recent work on Polymarket and prediction-market microstructure (SSRN, arXiv, NBER, conference papers, practitioner and industry research, 2023 to 2026). Especially: Polymarket liquidity rewards, fees, market makers, on-chain trader or address analysis, wash trading.
2. DeFi liquidity mining, "mercenary liquidity", incentivized liquidity on DEXs and on-chain order books (for example dYdX, Hyperliquid, Uniswap incentives).

THEN: maker-taker pricing and liquidity rebates; designated market maker and liquidity provider programs and their causal evaluations; displayed versus executable liquidity, fleeting liquidity, cancellations; adverse selection and price discovery; prediction-market microstructure in general; fragmentation and liquidity migration; causal evaluation of exchange rule changes; bunching estimators.

## Rules

- Do NOT cite a paper that you did not actually find and open (at least the abstract page).
- Verify title, authors, year, venue, and DOI or URL. NEVER invent DOIs, pages, or findings.
- If you know a paper only from memory and cannot find it, put it in a separate "to verify" list, not in the matrix.
- Record the search log: queries, databases, dates (UTC), number of hits screened.
- Absence of results is NOT proof of novelty (`CLAUDE.md` rule 9).

## Outputs

Create only these files. Do NOT edit `STATUS.md`, decision records, `source_registry.md`, or `policy_ledger.csv`. Another agent does the policy verification in parallel.

1. `research/literature_matrix.csv`: columns at least: lit_id, authors, year, title, venue_or_series, url_or_doi, literature_strand, setting_data, identification, outcomes, mechanism, main_finding, limitations, overlap_with_S1, overlap_with_S2, overlap_with_S3, overlap_severity (none, low, medium, high, preempts), verification_status (abstract_read or full_text_read), access_date_utc.
2. `research/literature_search_log.md`: queries, sources searched, dates, screened counts, "to verify" list.
3. `research/novelty_memo.md`: clearly labeled DRAFT (it stays a draft until Gate 0, decision D12). Answer the 6 questions in `CLAUDE.md` section 5 for S1, S2, and S3 separately. State which proposed contribution is most at risk from existing work, with lit_ids. Place each study on the `CLAUDE.md` novelty ladder, with honest uncertainty. Recommend keep, change, or drop for each study. Give the status of H9.

## Limits

Do NOT download datasets. Do NOT deploy anything.

## Handoff

Finish with a short handoff: files written, number of papers verified, the highest-overlap papers, the novelty risks.
