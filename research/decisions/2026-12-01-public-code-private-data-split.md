# Public code / private raw-data split — 2026-12-01

**Mode:** operational repository governance. No registered research parameter changes.

## Decision

`diegourda/polymarket-liquidity` becomes the public code repository. Raw and restricted data move to private `diegourda/polymarket-liquidity-data` before the visibility flip:

- all existing raw release assets, with their SHA-256 manifests;
- the pilot `data` branch;
- the `devin/1795304112-widened-matched-roster` branch, preserved because it may hold market-level data;
- PMData raw files. Existing aggregate PMData statistics and charts remain in the public research record only because the recorded PMData terms review classifies non-substitute derived outputs as shareable; raw files never enter git.

Public workflows continue to write raw watcher baselines and capture shards only to the private data repository. They use a fine-grained `DATA_REPO_TOKEN` limited to that repository with Contents read/write. Public-repository issues, caches and workflow dispatches continue to use the workflow `GITHUB_TOKEN`.

## Research invariance

This is a storage and billing-layout change only. It does not change reward-event eligibility, materiality thresholds, capture bands or window lengths, roster sizes, comparator rules, exclusion rules, outcome definitions, measurement parameters, or any registered identification-card text.

## Public-history rule

Before the visibility flip, the public code repository must not reference a reachable data-bearing ref in the code repository. The pilot data branch and widened-roster branch are deleted there after migration. No history rewrite is needed for the pilot data branch or release assets because they were never part of `main`; the pre-flip audit must confirm that `main` history contains no PMData raw files, no redistributable-restricted raw payloads, and no high-confidence secrets.
