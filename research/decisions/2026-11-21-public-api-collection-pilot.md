# Public read-only API collection pilot — 2026-11-21

**Disposition:** Approved by the user (Diego) on 2026-11-21 for this pilot only.
**Question put to the user:** May the project run a small, free collection pilot on Polymarket's public read-only APIs, recorded as a new decision in `research/decisions/`?
**Answer recorded:** "yes" (2026-11-21 11:14 UTC).
**Collector:** `pmliq` package in this repository (`python -m pmliq collect`), run by `.github/workflows/collect.yml`.

## What this decision authorizes

A bounded, unauthenticated collection of public market data from these documented endpoints:

| Source | Endpoint | Fields used |
|---|---|---|
| Gamma API | `GET /markets`, `GET /events` | market and event identifiers, category/tags, lifecycle and resolution fields, fee and reward parameters |
| CLOB API | `GET /markets/{condition_id}`, `GET /fee-rate`, `POST /books` | fee settings, order-book checkpoints with `hash` and `timestamp` |
| CLOB market WebSocket | public market channel (`book`, `price_change`, `last_trade_price`), no auth | live book events |
| Data API | `GET /v2/trades?condition=...` | public trades |

The collection follows Quant Research's pilot collection spec (drafted 2026-11-21), with the changes listed under "Changes from the spec".

Limits:

- **Window:** 2026-11-21 12:00 UTC to 2026-11-23 12:00 UTC (48 hours). This keeps one rule regime: after the 20 November maker-tier cutover and before the staged ExchangeV3 rollout (23 November 13:30 UTC). Jobs outside the window exit without collecting. The start boundary is SUPPORTED, not VERIFIED (the cutover is not in `policy_ledger.csv`). The end boundary (EX-002) is a published plan whose execution is UNKNOWN. The collector reads both from a cited config file. See the [pilot red flags audit](../audits/2026-11-21-pilot-red-flags.md).
- **Schedule:** one GitHub Actions job per hour that collects for 30 minutes. Within a job: WebSocket book events, a `POST /books` checkpoint every 60 seconds (every 15 seconds if the WebSocket fails), trades every 30 seconds per market, and fees and Gamma metadata once per job.
- **Strata are sampling frames, not treatments.** Gate 0 is open, so no treatment or comparison is constructed. Pilot outputs are coverage and feasibility counts only, with no spread, markout or cost compared across strata.
- **Sample:** at most 60 markets frozen from one Gamma snapshot before collection, by rule, without looking at fills, spreads or fee outcomes. Up to 30 no-fee markets with 24-hour volume of at least 5,000 USDC, and up to 30 fee-enabled markets with the same floor, taken by top-volume rank within each category. One YES token per market. The rule, the list and its SHA-256 hash are stored in a manifest. No-fee status and category nearly coincide; that confound is on file.
- **Exclusions:** a market whose fee or reward settings change during the window is excluded from that point on.
- **Stop rules:** collection stops on a rate-limit or terms notice, any endpoint requiring auth, raw size above 2 GB, or a rule or contract change affecting more than 20% of the markets.
- **Cost:** zero. GitHub Actions free minutes only (about 48 jobs of up to 40 minutes, under the 2,000 monthly private-repository minutes). No accounts, subscriptions, credentials, wallets, cloud services or spending.
- **Rate:** within documented public rate limits, with backoff on 429 responses, which are logged.
- **No orders, no authenticated endpoints, no own-account data.**

## Changes from the spec

- **Duty cycle instead of continuous capture.** Free Actions minutes cannot cover 48 hours of continuous collection (2,880 minutes). Each hour therefore has about 30 minutes of coverage. The job boundaries are recorded as gaps, and fills outside covered periods have no pre-trade book.
- **Trades endpoint.** Data API v1 `/trades?market=` is retired (HTTP 410). The collector uses `/v2/trades?condition=`.
- **Orderbook subgraph left out.** It is a third-party indexer that this decision does not name, and its manifest indexes only the V1 exchanges.

## What it does not authorize

- Any collection after the end date, any expansion of the roster, or any other source.
- Authenticated (L2) access, including own-fill collection.
- Any change to Gate 0, treatments, comparisons, outcomes or identification. The pilot is a data-feasibility check. Gate 0 remains OPEN.
- Publication or redistribution of collected data.

## Storage and the raw-data rule

`AGENTS.md` keeps raw data out of Git. The pilot writes collected files, gzipped and with the top 20 book levels per side, to the separate `data` branch only, never to `main`, under the 2 GB cap. The user approved the small, free, public read-only pilot but did not rule on keeping raw data in Git. This conflict is **open for the user** (see Open items). The four pre-decision runs collected on 2026-11-21 before this record existed are already on that branch and are labeled as such in the run logs.

## Open items

- **SRC-015 (Terms of Use) stays open.** Polymarket's Terms restrict automated access and access to Data by Capital Market Clients without written agreement, and the project has no written permission on record. The user's "yes" approves this small, free pilot. It is not a ruling on the Terms, and whether the project is a Capital Market Client affiliate is still a fact only the user can supply.
- **Raw data in Git stays open.** Storing raw pilot data on the `data` branch conflicts with the `AGENTS.md` rule that raw data is never tracked in Git. The user has not accepted this deviation, so it needs his ruling before the data is kept past the pilot or used in any analysis.
- Each job writes a run manifest (git commit, configuration hash, dependency hash, roster hash, row counts, coverage), as `AGENTS.md` requires.
- Coverage, gap rate, and bytes per job are **UNKNOWN** until measured. The run logs record them.

## Amendment — 2026-11-21, before the first collection job

Made at Quant Research's request after its format audit, within the same approval (public read-only, free, no accounts):

- **Both outcome tokens.** Books and fees are collected for both the YES and NO token of each rostered market, replacing "one YES token per market". Trades are reported per condition, so a NO fill otherwise has no book. The roster itself (which markets) is unchanged. Book bytes roughly double and stay under the 2 GB cap.
- **Re-frozen roster.** The first freeze truncated the Gamma frame at one page of 100 markets and left every category unknown. It was re-frozen once from a paginated snapshot before any collection began. The first freeze is kept on the `data` branch as superseded, and the new manifest names it.
- **Trade pagination.** Trade polls page back to the start of the poll window. Polls that hit the page cap are flagged as possibly truncated.

## Amendment — 2026-11-21, global stop rule

The spec's rule "stop if rule or contract changes affect more than 20% of markets" was implemented at first for contract-setting changes only. From the first job that runs the code merged with this amendment onward, the count also includes markets whose fee or reward settings changed. Each market is counted once, against the full frozen roster of 60 markets. Jobs before that point used the narrower rule; each job's run manifest records the code commit that applied. The exact effective time is the `started_at` of the first run manifest whose `git_commit` contains this change.

## Amendment — 2026-11-21 ~13:00 UTC, storage and trade repair after job 1

Job 1 (run `136fc794fc97417aa073de0069248aa2`, 12:08–12:38 UTC) collected books but **no fills**: every trade poll failed with HTTP 400 because `/v2/trades` takes cursor pagination, not `offset`. An annotation on the `data` branch marks the job as fills-failed. It also wrote about 0.77 GB on disk, which counts against the 2 GB cap. No data was rewritten or removed.

To keep the remaining jobs (to 23 Nov 12:00) under the cap, jobs from the merge of this amendment onward run with the following changes from the spec:

- Book depth: 20 → 10 levels per side.
- REST checkpoints: 60 s → 120 s. The 15 s fallback after a genuine WebSocket loss is unchanged.
- Trade polls: 30 s → 60 s, cursor-paginated, up to 5 pages.
- WebSocket `price_change` retention: at most one frame per market per 10 s, with skipped counts logged. Retained events are therefore not a continuous book stream.
- Capture size target: about 20 MB on disk per job. The global cap counts all committed bytes and stays authoritative, so a busy job may capture for less than 30 minutes.

## Amendment — 2026-11-21, after measured job 2

Authorized by the user's implementation instruction. Effective from the first
run manifest whose started_at is after this amendment's merge, using the merged
code/config recorded by git_commit and config_hash. Existing jobs, data,
manifests and roster are unchanged. This is a feasibility/resource amendment,
not a change to Gate 0, treatment definitions, outcomes or identification.

Changes from the preceding storage/trade amendment:

- REST checkpoints: **120 s -> 15 s**; fallback stays 15 s.
- Normalized depth: **10 levels per side -> every level within inclusive
  +/-$0.10 of the full two-sided mid**. Where mid is unavailable (including a
  crossed book), retain at most 20 levels per side and flag
  band_eligibility_unknown. Raw archival responses remain untruncated.
- Trade polls: **60 s -> 30 s**, with the existing cursor pagination/page cap.
- Capture allocation: the previous approximately 20 MB/job planning allowance
  (implemented as a 16 MB capture target plus end/tail reserve) becomes
  **28 MB/job total**, with a **25 MB capture target and 3 MB end/tail reserve**.
  Job-local size exhaustion is recorded and does not stop later jobs globally;
  the existing measured-data 2 GB cap remains authoritative. Busy jobs can
  still end early; the command's 30-minute ceiling includes metadata.
- WS loss remains logged but invalidates WS continuity only, not independently
  valid REST snapshots. Resynchronization is per token, so missing books cannot
  keep healthy tokens' REST snapshots in fallback. REST missing-book gaps stay
  token-scoped and are not suppressed. No cron or gate changes.

Measured basis: job 2, run 5df2f39e7e264e50b33e1bddcf9d0b90, added
**16,424,960 allocated bytes for 22m46s of capture** before the old target ended
capture. All 10,672 REST snapshots already used the 15-second fallback cadence.
Offline depth recompression and conservative scaling to 30 minutes estimated
about 24.94 MB/job for the band plus 30-second trades. This is a projection, not
proof of future volume or full-duration coverage. With 785,784,832 bytes already
committed, including trigger annotations, **28 MB x 37 further jobs gives
1,821,784,832 bytes (~1.82 GB)** and **178,215,168 bytes margin** below 2 GB.

Archived missing-book investigation: both absent tokens belong to the frozen
Brisbane Roar FC vs. Sydney FC draw market, condition
0x40bd1def67a1650a4615cecbe8b009d1bb131e5fbd4576a360b6955835fd602e.
The frozen Gamma token IDs exactly match job 1's archived CLOB token IDs.
That CLOB response at 12:08:44 UTC says active=true, closed=false,
enable_order_book=true and accepting_orders=true; Gamma still says open at
12:38. The event had ended and UMA resolution was proposed, but neither fact
establishes final market resolution. Job 2 lacks that condition in both Gamma
refresh responses, emits metadata_missing, and misses each token in all 92 REST
sweeps. There is no job-2 CLOB metadata response for this condition because the
collector skips CLOB metadata when Gamma omits it. Therefore wrong frozen IDs
are contradicted by the archived evidence; later closure/removal is possible
but **unverified**, and permanent unbookability is **unknown**. No live call was
made and no permanent exclusion is inferred. The general per-token resync fix
retains retries and real gaps while removing the whole-run fallback dependency.

## Deviation amendment — observed roster status and first-poll reachback

Authorized by the owner's roster-status implementation instruction and approved
scope addition for first-poll backfill/annotations. Effective from the same first
run manifest whose `started_at` is after merge, with this merged `git_commit`.
This is acquisition/coverage instrumentation, not a change to the research
estimand, treatment, frozen roster or identification. Historical artifacts remain
immutable; no collection/workflow dispatch is authorized by this amendment.

- Add source-scoped absence/reappearance `roster_status` rows after successful
  requested Gamma/books responses only. Preserve last observed Gamma fields,
  observation times, raw SHA references, null/unknown indicators and earliest
  historical absence evidence. Reason enum/basis describes last observed Gamma,
  never a proven lifecycle transition or cause. Both already-missing markets
  (Brisbane draw and Beijing 7°C) are seeded from the archived observations.
- Carry the small operational state in an additional immutable
  `roster_status_state` row per job, recovering later observations if a checkpoint
  was not persisted. Do not rewrite previous logs/state checkpoints. Existing
  gaps, retries, exclusions and global stop rules remain unchanged.
- First trade polls target each condition's prior capture end, derived from
  manifests plus actual trade-poll participation. Unknown history is explicitly
  flagged and retains the previous start-now fallback. Cursor traversal can add
  requests within the existing budget; cap-before-target remains truncated.
  First attempts may fetch six pages of 20; later attempts retain five pages
  of 20. No cadence or storage-limit changes: 30-second trades, 25 MB capture
  target, 28 MB job allowance, measured 2 GB global cap.
- Add an offline, idempotent annotation CLI for potentially incomplete historical
  first polls. The seven condition/jobs are listed in `docs/PILOT.md`; annotations
  require matching raw `has_more=true` evidence, preserve poll/raw references,
  and never edit old `possibly_truncated` values or manifests. Writing these
  annotations to data is a separate authorized operator action after merge.
  The generalized all-jobs dry run also identifies one matching job-2 case,
  documented alongside the original seven; it is not silently excluded.

Measured rationale: jobs 3–8 had 343/343 zero-length first-poll windows despite
approximately 70.7-minute start spacing. Seven first pages ended newer than the
previous capture end while advertising additional pages. Actual missing trade
counts are unknown. Two roster markets vanished after their last returned Gamma
objects were active/open/accepting orders with resolution proposed; omission
alone does not establish closure. These changes make both limitations explicit.

Owner-approved scope addition, same first-post-merge effective boundary: the
first attempt per condition/job has a separate `trade_backfill_page_cap=6`
(120 trades maximum), exceeding the normal `trade_page_cap=5` at 20 records/page.
Cap-before-boundary remains truncated, with the actual cap recorded per poll.
The [venue rate-limits page](https://docs.polymarket.com/quickstart/introduction/rate-limits)
documents `/v2/trades` at 300 requests/10 s, all-v2 at 800/10 s. Four workers
share existing 0.2 s/host dispatch pacing, including retries: about 50/10 s,
conservatively 51/10 s (17% of the endpoint limit), below the 50% design ceiling.
Nominal normal traffic is 60/30 = 2 requests/s for one-page polls; the limiter
still caps traffic when pages/retries increase. Existing 429 backoff/stop rules
and deadlines remain authoritative.

In archived ~42-minute inter-job gaps, the busiest observed condition had
21 fills, requiring at least two data pages; an overlap/boundary page can also
be needed. These counts are censored lower bounds, not a completeness claim.
Six pages provide margin without unbounded startup storage: using measured
job-8 maxima of 8 KiB/raw page and 8 KiB/20-fill part, 60 conditions each fetching
five additional pages adds 4,915,200 bytes. On top of the largest measured
job-3–8 allocation (22,044,672 bytes), 26,959,872 bytes fits under 28 MB with
1,040,128 bytes for status/checkpoint overhead. Future growth can still trigger
the existing capture/job/global caps; this is an estimate, not promised coverage.
Full calculations and the original seven/eighth annotation cases are in PILOT.md.

Review corrections preserve this instrumentation's meaning: replay complete
surviving transitions (not merely dedup signatures), replay one books response
atomically when missing tokens swap, and distinguish attempt-start cadence from
a retained backfill target after a failed first poll. No historical data changes.

### Clock-diagnostics deviation amendment — first job after its merge

Diego authorized diagnostic-only local clock measurements. At job start and
end, query `time.google.com` and `pool.ntp.org` once each over SNTP (UDP/123),
concurrently with a two-second phase bound including DNS. Persist queried
server, local query/send/receipt times, server timestamps, four-timestamp
offset and round-trip delay, stratum and errors/unknown flags. Invalid,
unsynchronized and timeout responses never substitute zero or fail collection.
Use only stdlib sockets; no dependency, system clock or OS time-service changes.

Summarize Date headers from already-issued Gamma, CLOB `/books` and Data API
`/v2/trades` responses, including error/retry responses: per-family counts and
min/median/max server Date minus local request/response midpoint, in seconds.
Missing/invalid headers and detected local clock steps are counted separately;
empty summaries remain null/unknown. Date has one-second resolution and may
come from a cache/CDN; this is not a precise independent venue-clock estimate.
SNTP is unauthenticated and assumes approximately symmetric paths. Diagnostics
do not correct timestamps or establish continuous clock stability.

Persist four NTP samples and three small HTTP summaries in the final manifest
and final runs JSON field, with start-only evidence in the initial runs row.
Waiting adds at most approximately four seconds/job and a few KiB of metadata;
existing cadence, acquisition deadlines, storage ceilings and stop rules stay
authoritative. No extra venue requests, workflow changes or historical rewrites.

The all-jobs backfill audit now includes a ninth case from pre-#11 job 9.
With owner authorization all nine additive annotation files were committed to
`data` as `9435f91b72e15550dcb264a06af6dbd338b7144d`. PILOT.md lists all nine;
annotation rerun found 0 new / 9 existing. Existing raw/normalized data unchanged.
