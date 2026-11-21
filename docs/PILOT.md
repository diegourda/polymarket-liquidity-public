# Bounded public pilot (implementation, not acquisition authorization)

No live requests are permitted until the lead confirms the decision is merged.
The decision record governs over the draft spec and this engineering document.
No subgraph, chain RPC, accounts, keys, private endpoints, or outcome comparisons.

## Environment and frozen roster

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# ONLY after explicit authorization:
.venv/bin/python -m pmliq roster --pilot-id public-20261121
```

The roster command makes exactly one Gamma `/markets` request: active=true,
closed=false, descending volume24hr, limit=500 (configurable 1..500). This is a
single response frame, not a complete census; universe completeness is UNKNOWN.
It does not call books, fees, trades or inspect fills/spreads. Active non-closed
binary Yes/No markets with Gamma feesEnabled boolean and volume24hr ≥ 5,000
qualify. No-fee: highest-volume 30. Fee: rank descending volume within each
category, then take the first 30 ordered by rank, category, condition ID. Thus
each category's first candidate precedes second-ranked candidates; deterministic
ties use condition ID. This makes the otherwise underspecified across-category
allocation explicit. Missing categories remain UNKNOWN, not invented labels.
The tag-derived category mix is recorded; fee/category confounding is not solved.

`data/roster/<pilot-id>.json` is immutable, opened exclusively: rerunning the same
pilot ID fails instead of silently rebuilding. It stores built_at UTC, rule and
version, snapshot hash/count/limit, selected list and its canonical JSON SHA-256,
stratum/category counts, YES token ID, volume, Gamma metadata, and exclusions.
The collector reads this file and verifies its hashes; it never discovers
or replace the roster. Data belongs on the separate data branch, never main.

The exact Gamma response bytes are retained alongside it as
`<pilot-id>.gamma.json.gz`, with raw and compressed SHA-256 checksums. The manifest
also records git_commit, created_at_utc, config_hash, and dependency_lock_hash
(SHA-256 of requirements.txt, pinned direct dependencies, not a transitive lock).
Unknown provenance is null plus an explicit unknown flag. An interrupted roster
write leaves the raw snapshot intact and refuses to replace it. Existing older
manifests without the raw snapshot cannot be used by the new collector; do not
silently retrofit or reacquire them without approval.

## Bounded collection (only after separate acquisition authorization)

```sh
.venv/bin/python -m pmliq pilot --config configs/pilot/public.json --minutes 30
```

The versioned JSON config holds the approved UTC start/end and cited regime
boundaries. No dates are embedded in collector code. The maker-tier boundary is
SUPPORTED by the November 19 protocol card, not by a policy-ledger entry; actual
execution is unobserved. EX-002 is a planned rollout with execution UNKNOWN.
PILOT_START_UTC/PILOT_END_UTC environment overrides may shorten but never extend
the config window. Outside the window the command makes no requests. It reads
only the frozen YES tokens (at most 60 markets); it never rebuilds the roster.

Total job acquisition time is bounded to at most 30 minutes, including metadata
and end-fee checks, and is cut short at the configured end. Up to 32 seconds are
reserved for end fee/metadata checks (depending on roster size); the actual book
capture interval is therefore shorter than the job ceiling. Network failures
can prevent the final observation, explicitly logged as a gap/deadline.

Public CLOB market WebSocket frames are archived exactly and normalized `book`
events retain the best 20 levels per side. `price_change` and `last_trade_price`
are event logs only: **no delta reconstruction or sequence validity is claimed**.
REST POST /books checkpoints every 60 seconds; while disconnected, checkpoints
run every 15 seconds. Reconnects have a 15-second backoff; WS gaps, connects,
reconnects, dropped/malformed frames, missed polls and endpoint errors are typed.
REST checkpoints do not prove uninterrupted coverage between frames. Boundary
gaps are explicitly `planned_job_boundary`; they do not pollute within-job
cadence checks. Gzip raw HTTP bodies are base64-encoded in CSV with source/hash;
raw WS frames retain their original JSON whitespace. Normalized books are capped
at 20 levels; raw response archives are untruncated for auditability.

Trades use Data API **/v2/trades?condition=**, not retired v1 or `market=`.
Polling is every 30 seconds per condition, staggered by 0.5 seconds. Request
pacing is at most two Data API calls/second and five CLOB/Gamma calls/second.
Overruns are logged, not silently described as 30-second coverage. One page
(500 trades) is requested: full-page polls are flagged possibly_truncated;
completeness remains UNKNOWN. Bounds are local poll observation bounds, not
an assertion that the server filtered exchange-time windows. Dedupe uses
trade_key across jobs and within each response. No fee is imputed as zero.

Gamma metadata and CLOB fee/reward config are checked at start and end (thus
at least per job, no job spans an hour). Any observed fee/reward/config change
excludes that market from that observation onward; previous rows are not deleted.
Rule/contract fields include Gamma description, outcome/token IDs and CLOB
exchange/version/address when present. More than 20% changed conditions triggers
a global stop. Unexposed rule/contract changes cannot be detected. There is no
account-authenticated path, Subgraph, S1 book walk, spread comparison or diagnostic
analysis in pilot mode. These belong to QR under its separate scope.

OTH-004 taker rebate program coverage stays null + taker_rebate_program_unknown
true: an offline inspection of all six saved pilot fee/market CSV files found
no explicit rebate-program coverage field. Those older normalized logs did not
archive full Gamma/CLOB responses, so public availability itself remains UNKNOWN.
Do not substitute feesEnabled, category or advertised maker rebate parameters
for account/market-specific taker rebate eligibility. Raw metadata is preserved
for later review if fields become available.

## Stops, budget and scheduling

Every global stop writes durable `data/STOP.json` plus a run/gap entry. Later jobs
honor it before constructing any client or opening WS. Stops include repeated
429/terms notices after backoff, forbidden/auth endpoints, conservative raw-byte
accounting exceeding 2 GB, and rule/contract changes affecting >20% of roster.
Raw cap accounting includes pre-existing gzip files and counts serialized raw
and normalized bytes conservatively (base64/CSV overhead and controls included).
Small control logs are still written after the cap to preserve the stop reason.

Before collection, readable GitHub Actions billing endpoints are used with
GITHUB_TOKEN; otherwise run-log reservations count **35 minutes per started job**
(deduplicating started/final records), including crashed jobs. This is stricter
than completed-duration-only estimation. A job stops when used + 35 > 1,800.
Fallback cannot observe unrelated workflows or unlogged crashes; its source
label explicitly records that limitation. No billing mutation or paid resources.

The four rotated hourly crons remain commented out until explicit activation:
`:00 / :15 / :30 / :45` rotating every four hours. Workflow timeout is 35 minutes,
with a config window gate before setup. Run records have actual start/end UTC,
row counts, covered/uncovered tokens, errors, config/lock/code/roster hashes and
an immutable JSON manifest under data/run_manifests. An always-run persistence
step commits only data to the data branch, including STOP/logs after a failure.

Size planning: the draft's 60 × 5,760 × 1.5 KB estimate is ~518 MB raw / 50–80 MB
gzip over continuous 48h; duty cycling halves checkpoint coverage but adds live
WS frames. **WS rate and actual compressed size are UNKNOWN offline**, not a
promised storage estimate. The 2 GB raw cap is authoritative. No new acquisition
was performed to estimate size or verify endpoint schemas.

## Offline verification

```sh
.venv/bin/ruff check pmliq tests
.venv/bin/python -m pytest -q tests/test_pipeline.py tests/test_roster.py tests/test_pilot.py
.venv/bin/python -m pytest -q tests/unit
```

Research files, scripts and tests/unit are preserved from origin/main. The
research suite uses pytest's subtests plugin, pinned in requirements.txt.
