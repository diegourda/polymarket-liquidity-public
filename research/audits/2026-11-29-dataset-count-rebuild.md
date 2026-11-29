# Dataset count rebuild from raw release assets (2026-11-29)

Every dataset count in the manuscript (`paper/manuscript/sections/data.tex`)
and `research/claim_evidence.csv` was rebuilt from raw sources in a fresh
clone and a fresh standard-library venv:

```bash
scripts/reproduce_counts.sh [WORKDIR]
```

Coverage and counts only. Nothing here computes spreads, impact, markouts or
fill quality. Raw data stay under `WORKDIR`, outside git.

## Inputs

| Source | What | Integrity check |
|---|---|---|
| `data` branch, commit `7f926bf4` | pilot run manifests, fill parts, raw rows | 12,862 `raw_http` and 267,479 `raw_ws` row SHA-256 values match their payloads (101,741 `raw_http` rows are recorded duplicates with no payload) |
| `public-postchange-20261123-raw` | 49 hourly shards, late-fetch shard, 50 manifests | 100/100 asset digests match GitHub; 50 shard digests and 150,103 unique manifested members match |
| `reward-baselines-202611-raw` | 11 polls: rewards, books, changes, manifest | 43/43 asset digests match GitHub; every manifested file matches; no unmanifested asset |
| `reward-change-captures-raw` | 4 capture windows | 8/8 asset digests match GitHub; 4 shard digests and 2,956 members match |

No integrity problem was found: no digest or size mismatch, no missing or
unmanifested member, no conflicting duplicate member across shards.

## Claims

| Claim | Count | Reported | Rebuilt | Status |
|---|---|---|---|---|
| DATA-03 | pilot run manifests | 33 | 33 | reproduced |
| DATA-03 | pilot manifests with capture starts | 32 | 32 | reproduced |
| DATA-04 | pilot manifest fill rows | 11,684 | 11,684 | reproduced |
| DATA-04 | pilot summed capture seconds | 54,770.79 | 54,770.789949 | reproduced |
| DATA-12 | pilot fill rows in fill parts | 11,684 | 11,684 | reproduced |
| DATA-12 | pilot cross-run distinct trade keys | 11,684 | 11,684 | reproduced |
| DATA-12 | excluded pre-pilot fill rows | 19,023 | 19,023 | reproduced |
| DATA-08 | post-change capture-bound runs (`data`, `data-b`) | 47, 57 | 47, 57 | reproduced |
| DATA-08 | post-change summed capture seconds | 83,656.913613, 82,726.887065 | same | reproduced |
| DATA-08 | post-change fill rows = distinct keys | 8,207, 4,547 | 8,207, 4,547 | reproduced |
| DATA-08 | post-change fill rows summed | 12,754 | 12,754 | reproduced |
| DATA-13 | trade keys / condition-key pairs in both | 469 | 469 | reproduced |
| DATA-13 | post-change distinct fills | 12,285 | 12,285 | reproduced |
| DATA-11 | post-change assets, bytes, digests verified | 100; 1,543,586,489; 100 | same | reproduced |
| WATCH-01 | about 8,500 rewarded markets per poll | ~8,500 | 8,480 to 9,190 | reproduced |
| WATCH-01 | about 17,000 rewarded-token books per poll | ~17,000 | 16,796 to 18,340 | reproduced |
| WATCH-04 | rewarded markets in the first stored poll (25 Nov) | 8,562 | 8,562 | reproduced (corrected) |
| WATCH-04 | markets without tokens in the first stored poll | 14 | 14 | reproduced (corrected) |
| WATCH-04 | markets without tokens across the 11 stored polls | 2 to 88 | 2 to 88 | reproduced (new) |

## Mismatch: WATCH-04 (98 of 8,536 markets without tokens), corrected

Before this audit, `data.tex`, `docs/ACTIONS.md` and WATCH-04 reported 98 of
8,536 rewarded markets without tokens on 25 November. The rebuild found 8,562
and 14, so the original claim did not reproduce.

The figure first appears in the description of PR #34 ("98 of 8,536 rewarded
markets had no tokens in `/sampling-markets`"), written from a local test poll
before the watcher was merged and run on Actions ("Not run on Actions yet").
That poll was never uploaded. The only 25 November poll in
`reward-baselines-202611-raw`, `20261125T230048Z`, requested 8,562 conditions
and lists 14 without tokens. The claim therefore has no stored raw evidence.
The stored polls range from 2 to 88 conditions without tokens
(see `counts.json`, `baselines.by_poll`).

Correction, applied in this PR: `data.tex`, `docs/ACTIONS.md` and WATCH-04 now
cite the stored polls ("14 of 8,562 in the first stored poll, 25 Nov 23:00
UTC; 2 to 88 across the 11 stored polls"), and the rebuild checks all three
figures. The claim is a data-gap note and changes no other count.

## Counts with no manuscript claim

Inventory only; recorded so later claims can cite a reproduced figure.

- Post-change: 48 and 58 run ids per directory (one start-only run each
  without capture bounds); late-fetch shard holds 60 files and 51 fill rows,
  kept separate from the pilot tables.
- Reward baselines, per poll: 8,474 to 9,182 conditions requested; 1,207 to
  1,714 changed terms, of which 477 to 968 material (10 change files).
- Reward captures:

| Window | Runs | Capture-bound runs | Summed capture s | Fill rows = distinct keys |
|---|---|---|---|---|
| rwc-20261126T0936Z | 5 | 5 | 6,984.120068 | 1,429 |
| rwc-20261127T0943Z | 5 | 5 | 6,940.252996 | 1,571 |
| rwc-20261128T0857Z | 2 | 1 | 1,724.793702 | 1,199 |
| rwc-20261129T0851Z | 2 | 1 | 1,700.771316 | 1,380 |

## Notes

- Python 3.10+ and `gh` are the only requirements; the script imports no
  third-party package. A full run took about one minute after download.
- Pilot blobs are read by object id: resolving `commit:path` in the data tree
  (85,898 `raw_ws` parts) cost a linear directory scan per lookup.
