# Phase 1 metadata coverage carried as unknown

**Decision date:** 2026-11-16 UTC
**Decided by:** The user, in the working session, after the Plan 01-04 rights stop.
**Disposition:** Revise Plan 01-04. Carry market-metadata coverage as UNKNOWN. Proceed to the Gate 0 review in Plan 01-05.

## Context

The user approved the 16-market scope in [`research/audits/phase1-metadata-scope.md`](../audits/phase1-metadata-scope.md), SHA-256 `203aa60a25e2d77699a704164b594aec2a6fe5d9c9f610c3816ee1c1dd0a6145`, as a proposal only. See [the scope decision](2026-11-16-phase1-metadata-scope-approval.md).

Collection needs two conditions: written Polymarket clarification or permission for this research use, and a separate user approval. Neither condition exists. The Polymarket Terms of Use (effective 2026-08-11) restrict automated data gathering. The scope decision says: "If written permission is not obtained, keep metadata coverage unknown and carry the limitation to Gate 0." The user selected that path.

## Decision

1. Do not make a Gamma request. Do not contact Polymarket. The rights stop stays in force.
2. Plan 01-04 closes as **complete with a recorded limitation**. Task 1 (scope draft) and Task 2 (scope-only approval) are complete. In Task 3, only the offline preparation is complete: the local checker, ten synthetic tests, and the `/data/raw/` ignore rule. The retrieval part of Task 3 and all of Task 4 (crosswalk and coverage review) are not executed.
3. Do not create these artifacts: `data/manifests/phase1_market_metadata/<run-id>.json`, `research/market_policy_crosswalk.csv`, `research/audits/phase1-market-coverage.md`. A placeholder file would imply a collection run that did not occur.
4. Do not edit the approved scope document. Its hash stays valid for a future collection decision.

## Plan 01-04 requirements not met

The status of each item below is UNKNOWN. It is not "zero", "none found", or "not applicable".

| Item | Requirement | Status after this decision |
|---|---|---|
| D-02 | One targeted dated official follow-up under the approved caps | Not done. The unresolved markets and periods are not named at market level. |
| D-03 | Sample frozen by launch date and group; unavailable slots documented | Not done. No candidate IDs exist. |
| D-04 | Historical values specific to supported markets and dates | Market-level support is UNKNOWN. Ledger-level source claims are unchanged. |
| D-05 | Sampled histories and group-period coverage map | Not produced. |
| D-06 | Checked, verified, disputed, and unknown counts | No counts. No denominator is known. |
| D-07 | Gap stays unknown unless a source dates its coverage | Satisfied trivially: all market-level coverage is unknown. |
| D-08 | Native IDs preserved; only confirmed links in the crosswalk | No crosswalk exists. |
| D-17 | Exact bytes, checksums, and lineage from the first response | No response exists. The checker is ready for a future approved run. |

## Consequences for Gate 0 (Plan 01-05)

- The Gate 0 review packet must report market-level metadata coverage and the market-policy crosswalk as UNKNOWN. It must state the cause: the data-rights stop.
- Data rights is a Gate 0 item. The review packet records the Terms concern as an open issue with its severity and effect on the gate.
- The independent reviewer (D13) decides whether unknown market-level coverage is consequential for a Gate 0 pass. This decision does not pre-judge that answer. Gate 0 can stay OPEN for this reason.
- No treatment or comparison definition may assume that a policy applied to a specific market or date. The policy ledger supports only claims at the scope of its sources.
- Phase 2 feasibility remains a separate user-approved step. Phase 2 inherits the unknown coverage. It must not collect Polymarket data without the same rights support and approval.

## Conditions to reopen

Reopen metadata collection only when both are recorded:

1. Written Polymarket clarification or permission that covers this research use.
2. A separate, explicit user approval of the collection, tied to the scope hash above or to a new reviewed scope version.

Then execute the retrieval part of Plan 01-04 Task 3 and Task 4 as a new dated run. Record it in a new decision record. Do not rewrite this record.
