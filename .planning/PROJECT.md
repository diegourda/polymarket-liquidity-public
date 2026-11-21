# Polymarket Market Liquidity Incentives Research

## What This Is

This project studies whether Polymarket's quote rewards, maker rebates, and taker fees change the amount, quality, resilience, and economic value of liquidity. It aims to produce a defensible empirical paper for a finance or economics audience, while allowing a clear descriptive result or an honest conclusion that the available evidence cannot answer the causal question.

## Core Value

Produce a defensible answer—or an honest no-answer—about whether liquidity incentives improve executable, resilient, economically useful liquidity in Polymarket markets.

## Requirements

### Validated

- Phase 1 delivered the literature matrix and a dated institutional handoff with evidence limits. The user accepted the handoff on 2026-11-19. See the [Phase 1 decision](../research/decisions/2026-11-19-phase1-handoff.md).

### Active

- [ ] Verify each incentive's policy dates, eligibility, formula, and affected markets from primary sources; preserve unresolved conflicts in the policy ledger.
- [ ] Complete the literature review and assess novelty; keep novelty claims provisional until the institutional record is adequate.
- [ ] After the user's review of the current policy and literature work, test whether available data identify fills, maker and taker roles, fee payments, and quote-reward recipients.
- [ ] Write at least two identification cards with explicit estimands, assumptions, falsification tests, and kill criteria before treatment construction or large-scale ingestion.
- [ ] Define a small set of primary outcomes that measure executable or economically meaningful liquidity; do not treat displayed size or trading volume alone as proof of real liquidity.
- [ ] Preserve raw data, provenance, uncertainty, failed specifications, and reproducible links from sources and inputs to results.
- [ ] Obtain review from someone who did not produce the relevant evidence before passing consequential research gates or making publication claims.

### Out of Scope

- A trading bot, live trading, dashboard, or promotional study — this repository is for empirical research.
- Kalshi as an automatic comparison group or part of the current study sample — venue differences would add major confounding.
- Treating quote rewards, maker rebates, and taker fees as one interchangeable policy — their rules and economic channels must be examined separately.
- A causal claim based only on before-and-after movement, statistical significance, or displayed depth — those do not establish improved executable liquidity.
- Cloud infrastructure or large data downloads without the user's approval — these require a separate cost and data-rights decision.

## Context

- **Research question:** When markets pay for displayed quotes or executed fills, what changes in liquidity quantity, quality, resilience, and economic usefulness, and through which mechanisms?
- **Audience and standard:** The target is a strong finance or economics paper. Novelty is a priority, but it must follow from verified institutions, measurable outcomes, and a credible identification argument. A descriptive paper may be acceptable if the evidence cannot support a causal design.
- **Current study order:** S1 examines the fill side using on-chain fills; S2 asks who receives quote-reward payments and whether those addresses also supply fills; S3 is optional and concerns bunching near quote-reward formula limits, which requires suitable order-book data.
- **Existing work:** `research/` contains the current status, source registry, policy ledger, literature matrix and search log, novelty memo, decision record, and a Gate 0 audit. These are the source of project-specific context and should be updated rather than duplicated without reason.
- **Evidence state:** The 2026-11-15 Gate 0 audit reports evidence that quote rewards, taker fees, and maker rebates exist, and that maker rebates are funded by taker fees. It also reports unresolved conflicts in eligible markets, rates, dates, payout units, and market-by-day coverage. It recommends that Gate 0 remain unpassed. These findings are preliminary and must be checked against their cited primary sources and independently reviewed.
- **Gate 0 status:** Open. The D13 source review returned **CONCUR WITH CHANGES** with limited independence. Coauthor disposition of the proposed corrections, market-level coverage, and consequential policy conflicts remain open. Phase 2 has proposal-only approval.
- **Data limits:** Historical order-book availability, data rights, fill-level fee and role fields, and address-level reward links are not yet established. Sparse book samples cannot prove continuous quote survival or arbitrary passive-order fill probability.
- **Working style:** The user has asked to see the plan before work and to review each step. Keep the existing approval gates and kill criteria. Wait for explicit user approval before the Phase 1 metadata pull and the Phase 2 feasibility test. Assess the collector alongside Phase 1, with separate user approval before setup or collection.

## Constraints

- **Scientific validity:** Verify policy facts from primary sources and distinguish verified facts, supported claims, hypotheses, assumptions, unknowns, and disproven claims.
- **Identification:** Do not define treatment or make causal claims while policy timing, comparison groups, or concurrent changes remain unresolved.
- **Measurement:** Prioritize executable cost, time-weighted executable depth, and resilience where data support them; state units, windows, assumptions, and uncertainty.
- **Data preservation:** Keep raw source data immutable, preserve lineage, and do not silently impute, drop, or forward-fill observations.
- **Resource use:** Ask before large downloads or cloud infrastructure; follow source terms, rate limits, and data rights.
- **Scope:** Study Polymarket only for now. Do not use Kalshi as an automatic control.
- **Review:** Record consequential research decisions and obtain a distinct review before passing gates or making publication-ready claims.
- **Language:** Use clear, simple English in project-facing documents.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Target a strong finance or economics paper; allow more than six months. | A credible design and novelty assessment take priority over speed. | In force; evidence pending |
| Study Polymarket only; do not use Kalshi as an automatic control. | Venue differences bundle confounders. | In force; evidence pending |
| Treat quote rewards, maker rebates, and taker fees as separate policy dimensions. | A fee change alone does not identify the effect of maker rebates or quote rewards. | In force; policy audit pending |
| Allow a descriptive paper if causal identification is not defensible. | Honest scope is preferable to unsupported causal claims. | In force; evidence pending |
| Do not approve cloud infrastructure or large downloads without user review. | Cost, data rights, and collection scope must be assessed first. | In force |
| Review each work step and retain approval gates and kill criteria. | The user requested review before advancing through the research plan. | In force |
| Keep the novelty memo provisional until institutional verification and recent-literature review are adequate. | The contribution depends on which mechanisms exist and can be separated. | In force |
| Disclose when research and review are not fully independent. | A separate agent instance is not the same as independent external validation. | In force |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition:**
1. Move validated requirements to Validated with the phase reference.
2. Move invalidated requirements to Out of Scope with a reason.
3. Add requirements that emerge from evidence or user decisions.
4. Record decisions and their outcomes.
5. Update the project description if the research question or scope changes.

**After each milestone:** review the full document, the core value, exclusions, open evidence gaps, and the current research state.

---
*Last updated: 2026-11-19 after Phase 1 handoff acceptance.*
