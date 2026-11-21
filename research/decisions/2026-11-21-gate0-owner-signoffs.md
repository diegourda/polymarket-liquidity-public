# Gate 0 owner sign-offs: Phase 1 corrections, November ledger entry and SRC-015 — 2026-11-21

**Disposition:** Approved by Diego on 2026-11-21. He approved by marking each ask done on his inbox, with no written words. Poke relayed the approvals and their scope. The scope below is recorded narrowly for that reason.
**Gate 0:** Remains **OPEN**. The only remaining items are the independent review and final pilot coverage.

## 1. Phase 1 source corrections and November ledger entry

Diego approved the [Phase 1 patch](../audits/2026-11-18-s2-phase1-proposed.patch) as drafted, and it is now applied. The patch passed `git apply --check --whitespace=error-all` against this branch. It changes `policy_ledger.csv`, `source_registry.md`, `novelty_memo.md` and `audits/phase1-gate0-review-packet.md`. The ledger now has 71 unique rows.

The applied patch adds the November entries `MR-A-2026-11-20` (maker tiers), `TF-A-2026-11-20` (taker fee coefficients) and `OTH-A-2026-11-20` (taker rebates). SRC-020 is **VERIFIED as published (announcement only)**. Its rollout is **not verified**: the observed implementation date, market assignment, collection and payments stay UNKNOWN.

## 2. SRC-015 Terms of Use (data-rights scope)

The Terms are cleared only for:

- the free, public, read-only API access of the [approved pilot](2026-11-21-public-api-collection-pilot.md), and
- internal analysis of that pilot's data.

Not cleared: any wider or later collection, and any redistribution of raw data. Both need Diego's written scope first. This is the owner's scope decision, not a legal determination about the Terms.

Superseded in part by the [21 November SRC-015 scope-widening decision](2026-11-21-src015-scope-widening.md) for its listed items only; its conditions apply, and the raw-data storage exception remains pilot-only.

## 3. Independent-review outreach

Diego sent the Gate 0 independent-review ask to Philipp Dubach on 21 November 2026. The review has not yet been received. Gate 0 remains **OPEN** on independent review and final pilot coverage.
