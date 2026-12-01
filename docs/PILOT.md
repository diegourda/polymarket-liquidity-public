# Bounded public pilot (implementation, not acquisition authorization)

## Pilot deviations

Operational chronology transcribed from the dispatcher's contemporaneous gap
log after collection ended. These are scheduling/coverage observations, not
causal claims or retrospective changes to raw data. Delayed or skipped jobs
leave wider unobserved intervals; "no collected data lost" does not mean
continuous coverage. Dispatcher repairs below did not change collector rules.
The [contemporaneous dispatcher log](pilot_gaps_log.md) is preserved verbatim
without redactions; its final entry's "Capture ran 27.5 s" is corrected below
using the immutable data snapshot, not silently changed in the source log.

| UTC window / event | Cause, intervention and effect on data |
|---|---|
| 2026-11-22, job due approximately 05:58; sent 06:22:03 | The dispatch session suspended around 05:06. On resume, background GitHub CLI authentication failed; dispatcher and watcher restarted at approximately 06:21. Job 15 was about 24 minutes late, widening dispatch spacing from about 80 to 104 minutes. Existing collected data were unaffected. |
| 2026-11-22, 07:41:18 failed dispatch; manual dispatch 07:45:56 (run 44999706137) | A long-running dispatch process had stale authentication despite a fresh shell working. The job was about four minutes late. Failed-dispatch retries changed from a ten-minute sleep to one-minute retries; the overdue threshold changed from 90 to 85 minutes. Processes restarted around 07:50. |
| 2026-11-22, authentication diagnosis around 08:01 | The background CLI used integration credentials refreshed on session wake; a failed call at 08:01:16 preceded credential refresh at 08:01:18. The wake-time recovery check was changed to dispatch when at least 80 minutes had elapsed and nothing was running; empty CLI results could no longer trigger normal loop handling. This explained why suspension alone did not explain every miss. |
| 2026-11-22, approximately 08:55–13:36 | No session wake occurred between approximately 08:21 and 13:36: queued reminders did not execute, credentials stayed stale, and jobs due around 09:06, 10:26, 11:46 and 13:06 were not dispatched. Schedule run 45005068089 at 08:55:35 was gate-skipped in 14 seconds, with no capture. Manual dispatch resumed at 13:36:58 (45028415411). This was an approximately 4.5-hour coverage gap, not loss of already collected data. Reminders changed to ten minutes and authentication checks gained a 15-second retry. |
| 2026-11-22, 15:51–17:58 | Another missed-wake interval left the job due around 16:17 undispatched. Schedule run 45045614611 collected from its 16:45:35 start (31m51s overall, zero errors), approximately 28 minutes late. A queued recovery check then dispatched 45052437796 at 17:58:53, 73 minutes after the schedule start. The workflow's 70-minute gate allowed this: spacing was about seven minutes shorter than usual, not overlapping collection. Dispatcher gating was updated to include collecting schedule runs. |
| 2026-11-22, 22:11–22:35 | Schedule run 45076326967 was created at 22:11:38 while job 22 (45075390943, dispatched 22:02:08) collected. Workflow concurrency held it pending until 22:34:46; the 70-minute gate then skipped capture and commit in 13 seconds, producing no collection data or raw-data cap cost. Job 22 completed with zero errors. |
| 2026-11-22, around 22:45 | The dispatcher initially misclassified that queued schedule skip as a collecting run because creation-to-update elapsed time exceeded 60 seconds. This would have deferred the next dispatch from about 23:22 to 23:31. Classification was changed to inspect whether the capture step actually ran, and the dispatch loop restarted around 22:45. No overlapping capture resulted. |
| 2026-11-22, 23:31 | Parsing tab-separated active-run fields collapsed an empty conclusion and lost the creation time. Gates failed safe while a run was active: no extra or missed dispatch was recorded. Using an explicit pipe delimiter fixed the dispatcher parser. |
| 2026-11-23, 11:16 schedule run 45163650508 | Gate-skipped with its capture step skipped; no collection data or raw-data cap cost. |
| 2026-11-23, 11:28:56 early stop | Labeled job 32 in the dispatcher log, Actions run 45165388253 was dispatched at 11:27:32. Collector run `a95e3353c4f547bb8dbef3ba0f2e9afe` lasted 27.49691867828369 seconds (11:28:29.085523–11:28:56.574740) in its initial settings pass and stopped with `rule_fee_reward_change_over_20_percent`, zero errors, and null capture start/end. It wrote metadata, fee-regime, state, stop and run records, but no quote/fill or WS capture rows. Six conditions acquired new CLOB reward entries dated 2026-11-23 and reward-rate changes: 165→100, 805→245, 385→200 (new reward ID), 295→340, 190→40 and 75→50. Spread/minimum-size terms were unchanged. Exclusions rose from 7 to 13 of 60, exceeding 20%. Manifest `raw_bytes=1438183424` is cumulative allocated storage at that accounting point (71.91% of the global 2 GB cap), not bytes written by this run. The final 11:29–12:00 window was uncovered, approximately 31 minutes short. This was the intended stop rule, not a dispatcher/collector failure; these are observed reward-rate resets, not evidence of why rewards changed. |
| 2026-11-22 04:51:48.279750 and 2026-11-23 07:56:30.908819 | Two **unclassified** `ws_drop` observations: collector runs `aa0fe1bf447a4d39805165f3c250b669` and `acb02d2b5d0948dc90a392f045d5861a`, respectively. Both logged `reason={"code": null}`, with empty token scope and gap start/end. They precede their respective capture ends by 951.019325 seconds and 0.052529 seconds (about 53 ms). Cause and exact loss/recovery interval are unknown; neither is attributed to a planned or unplanned close. |

### Final snapshot reconciliation

Read-only Git-object audit of the private data repository's `data` branch at
`7f926bf41ba95c566b5c196053b8b6a116b32c07` finds **33 manifests** in
`data/run_manifests/`: 32 with non-null capture starts (31 completed, one
deadline) and one stopped before capture. Thus the dispatcher's "job 32"
label is not the total manifest count. The stopped manifest is
`data/run_manifests/a95e3353c4f547bb8dbef3ba0f2e9afe.json`.
Its `row_counts` agree with all 11 gzip CSV parts named for, and carrying,
that run ID: `raw_http=123`, `fees=81`, `markets=81`, `crosswalk=81`,
`pilot_fee_regimes=11`, `roster_status_state=1`, `gaps=3`, `runs=2`.
No quote, fill, trade-poll, raw-WS or book-event parts carry this run ID;
these tables are absent from its manifest's row-count map, not recorded as
explicit zero fields. The 11 fee-regime rows concern six conditions.
`discarded_row_counts={}` and `errors=0` do not mean no rows were written.

`data/STOP.json` records this stop at `2026-11-23T11:28:56.388750+00:00`.
`data/pilot_state/public-20261121.json` retains 13 exclusions,
`last_job_end=2026-11-23T11:28:56.574740+00:00` and
`raw_bytes=1438199808`. In collector commit `d11f5d15` (the manifest's code
commit), `Store.__init__` counts allocated files across the entire data root;
`pilot()` copies this cumulative counter to the manifest before writing its
final boundary/run records. The later state counter is therefore distinct
from the manifest's earlier cumulative figure; neither is a per-run byte total.
The final boundary row's generic `capture_ended; next_start_UNKNOWN` text
does not establish capture when both capture timestamps are null.

The two unclassified drop rows are in `data/gaps/date=2026-11-22/` part
`aa0fe1bf447a4d39805165f3c250b669-00000267-f7084a51.csv.gz` and
`data/gaps/date=2026-11-23/` part
`acb02d2b5d0948dc90a392f045d5861a-00000811-137f6a24.csv.gz`.
Their `collected_at` values are observation/processing timestamps, not proven
loss onset. Corresponding manifest capture ends are
`2026-11-22T05:07:39.299075+00:00` and
`2026-11-23T07:56:30.961348+00:00`. The offsets above are simple timestamp
differences, not outage-duration estimates.

Post-pilot logger `pilot-0.5.0` adds forward-only connection, incident, timing
and lifecycle evidence described in LOG_FORMAT.md. It does not authorize a new
collection, extend the pilot window, backfill these gaps, or alter historical
manifests, operational sampling, cadence, endpoints, or stop thresholds.

Gamma refresh keeps the exact single `limit=100` request for the 60-market
pilot (no request, config, schedule or storage change). Larger rosters paginate
`/markets` with `offset` through the first short page, deduplicating conditions.
Only a complete successful sweep updates presence/settings; a failed or stalled
page leaves presence unknown, not absent. Existing deadlines/retries still apply.

## Post-merge roster-status and backfill deviation

The first job after this amendment merges adds immutable `roster_status`
absence/reappearance observations for successful Gamma/book responses. Last
Gamma fields and their time/SHA explain the **observed status**, never infer
resolution or a cause of disappearance. The earliest historical absence is
seeded from archived successful observations; already-missing Brisbane draw
and Beijing 7°C receive new rows after the next successful absence response.
An append-only `roster_status_state` checkpoint carries the small state across
jobs. Existing files, gaps, retries, exclusions and stop rules are unchanged.
See `LOG_FORMAT.md` for null semantics, partial token reappearance and provenance.

The first trade poll per condition targets that market's latest successful
`trade_polls.poll_window_end`, recorded as `previous_market_poll_end`. A poll
must have no error/failed page, explicit `possibly_truncated=false`, and
`window_start_reached=true`. Its start must be at or before the existing W;
the first qualifying success seeds an unknown W. Failed/capped attempts and
later disconnected successes do not replace W. Cadence stays unchanged; the
next restart/handoff re-polls from W under the first-poll cap, deduplicating by
`trade_key`. Only without a
successful prior market poll use the prior run-level capture end, recorded as
`previous_capture_end` (also for never-polled markets). Unknown previous ends
retain the old start-now fallback with explicit unknown/reason fields. Normal
cursor pagination may fetch additional pages, charged to the existing runtime,
HTTP and storage limits. The first attempt's cap is **6 × 20**; later attempts
remain **5 × 20**, cadence 30 seconds. Cap-before-target remains
`possibly_truncated=true`. Failed first attempts keep their window provenance
on retry; missed-poll gaps measure actual attempt spacing, not the inter-job
window. No cron/gate changes.

Continuous handoffs use the same successful per-market bounds, not the common
capture boundary. Rotation keeps the earlier successful bound from incumbent
and destination history to avoid skipping older destination intervals; without
either, use destination capture history or the incumbent capture end. These
fallbacks are not proof of trade coverage. Polls excluded by a capture cutoff do
not advance successful bounds. Re-enabling `trade_polling_enabled` in a later
process retains the last successful poll through trade-free runs; without any
successful history, the explicit capture-end fallback still applies.

Handoffs flush incumbent data, then persist/flush per-market control seeds in
`trade_watermarks` before scheduling destination polls. Recovery opens only
manifested runs' poll/seed parts; it does not inspect unmanifested partial gzip
files. The destination seed survives failed or absent destination polls.
The existing `discarded_row_counts` manifest marker is supplemented by
`storage_discard_started_at`: the earliest collection time of discarded buffered
rows, not the later flush wall time. Polls at/after that cutoff cannot advance
W. The same pure transition replays live tentative advances and on-disk history;
every market freezes after a discard for the rest of that process/session.
Legacy runs with discards but no cutoff conservatively contribute no advances.

### First-poll rate and storage envelope

The [Polymarket rate-limits page](https://docs.polymarket.com/quickstart/introduction/rate-limits)
documents Data API **`/v2/trades`: 300 requests/10 seconds**, and all v2 endpoints
combined: 800/10 seconds. These are IP-based sliding-window limits (not the v1
`/trades` limit). The config's `trade_backfill_limit_basis` cites this source.
The existing four-worker pool spreads requests, and `PublicClient` serializes
starts for the Data API host at **one per 0.2 seconds**, including retries.
At 60 conditions and one page every 30 seconds the nominal load is **2 req/s**;
jobs 3–8 actually made about **1.9 req/s**. Even first-poll saturation remains
about **50/10 seconds** (conservatively 51 at the interval boundary), **17% of
300**, safely below the 50% design ceiling. Normal polls needing all five pages
would demand 10 req/s but remain throttled locally to 5 req/s; scheduling can
overrun, and existing gap reporting still applies. No rate limiter or 429
handling is bypassed: Retry-After/backoff and repeated-notice STOP still apply.

Archived gap counts across all retained fills, jobs 3–8:

| Job | Gap minutes | Busiest condition's observed gap fills | Minimum 20-row data pages |
|---|---:|---:|---:|
| 3 | 47.759 | 14 | 1 |
| 4 | 42.513 | 20 | 1 |
| 5 | 41.868 | 20 | 1 |
| 6 | 41.950 | 21 | 2 |
| 7 | 41.967 | 20 | 1 |
| 8 | 41.981 | 19 | 1 |

The maximum is the job-6 Riemann Hypothesis condition. These are **censored
lower bounds**, not proof that two pages retrieve everything: the known
first-page problem can omit gap fills, and overlap/head trades can require
another page to demonstrate reaching the boundary. Six pages retain room for
120 rows, over five times the observed maximum, while bounding startup cost.
At full saturation all 60 initial polls take 360 requests (at least 72 seconds
under host pacing), not a simultaneous burst. Deadlines remain authoritative.

Storage basis: recompressing job-8 retained HTTP trade rows gives **8 KiB** as
the maximum allocated one-row raw part; groups of 20 actual fill rows allocate
up to **8 KiB**. A deliberately conservative measured-envelope allowance is
therefore **16 KiB per extra page**, including entirely new fills. Relative to
the archived one-page starts, all 60 conditions reaching six pages adds at most
**60 × 5 × 16 KiB = 4,915,200 bytes** under that envelope. Added to the largest
job 3–8 allocation, **22,044,672 bytes**, this is **26,959,872 bytes**, leaving
**1,040,128 bytes** within the unchanged 28 MB allowance for new status/checkpoint
rows and overhead. A three-page startup scenario adds about **1.97 MB/job**.
This is a measured-envelope estimate, not a guarantee for future payload sizes
or activity. The existing 25 MB capture target, 28 MB total allocation and
measured 2 GB global cap still stop acquisition normally if needed.

Historical gap annotations are an operator action, not a collection side effect:

```sh
python -m pmliq.annotate_backfill --data-dir /tmp/dchk/data --dry-run
# Only after authorization, omit --dry-run; commit only the new annotation files.
```

The generalized detector identifies these **nine** observed condition/jobs in
archived jobs 2–9 (not a count of missing trades):

| Job / internal run ID | Condition ID |
|---|---|
| 2 / `5df2f39e7e264e50b33e1bddcf9d0b90` | `0x3a0c86d7d9d3e4e82d533d2b1351b5d3e63577f8e1495e2804b9ae540135a556` |
| 4 / `63c91d9e70c94e9caeeded7d8f0d4e0a` | `0x2dcbc71a3f8108936e768b503d565fbda7a644b2a0bd9ed45f74982a2bb11fba` |
| 5 / `9d239bedf2504612840fbb61b16adfe4` | `0x1c4c6a698f0591ddf0c96e1beb56f8c75112ef849331bf3b0388f14830a7421d` |
| 6 / `fece9fabdd1c4cc3a26f180213a3b751` | `0xc2ea0e9bbe2da497f533cb1fecf389410c2095b1153b602fb81a7662f6ba7830` |
| 6 / `fece9fabdd1c4cc3a26f180213a3b751` | `0x39037b0f4d68925a61cbc5b720f0825325d03a6d07cce28e12bd63187f1b3539` |
| 6 / `fece9fabdd1c4cc3a26f180213a3b751` | `0x32018ac6e226dbcf3154e78f6f834e381077a23bb412dc9d28f480613e34b21e` |
| 7 / `eee7bc3d239048cfa1ee8a5e2aa55bba` | `0x1c4c6a698f0591ddf0c96e1beb56f8c75112ef849331bf3b0388f14830a7421d` |
| 8 / `c24b0f4572f74ff1a558e6d52995bf9a` | `0x27748e74503ff93d998d1e857980c43eca77c38efd61f642dd43d41a18525250` |
| 9 / `83017b432f2142eda7227113abb0c006` | `0x3c7507dd1bc657badd37831e75cfe4865eba54f0f237129b22698791b9383f53` |

An all-jobs dry run additionally finds job 2, run
`5df2f39e7e264e50b33e1bddcf9d0b90`, condition
`0x3a0c86d7d9d3e4e82d533d2b1351b5d3e63577f8e1495e2804b9ae540135a556`:
its oldest first-page trade is 2026-11-21 13:03:31 UTC, newer than job 1's
12:38:05.741515 capture end, with more pages advertised. Thus the default
all-jobs detector initially reported eight, including the original seven in
jobs 3–8. Fresh data adds job 9's US x Iran Effective Ceasefire by November 22
condition: oldest fetched 21:14:53 UTC, after the previous capture end of
20:59:15.885630 UTC, with more pages advertised. Job 9 still used pre-#11 code.
All nine annotations were authorized and committed additively on `data` in
`9435f91b72e15550dcb264a06af6dbd338b7144d`; rerun: 0 new / 9 existing.

### Per-job clock diagnostics

Starting with the first job after the clock-diagnostics amendment merges,
`pilot-0.4.2` records `clock_diagnostics` in the run manifest and as JSON in
`runs`. Two public SNTP queries (`time.google.com`, `pool.ntp.org`, UDP/123)
run concurrently before acquisition and again during finalization. Each phase
has a two-second total wait, including DNS: at most four datagrams/job and
approximately four seconds of diagnostic waiting. No NTP retries or additional
Polymarket API requests are made. Errors/timeouts are recorded, never fatal.

Resolved NTP IP/port and retained request/response hex are saved for auditing.
Positive SNTP offset means server ahead of the local clock. Offset and network
round-trip delay use all four SNTP timestamps; mode/version, originate echo,
stratum, leap-unsynchronized and time-order checks reject invalid responses.
A >0.1-second discrepancy between local wall elapsed and monotonic elapsed
also rejects the sample. The NTP era nearest local time is assumed (within
68 years). These unauthenticated observations assume roughly symmetric network
delay; Google leap smearing and pool server differences can matter. Two samples
per server cannot establish continuous clock stability.

Existing Gamma, CLOB `/books` and Data API `/v2/trades` response Date headers
are summarized separately: count, valid/missing/invalid/clock-step counts,
and min/median/max of **server Date − midpoint(local request start, local
response receipt)** in seconds. Receipt is immediately after the existing HTTP
call returns, before raw persistence/JSON parsing. HTTP errors/retries count
when they return responses; network failures without responses do not. This is
a coarse diagnostic, not an independent venue-clock estimate: Date has
one-second resolution, may reflect a CDN/cache, and transport can be asymmetric.

All missing measurements remain null with unknown flags, not zero. No quote,
trade, capture-boundary or collection timestamps are corrected or relabeled.
Only four NTP records and three HTTP summaries are persisted, normally a few
KiB in the manifest/final runs row; the initial runs row contains start samples
and empty HTTP summaries. Existing storage, cadence, deadlines and stop rules
are unchanged. A bounded late DNS worker is daemonized; its eventual result
cannot modify the persisted timeout observation.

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

The roster command makes one bounded paginated Gamma acquisition: active=true,
closed=false, descending volume24hr, up to snapshot-limit=500 markets (configurable
1..500). Each `/markets` page requests at most 100 with an advancing offset,
until the limit is reached or a short/empty page exhausts results. This is not
an atomic exchange snapshot; volume ordering can change between requests and
universe completeness remains UNKNOWN. Repeated non-advancing pages fail closed.
It does not call books, fees, trades or inspect fills/spreads. Active non-closed
binary Yes/No markets with Gamma feesEnabled boolean and volume24hr ≥ 5,000
qualify. No-fee: highest-volume 30. Fee: rank descending volume within each
category, then take the first 30 ordered by rank, category, condition ID. Thus
each category's first candidate precedes second-ranked candidates; deterministic
ties use condition ID. This makes the otherwise underspecified across-category
allocation explicit. Missing categories remain UNKNOWN, not invented labels.
The tag-derived category mix is recorded; fee/category confounding is not solved.
The saved original `/markets` response had event summaries **without tags**.
An authorized read of `/events?id=770450&limit=1` verified that full event objects
contain `tags: [{id,label,slug,...}]`. Missing event tags are fetched once per
unique event ID, only for markets without a category/tag label, and attached
before applying the existing sorted-label category fallback. No inference from
titles, ticker, category keywords, fees, books or fills is used. Tag combinations
are not asserted to be an official single-category taxonomy. Still-unavailable
categories stay null with category_unknown=true.

`data/roster/<pilot-id>.json` is immutable, opened exclusively: rerunning the same
pilot ID fails instead of silently rebuilding. It stores built_at UTC, rule and
version, snapshot hash/count/limit, selected list and its canonical JSON SHA-256,
stratum/category counts, YES token ID, volume, Gamma metadata, and exclusions.
The collector reads this file and verifies its hashes; it never discovers
or replaces the roster. Data belongs on the private data repository's `data` branch, never main.

All exact Gamma page/event response bytes are retained alongside it as
`<pilot-id>.gamma.json.gz`, a gzip JSON archive with format
`pmliq-gamma-snapshot-v2`. Each response records endpoint, request params, received_at,
SHA-256 and a base64 body (the exact source bytes). The uncompressed archive and
compressed archive have separate checksums; snapshot_sha256 hashes the concatenated,
event-enriched market list actually used by selection. The manifest
also records git_commit, created_at_utc, config_hash, and dependency_lock_hash
(SHA-256 of requirements.txt, pinned direct dependencies, not a transitive lock).
Unknown provenance is null plus an explicit unknown flag. An interrupted roster
write leaves the raw snapshot intact and refuses to replace it. Existing older
manifests without the raw snapshot cannot be used by the new collector; do not
silently retrofit or reacquire them without approval.

For the explicitly authorized pre-collection correction, the first freeze's
manifest and raw archive are moved byte-for-byte to `data/roster/superseded/`.
`--supersedes roster/superseded/<pilot-id>.json` records that manifest's file/list
hashes, preserved archive path and correction reason in the new manifest. It
validates the preserved archive before making requests. The command still refuses
an existing active manifest. The workflow reads only the exact active
`data/roster/<pilot-id>.json` from config, never scans superseded manifests. The
old manifest's original raw_snapshot_path is unchanged; the new supersedes link
records the relocated raw archive for audit.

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
the same frozen markets (at most 60); it never rebuilds the roster. Per the
subsequent explicit instruction, **both YES and NO outcome tokens are collected**,
a change from the decision's "one YES token". NO IDs are read only from each
frozen record's Gamma outcomes/clobTokenIds, never rediscovered. Books and fee
polling cover both tokens; trades retain both, with token_role=yes/no. REST
batches contain at most 60 tokens each (up to two batches for 120 tokens).

Total job acquisition time is bounded to at most 30 minutes, including metadata
and end-fee checks, and is cut short at the configured end. Up to 44 seconds are
reserved for end fee/metadata checks (depending on roster size); the actual book
capture interval is therefore shorter than the job ceiling. Network failures
can prevent the final observation, explicitly logged as a gap/deadline.

Public CLOB market WebSocket retained frames are archived exactly and normalized `book`
events retain the best 10 levels per side. `price_change` events are selected at
most once per market per 10 seconds; skipped counts are logged as planned_ws_sampling,
not transport loss or a reason to invalidate a book. Book and last_trade_price
frames are not sampled. Selection applies inside event arrays too. Mixed frames are retained whole when
another event must be kept; skipped price changes can remain incidentally in
those exact raw bytes, but are omitted from normalized book_events. Original
array indices are preserved and frame/event skip counts are reported separately.
`price_change` and `last_trade_price` are event logs only:
**no delta reconstruction or sequence validity is claimed**.
REST POST /books checkpoints every 15 seconds; while disconnected, checkpoints
run every 15 seconds. Reconnects have a 15-second backoff; WS gaps, connects,
reconnects, dropped/malformed frames, missed polls and endpoint errors are typed.
REST checkpoints do not prove uninterrupted coverage between frames. Boundary
gaps are explicitly `planned_job_boundary`; they do not pollute within-job
cadence checks. Gzip raw HTTP bodies are base64-encoded in CSV with source/hash;
raw WS frames retain their original JSON whitespace. Normalized books are capped
at 10 levels; retained raw response/frame bodies are untruncated for auditability.

Trades use Data API **/v2/trades?condition=**, not retired v1 or `market=`.
Optional `"trade_polling_enabled": false` disables all pilot Data API trade
requests in single-run and continuous modes; absent or true preserves polling.
Books, WS (including trade-price events), settings and all stop rules remain
unchanged. No fills or trade-poll rows/watermarks are created while disabled.
The manifest config records the flag; rotation configs must match it. A later
enabled run targets each market's last successful poll-window end, subject to the existing
backfill page cap, which does not guarantee recovery of a long deferred interval.
This flag does not affect the separate `pmliq collect` command.

Polling is every 30 seconds per condition. Four workers service production trade
polls, at most one poll per condition at a time; a shared limiter permits at most
five calls/second per host. Workers have separate HTTP sessions; storage writes
are synchronized. Books, heartbeats and WS draining stay on the main loop.
Overruns are logged, not silently described as complete coverage. Trade polls
page by cursor, up to six pages of 20 on the first attempt per condition/job
and five pages of 20 thereafter, until descending exchange timestamps
reach poll_window_start or results run out. A page cap or stalled pagination
sets possibly_truncated and emits a typed gap. Missing/nonmonotone timestamps
prevent declaring the time boundary reached. Two authorized diagnostic GETs on
21 November established that offset=0 returns 400 and the otherwise identical
limit=500 request without offset returns 200 with pagination.next_cursor. Cursor
continuations are fixture-tested, not live-tested; completeness remains UNKNOWN.
HTTP errors include their status and a bounded, ID-redacted body snippet in gaps;
non-retryable 4xx errors are not retried. Bounds are local poll observation bounds, not
an assertion that the server filtered exchange-time windows. Dedupe uses
trade_key across jobs and within each response. No fee is imputed as zero.

Gamma metadata and CLOB fee/reward config are checked at start and end (thus
at least per job, no job spans an hour). Any observed fee/reward/config change
excludes that market from that observation onward; previous rows are not deleted.
Rule/contract fields include Gamma description, outcome/token IDs and CLOB
exchange/version/address when present. More than 20% changed conditions triggers
a global stop by default. The optional JSON pilot config key
`"global_change_stop_enabled": false` disables only this global threshold stop,
including checks against persisted changes at job start and new observations in
legacy and continuous mode. Omitted or `true` preserves the existing stop. The
value must be a JSON boolean. Per-market fee/reward exclusions still begin with
the first new-terms observation; fee regimes, `excluded_from` and excluded flags
are unchanged. A `gaps` control marker with `gap_type=stop_suppressed` records
each above-threshold check, its reason and changed/roster condition counts;
`invalidates_sources=[]` because suppression itself is not an outage. The run
manifest echoes the explicit config flag. No other stop is disabled, and an
existing `STOP.json` still prevents restart: an operator must separately handle
that durable marker after reviewing its cause. Continuous rotation requires the
same explicit flag in both source and destination configs (only `pilot_id` may
differ); e.g. set it in both postchange config files before requesting rotation.
This opt-out does not restore excluded markets or imply unaffected coverage.
When it is false and no roster conditions remain outside the union of fee/reward
exclusions and contract changes, collection still stops with the distinct reason
`no_eligible_markets`. This guard applies at startup and after complete settings
passes in both modes; it prevents an empty capture or zero-token WS connection.
At a continuous boundary, the prepared stopped successor has null capture bounds.
Unexposed rule/contract changes cannot be detected. There is no
account-authenticated path, Subgraph, S1 book walk, spread comparison or diagnostic
analysis in pilot mode. These belong to QR under its separate scope.

OTH-004 taker rebate program coverage stays null + taker_rebate_program_unknown
true: an offline inspection of all six saved pilot fee/market CSV files found
no explicit rebate-program coverage field. Those older normalized logs did not
archive full Gamma/CLOB responses, so public availability itself remains UNKNOWN.
Do not substitute feesEnabled, category or advertised maker rebate parameters
for account/market-specific taker rebate eligibility. Raw metadata is preserved
for later review if fields become available.
Changing this null tag requires a validated public source explicitly listing
covered markets; an advertised rebate rate, maker rebate or positive fee alone
does not establish taker-program coverage.

## Stops, budget and scheduling

Every global stop writes durable `data/STOP.json` plus a run/gap entry. Later jobs
honor it before constructing any client or opening WS. Stops include repeated
429/terms notices after backoff, forbidden/auth endpoints, conservative raw-byte
accounting exceeding 2 GB, and, by default, rule/contract changes affecting >20%
of roster (the narrowly scoped opt-out is documented above).
Cap accounting sums every existing file under the data root, including job 1 and
annotations: max(apparent bytes, allocated filesystem blocks). New gzip chunks
are charged compressed bytes rounded to 4 KiB, not uncompressed CSV. Buffered
tables flush every 120 seconds or 8 MiB estimated input; controls are immediate
and all remaining buffers flush on exit. A forced kill can lose a buffered tail.
book_events references raw_ws by hash/index rather than duplicating payloads;
repeated raw_http bodies in one job reference the first body with the same hash.
Small control logs are still written after the cap to preserve the stop reason.

Before collection, readable GitHub Actions billing endpoints are used with
GITHUB_TOKEN; otherwise run-log reservations count **35 minutes per started job**
(deduplicating started/final records), including crashed jobs. The pre-setup gate
also reads this workflow's current-month Actions job history, including all
rerun attempts: each job's actual start/end interval is rounded up to minutes,
and each run costs at least one minute, including no-op/canceled ticks. Queuing
time is not billed as execution. Unfinished jobs and unobservable earlier
attempts of the current run reserve 35 minutes. The collector
uses the greater of billing/run-log usage and gate history, then additionally
reserves one minute per remaining 15-minute tick through the window end. It stops
if that total plus the next 35-minute job exceeds 1,800. Gate history has a
matching check. Unknown/malformed API history fails closed without setup or
collection, with the reason logged. Billing-unreadable fallback cannot observe
other workflows/repositories; its source explicitly records UNKNOWN. No billing
mutation or paid resources.

The workflow now uses `*/15 * * * *` (UTC), replacing the four hourly rotations.
After a shallow code-only checkout, `python pmliq/pilot_gate.py` runs using only
the runner's standard library, before Python setup, dependency install, data
restore or acquisition. It checks the approved window, then uses GITHUB_TOKEN
(actions:read) to page this workflow's Actions runs and job steps. Four bounded
workers fetch job histories; HTTP requests have three-second timeouts and the
gate's API work has a 40-second deadline. Incomplete/repeating pages fail closed. It
excludes its own run and permits capture only when no other run is in progress
and no **actual collection** started in the preceding 70 minutes. Skipped gate
ticks do not reset that clock: the gate checks whether the capture step ran,
including the old unnamed pilot step. The existing liquidity-data concurrency
group and cancel-in-progress=false remain. Manual starts obey the same gate.
Expected cadence is one approximately 30-minute capture per 75 minutes, with
start minutes rotating by +15 each hour. A dropped tick leaves another scheduled
opportunity 15 minutes later; GitHub's best-effort scheduling cannot guarantee
that opportunity fires or starts on time. Actual starts are logged, not inferred.

At 2026-11-21 13:33 UTC, a conservative projection to 23 November 12:00 UTC is
186 remaining ticks: up to 38 jobs x 35 minutes + 148 no-op ticks x 1 minute =
1,478 minutes. Adding 70 minutes reserved for the two known pilot jobs gives
1,548, below the 1,800 guard and 2,000 allowance. This is a pilot projection,
not measured account billing: account-wide usage already incurred must be at
most 522 minutes for 1,478 additional minutes to fit 2,000. Unrelated usage and
no-op steps exceeding one minute reduce headroom; history is rechecked each tick.
Disable/remove the schedule at the pilot end: window gating prevents collection
but an enabled 15-minute cron still bills no-op runners after the window.

Workflow timeout remains 35 minutes. Run records have actual start/end UTC,
row counts, covered/uncovered tokens, errors, config/lock/code/roster hashes and
an immutable JSON manifest under data/run_manifests. An always-run persistence
step commits only data to the private data repository's data branch, including STOP/logs after a failure.
Run rows and immutable manifests also record Actions event, run ID, attempt,
matched schedule and manual status with individual unknown flags. Outside Actions
all are null/unknown; legacy rows must not be classified from their timing.
The additive trigger-attestation command in LOG_FORMAT.md backfills only the two
owner-confirmed manual runs, without modifying manifests or job-1 annotations.

Repair size planning (21 November): all 182,547 previously committed files total
117,250,693 apparent / 769,347,584 conservatively allocated bytes. Job 1 remains
unchanged; an additive run_annotations record marks fills_failed. Offline replay
with price-change retention, ten-level books and buffered/reference storage uses
12,873,728 allocated bytes in 16 gzip parts (the original retained frames only).
A conservative proxy serializing 20 legacy normalized fills per response costs
3,897 gzip bytes, or 7,014,600 bytes for 1,800 one-page polls. This is a proxy,
not an assertion about future live trade volume or pages. Combined replay/proxy
is about 19.9 MB before timing/churn variation. Capture ends early at a 16 MB
allocated-output target (planned_storage_budget), reserving about 4 MB for end
metadata and tails. A 20 MB/job allowance × 46 jobs + existing data is about
1.69 GB, leaving about 310 MB below 2 GB. The global cap remains authoritative;
future activity/page counts can change size and shorten capture. These retention
and cadence deviations apply only to new jobs and are saved in run config hashes.

Post-job-2 amendment: REST snapshots are now 15 seconds in both checkpoint and
fallback modes; trades are 30 seconds. Normalized depth keeps every level within
inclusive +/-0.10 of a valid full-book mid; undefined-band books retain up to 20
levels per side with band_eligibility_unknown=true. WS resync is token-local,
and WS loss cannot invalidate independently observed REST snapshots. Missing
tokens remain retried, without forcing healthy tokens' snapshots into fallback.
Gap source-family scope and the operational WS flag are defined in LOG_FORMAT.md.

The preceding 16 MB capture target / 20 MB planning figure is historical.
New jobs have a 25 MB capture target within a 28 MB total allocated-byte
allowance, reserving 3 MB for end metadata and buffered tails. The job-local
limit preserves terminal evidence without a global STOP; the measured-data
2 GB guard is unchanged. These remain ceilings, not promises of 30-minute
coverage. The command's 30-minute ceiling includes metadata. Job 2 added
16,424,960 allocated bytes for 22m46s of capture and hit the old storage target.
At 28 MB x 37 future jobs plus 785,784,832 committed bytes (including trigger
annotations), projected total is 1,821,784,832 bytes, leaving 178,215,168 bytes.
Future activity can shorten capture. No workflow cron or gate changes accompany
this amendment.

## Offline verification

```sh
.venv/bin/ruff check pmliq tests
.venv/bin/python -m pytest -q tests/test_pipeline.py tests/test_roster.py tests/test_pilot.py
.venv/bin/python -m pytest -q tests/unit
```

Research files, scripts and tests/unit are preserved from origin/main. The
research suite uses pytest's subtests plugin, pinned in requirements.txt.
