# Post-pilot raw-data storage — 2026-11-21

**Disposition:** Decided by Poke under Diego's earlier delegation on storage, 2026-11-21.
**Gate 0:** Remains **OPEN** on independent review and final pilot coverage.

## 1. Storage rules

- Raw post-pilot data stay out of git, including the `data` branch.
- Historical pulls are stored on the logger's VM, with SHA-256 manifests.
- Forward-roster shards are stored as private GitHub release assets of this repository, with SHA-256 manifests.
- A private Hugging Face dataset is the backup.
- Nothing is redistributed, consistent with the [SRC-015 scope-widening conditions](2026-11-21-src015-scope-widening.md).

Manifests follow [AGENTS.md §4](../../AGENTS.md#4-data-architecture-and-contracts).

## 2. Relationship to the pilot exception

No REPRO-01 exception is needed because raw post-pilot data stay out of git. The [pilot raw-data storage exception](2026-11-21-pilot-raw-data-storage-exception.md) remains pilot-only.
