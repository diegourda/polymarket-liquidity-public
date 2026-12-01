# Public code / private raw-data split — 2026-12-01

**Mode:** operational repository governance. No registered research parameter changes.

## Decision

`diegourda/polymarket-liquidity` becomes a fresh public code repository containing only the audited code/research `main` history. The existing private repository is renamed `diegourda/polymarket-liquidity-data` and remains the archive for:

- all existing raw release assets, with their SHA-256 manifests;
- the pilot `data` branch;
- the `devin/1795304112-widened-matched-roster` branch, preserved because it may hold market-level data;
- PMData raw files. Existing aggregate PMData statistics and charts remain in the public research record only because the recorded PMData terms review classifies non-substitute derived outputs as shareable; raw files never enter git.

The raw artifacts stay where they already are when the archive is renamed; no copy, deletion, visibility flip, or server-side purge is needed. Data-bearing objects never enter the fresh public repository because only `main` and code-only pull-request branches are pushed there.

Public workflows continue to write raw watcher baselines and capture shards only to the private data repository. When the public watcher cache is absent, the watcher restores its logical comparison state from a private operational state release; during the one-time cutover it can seed that state from the newest raw reward baseline. The archive watcher remains enabled through one successful archive poll after the first public bootstrap, so any archive dispatch failure is retried before it is disabled. They use a fine-grained `DATA_REPO_TOKEN` limited to that repository with Contents read/write. Public-repository issues, caches and workflow dispatches continue to use the workflow `GITHUB_TOKEN`.

## Research invariance

This is a storage and billing-layout change only. It does not change reward-event eligibility, materiality thresholds, capture bands or window lengths, roster sizes, comparator rules, exclusion rules, outcome definitions, measurement parameters, or any registered identification-card text.

## Public-history rule

Before the initial public push, the exported `main` history must contain no PMData raw files, no redistributable-restricted raw payloads, and no high-confidence secrets. The fresh repository must not receive the pilot data branch, widened-roster branch, raw release tags, or `refs/pull/*/head` entries from the old archive.
