# Roadmap: Polymarket Market Liquidity Incentives Research

## Overview

The project moves through the existing research gates: establish institutional facts and novelty, test data feasibility, choose an honest research scope, lock measures and the analysis plan, estimate and falsify, then prepare a reproducible paper or an evidence-supported pivot. User review remains between research steps. No phase assumes that the evidence will support a causal claim.

## Phases

- [x] **Phase 1: Institutional Truth and Literature Review** - Reconcile the policy record, crosswalk, literature, and Gate 0 review. (completed 2026-11-19)
- [ ] **Phase 2: Data Feasibility** - Test the approved data questions and record the Gate 1 decision.
- [ ] **Phase 3: Identification and Scope Decision** - Compare S1 and S2, then select one main contribution or record a stop or pivot.
- [ ] **Phase 4: Measurement and Analysis Plan** - Independently review the design and lock measures and the analysis plan before inspecting confirmatory outcomes.
- [ ] **Phase 5: Estimation and Falsification** - Run only the analysis supported by the locked design and preserve all results.
- [ ] **Phase 6: Reproducibility and Paper** - Complete the audit trail, independent review, and paper or honest pivot.

## Parallel decision during Phase 1

**COLL-01 — Order-book collector go/no-go.** Start alongside Phase 1, without a Gate 0 or Gate 1 prerequisite. Record in `research/decisions/` the data lost by waiting, expected coverage, data rights, cost, and uncertainties. Record a go, no-go, or defer decision with a revisit trigger if needed. Cloud setup and collection each require separate user approval. Revisit the decision if Phase 2 supplies material new evidence.

## Phase Details

### Phase 1: Institutional Truth and Literature Review
**Goal:** Establish a source-backed policy and literature record, reconcile the current status, and document the Gate 0 decision.
**Depends on:** Nothing
**Requirements:** POL-01, POL-02, POL-03, LIT-01, LIT-02, REPRO-01, GATE-01
**Success Criteria** (what must be true):
  1. The policy ledger separates quote rewards, maker rebates, and taker fees, records the named concurrent changes, and cites primary sources with dated rules and uncertainties.
  2. After written rights clarification or permission and the user's separate explicit collection approval, a bounded market-metadata pull investigates the February fee-scope and Sports-rebate conflicts, and an audited market-ID-by-date crosswalk reports coverage and unknown settings before treatment definitions.
  3. `research/STATUS.md` agrees with the audit. A dated Gate 0 record in `research/decisions/` documents contract taxonomy, data rights, chronology, policy conflicts, and reviewer status. Passing requires the D13 independent review and resolution or defensible bounds for consequential conflicts. If a reviewer is unavailable, record the pending review and open blockers. Phase 1 can finish and the user can approve Phase 2 feasibility while Gate 0 remains open.
  4. The literature matrix covers the required adjacent fields, and the novelty memo states the unresolved proposition and falsification evidence while remaining provisional until Gate 0 is adequately reviewed.
  5. The user reviews these outputs before the data test begins.
**Plans:** 5/5 plans complete. Market-level metadata coverage remains UNKNOWN under Plan 01-04. The user accepted the [Phase 1 handoff](../research/decisions/2026-11-19-phase1-handoff.md). Gate 0 remains OPEN.
**Wave 1**
- [x] 01-01-PLAN.md — Decide whether a one-week order-book collector pilot is worth pursuing.
- [x] 01-02-PLAN.md — Reconcile policy rules, dates, and conflicting sources.
- [x] 01-03-PLAN.md — Refresh the literature review and provisional novelty memo.

**Wave 2** *(complete with metadata coverage unknown; no data collected)*
- [x] 01-04-PLAN.md — Propose the bounded metadata pull and record the decision to carry market-level coverage as unknown because of the rights stop.

**Wave 3** *(handoff accepted; D13 corrections pending coauthor disposition)*
- [x] 01-05-PLAN.md — Prepare the independent review, record Gate 0, and review the handoff.

### Phase 2: Data Feasibility
**Goal:** Establish whether the approved data sources can answer the S1 and S2 questions under the approved feasibility scope.
**Depends on:** Phase 1
**Requirements:** DATA-01, REPRO-01, GATE-01
**Success Criteria** (what must be true):
  1. The limited data test covers the on-chain contract versions before and after April 28, 2026, and confirms that the market sample is the international CLOB only.
  2. A coverage and quality report states what fills reveal about maker/taker roles and fees, whether historical books exist, and what data rights apply. For S2, test whether an observed quote-reward payment can be joined to maker-side fills by recipient wallet, market, and earning period. Distinguish reward type, earning period from payment date, and observed amounts from allocations. Report unmatched payments, uncertain address links, and coverage of each join field.
  3. Record which candidate measures can be constructed, with sources, coverage, time alignment, units, and limits. Log and retain bounded feasibility diagnostics separately from material reserved for confirmatory analysis. Use pilot diagnostics to test whether the fields and measures work. Treatment comparisons, study estimates, and selection of hypotheses or primary outcomes based on pilot differences are outside this scope. Cloud setup and large downloads require separate approval.
  4. Preserve exact, immutable raw bytes with checksums and provenance manifests from the first download, including any earlier Phase 1 metadata pull. Record Gate 1 feasibility, coverage, rights, and limitations in a dated decision in `research/decisions/`.
  5. Record which S2 link fields are supported and whether the direct link is feasible. If the direct link fails, record an S2 stop or a narrower descriptive pivot before substantial implementation. S3 remains optional and requires verified reward thresholds, suitable book coverage to measure quote persistence and execution cost, and any separate collector approvals.
**Plans:** 0/3 plans executed across 3 waves
**Wave 1**
- [ ] 02-01-PLAN.md — Prepare and approve the bounded feasibility scope

**Wave 2** *(blocked on Wave 1 completion)*
- [ ] 02-02-PLAN.md — Preserve and audit the approved data pilot

**Wave 3** *(blocked on Wave 2 completion)*
- [ ] 02-03-PLAN.md — Assess reward links and record Gate 1

**Cross-cutting constraints:** <!-- gsd:generated -->
- Phase 2 execution requires review of Phase 1 and explicit approval of the exact test scope.

### Phase 3: Identification and Scope Decision
**Goal:** Compare feasible S1 and S2 designs and select one main contribution, or record a stop or pivot.
**Depends on:** Phase 2
**Requirements:** ID-01, DEC-01, LIT-02, GATE-01
**Success Criteria** (what must be true):
  1. The S1 and S2 cards specify units, estimands, assumptions, confounders, data needs, falsification tests, and kill criteria. Define and construct treatment and its comparison only after a documented Gate 0 pass. While Gate 0 is open, limit the cards to conditional design sketches or descriptive scopes that the open blockers allow.
  2. For S1, document whether verified policy variation supports a separate rebate-rate analysis or only a joint fee-and-rebate study. A separate analysis requires credible variation in the rate and a defensible comparison. Realized fee-funded rebates also depend on trading activity. Kalshi is outside the approved study scope.
  3. Select one main contribution only if the outcome is measurable, the contribution adds something specific to the closest work, and a credible comparison or meaningful descriptive question supports it. For S2, explain what the direct link can tell us about who earns rewards and supplies fills. If the evidence supports only a repetition of a fee-rollout analysis or broad wallet overlap, record which study stops or pivots.
  4. Update the novelty memo against the identification cards and recent literature. Finalize it once Gate 0 passes and the evidence supports the remaining contribution. Otherwise document the limits and keep the affected claims provisional. Record the Gate 2 decision in `research/decisions/`. State the policy variation and the causal or descriptive scope separately, or record the reason to stop or pivot.
**Plans:** TBD (created during phase planning)

### Phase 4: Measurement and Analysis Plan
**Goal:** Review and lock feasible outcomes and analysis choices before inspecting confirmatory outcomes.
**Depends on:** Phase 3
**Requirements:** MEAS-01, PLAN-01, GATE-01
**Success Criteria** (what must be true):
  1. Each primary outcome has a stated unit, window, sample, and construction that can be checked against available data.
  2. If historical books or valid quotes are unavailable, the plan excludes effective spreads, executable costs, and executable-liquidity claims; any trade-based fallback is labeled as a narrower markout or price-response measure and used only when trade signs and later prices support it.
  3. A dated analysis plan records the estimand, treatment where applicable, sample, primary outcomes, windows, estimator, uncertainty method, and falsification tests before confirmatory outcome inspection. Reference the logged Phase 2 diagnostic scope and identify the material reserved for confirmation. Label analyses informed by prior outcome inspection as exploratory.
  4. Implement versioned outcome code with hand-checked unit tests and simulation fixtures. File a dated Gate 3 decision in `research/decisions/` after the user reviews the tested measures and locked plan, before estimation.
  5. Before the Gate 3 decision, a reviewer who did not develop the design checks whether the proposed measures capture the stated research outcome and whether the comparison supports the intended claim. Record the review, responses, and unresolved issues in the gate record. If review is pending or identifies a blocker, record Gate 3 as open and pause estimation.
**Plans:** TBD (created during phase planning)

### Phase 5: Estimation and Falsification
**Goal:** Estimate only the selected scope and test the assumptions and alternative explanations that could invalidate it.
**Depends on:** Phase 4
**Requirements:** EST-01, GATE-01
**Success Criteria** (what must be true):
  1. Estimates follow the locked plan and use methods and uncertainty calculations that match the treatment timing and dependence in the data.
  2. Results report effect sizes, uncertainty, economic magnitude, sample composition, and the falsification and robustness checks appropriate to the design.
  3. Null results, failed specifications, and unresolved threats remain documented; causal language is withheld when identification assumptions fail.
  4. Complete adversarial reviews of causal identification, microstructure measurement, and data and reproducibility. Record objections, severity, tests, evidence, and resolution. Unresolved blockers prevent causal or publication-ready claims.
  5. Maintain `research/claim_evidence.csv` and record separate dated Gate 4 and Gate 5 decisions in `research/decisions/` for estimation and interpretation. Link each empirical claim to its evidence, checks, and limitations.
**Plans:** TBD (created during phase planning)

### Phase 6: Reproducibility and Paper
**Goal:** Produce a reproducible evidence record and a paper or pivot whose claims match the data and design.
**Depends on:** Phase 5
**Requirements:** REPRO-01, PUBL-01, GATE-01
**Success Criteria** (what must be true):
  1. Raw inputs are unchanged and checksummed; manifests link sources, coverage, schemas, code, configuration, runs, and outputs, including failed and exploratory runs.
  2. A clean reproduction can regenerate reported tables and figures from documented inputs, and each empirical claim links to evidence, data, code, and output.
  3. The paper states uncertainty, limitations, and data availability, and an independent data and inference review is completed before publication-ready claims.
  4. The final report states the policy scope and the level of inference the evidence supports, or documents the stop or pivot. Record Gate 6 readiness or remaining blockers in a dated file in `research/decisions/`.
**Plans:** TBD (created during phase planning)

## Progress

**Execution Order:** Phases run in order 1 → 2 → 3 → 4 → 5 → 6, with the collector decision running alongside Phase 1. User review applies before the next research step.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Institutional Truth and Literature Review | 5/5 | Complete, Gate 0 open | 2026-11-19 |
| 2. Data Feasibility | 0/3 | Planned, pilot approval pending | - |
| 3. Identification and Scope Decision | 0/TBD | Not started | - |
| 4. Measurement and Analysis Plan | 0/TBD | Not started | - |
| 5. Estimation and Falsification | 0/TBD | Not started | - |
| 6. Reproducibility and Paper | 0/TBD | Not started | - |
