# Pilot red flags — 2026-11-21

Audit entries required by `AGENTS.md` §12 for the [public read-only collection pilot](../decisions/2026-11-21-public-api-collection-pilot.md). The pilot is a Gate 1 feasibility check, and none of these entries is resolved by it.

## RF-2026-11-21-01 — Snapshots too sparse for persistence measures (red flag 2)

- **Severity:** MAJOR for any quote-persistence or fleeting-liquidity measure. Not a blocker for the feasibility counts.
- **Evidence:** the earlier pilot runs polled books far less often than trades arrive (115 of 4,887 unique fills had a pre-trade mid, with a median trade age of about 15,000 s). The new pilot captures about 30 minutes per hour (WebSocket events plus 60-second checkpoints), and the other half of each hour has no book.
- **Potential bias:** quote survival is overstated, and quotes that are posted and cancelled inside uncovered periods are never seen.
- **Resolution plan:** report the sampling frequency, gap counts by type, and pre-trade mid coverage at 5/15/30 s. Do not estimate persistence across planned job-boundary gaps.

## RF-2026-11-21-02 — No-fee status tied to category and popularity (red flags 5 and 7)

- **Severity:** BLOCKER for any fee versus no-fee comparison. Not a blocker for the feasibility counts.
- **Evidence:** in the earlier pilot, only 6 of 50 top-volume markets were zero-fee. The spec expects the no-fee stratum to come mostly from the fee-free Geopolitics category and from temporarily fee-free markets.
- **Potential bias:** fee status is confounded with event type, trader base and volume, so differences between strata are not attributable to fees.
- **Resolution plan:** record the category mix and volume of each stratum. Compare no outcomes across strata in this pilot (PLAN-01). Any later design needs an identification card.

## RF-2026-11-21-03 — ExchangeV3 migration changes sample composition (red flags 6 and 7)

- **Severity:** MAJOR.
- **Evidence:** EX-002 (`policy_ledger.csv`) plans the ExchangeV3 Phase 1 rollout for 2026-11-23 08:30 ET (13:30 UTC). This is VERIFIED as a published plan, and its execution is UNKNOWN. New markets in the rolled-out categories move to new contracts and position IDs, while existing CTF markets keep theirs.
- **Potential bias:** markets created or migrated after the rollout belong to a different contract regime and enter the sample unevenly by category.
- **Resolution plan:** the pilot window ends 2026-11-23 12:00 UTC, before the planned rollout. If any data falls after it, tag those rows as a separate regime and keep only markets created before 23 November.

## Window boundary status

- **Start (after the 20 November 23:59 UTC maker-tier cutover):** SUPPORTED. The source is the [November prospective protocol](../identification_cards/2026-11-19-november-prospective-protocol.md). The cutover is not in `policy_ledger.csv`, and adding a ledger row is the user's call.
- **End (before EX-002 Phase 1):** VERIFIED as a published plan, with execution UNKNOWN.
