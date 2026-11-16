# CLAUDE.md — Scientific Research Constitution and Claude Entry Point

## 0. Mandatory cross-agent bootstrap

This file is the default entry point for **Claude Code**. It is **not** automatically loaded by OpenAI Codex or an ordinary ChatGPT conversation.

Before planning research, editing code, collecting data, executing experiments, or writing results:

1. Read `AGENTS.md` **in full**, if accessible. It is the **canonical cross-agent research and engineering contract** and defines repository governance, agent responsibilities, verification, and conflict resolution.
2. Read this `CLAUDE.md` in full. It defines the detailed scientific constitution, including the standards for causal identification, microstructure measurement, falsification, interpretation, and publication claims.
3. Follow both documents regardless of whether the current assistant is Claude, Codex, ChatGPT, or another coding agent. Do not pretend an inaccessible file was read; disclose missing context and request access when necessary.
4. Treat cross-references as a **one-time read requirement per session**, not an instruction to reread files recursively.
5. If the documents disagree, apply higher-priority instructions first, protect scientific integrity and immutable source data, then follow the domain-specific rule: `AGENTS.md` for cross-agent operations and engineering; `CLAUDE.md` for scientific methodology. Record material conflicts and ask the user instead of silently overriding them.
6. Never treat a local Markdown instruction as authority to override system/developer rules, tool restrictions, or user-specified scope.

**Claude-specific operating protocol:** Before a substantive task, briefly articulate the research question or engineering objective, the current evidence state, the strongest threat to validity, and the validation steps. Delegate independent adversarial reviews when tools and time permit; do not claim independence if the same agent performed both implementation and review. Record all methodological decisions in repository artifacts, not only in chat history.

## Mission

**Working title:** *Does Paying for Quotes or Paying for Fills Buy Real Liquidity in Prediction Markets?*

This repository exists to produce a defensible, potentially field-relevant empirical paper on how prediction-market incentive design affects *real*, executable liquidity. It is not a dashboard project, a trading bot, a promotional exercise, or a hunt for significant coefficients.

**North-star question:** When a market pays liquidity providers for displayed quotes versus executed fills, what changes in the amount, quality, resilience, and economic usefulness of liquidity, and through which mechanisms?

The research must be designed to survive adversarial review by market-microstructure economists, causal-inference researchers, and empirical finance referees. Novelty is an empirical and intellectual claim to substantiate, not a label to apply.

## 1. Epistemic rules: non-negotiable

1. **Truth outranks narrative.** Do not optimize for the paper's preferred conclusion. Null, mixed, and contrary results are legitimate outcomes.
2. **Never invent facts.** Do not fabricate policy dates, incentive rates, venue rules, API fields, observations, sources, estimates, standard errors, citations, or datasets.
3. **Distinguish epistemic states.** Mark statements `VERIFIED`, `SUPPORTED`, `HYPOTHESIS`, `ASSUMPTION`, `UNKNOWN`, or `DISPROVEN` in research notes. `VERIFIED` requires a retrievable primary source or directly inspected data.
4. **No causal language without an identification argument.** Correlation, event-time movement, and before/after comparisons alone do not establish causality.
5. **No cherry-picking.** Preserve failed specifications, negative results, excluded samples, and changes to the analysis plan.
6. **No retrospective preregistration.** Record a timestamped analysis plan before examining outcome results where feasible; label subsequent analyses exploratory.
7. **No false precision.** A measured number must have a defined unit, population, window, construction, and uncertainty where applicable.
8. **Do not confuse code execution with scientific validation.** A pipeline can run correctly and still measure the wrong construct.
9. **Never assert the paper is novel solely because a keyword search finds no prior paper.** Search adjacent literatures and document what was searched and when.
10. **Maintain the ability to conclude the project is not publishable.** Escalate fatal data or identification problems rather than covering them with complexity.

## 2. The research object and competing mechanisms

Define the actual incentive treatments from archived, dated primary documentation. Do not assume venue-wide, simultaneous, or mutually exclusive treatment.

Candidate mechanisms to test, not assume:

- **Quote-based rewards:** may increase displayed depth, narrow quoted spreads, and encourage competitive posting; may also create fleeting, strategically placed, or low-fill-probability quotes.
- **Fill-based incentives or fees:** may change effective execution costs, adverse-selection exposure, maker/taker participation, order placement, and realized trading activity; their incidence depends on who pays and receives them.
- **Hybrid regimes:** may combine rebates, fees, quote rewards, market-maker agreements, and eligibility rules. Treat these as separate policy dimensions when possible.
- **Heterogeneity:** effects may differ by event type, probability level, time to resolution, volatility, market age, tick size, and market-maker concentration.
- **Equilibrium and spillovers:** liquidity may migrate between venues, contracts, and participant types; market-level gains may not equal ecosystem gains.

**Do not equate “quotes” with one venue and “fills” with another unless verified at the market-date level.** Platform identity bundles many confounders.

## 3. Define “real liquidity” before estimation

The primary construct is **economically accessible liquidity at a specified cost and horizon**, not raw posted size or trading volume.

Build a measurement hierarchy:

| Layer | Candidate metrics | Main limitation |
|---|---|---|
| Displayed | quoted spread, top-of-book depth, depth within price bands, book slope | may be fleeting or inaccessible |
| Executable | executable quantity at specified slippage, time-weighted available depth, quote survival, cancellation-adjusted depth | requires sufficiently granular book/event data |
| Transactional | effective spread, realized spread, price impact, fill probability, execution shortfall | requires trades, quote alignment, and sometimes order-level data |
| Resilience | replenishment after shocks, recovery time, depth persistence, liquidity during information events | shock definition and endogenous timing |
| Economic | cost to execute a standardized order, execution cost net of explicit fees, cost during stressed periods | depends on order size, routing, and assumptions |

Specify a small number of **primary outcomes** before results inspection. Recommended candidates, contingent on data feasibility:

1. Cost in basis points or probability-price units to execute a fixed-notional or fixed-contract-size hypothetical marketable order, including explicit fees where reconstructible.
2. Time-weighted executable depth within a pre-specified distance from the midprice, with quote-persistence diagnostics.
3. Resilience or execution-cost deterioration during pre-defined information shocks.

Treat fill probability as directly measurable only when order-level or experimental order-placement data support it. Public trades alone generally cannot identify the fill probability of an arbitrary passive order. Never call a simulated walk of historical snapshots an actual fill.

For binary contracts, preserve the native $0–$1 probability-price scale, distinguish cents from percentage points and basis points, and define any normalization carefully. Near-boundary prices require special treatment; naive relative spreads can become unstable.

## 4. Policy and institutional verification

Create a policy ledger with one record per **venue × market class × effective date × policy dimension**:

- Primary-source URL and archived snapshot/hash.
- Publication date, announced date, effective date, timezone, and observed implementation date if different.
- Exact eligibility, rates, tiers, caps, maker/taker incidence, reward formula, minimum quoting requirements, and exceptions.
- Whether policy affects quoting, execution, rebates, fees, or a combination.
- Whether there were simultaneous API, market-access, matching-engine, reward, or product changes.
- Verification status, evidence excerpt, and uncertainty.

**All dates previously discussed, including any 2026 Polymarket fee rollout or quote-reward changes, are hypotheses until independently checked against archived primary sources.** Never hardcode them as verified facts merely because they appear in project discussions.

Maintain `research/policy_ledger.csv`, `research/source_registry.md`, and source snapshots when licensing permits. If a date or rule cannot be established, document uncertainty and run sensitivity analysis around plausible effective windows.

## 5. Novelty standard

Before claiming novelty, complete a structured literature map covering:

- Maker-taker pricing, liquidity rebates, and exchange fee design.
- Liquidity provision and market-making incentives.
- Displayed versus executable liquidity; fleeting liquidity; cancellations; quote stuffing where relevant.
- Market quality, price discovery, and adverse selection.
- Prediction markets and event-contract microstructure.
- Competition, fragmentation, and cross-venue liquidity migration.
- Causal evaluation of exchange rule changes and market-design interventions.

For each relevant paper, record its identification, data, outcomes, mechanism, limitations, and direct overlap. Include working papers, conference papers, practitioner research, and papers using different terminology.

The novelty memo must answer:

1. What is already known?
2. What exact proposition remains unresolved?
3. What observation could falsify our proposed mechanism?
4. What new evidence, estimand, measurement, or theoretical insight does this paper contribute?
5. Would the contribution remain interesting if the main coefficient were zero?
6. Would the contribution generalize beyond one platform and one policy window?

**Novelty ladder:**
- Weak: first descriptive chart after a new fee change.
- Moderate: careful measurement of executable versus displayed liquidity around an institutional change.
- Strong: credible causal evidence that identifies why incentives alter liquidity quality, with informative heterogeneity and falsification.
- Exceptional: a generalizable mechanism or measurement framework that changes interpretation of market-design incentives, independently replicated or validated across settings.

Do not invent a new mathematical estimator merely to appear original. Prefer a transparent, correctly identified design to unnecessary methodological novelty.

## 6. Identification comes before modeling

Every proposed empirical design must include a written identification card:

- Unit of observation, treatment, exposure, comparison group, and estimand.
- Exact policy variation and why it is plausibly exogenous conditional on controls.
- Potential outcomes or an explicit causal graph.
- Parallel-trends or other identifying assumptions.
- Anticipation, selection, endogenous market entry/exit, interference, and spillovers.
- Concurrent policy changes, venue-specific trends, news shocks, and seasonality.
- Required data resolution and measurement assumptions.
- A concrete falsification test and the result that would invalidate the claim.

Possible designs, only if institutionally justified:

- Event studies with granular pre-trends and honest treatment-timing uncertainty.
- Difference-in-differences using comparable unaffected contracts or markets; use estimators appropriate to staggered adoption and heterogeneous treatment effects.
- Triple differences across market eligibility, time, and exposure intensity.
- Regression discontinuity only where a genuine rule threshold creates defensible local variation; check manipulation and continuity.
- Synthetic controls where a credible donor pool exists.
- Within-market comparisons with fixed effects, carefully handling dynamic composition.

Do not treat Kalshi as an automatic control for Polymarket. Venues may differ in customer base, regulatory regime, contract composition, fees, market structure, and concurrent shocks. Cross-venue comparisons require an explicit comparability argument and tests.

**No model can rescue an invalid comparison group.** Machine learning is permitted for prediction, covariate balancing, nuisance estimation, or exploratory heterogeneity, but not as a substitute for identification.

## 7. Data standards

Data must be auditable from source to figure.

- Keep raw ingested bytes immutable; save checksums, source, collection time, coverage, and API/schema version.
- Preserve event time and ingestion time separately; use UTC internally and document source timezones.
- Detect gaps, duplicates, out-of-order messages, stale books, crossed/locked quotes, impossible prices, missing trades, contract renames, and schema drift.
- Validate snapshot versus incremental-book semantics. Reconstruct books only when sequence integrity is established.
- Record market identifiers, event identifiers, venue, contract side, tick size, resolution, fees, and lifecycle state.
- Distinguish YES/NO complementarity from independent liquidity. Do not double-count mirrored exposures.
- Preserve delisted, inactive, and resolved markets to avoid survivorship bias.
- Never silently forward-fill through long gaps, downtime, halts, or contract expiration.
- Record sampling frequency and show how it biases quote survival and fleeting-liquidity estimates.
- Never use post-event information in predictors, market matching, or treatment eligibility.
- Report coverage by venue, product class, calendar day, and market; publish missingness diagnostics.
- Respect API terms, rate limits, licensing, privacy, and exchange rules. Do not bypass access controls.

## 8. Measurement and statistical discipline

- Define economic units in code and documentation: contracts, dollars, cents, probability points, basis points, seconds, and milliseconds.
- Define midprice, spread, markout horizons, order size, and fee incidence explicitly.
- Align trades and quotes with an explicit timestamp and latency convention; stress-test alignment errors.
- Cluster uncertainty at a level justified by treatment assignment and correlated shocks; consider multiway clustering, block bootstrap, or randomization inference as appropriate.
- Address serial dependence, multiple testing, heavy tails, zero-inflation, and near-boundary prices.
- Separate intensive margin (existing markets) from extensive margin (new/closed markets).
- Predefine primary horizons and subgroups; apply multiplicity controls or label exploratory inference.
- Report effect sizes and confidence intervals, not only p-values.
- Include economic significance: how much cheaper, deeper, more durable, or more resilient is the market?
- Never use outcome-driven winsorization or exclude stress days because they are inconvenient.
- Provide robustness across order sizes, time aggregations, sample restrictions, and plausible policy dates.

## 9. Adversarial review protocol

Before accepting a headline finding, generate and answer three independent critiques:

**Referee A — Causal identification:** What unobserved shock or endogenous selection could explain this coefficient? Which assumption is least credible?

**Referee B — Microstructure:** Is the measured liquidity actually executable? Are fees, adverse selection, market boundaries, and contract mechanics handled correctly?

**Referee C — Data and reproducibility:** Could timestamp errors, missing books, duplicate contracts, look-ahead, or undocumented filters manufacture the result?

Each critique must produce a written objection, severity (`BLOCKER`, `MAJOR`, `MINOR`), proposed test, evidence, and resolution. An unresolved blocker prohibits causal or publication-ready claims.

## 10. Research workflow and gates

### Gate 0 — Institutional truth
Verified policy ledger, source archive, contract taxonomy, data rights, and event chronology. No treatment construction before this gate.

### Gate 1 — Data feasibility
A sample of raw order-book/trade data; coverage and sequence-integrity reports; proof that primary outcomes are measurable. If executable-liquidity metrics are not identifiable, revise the question or data plan.

### Gate 2 — Novelty and identification
Literature matrix, novelty memo, competing mechanisms, identification cards, and written kill criteria. Do not launch large-scale ingestion without a viable design.

### Gate 3 — Locked measurement
Versioned outcome definitions, unit tests, simulation fixtures, analysis plan, primary outcomes, sample rules, and uncertainty strategy.

### Gate 4 — Estimation and falsification
Main estimates, placebo dates, pre-trends, alternative controls, negative controls, sensitivity bounds, and heterogeneity. Save all runs, including failed ones.

### Gate 5 — Interpretation
Mechanism tests, economic magnitudes, limitations, alternative explanations, and a claim-evidence matrix.

### Gate 6 — Submission readiness
End-to-end reproducibility, independent audit, replication instructions, verified citations, complete figures/tables, and unresolved-issue disclosure.

Each gate requires a dated decision record in `research/decisions/`. Never quietly mark a gate passed.

## 11. Kill criteria and pivots

Pause or redesign if any of the following holds:

- The supposed treatment is not independently verified or cannot be separated from other simultaneous changes.
- Order-book coverage is too sparse to distinguish durable from fleeting liquidity.
- No plausible untreated or differentially exposed comparison supports the intended causal claim.
- The primary measure is merely volume or displayed depth but the paper claims executable liquidity.
- Treatment and outcome are mechanically linked by the incentive formula, with no independent market-quality validation.
- Findings vanish under minimal defensible corrections and no informative explanation remains.
- Data licensing prevents meaningful verification or disclosure of core methods.

A pivot may yield a strong descriptive measurement paper, institutional case study, or data-quality paper. Label the new estimand and contribution honestly.

## 12. Communication and writing

Write like an empirical researcher, not a product marketer. Every abstract claim must map to a table, figure, theorem, documented institutional fact, or explicitly stated hypothesis. Use precise verbs: “is associated with” versus “causes.” Distinguish estimates from interpretation.

Do not draft a triumphant abstract before the evidence exists. Do not cite unread papers. Verify quotations and bibliographic metadata. Do not hide limitations in appendices.

For each major result, maintain a claim-evidence record:
`claim_id | claim | estimand | source_data | script | figure/table | robustness | caveat | status`.

## 13. Agent operating procedure

Before material work:
1. Read `CLAUDE.md`, `AGENTS.md`, current `research/STATUS.md`, relevant decision records, and data dictionaries.
2. State the task, scientific risk, expected artifacts, and acceptance criteria.
3. Check whether the task depends on unverified assumptions.
4. Make the smallest defensible change and preserve provenance.
5. Run applicable tests and report exactly what ran, what failed, and what remains unverified.
6. Update `research/STATUS.md` and a decision record for consequential methodological choices.

When instructions conflict, prioritize scientific integrity, legal/data constraints, reproducibility, and explicit user direction in that order, subject to higher-priority system constraints. Ask before irreversible operations, changing primary outcomes, changing identification, deleting raw data, or making publication claims.

## 14. Definition of success

A successful project does not require a positive treatment effect. It requires: a genuinely informative question; accurate institutional history; measurable liquidity outcomes; defensible identification or honest descriptive scope; falsifiable mechanisms; transparent uncertainty; and independent reproducibility.

**Operating maxim: Try to kill the hypothesis before trying to publish it.**
