# Prospective feasibility review | 19 November 2026

**Disposition.** Record two candidate protocols before the announced November reform. Both require coauthor review. The decision concerns protocol preparation only. Gate 0 and the [existing one-payment scope](../audits/2026-11-18-s2-pilot-scope.md) retain their recorded status.

**Versions checked at 00:44 UTC on 19 November.** SHA-256 is over the exact local file bytes. For subsequent revisions, retain this version and date the amendment, including whether outcomes had become available. This local timestamp has no independent attestation.

- [November maker-tier protocol](../identification_cards/2026-11-19-november-prospective-protocol.md) — `03822f84ea0920d34f5443ad83ccdf385066d262af3015d52cc332b395d6256c`
- [Reward payment sampling supplement](../audits/2026-11-19-reward-pilot-selection.md) — `d2bb001287afca450e51618dcbf2f52f8be5111d63287009805bea1ca6020185`

**Dependencies and provenance.** Read AGENTS.md and CLAUDE.md in this working session, the November 17 and 18 decisions, both design cards, the original S2 scope and the post-payment timing audit. The venue announcement and two official earnings endpoint specifications support published rules and field meanings. Implementation, source rights for this data route, historical market mapping and independently attributed payments still require evidence.

**Risks reviewed.** A separate AI reviewer challenged the proposed studies without implementing the code. The proposals incorporate a common pre-trade landmark, explicit treatment of accounts changing tier, the mixed UTC date at cutover, a separate risk set for validation accounts with positive eligible fees, distinction between a distribution transaction and an account statement, preservation of earlier unresolved payments, and two complementary book measures to address selection into liquidity-depleting trades. A coauthor review of the scientific design and an independent review of real-data reconciliation remain pending.

**Checks.** The offline checker now reports signed-component outer bounds. Unit tests cover known and unassigned debits, mixed signs checked against enumeration, an inconsistent attribution, and missing offsetting records. The full offline pytest suite passed 33 tests and 22 subtests. The July mint replay reproduced the saved fee and cash values. The proposed Phase 1 patch still passes `git apply --check --whitespace=error-all`. No new empirical dataset was obtained.

**Decision still needed.** For S2, secure the evidence required in the [source and participant inquiry](../audits/2026-11-18-s2-pilot-outreach.md) or document an equivalent permitted public source. The first pilot tests attribution and coverage for a specified account and payment. For S1, establish whether independent entitlement records and complete trailing weighted volume are attainable, then obtain coauthor disposition before selecting a primary outcome or constructing treatment.
