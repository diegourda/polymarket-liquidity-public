# Requirements: Polymarket Market Liquidity Incentives Research

**Defined:** 2026-11-16  
**Core Value:** Produce a defensible answer—or an honest no-answer—about whether liquidity incentives improve executable, resilient, economically useful liquidity in Polymarket markets.

## v1 Requirements

### Institutional Truth

- [ ] **POL-01**: The policy ledger keeps quote rewards, maker rebates, and taker fees separate and records relevant concurrent changes as possible confounders. These include the April 28, 2026 exchange upgrade, taker rebates launched May 28, 2026, the holding-reward rate change from 4.00% to 3.25% with its effective date unresolved, and sponsored quote rewards. After explicit user approval of its scope, a small, targeted pull of market metadata and fee-schedule fields (`feesEnabled`, rate, exponent, and maker-rebate rate) is used to investigate the February 2026 fee-scope and Sports-rebate conflicts. Current API fields are not treated by themselves as proof of historical settings.
- [x] **POL-02**: `research/STATUS.md` is reconciled with the Gate 0 audit. Gate 0 remains open until policy conflicts are resolved or clearly bounded, contract taxonomy, data rights, and event chronology are documented, and a coauthor or separate reviewer independently checks the policy-source conflicts as required by D13. If the reviewer is unavailable, document the pending review and blockers in the dated Gate 0 decision. Phase 1 can finish and the user can approve Phase 2 feasibility while Gate 0 remains open.
- [ ] **POL-03**: An audited crosswalk links stable market IDs to dates, contract versions, fee settings, reward allocations, and source records. Its coverage and missing values are reported before any treatment is defined; unknown settings are not treated as zero.

### Literature and Contribution

- [x] **LIT-01**: The literature matrix covers maker-taker pricing, liquidity incentives, displayed and executable liquidity, market quality, prediction-market microstructure, fragmentation, and causal evaluations of market-rule changes. For each source, it records data, methods, outcomes, mechanisms, limitations, and overlap with this project.
- [ ] **LIT-02**: The novelty memo states the unresolved proposition, evidence that could falsify it, and the project's potential contribution. It remains provisional until institutional facts and recent Polymarket and DeFi work have been reviewed. Phase 3 updates it against the identification cards and finalizes it after Gate 0 passes and the evidence supports the contribution.

### Data and Identification

- [ ] **DATA-01**: After user approval, a bounded test checks maker and taker roles, fees, historical books, coverage, and data rights for the international CLOB across the contract versions before and after April 28, 2026. Test whether observed quote-reward payments link to maker-side fills by recipient wallet, market, and earning period. Distinguish reward type, payment date, and observed versus allocated amounts. Report unmatched payments and uncertain address links. Record candidate measures, sources, time alignment, units, coverage, and limits. If the direct link fails, record an S2 stop or descriptive pivot before substantial implementation. Separate approval is required for cloud setup or large downloads.
- [ ] **ID-01**: At least two identification cards cover S1 and S2. Each states the unit, estimand, assumptions, confounders, data needs, falsification tests, and kill criteria. Treatment and its comparison can be defined only after Gate 0 passes. While Gate 0 is open, the cards may document conditional designs or descriptive scopes within the blockers. S1 compares the feasibility of studying the joint policy and a separate rebate-rate effect. A separate effect requires verified rate variation and a defensible comparison. Realized rebates also depend on trading activity. Kalshi is outside the approved study scope.

### Measurement and Analysis

- [ ] **MEAS-01**: Phase 2 documents which outcomes are feasible. Phase 4 locks outcomes supported by the data before confirmatory outcome inspection. Without historical books or valid contemporaneous quotes, the study does not calculate effective spreads or executable costs and does not claim to measure executable liquidity. Trade-based post-trade markouts or price-response measures are used only if trade signs and later prices support them, and are labeled as narrower outcomes. Traditional effective or realized spreads are not claimed without the required quote alignment. Phase 4 implements versioned outcome code with hand-checked unit tests and simulation fixtures.
- [ ] **PLAN-01**: Before confirmatory outcome inspection, record a dated, timestamped plan with the estimand, treatment where applicable, sample, primary outcomes, units, windows, estimator, uncertainty method, and falsification tests. Log Phase 2 feasibility diagnostics separately from material reserved for confirmation. Do not use pilot outcome differences to select hypotheses or primary outcomes. Label analyses informed by earlier outcome inspection as exploratory. Before Gate 3, a reviewer who did not develop the design checks the comparison and whether the measures capture the intended outcomes. Record the review and keep Gate 3 open if it is pending or raises a blocker.
- [ ] **DEC-01**: After DATA-01 and ID-01, use the dated Gate 2 record to select one main contribution based on a measurable outcome, a specific addition to the closest work, and a credible comparison or a meaningful descriptive question. Record the chosen policy variation separately from whether inference is causal or descriptive. Record a stop or pivot if the evidence meets a kill criterion or supports only a repetition of existing work.
- [ ] **EST-01**: Estimation starts only after the scope and analysis plan are locked. Results report uncertainty and economic size, include falsification and robustness checks appropriate to the design, and preserve null findings, failed specifications, and sample-composition changes. Statistical significance alone does not support a causal claim. Phase 5 completes adversarial reviews of identification, microstructure, and data and reproducibility, and maintains a claim-evidence matrix.

### Reproducibility and Reporting

- [ ] **REPRO-01**: From the first download, including approved Phase 1 metadata, preserve immutable raw bytes and checksums. Phase 2 applies this to all feasibility inputs and Phase 6 verifies the full trail. Manifests record provenance, coverage, schemas, transformations, inputs, configuration, and output lineage. Each run has a unique record, and failed or exploratory runs are preserved rather than overwritten or relabeled.
- [x] **COLL-01**: Alongside Phase 1, a dated go/no-go decision addresses a one-week order-book collection pilot. It records the data lost by waiting, likely coverage, data rights, and cost. A go decision still requires separate user approval before cloud setup or collection. Revisit it if Phase 2 supplies material new evidence.
- [ ] **PUBL-01**: The paper or final research report maps each empirical claim to its evidence, data, code, and output; states uncertainty and limitations; and includes data-availability and replication information. An independent data and inference review is completed before publication-ready claims are made.

### Research Gate Records

- [ ] **GATE-01**: Record each gate decision in a dated file in `research/decisions/`. Include evidence, unresolved blockers, and the status. Gate 0 belongs to Phase 1, Gate 1 to Phase 2, Gate 2 to Phase 3, Gate 3 to Phase 4, Gates 4 and 5 to Phase 5, and Gate 6 to Phase 6.

## v2 Requirements

Deferred until the collector decision and any required approvals:

- **S3-01**: Assess reward-threshold responses as a separate optional study only if reward thresholds can be verified, book data support persistence and execution-cost measures, and any needed collection is separately approved.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Kalshi as an automatic control or part of the current study sample | Venue differences can confound the comparison. |
| Live trading, a trading bot, or a dashboard | This is an empirical research project, not a trading product. |
| Running the S3 order-book pilot in v1 | S3 depends on suitable data and a separate go/no-go and collection approval. |
| Cloud infrastructure or large data downloads without separate user approval | Cost, data rights, and collection scope must be reviewed first. |
| A separate causal claim for maker rebates when rebates and taker fees cannot be distinguished | The study must describe the joint policy when the data do not identify separate effects. |
| Claims of executable liquidity without suitable historical book or quote data | Trade-only outcomes cannot establish the cost or quantity available to execute. |

## Traceability

Phase assignments will be added during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| POL-01 | Phase 1 | Blocked (metadata pull requires rights and approval) |
| POL-02 | Phase 1 | Complete |
| POL-03 | Phase 1 | Blocked (market coverage and crosswalk unknown) |
| LIT-01 | Phase 1 | Complete |
| LIT-02 | Phases 1 and 3 | Provisional (Phase 3 review pending) |
| DATA-01 | Phase 2 | Pending |
| COLL-01 | Alongside Phase 1 | Complete |
| ID-01 | Phase 3 | Pending |
| DEC-01 | Phase 3 | Pending |
| MEAS-01 | Phase 4 | Pending |
| PLAN-01 | Phase 4 | Pending |
| EST-01 | Phase 5 | Pending |
| REPRO-01 | First download through Phase 6 | Open (applies through Phase 6) |
| PUBL-01 | Phase 6 | Pending |
| GATE-01 | Phases 1–6 | Open (Gate 0 decision recorded) |

**Coverage:**
- v1 requirements: 15 total
- Mapped to phases or the parallel decision: 15
- Unmapped: 0

---
*Requirements defined: 2026-11-16*  
*Last updated: 2026-11-19 after Phase 1 handoff acceptance*
