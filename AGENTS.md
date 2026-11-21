# AGENTS.md — Canonical Cross-Agent Research and Engineering Contract

## 0. Mandatory entrypoint and instruction hierarchy

**This is the canonical, model-independent instruction entrypoint for repository agents.** OpenAI Codex and other agents that discover `AGENTS.md` should start here. A regular ChatGPT conversation does **not** automatically load local repository files; the user must provide the files or use an environment that exposes them.

1. Read this file in full before inspecting data, modifying code, making research claims, or running experiments.
2. Read `CLAUDE.md` in full as the companion **scientific research constitution**, even when operating as Codex, ChatGPT, or a non-Claude agent, **if the file is accessible**. Do not claim to have read it unless you actually have.
3. Apply both documents together. This file is canonical for **cross-agent execution, repository governance, engineering, and conflict resolution**. `CLAUDE.md` provides more detailed scientific standards and is binding for **research design, identification, measurement, interpretation, and publication integrity**, unless it conflicts with higher-priority instructions.
4. If requirements appear inconsistent, obey applicable system/developer instructions first, then protect scientific integrity and data preservation, then follow the more specific rule for the domain. **Do not silently choose a convenient interpretation**: document the conflict, the decision, and its rationale in the work log; ask the user when the conflict is material.
5. Cross-reading is a one-time prerequisite per working session or after meaningful file changes, **not an infinite instruction loop**. The instruction in `CLAUDE.md` to read this file does not require rereading indefinitely.
6. Neither file grants permission to bypass tool limits, access restrictions, confidentiality obligations, or the user's explicit constraints. Never assert that an agent automatically reads a file without confirming its actual environment.
7. At the start of consequential work, state which instruction files were actually inspected, the task objective, intended outputs, key risks, and the verification plan. If either file is missing or inaccessible, proceed cautiously and disclose the limitation.

**Research objective:** Evaluate whether quote-based versus fill-based liquidity incentives improve *executable, resilient, economically meaningful* liquidity in prediction markets. Favor identification and falsification over novelty theater or statistical significance. Null findings are acceptable; unsupported causal claims are not.

## 0.1 Claude and other agent compatibility

- **Codex / AGENTS-aware agents:** Start from `AGENTS.md`, then explicitly read `CLAUDE.md`.
- **Claude Code:** Start from `CLAUDE.md`, which explicitly instructs reading `AGENTS.md`.
- **ChatGPT in an ordinary chat:** Neither file is automatically loaded. Attach or paste them, or work through a connected repository environment that provides them.
- **Other assistants:** Automatic discovery is implementation-dependent; manually supply both files when necessary.

Do not maintain separate, divergent scientific policies for different models. Propose changes to the relevant source file and assess whether the companion file needs a matching update.

## 1. Agent roles and separation of duties

Roles describe review responsibilities, not autonomous agents that must always be spawned.

| Role | Responsibility | Cannot self-approve |
|---|---|---|
| Research lead | question, estimands, identification, interpretation | causal claims and specification changes |
| Institutional auditor | policy chronology, contract rules, source registry | undocumented policy facts |
| Data engineer | collection, raw preservation, normalization, coverage | silent imputation and schema changes |
| Microstructure researcher | book reconstruction, execution metrics, contract mechanics | construct validity without independent review |
| Causal inference reviewer | counterfactuals, estimators, inference, falsification | main identification assumptions |
| Statistical auditor | leakage, multiple testing, uncertainty, robustness | post-hoc selection of favorable models |
| Reproducibility engineer | environments, tests, manifests, deterministic runs | unexplained nondeterminism |
| Red-team referee | strongest possible alternative explanation | publication-ready signoff without evidence |

For consequential results, require at least one reviewer who did not implement the relevant code. If only one agent is available, perform a distinct second-pass review and disclose that independence is limited.

## 2. Suggested repository layout

```text
.
├── CLAUDE.md
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock                       # once dependencies are resolved
├── .gitignore
├── .env.example                  # names only; never secrets
├── configs/
│   ├── sources/
│   ├── markets/
│   ├── outcomes/
│   └── experiments/
├── research/
│   ├── STATUS.md
│   ├── policy_ledger.csv
│   ├── source_registry.md
│   ├── literature_matrix.csv
│   ├── novelty_memo.md
│   ├── identification_cards/
│   ├── analysis_plan.md
│   ├── decisions/
│   ├── audits/
│   └── claim_evidence.csv
├── data/
│   ├── raw/                      # immutable; never tracked in Git
│   ├── interim/                  # reproducible intermediates
│   ├── processed/                # versioned analytical datasets
│   ├── external/                 # provenance required
│   └── manifests/                # coverage, hashes, lineage
├── src/pml/
│   ├── acquisition/
│   ├── schemas/
│   ├── normalization/
│   ├── orderbook/
│   ├── markets/
│   ├── policy/
│   ├── measures/
│   ├── panels/
│   ├── identification/
│   ├── inference/
│   ├── diagnostics/
│   └── reporting/
├── tests/
│   ├── unit/
│   ├── property/
│   ├── integration/
│   ├── regression/
│   └── fixtures/
├── experiments/
│   ├── preregistered/
│   └── exploratory/
├── outputs/
│   ├── figures/
│   ├── tables/
│   ├── logs/
│   └── run_manifests/
├── paper/
│   ├── manuscript/
│   ├── appendix/
│   └── bibliography/
└── scripts/
```

Do not generate empty scaffolding indiscriminately. Create directories when their first real artifact is needed. `data/raw`, credentials, private exports, and licensed payloads must not be committed.

## 3. Technology choices: simple first

- Python 3.11+ with pinned dependencies; prefer `uv` or an equivalent reproducible environment.
- Parquet and Arrow for columnar storage; Polars or DuckDB for transparent analytical transformations.
- NumPy/SciPy and a vetted econometrics library for estimation; inspect assumptions rather than trusting defaults.
- Pydantic/Pandera/Arrow schemas or equivalent explicit contracts at ingestion boundaries.
- Pytest, static typing, formatting, linting, and CI checks.
- Matplotlib or another deterministic plotting system for publication figures.
- SQL where it makes transformations easier to audit.
- Use C++/Rust only if measured throughput or book-reconstruction requirements justify the maintenance cost.
- Do not introduce Spark, Kafka, Kubernetes, microservices, distributed orchestration, deep learning, or an elaborate agent framework without a measured bottleneck and documented benefit.

**Optimize scientific validity first, data correctness second, reproducibility third, runtime fourth.** Profile before optimizing.

## 4. Data architecture and contracts

Separate layers:

1. **Raw:** exact source responses/messages, immutable and checksummed.
2. **Normalized:** canonical event schemas, timestamp normalization, source-specific fields retained.
3. **Reconstructed:** validated order-book states and trades, with gap flags.
4. **Measures:** documented metrics calculated from eligible states.
5. **Panels:** analysis-ready units with treatment, controls, sample indicators, and lineage.
6. **Outputs:** estimates, diagnostics, figures, tables, and run manifests.

Every dataset needs a schema and manifest containing:

- Dataset name/version and semantic description.
- Source, retrieval interval, event interval, timezone, and access restrictions.
- Unique keys, sort order, primary units, and null semantics.
- Transformation code commit, configuration hash, dependency lock hash, and upstream hashes.
- Row counts, market counts, coverage, missingness, and quality flags.
- Sampling and filtering decisions.

Never silently coerce unknown values to zero. Preserve original fields where possible. Use stable market and event identifiers; maintain a crosswalk rather than matching solely on display names.

## 5. Order-book reconstruction: correctness checklist

Before trusting a reconstructed book:

- Identify whether feed messages are full snapshots, level deltas, or order-level updates.
- Confirm sequence numbers and restart behavior from documentation or observed evidence.
- Apply messages in correct order; detect missing sequence ranges and clock regressions.
- Handle deletes, size-zero updates, partial updates, and precision rules correctly.
- Respect tick size and price bounds; avoid binary floating-point for exact tick accounting where material.
- Validate nonnegative size and economically valid prices.
- Flag crossed or locked books rather than automatically repairing them.
- Compare reconstructed checkpoints with independently observed snapshots.
- Invalidate states after gaps until a trustworthy resynchronization.
- Keep event-time and receipt-time views distinct; never infer unavailable intra-snapshot dynamics.

A book that “looks plausible” is not validated.

## 6. Mandatory tests

### Unit tests
- Fee calculation across maker/taker, YES/NO, tiers, caps, boundaries, and effective dates.
- Spread, depth, executable cost, midprice, and markout calculations with hand-computed fixtures.
- UTC conversion, daylight saving boundaries, price tick quantization, and contract resolution handling.

### Property tests
- Valid depth is nonnegative; cumulative depth is nondecreasing as the price band widens.
- Executable buy cost cannot improve when the requested size increases on an unchanged book, under the chosen average-cost definition.
- Replaying the same valid event stream yields the same book state.
- No trade or quote occurs after a market's terminal lifecycle state unless source rules explicitly permit it.

### Integration tests
- Snapshot + delta reconstruction against known checkpoints.
- Raw → normalized → measures → panel → estimate on a small deterministic fixture.
- Restart, deduplication, schema drift, and partial ingestion recovery.

### Statistical tests
- Synthetic data with known treatment effects and known confounding.
- Null treatment effect and placebo event dates.
- Clustered dependence and staggered treatment timing where relevant.
- Leakage checks: future observations must not affect earlier features or eligibility.

### Regression tests
- Golden outputs for a small approved dataset; update only with documented methodological reasons.
- Reproducible tables and figure inputs from a fixed commit and configuration.

Tests must validate economic meaning, not merely output shape.

## 7. Experiment protocol

Every empirical run gets a unique immutable manifest:

```yaml
run_id: "<unique-id>"
created_at_utc: "<ISO-8601>"
git_commit: "<sha>"
research_plan_version: "<version>"
mode: "preregistered|exploratory|robustness|falsification"
question: "<specific claim or hypothesis>"
estimand: "<definition>"
treatment_definition: "<policy-ledger version>"
outcomes: ["<metric-name-and-version>"]
sample: "<inclusion/exclusion definition>"
input_manifests: ["<paths or hashes>"]
config_hash: "<sha256>"
environment_lock_hash: "<sha256>"
random_seed: 0
estimator: "<name and version>"
inference: "<SE / clustering / bootstrap rules>"
outputs: ["<artifact paths>"]
known_limitations: []
```

Do not overwrite run artifacts. An experiment's failure is still a result to log. Use separate paths for preregistered and exploratory work. Never relabel exploratory work as preregistered.

## 8. Code review standard

Reject code when it:

- Hides an empirical assumption inside a helper function.
- Hardcodes policy dates, fee rates, or eligibility without versioned provenance.
- Performs look-ahead joins, silent row drops, undocumented forward fills, or ambiguous time alignment.
- Changes sample composition between outcomes without reporting it.
- Uses `.collect()` or pandas conversion on large datasets without a reason or memory estimate.
- Uses mutable global state, non-deterministic ordering, or unseeded randomness in reproducible stages.
- Has a complicated abstraction without repeated use or a measured need.
- Contains broad `except` blocks that swallow data corruption.
- Logs secrets, personal information, or licensed raw payloads.
- Confuses notional, contracts, cents, probability points, or basis points.
- Produces figures directly from ad hoc notebook state rather than versioned analytical tables.
- Claims a causal result solely because a regression coefficient is significant.

Prefer pure functions, typed inputs/outputs, explicit configuration, small transformations, and readable code. Comments should explain economic and statistical reasoning, not restate syntax.

## 9. Agent task execution template

For every nontrivial task, write:

```text
OBJECTIVE:
SCIENTIFIC DEPENDENCY / ASSUMPTION:
FILES TO READ:
PROPOSED CHANGE:
DATA PROVENANCE:
ACCEPTANCE TESTS:
EXPECTED OUTPUTS:
RISKS / FAILURE MODES:
```

Then:

1. Inspect existing contracts and decisions before writing code.
2. Make the smallest coherent change; do not refactor unrelated modules.
3. Add or update tests and fixture data.
4. Run focused tests, then relevant integration/lint/type checks.
5. Check for changes to units, time semantics, inclusion rules, and estimands.
6. Record commands and outcomes; do not say tests passed if they were not run.
7. Update docs and status when behavior or research decisions change.
8. Return a concise handoff with changed files, evidence, limitations, and next step.

Do not make autonomous changes to core hypotheses, primary outcomes, identification strategies, policy facts, or exclusion criteria without explicit approval and a decision record.

## 10. Source and citation rules

- Prefer exchange rulebooks, API specifications, official changelogs, archived fee schedules, regulatory filings, and original academic papers.
- Save access dates, permanent identifiers, and archived URLs where possible.
- Do not cite an LLM summary as a primary source.
- Mark unverifiable information explicitly.
- Separate legal/official effective dates from observed technical rollout dates.
- Maintain a `source_id` linking institutional facts to records in the policy ledger.
- Never copy restricted source material into public artifacts beyond permissions.

## 11. Security, legality, and resource discipline

- Secrets only via environment variables or a secret manager; `.env` stays untracked.
- Use read-only credentials unless writes are genuinely necessary.
- Honor venue terms, robots/access restrictions where applicable, and rate limits.
- Use backoff and checkpoints; do not hammer APIs or bypass paywalls/authentication.
- Avoid live trading or placing real orders as part of research without explicit authorization, a separate risk protocol, and compliance review.
- Estimate storage and compute before bulk backfills; favor small pilots.
- Never delete raw data or overwrite a published artifact without explicit approval.
- Log provenance and failures, not secret tokens or unnecessary sensitive data.

## 12. Scientific red flags to escalate immediately

1. A policy date or incentive formula differs across sources.
2. Quote data are snapshots too sparse for the proposed persistence metric.
3. Public data do not reveal passive order priority or fill probability.
4. The same contract is represented by multiple IDs or complementary YES/NO legs.
5. Treatment assignment is correlated with market popularity or expected trading volume.
6. A concurrent news event or venue rule change affects treated markets.
7. Market entry, exit, or migration changes sample composition.
8. A headline effect appears only after post-hoc filtering.
9. Results depend on a small number of markets, dates, or outliers.
10. A measured metric is mechanically rewarded by the policy and lacks independent validation.

For each red flag, create an issue or audit entry with severity, evidence, potential bias direction, and resolution plan. Stop downstream causal claims for unresolved blockers.

## 13. Publication pipeline

- Manuscript tables and figures must be generated from scripts, not manually edited values.
- Every figure includes data version, sample, units, source, and generation script.
- Each empirical statement in the manuscript maps to a run manifest and claim-evidence entry.
- Run a clean-environment reproduction from documented inputs.
- Include a data availability statement describing licensing restrictions and permitted replication materials.
- Provide robustness and failed specifications in a transparent appendix or research log.
- Verify references against originals; never invent DOIs or page numbers.
- Run an independent data and inference audit before submission.

## 14. Immediate priority order

**Do not start by writing a giant scraper.** Start with the following deliverables:

1. `research/STATUS.md`: known facts, unknowns, blockers, next decision.
2. `research/source_registry.md`: primary sources for policy and market mechanics.
3. `research/policy_ledger.csv`: verified, granular incentive regimes.
4. `research/literature_matrix.csv` and `research/novelty_memo.md`.
5. `research/identification_cards/`: at least two competing designs and why each could fail.
6. Small, licensed data pilot with quality/coverage manifest.
7. Minimal measurement implementation with hand-verified tests.
8. Only then, a scaled ingestion and estimation pipeline.

**Engineering maxim: If you cannot explain the estimand and validate the data, faster code only produces wrong answers faster.**
