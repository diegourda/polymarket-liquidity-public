# Forward-roster feasibility: Geopolitics clause rules — 22 November 2026

## Finding and scope

**SUPPORTED within the committed aggregate summaries:** Under the unchanged Geopolitics clause rules (the v2 builder), no fee/zero pair forms among the coded markets across all 167 CLOB-positive Geopolitics conditions (8 inside the 626 cohort, 159 outside).

This is a metadata feasibility finding for these rules and this census/review date only, not a fee effect, liquidity outcome, or general claim about category matching. Only 70 of 347 prior annotations pass the compatibility builder, and 155 of 159 outside-cohort positives remain unresolved, including 130 with insufficient outcome referent. This is a limit of the rules, not proof of no overlap. A positive fee setting is not evidence of a fee paid. Gate 0 remains **OPEN**.

## Pinned provenance and verification boundary

All numerical sources below are committed at `71d39a44f5d5a544e063c3f37ba6c29a709fb138` on the logger's `devin/1795304112-widened-matched-roster` branch, accessed 22 November 2026. The [aggregate-summary index](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/README.md) links the separate passes. They were read using `git ls-tree` and `git show`, without merging the branch, copying raw data, acquiring metadata, or rerunning matching. These retrospective summaries resolve the earlier missing-summary limitation; they include declaration timestamps and hashes but are not a new empirical run or an independent replay of private freeze files.

**VERIFIED WITHIN SUMMARY** means checked against the pinned summary, not independently reconstructed from row-level data. Local freeze paths identify historical artifacts; this write-up does not claim to have independently inspected them. Same-implementer programmatic blinding is not independent human review. The review date does not establish synchronized timestamps for all observations. No manuscript table is introduced; prose counts map to claim-evidence rows FR-01 through FR-13.

## Pass-by-pass results — separate scopes, not one attrition chain

### Original residual-tag v1 — preserved unchanged

[V1 summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/v1.md), **VERIFIED WITHIN SUMMARY:** 149,563 census conditions → 631 known/agreed census fees → 468 basic-eligible conditions → 441 passing specific-cell, contract, lifecycle, orders and horizon checks. One candidate edge before calipers becomes zero afterward; pairs after caps and refresh are both zero. After-caliper distance n=0 means undefined statistics, not zero distances. No canary ran. This original intake is not the expanded 167-positive Geo denominator. The original freeze remains unchanged; its summary is retrospective and exploratory.

### Exploratory v2 audit and QR-final restart

[V2 summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/v2.md), **VERIFIED WITHIN SUMMARY:** initial v2 has 1784 combined observations → 1760 known/agreed fees → 1509 basic-eligible conditions → 695 unambiguously mapped families → 26 complete qualifiers, with zero complete-key edges before/after calipers and zero pairs.

The separate QR-final restart retains 1784 → 1760 → 1509, then has 765 mapped conditions, 139 adjudicated non-Geo conditions, 135 complete non-Geo qualifiers and four non-Geo mismatches. Its 626 Geo conditions are deferred under the cross-category cap, not counted as qualifier failures. It also has zero complete-key edges and pairs. Both v2 freezes have distance n=0 and undefined extrema/medians. The qualifier-ignoring Technology diagnostic is not eligible matching evidence.

The **58 unmapped first failures** are from the v2 exclusion audit's **core60 original zero endpoints**, not non-Geo v3 attrition. Its other first failures are zero ambiguous and two without an opposite-fee complete key. These are a separate endpoint denominator, not additions to either attrition chain.

### Exploratory non-Geopolitics v3 — one historical smoke-test pair

[Non-Geo v3 summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/nongeo-v3.md), **VERIFIED WITHIN SUMMARY:** 1784 combined observations → 1760 known/agreed fees → 1507 basic eligible → 370 non-Geo/nonregistry → 158 mapped → 151 final qualified/eligible (148 initially qualified; seven final unresolved/mismatched). Six edges before calipers become four afterward; disjoint and freshly verified final pairs are each one. Edge counts are not counts of disjoint pairs.

The Lutnick–Vance pair is outside Geopolitics, in the Politics/appointments cell. It is retained only as a **finished smoke test**, not recurring collection; the widened config is disabled. Recorded capture is 600.151042 s (approximately 600 s). No run ID is asserted because it is not in the committed summaries. We report no quote/fill outcomes or liquidity comparison from this smoke test.

### Exploratory Geopolitics v1

[Geo v1 summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/geo-v1.md), **VERIFIED WITHIN SUMMARY:** 626 mapped cohort records → 242 initially known qualifiers → 347 final known qualifiers, with 279 unresolved. All 347 pass known/agreed fees, basic eligibility and final eligibility. Edges before/after calipers and pairs are zero; distance n=0 with undefined statistics. No Geo canary ran. This pass is distinct from original residual-tag v1.

### Exploratory Geopolitics v2 clause pass — original cohort

[Geo v2 summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/geo-v2.md), **VERIFIED WITHIN SUMMARY:** of 279 requested reviews, 126 are complete and 153 unresolved. The unresolved reasons are compound predicate 58, insufficient outcome/conditional referent 47, unbound actor/target/threshold 22, missing theater/locality 11, multiple conditional clauses eight, missing actor four, and unnamed country/assignment three.

The 347 prior annotation lines are carried unchanged, but only 70 pass the clause-compatible builder. These are limits of the builder, not proof of no semantic overlap. The full 626 cohort yields 196 clause-compatible records, all passing fee agreement and basic eligibility, then 194 after two lifecycle exclusions: five CLOB-positive and 189 zero. There are zero complete-key edges before/after calipers and zero pairs. Age/close distances have n=0, with undefined extrema and medians, not zero distances. No new canary ran; quote coverage is unqueried/N/A, not a zero rate, and capture statistics are unmeasured.

### Exploratory Geopolitics v2b — unchanged builder applied to outside159

[Geo v2b summary](https://github.com/diegourda/polymarket-liquidity-data/blob/71d39a44f5d5a544e063c3f37ba6c29a709fb138/research/audits/widened_roster/geo-v2b-outside159.md), **VERIFIED WITHIN SUMMARY:** 159 outside-cohort CLOB-positive conditions → four clause-complete → two known/agreed fees after two Gamma/CLOB disagreements → two basic/lifecycle/order/horizon eligible → zero with an exact mapped family. Both survivors are unmapped under the unchanged scoped family map.

Of these 159, 155 remain unresolved: 130 insufficient outcome referent/conditional clause, 18 unbound actor/target/threshold, four unsupported atomic grammar, and three compound predicate. The 189 frozen zero rows remain unchanged and usable. Edges before/after calipers and pairs are zero; age and close distance n=0 before and after, with undefined extrema and medians. No canary ran.

The summary reports **141 earlier freeze files hash-identical**, the builder unchanged, and **no new metadata, re-verification or rewards requests**. It reports evidence/perturbation checks for all 159 inputs. We verified these preservation/request statements in the committed summary, not by rehashing private freezes or auditing network traffic. Quote coverage is unqueried/N/A and new capture statistics unmeasured. This completed pass replaces the former uncoded status without changing the rules.

## Nested fee-setting denominators

**VERIFIED WITHIN SUMMARIES:** the expanded combined Geo pool has **167 CLOB-positive conditions = eight inside the 626 adjudicated cohort + 159 outside**. The Geo v1 summary records 165 Gamma agreements and two disagreements outside the cohort in that combined pool. The outside159 pass separately rejects two disagreements at its recorded fee-agreement stage; we do not silently treat these as the same verification epoch.

Within the **eight inside the cohort**, v1 qualifier passes 3/8; Gamma agreement independently passes 8/8; both pass 3/8. Geo v2 clause qualification passes 5/8, with agreement for all five. The final original-cohort eligible pool is five positive-setting and 189 zero-setting records. These are nested denominators, not competing totals; none establishes fee payment or policy rationale.

## Interpretation and operational status

Poke and Quant Research's agreement to stop iterating matching rules remains in the [decision record](../decisions/2026-11-22-forward-roster-matching-rules.md). The unchanged-rule outside159 pass is now complete. V1 stays unchanged; the v2 audit, non-Geo v3 and Geo strata remain exploratory. There is no new collection authorization, pilot change, general category-matching failure, or conclusion about the eventual forward evidence base. Neither missing-clause exclusions nor unmapped survivors demonstrate absence of semantic overlap. The Geopolitics result must not be extended to other dates, alternative builders, or the separate non-Geo smoke-test pair. Gate 0 remains **OPEN**.
