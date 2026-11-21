# Decision record: Session 1 research direction

Date: 2026-11-15 (UTC)
Decided by: the user
Recorded by: AI agent (Claude Opus 5.5, Cursor)
Gate: before Gate 0. This record does NOT mark a gate as passed.
Language: ASD-STE100 Simplified Technical English.

## 1. Context

The user started the paper "Does paying for quotes or paying for fills buy real liquidity in prediction markets?" The repository had only `CLAUDE.md` and `AGENTS.md`. The agent proposed a research direction. The user made the decisions below. Full list: `research/STATUS.md`, section 2.

## 2. Decisions

| ID | Decision | Rationale |
|---|---|---|
| D1 | Target a top finance or economics journal. More than 6 months is acceptable. | Novelty is the first priority. A strong design needs time. |
| D2 | Polymarket only. No Kalshi now. | Cross-venue comparisons bundle many confounders (`CLAUDE.md` section 6). |
| D3 | Study order: S1 fill side from on-chain fills; S2 address-level link between quote-reward money and fills; S3 (optional) bunching at reward-formula limits. | S1 and S2 can possibly use free on-chain data. S3 needs order-book data, which is possibly not available. |
| D4 | Quote rewards, maker rebates, and taker fees are three separate mechanisms. | A taker fee increases the cost of trades. A maker rebate pays for fills. A fee change does not identify the effect of maker rebates. |
| D5 | A descriptive paper is possibly acceptable. | `CLAUDE.md` section 11 permits an honest pivot. |
| D6 | No cloud infrastructure without user approval. | Cost and control. |
| D7 | Ask before large downloads. | Resource discipline (`AGENTS.md` section 11). |
| D8 | Plan before work. Stop after each step for review. | User preference. |
| D9 | Record the funding source of maker rebates. | If taker fees fund the rebates, the rebate quantity is endogenous. |
| D10 | Test independence in time AND across markets. | Separation in time only is weak, because other events can occur on the same dates. |
| D11 | If mechanisms are bundled, the scope can change. | The title must agree with what the data can identify. |
| D12 | The novelty memo stays a draft until Gate 0. Search recent Polymarket and DeFi liquidity-mining work first. | The possible contribution depends on which mechanisms exist and are separable. Recent work is the largest novelty risk. |
| D13 | Disclose that Step 2 and Step 4 are done by AI agents in the same project. | `AGENTS.md` section 1 requires disclosure when review is not independent. |

## 3. Alternatives that were rejected

- Polymarket versus Kalshi as treatment and control. Rejected: venue identity bundles confounders.
- One combined "fill-side" treatment (fees and rebates together). Rejected by D4.
- Start with a large scraper. Rejected: `AGENTS.md` section 14 requires Gate 0 and a pilot first.

## 4. Open items

- Cloud server for order-book collection (approx. 5-10 USD/month, estimate). Open. The user will discuss it with the coauthors.
- Roles of the coauthors. Open.

## 5. Status of evidence

All Polymarket policy facts (H1 to H9 in `STATUS.md`) are HYPOTHESES on this date. No primary source was examined before this record.
