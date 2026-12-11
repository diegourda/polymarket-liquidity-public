# Research log contract (v1)

## Opt-in continuous logical runs

`python -m pmliq pilot --continuous` keeps one HTTP transport, one state owner,
and (unless recovery or token membership requires replacement) one WS connection.
Without this flag the one-shot code path is unchanged. This mode does not start
collection automatically, extend the approved window,
or change any data-table fields, endpoints, sampling intervals or stop thresholds.

The first run performs the existing cold-start admission/settings pass and
opening `planned_job_boundary` observation. While acquisition continues, a
single settings worker fetches an END pass for the incumbent and then a START
pass for its successor. The collector replays each recorded result through the
existing settings logic: observations for excluded markets are retained, and
the market-change threshold is checked after the complete observable pass (or
before propagating a settings deadline). Settings/lifecycle rows belong to their
respective logical run; HTTP/raw transport evidence belongs to its receipt run.
Lifecycle initial/change tracking is per logical run. Fill `trade_key` dedupe,
WS sampling and incident state persist across healthy boundaries.

The initial lead is `max(60 seconds, 3 * cold-start pass duration + 30 seconds)`;
thereafter it is `max(60 seconds, last measured pair + max(30 seconds, half that pair))`. If the lead is
longer than the requested span, preparation starts immediately. B is sampled
on the collector after applying the successor START pass, once incumbent trade
polls have completed. New trade submissions briefly wait for those polls;
WS/book acquisition continues. At B, old capture end equals new capture start;
new polls use each market's last successful poll-window end as
`previous_market_poll_end`, falling back to B as `previous_capture_end` only
without a successful market poll. `--minutes` is a
per-logical-run capture target, not a session duration. A missed target keeps
acquisition admitted until B for up to five additional minutes, never beyond
the 30-minute capture ceiling, approved `end_utc`, storage caps or STOP. The
manifest records actual span overrun seconds/reason. If the grace limit is
exhausted, normalized capture pauses while the pending settings pass completes;
the hard cutoff is installed when capture starts and enforced by receipt time,
including worker writes while the collector is delayed. The deadline is derived
from the capture-start UTC/monotonic pair (bounded by approved end), not the later
collector wakeup time. Pre-cutoff queued receipts remain eligible; receipts at
the cutoff or later do not. Observed processing/end samples are recorded separately
when a scheduled cutoff is used, without rewriting original receipt timestamps;
no new book/trade polls are scheduled. Raw WS/HTTP and transport evidence continue
to be archived under the incumbent until B, subject to the same caps. The next
run resumes admission with explicit `planned_job_boundary` gap bounds, resync
required, and trade backfill from each market's last successful admitted poll.
On rotation, retain the earlier successful per-market bound from the incumbent
and destination so older destination history is not skipped. Failed, truncated
or unadmitted polls do not advance this bound. Only without either successful
bound use restored destination capture history, or the incumbent capture end;
the `previous_capture_end` reason identifies this fallback, not trade coverage. Late
normalized receipts inside the gap remain excluded/countable even after B;
unadmitted fills do not poison the in-process dedupe set. This fallback does not
end the session merely because a logical target was missed. Approved-window
expiry, STOP, caps and existing errors still end the session. At 80% of the
configured capture-byte target, preparation starts early;
queued/pending size estimates request off-path compressed flushes at that watermark.
Further flushes require at least 5% of the target in new queued/pending evidence,
avoiding repeated tiny parts while preparation runs. Admission uses persisted
allocated bytes, never the uncompressed estimates. Byte pressure can promote a
terminal END wait to a successor START while approved time remains;
reaching that target without a ready boundary ends storage-limited. Per-run total
caps (including the existing 64 KiB control reserve), the global cap and window
remain authoritative.

Captured rows route by original monotonic receipt where available, otherwise
receipt UTC, otherwise their existing processing UTC (receipt remains explicitly
unknown). Equality at B belongs to the successor. A poll is not split or assigned
an invented receipt. In-flight books may straddle B; each response retains its
own timing. Retirement waits for those pre-boundary workers and drains queued WS
events before sealing the old run. A late old receipt after sealing is an error,
not permission to rewrite its immutable manifest. Every part retains its own
logical `run_id`. There is no planned outage row between healthy logical runs.
If exclusions change the subscription set, existing WS incident/reconnect/gap
records describe a real close/reopen and required resynchronization instead.

Files, flushes and immutable manifests use one background writer. The ordinary
evidence queue is bounded to 8 MiB; state saves coalesce to the latest snapshot.
Control rows retain their existing cap exemption. Writer failures propagate to
the collector; optional evidence cannot suppress mandatory STOP persistence.
Run counters, token coverage, discarded rows and allocated-part cap accounting
are separate per logical run. Manifests themselves are charged to global storage
during the session; prior raw parts/manifests are never changed.

Only immutable JSON manifests gain these fields (not columns in `runs`):

| Field | Meaning |
|---|---|
| continuous_session_id | UUID shared by the process's logical runs. |
| previous_run_id | Predecessor UUID, null for the cold start (`boundary_mode` disambiguates no predecessor). |
| boundary_mode | `cold_start` or `continuous`; not a claim of sequence completeness. |
| capture_duration_seconds | Monotonic admitted capture span, using the scheduled cutoff when applicable; null if capture never began. |
| capture_started_mono_ns, capture_finished_mono_ns | Local monotonic capture bounds; identical across a healthy handoff. A scheduled finish is identified by capture_finished_basis below, rather than misrepresented as a measured wakeup sample. Null if capture never began. |
| capture_finished_basis, capture_end_observed_at, capture_end_observed_mono_ns | Present when finish uses a scheduled hard admission cutoff: basis `scheduled_admission_deadline`, with separate observed UTC/monotonic processing samples. This includes delayed grace handling or shutdown after an earlier approved-end cutoff; it does not claim capture remained admitted until processing resumed. Otherwise finish bounds are the original boundary samples. |
| capture_monotonic_unknown, capture_clock_id | Group unknown flag for the capture bounds and their process clock domain. |
| post_capture_rows_not_emitted | Per-run counts of quotes/book_events/fills/trade_polls received after its admission cutoff and not admitted to normalized capture, including a grace-exhaustion pause. Raw WS/HTTP and transport/incident evidence remain preserved; healthy handoffs exclude no admitted rows. |
| capture_span_overrun_seconds, capture_span_overrun_reason | On captured runs: positive seconds beyond the requested logical target and `boundary_preparation_not_ready`, or zero/null. Grace is at most five minutes and cannot extend capture beyond the 30-minute ceiling or approved window. |
| boundary_gap_before_seconds, boundary_gap_after_seconds, boundary_gap_reason | Present on a resumed successor/incumbent after grace exhaustion: measured admission gap and `boundary_preparation_exceeded_grace`. Reason alone can accompany an open gap if the session terminates before resume. The bounds are also recorded as planned boundary gaps; the raw connection may still have been receiving. |
| boundary_pair_duration_seconds | Measured END/START preparation duration when completed. |
| clock_diagnostics_scope | `continuous_session_cold_start_and_cumulative_http`: cold-start NTP reused, HTTP summary cumulative through retirement; final process run also retains end NTP. No interpolated clock measurements. |
| exit_at_boundary | Present/true when the control-file request ends the session. |
| rotated_from, rotated_to | Present on the successor/incumbent of an executed directory handoff; other side's absolute data_dir, pilot_id and run_id. |
| settings_evidence_data_dir | On a prepared rotation successor (including a stopped one), the source directory containing its pre-B START HTTP/raw evidence. Settings rows themselves belong to the successor. No raw parts are copied or rewritten. |

### Legacy manifest audit

The writer finalizes counts and coverage after draining buffered parts, before
writing either the final `runs` row or immutable JSON. There are no published
placeholder values. `row_counts` counts persisted rows for that `run_id`,
including its final `runs` row, not the session total. Coverage is the set of
tokens with persisted quotes attributed to that run's capture span; the without
set is the frozen token universe minus that set (including excluded tokens, as
in legacy). Discarded counts are per run, not per session. `raw_bytes` retains
legacy's **directory-cumulative allocated-byte counter**, not a per-run size or
session sum. It is sampled after buffered evidence is flushed, before the final
`runs` row and this manifest; unlike legacy, a terminal closing gap may already
be included. Manifest allocation is charged afterward to that directory's cap.
This timing difference is conservative and explicit, not a claim of exact final
on-disk directory size. Per-run cap usage is separate from `raw_bytes`.

All other legacy keys were audited against `pilot()`:

- `run_id`, `pilot_id`, roster/snapshot hashes, subscribed counts, logger version,
  coverage caveat, config/hash, dependency lock fields and trigger provenance
  retain their meanings. Requested minutes are included in config/hash.
- `created_at_utc` and `git_commit`/unknown are process provenance reused for
  logical runs, refreshed off-path when preparing a new directory. No Git call
  occurs at B; they are not claimed as new per-boundary measurements.
- `started_at` is logical preparation start, `finished_at` logical retirement;
  `actual_duration_seconds` is their elapsed UTC difference, including settings
  and finalization scheduling, not process lifetime or capture duration.
  Capture bounds describe admitted capture, rather than separate sockets;
  healthy bounds are contiguous and grace-exhaustion bounds carry an explicit gap.
- `errors`, exclusions and status/reason/error type are run-specific snapshots;
  an exclusion list, like legacy, is cumulative pilot state as of retirement,
  not merely the changes first observed within that run.
- Budget reservation is unchanged per logical admission. Used/source are the
  cold-start usage plus session reservations, not fresh billing measurements at
  each boundary. Rotation conservatively takes the maximum of that reservation
  estimate and destination cold-start usage before reserving the successor.
- `clock_diagnostics` retains uncorrected observations; its session-cumulative
  HTTP/cold-start NTP scope differs from one-shot endpoint sampling as described
  by `clock_diagnostics_scope`. Final shutdown also samples end NTP.

The legacy key set is retained in normal completed manifests; continuous-only
keys are additive and excluded from the `runs` table's columns. Optional stop,
error and budget keys remain conditional just as they are in legacy.

### In-process directory rotation

Write `<current data-dir>/ROTATE_TO.json` as
`{"data_dir": "/absolute/new/data", "config": "/absolute/new/config.json"}`.
Relative paths resolve against the current data directory. The directory must
already contain its valid frozen roster/snapshot. Write the request atomically
and leave it unchanged until consumed. Preparation reads it after END, before
fetching START. A request appearing during a provisional old-directory START
fetch triggers destination preparation before B. When the ordered market IDs
and token-to-condition mapping match, the already-fetched public START pass is
replayed against fresh destination state, rather than repeating identical
requests. Otherwise a fresh destination START is fetched and the unused pass
remains raw-only. `rotation_reprepare` records this decision path. The bounded
overrun/gap policy above applies if preparation is late; the approved window is
never extended. `EXIT_AT_BOUNDARY` present then takes precedence.
The validated effective config must match exactly except for a different
`pilot_id`; paths must be disjoint, and a destination STOP marker refuses entry.
No date or planned split time is hardcoded or treated as a policy fact.

Config/roster validation, scanning, state/history restoration and provenance
run on the settings worker while the incumbent captures. A fresh Store loads
only destination persistent state, with its own scan/cap/accounting. START
replays on the collector against that fresh runner: a new directory establishes
its baseline from START, whereas existing destination baselines/exclusions keep
the cold-start stop semantics. A destination settings stop writes STOP there,
not in the incumbent directory; no acquisition is admitted there.

At healthy B, acquisition transfers to that prepared context without replacing
the HTTP transport/throttle or WS evidence session/connection. In-flight polls
and the current book batch finish before application; scheduling resumes at B.
WS acquisition continues while they finish. Receipt routing carries original
pilot/run IDs to the correct store. Session fill dedupe is retained in addition
to restored destination keys. Fresh persistent baselines, exclusions, fee and
roster histories are not copied from the incumbent.

Both manifests record the other side; a zero-length `data_dir_rotation` control
row in `gaps` has `invalidates_sources=[]` (it is not an outage). If admission
paused during grace exhaustion, separate planned boundary rows and manifest
gap fields record that real gap; the rotation row does not claim it was gap-free. The request is
consumed. Invalid requests are consumed with `rotation_refused`, also with no
source invalidation, and normal old-directory boundaries continue. A changed
active token set still invokes the documented real reconnect/gap fallback.
Post-B acquisition never charges or saves incumbent state: only queued pre-B
evidence, its final state/checkpoint and immutable manifest drain there. That
writer then closes off-path; after retirement the old directory is untouched.
The successor's cap and persistent state are independent.

Provenance and billing/history queries are performed at cold start only; each
successor reserves the unchanged configured Actions allowance against that
initial usage plus this session's reservations. This does not observe new,
unrelated Actions usage during the session. No Git, history rescan, billing or
NTP request runs on the boundary acquisition path. END/START requests share the
same existing 0.2-second per-host throttle with books/trades; contention can still
cause honestly reported scheduler overruns. Diagnostics do not correct clocks.

`<data-dir>/EXIT_AT_BOUNDARY` requests exit at the next completed preparation.
The incumbent ends normally. The already-prepared successor has settings and a
manifest but null capture bounds, `status=completed`, and `exit_at_boundary=true`;
it was not admitted to acquisition. The closing planned boundary row records
`exit_at_boundary; control_file_consumed`; the file is removed after persistence.
No STOP marker is created for this request. A boundary settings stop instead
ends the incumbent normally and records the successor as stopped with null
capture bounds and the existing STOP reason/marker. Process termination retains
the closing boundary observation; transport shutdown notices remain evidence.

## Forward-only post-pilot evidence (`pilot-0.5.0`)

Applies only to new runs. No prior parts, state observations, or immutable run
manifests are rewritten or backfilled. The acquisition endpoints, intervals,
sampling rules and stop thresholds are unchanged. New evidence is buffered by
the existing Store, charged to allocated per-job/global bytes and subject to
the same caps; it has no unbounded side queue or exempt evidence files. A cap,
crash or forced termination can prevent final evidence from being written.

All new tables have `run_id`, `pilot_id`, `collected_at` (processing UTC).
IDs are UUID strings; UTC fields are ISO-8601 strings. `received_mono_ns`,
`sent_mono_ns`, `finished_mono_ns` and `loss_onset_mono_ns` are integer
nanoseconds from an injected monotonic clock. `clock_id` identifies the process
clock domain: do not subtract values across domains. Receipt wall and monotonic
times are captured together, not corrected by NTP or HTTP offsets. Hardware
packet timestamps are not available. Unknown nullable observations use empty CSV
cells plus explicit unknown flags; valid zero counts/times are not unknown.

| Table | Additive evidence fields and meaning |
|---|---|
| raw_ws, book_events, WS quotes | `ws_session_id` spans attempts in one job; `ws_connection_id` identifies one attempt, including failures; `ws_connection_id_unknown`. `received_at, received_mono_ns, clock_id` retain original frame receipt, with `received_at_unknown, received_mono_ns_unknown`; child array events inherit frame clocks. Existing raw payloads/exchange timestamps are unchanged. |
| gaps | Unique `gap_id`. WS notices and sampling summaries add session/connection/receipt context. Notices add `event_id, incident_ids` (JSON array), `callback_received_at, callback_received_mono_ns` and unknown flags; processing `collected_at` does not replace callback time. Sampling counters are partitioned by connection, without changing sample selection. |
| ws_events | One row per queued control/notice event: `event_id, event_type, details` (JSON), session/connection/receipt context and `incident_ids`. Close events additionally have `close_initiator` (`local/unknown`), `close_intent` (`planned/unplanned/unknown`), nullable `shutdown_reason, close_code, close_reason` with unknown flags. These fields are not applicable on non-close rows. `ws_close_requested` precedes local library close; callback rows remain separate evidence. |
| ws_subscriptions | Session/connection/receipt context, `subscription_id, action` (`initial/subscribe/unsubscribe`), `requested_token_ids` JSON, `token_list_sha256`, exact `request_payload`, pre-send `sent_at, sent_mono_ns`, `send_status` (`sent/failed`), nullable `ack_received_at, ack_raw_event_id`, `ack_unknown=true`. Hash input is UTF-8 compact JSON of sorted unique token strings. Send success is not a venue acknowledgment. No supported explicit market-channel ACK has been established; arbitrary inbound messages remain raw frames, not inferred ACKs. Exclusion from polling is not an unsubscribe. |
| ws_incident_events | Append-only `incident_id, event_id, state, kind`, connection/receipt context; opening/update rows include `origin_connection_id`, nullable `replacement_connection_id`, `affected_token_ids` JSON, `loss_onset_at, loss_onset_mono_ns, loss_onset_unknown, onset_basis`. States: `opened/updated/recovered/capture_ended_unrecovered`. Repeated notices on one still-open originating connection join its incident; new-connection losses create distinct potentially overlapping incidents. Later state rows do not revise earlier rows. |
| ws_token_recovery | `incident_id, token_id`, connection/receipt context, `evidence_kind` (`rest_snapshot_observed/collector_resync_cleared/ws_frame_observed`), nullable `request_id, raw_sha256` with unknown flags; `recovery_unknown` remains true except on collector-clear evidence. Repeated observational evidence is bounded to first kind/token/connection per open incident. |
| http_requests | One row per dispatched attempt: `request_id, operation_id` (shared across retries), integer `attempt`, `method, endpoint`, UTC `sent_at, received_at, finished_at`, corresponding monotonic ns and `clock_id`; nullable `status_code, error_type, body_sha256`; `date_header_values` (JSON list of library-exposed, unmodified Date strings), `date_state` (`valid/invalid/missing/no_response`), explicit receipt/status/body/header unknown flags, and `incident_ids` for books requests. Never contains response bodies or credentials. Missing headers are `[]`; no-response headers are null. Error HTTP responses retain actual status/body hash, even if no transport exception occurred. |
| raw_http, REST quotes, fills | `request_id, received_at, received_mono_ns, clock_id` plus request/receipt unknown flags join the exact HTTP response. Body deduplication does not deduplicate request timing. REST rows do not claim a WS origin. Each fill inherits its own page's receipt rather than parser time; `timestamp, fill_ts` remain original exchange values, with no inferred precision. |
| quotes, trade_polls | Quotes carry `incident_ids` for applicable pending token incidents. `trade_polls.page_request_ids` is an ordered JSON array with `page_request_ids_unknown`; an unknown request is null in the array, not a fabricated ID. |
| market_lifecycle | `observation_id, condition_id, observed_at`, nullable `previous_observation_id, request_id, raw_sha256` plus unknown flags; `record_kind` (`initial/change`); nullable boolean `active, closed, accepting_orders`, string `uma_resolution_status, end_date`, each with unknown flag; `transition_fields` is JSON of changed fields and before/after values. First successful returned object per condition/run is initial; subsequent changed observations link it. Previous-run lifecycle values are not silently seeded from historical data. Absence and request failure emit no lifecycle transition. |

Queue-overflow onset means the first observed local queue rejection, not the
first missing exchange event. Its retained metadata/count uses constant space
outside the bounded frame queue. A transport close/error retains callback
detection time but remote loss onset remains null/unknown. Local malformed-frame
detection similarly cannot establish when an exchange stream became incomplete.
Planned sampling never opens an incident; a planned shutdown callback is not
automatically an unplanned drop/fallback. A coincident remote close still cannot
be causally ruled out from a local-close request alone.

`ws_error` payloads include `type`, nullable HTTP `status`, and `message`
(`str(error)[:200]`, possibly empty). The same JSON is retained in
`ws_events.details` and `gaps.reason`; no CSV columns or raw frame schemas change.
Historical payloads without `message` have unknown exception text.

Continuous token-set reconnects reset the 15-second retry timer at the fresh
attempt. An expired timer from the previous connection must not immediately
close a handshaking replacement. In websocket-client 1.8.0, such a local close
can cause a failed subscription (`WebSocketConnectionClosedException`) followed
by `AttributeError` when the handshake thread dereferences the cleared socket.
The retry interval is not extended indefinitely: a still-disconnected attempt
can be replaced after 15 seconds. This does not eliminate genuine transport loss.

"WS states invalid until checkpoint" does not discard subsequent evidence:
raw frames and selected `book_events` remain archived (`reconstruction_validated`
is always false); WS snapshot quotes carry `ws_resync_required=true` for pending
tokens. REST fallback snapshots remain independently usable subject to their own
quality flags. Only a valid REST snapshot on the same stable connected socket,
without newer loss during the request, clears each token's operational resync
flag. A reconnect or WS snapshot alone does not prove continuous reconstruction
or recover events missed during the outage.

Reconnect gaps/events and REST requests/quotes link all relevant still-open
incident IDs. Recovery is per token: a valid REST snapshot is distinct from WS
traffic and from clearing the collector's operational resync flag. Clear requires
the same still-connected socket and no newer callback/processed loss generation
during the request. Missing, malformed and failed tokens remain pending. An
incident becomes recovered only after all scoped tokens clear. Exclusion is not
recovery, and capture end leaves pending incidents unrecovered. None of these
records proves sequence continuity or lossless order-book reconstruction.

`market_lifecycle.closed_time` and `uma_resolution_time` are nullable normalized
UTC strings, populated only from literal Gamma `closedTime` and
`umaResolutionTime`, respectively, when timezone-qualified ISO strings parse.
Each has `*_raw` (original scalar encoded as JSON), `*_source_field`,
`*_parse_error`, and `*_unknown`. Missing/null stays null; invalid values retain
raw evidence with null normalized value and an error. Other source fields remain
in `markets.gamma` and raw HTTP, not guessed into aliases. In particular
`umaEndDate` is not treated as actual resolution time. A supplied source-labeled
timestamp is not independent on-chain verification. Scheduled `end_date`,
`closed_time`, actual resolution time and local observation time are distinct.
Existing `roster_status` continues to describe source presence, not lifecycle.

## Per-job clock diagnostics (`pilot-0.4.2`)

Effective from the first job after the clock-diagnostics amendment merges.
Immutable run manifests contain a `clock_diagnostics` object; `runs` stores
the same structure as a JSON string. Version 1 has `timestamps_corrected=false`,
`ntp`, `http_dates`, `http_date_resolution_seconds=1`, and
`http_offset_definition=server_date_minus_local_request_response_midpoint_seconds`.
The initial runs row contains start samples; final evidence adds end samples
and HTTP summaries, including on deadline/stop/failure paths.

Each `ntp` entry has `phase` (`start`/`end`), `server`, UTC ISO-8601
`query_started_at`, `query_finished_at`, `local_send_at`, `local_receive_at`,
`server_receive_at`, `server_transmit_at`, `offset_seconds`,
`round_trip_delay_seconds`, `stratum`, `offset_unknown`,
`round_trip_delay_unknown`, `stratum_unknown`, and nullable `error`.
`server_address` contains the resolved IP/port pair (or null with
`server_address_unknown=true`); `request_hex` and `response_hex` preserve the
retained NTP packet bytes, including rejected responses, when available.
Offset is `((server_receive-local_send)+(server_transmit-local_receive))/2`;
positive means server ahead. Delay subtracts server processing time from local
elapsed time. Missing/rejected values are null, never manufactured zeroes.
Observed invalid strata (e.g. kiss-of-death 0) are retained with an error while
offset/delay remain unknown. DNS/UDP waits are bounded to two seconds/phase.
Servers are `time.google.com` and `pool.ntp.org`; unauthenticated NTP and
asymmetric routing limit interpretation. See PILOT.md for validation checks.

`http_dates` has `gamma`, `clob_books`, `data_trades` summaries, each containing
`count`, `valid_count`, `missing_date_count`, `invalid_date_count`,
`local_clock_step_count`, `offset_unknown` and `offset_seconds` with nullable
`min`, `median`, `max`. An entirely empty/invalid group has null statistics and
`offset_unknown=true`. Counts include every matching HTTP response, including
HTTP error/retry responses, but not failures without a response. The Date
observation uses local request/response midpoint, before raw persistence and
parsing. A >0.1-second wall-versus-monotonic elapsed discrepancy rejects an
observation as a local clock step. One-second Date quantization, caching/CDNs
and transport asymmetry preclude interpreting this as precise venue clock skew.
No additional HTTP requests, timestamp corrections or historical rewrites occur.


## Additive pilot amendment: roster observations and first-poll backfill

Effective from the first post-merge job using this amendment's code. No existing
rows, manifests or annotations are rewritten.

`roster_status` is an append-only table of source-presence transitions. It uses
the existing gzip CSV store and byte limits. Common `run_id`, `pilot_id` and
`collected_at` apply; `collected_at` is the successful response observation time,
not the later position at which the market is processed in a metadata loop.

| Field | Meaning |
|---|---|
| condition_id, source | Frozen market ID; `gamma` or `books` |
| transition, present | `absence` or `reappearance`; boolean market presence at that source. A partial token reappearance can leave `present=false`. No initial healthy-presence row is emitted. |
| missing_token_ids | JSON string array of requested book tokens observed absent; empty for Gamma. Tokens not requested are not marked missing. Unknown token presence is not false. |
| first_unobserved_at, first_unobserved_at_unknown | Nullable first successful absence observation in the current uninterrupted episode, carried across jobs; null on complete reappearance. This bounds observed coverage, not a lifecycle event. |
| first_unobserved_raw_sha256, first_unobserved_raw_sha256_unknown | Nullable SHA of the earliest absence response, explicit unknown flag |
| raw_sha256, raw_sha256_unknown | Nullable SHA of this observation's raw HTTP response, explicit unknown flag |
| last_gamma_fields | JSON object preserving `closed`, `active`, `umaResolutionStatus`, `endDate`, `acceptingOrders`; missing/null values remain null |
| last_gamma_unknown_fields | JSON array naming null/unknown fields; null is never false or zero |
| last_gamma_observed_at, last_gamma_observed_at_unknown | Nullable observation time of the last returned Gamma object, not the absence time |
| last_gamma_raw_sha256, last_gamma_raw_sha256_unknown | Nullable SHA of that Gamma response, explicit unknown flag |
| reason, reason_basis | `gamma_reported_closed`, `gamma_reported_inactive`, `gamma_reported_not_accepting_orders`, `resolution_proposed`, or `unknown`; basis is always `last_observed_gamma` |

Reasons describe the **last observed Gamma fields**, not a proven cause of
omission. In particular `proposed` is not `resolved`, and a passed `endDate`
does not imply closure. Failed requests do not produce source-absence records.
Gamma observations cover only requested frozen conditions; books observations
cover only tokens in the successful batch. Existing gaps/retries/exclusions and
stop rules are unchanged.

For rosters above 100 conditions, Gamma refresh buffers offset pages until a
short page completes the sweep; page failures/stalls emit no absence transitions
or metadata-missing gaps. Returned conditions retain their page's observation
time/SHA; omissions use the final successful page, bounding sweep completion,
not a simultaneous snapshot. Recovery never treats a partial page as a complete
roster. The 60-market pilot's single request and HTTP parameters are unchanged.

`roster_status_state` is an append-only operational checkpoint, one row per job
when storage permits: common fields plus `state` (versioned JSON containing the
small per-market/source state and covered run IDs). It is not analytical input.
The next job loads the latest checkpoint and replays later immutable evidence.
If no checkpoint exists, bootstrap uses prior successful Gamma response bodies,
REST quotes and `metadata_missing`/`book_absent_from_batch` gaps. Normalized Gamma
observations or missing-metadata gaps establish successful processing before a
raw Gamma snapshot is replayed, including markets whose later normalization did
not complete. Response payload checksums are verified. Each observation is linked to
its preceding same-run/same-endpoint raw response for observation time and SHA;
the normalized observation/gap is proof that processing succeeded. Missing Gamma
payloads fall back to the preserved `markets.gamma` objects. Without a
raw reference, time falls back to the evidence row and SHA is explicitly unknown.
Already-missing markets emit their first new transition only after another
successful absence observation; earliest historical absence times are preserved.
Existing files are never retrofitted. Checkpoints use normal buffering/caps;
if discarded, immutable observations and transitions remain the recovery source.

`fills` and `trade_polls` add `poll_window_start_unknown` (boolean) and
`poll_window_start_reason` (`previous_market_poll_end`, `previous_capture_end`,
`previous_poll`, or `unknown_previous_capture_end`). Each condition's first poll
uses its contiguous per-market watermark W. One shared pure transition is used
live and in recovery: advance to `poll_window_end` only with no `error_type` or
`failed_page`, explicit `possibly_truncated=false`, `window_start_reached=true`,
and `poll_window_start <= W` when W is known. The first qualifying poll seeds
an unknown W. Disconnected successes leave W unchanged. Recovery streams runs
in manifest-start order, then immutable parts in their persisted write order;
within each market this matches live poll serialization. Cadence/attempt state
remains separate and unchanged. Only
parts whose filename run ID has a manifest for this pilot are opened, for both
polls and control seeds. Unmanifested partial gzip files are not read. Without a
successful market poll, use the latest prior manifest capture end, including
for never-polled roster markets, and record `previous_capture_end`. Historical
rows missing the truncation flag are not treated as proven successful polls.

`trade_watermarks` contains durable boundary/rotation control seeds: normal
pilot/run/collection fields plus `condition_id`, `watermark_end`, and
`watermark_reason` (the existing start-reason values). The incumbent writer is
flushed before transfer; seeds are flushed in the destination before new polls
are scheduled. Each run's seeds are replayed before its polls and
take precedence over capture-end fallback, including when the destination has
no successful polls. Seeds without a run manifest are ignored, not trusted.

The existing manifest `discarded_row_counts` is the discard marker. New
`storage_discard_started_at` records the earliest `collected_at` among discarded
buffered rows, conservatively covering polls persisted ahead of discarded fills
in the same flush. Polls collected at or after that cutoff cannot advance W.
Generic date-only rows conservatively use the beginning of their UTC day.
Live watermarks are replayed against the cutoff, rewinding tentative advances;
all markets then freeze for the rest of this process/session, across rotation.
Subsequent manifests inherit the cutoff. Legacy manifests with nonzero discard
counts but no timestamp contribute no poll advances. Control seeds remain usable.
Unknown history falls back to the current poll start and is flagged, never
silently treated as gap coverage. Subsequent successful polls keep the existing
within-job watermark. The lower bound is the pagination stopping target, not
an API-side timestamp filter. Existing cursor/page caps and
`possibly_truncated` semantics apply; reaching the cap before that target is
truncated. `trade_polls.page_cap` records the selected bound: **6 × 20** for the
first attempt per condition/job, **5 × 20** for later attempts. An initial
failure retains its lower-bound reason on retry, while missed-poll timing uses
the last actual attempt start, not the retained inter-job target. A retry is a
later attempt and uses the normal five-page bound. Normal cadence, page size,
storage allocation, HTTP-budget and retry rules are unchanged. The supported
maximum page size is not the configured size; see the cited rate-limit and
storage arithmetic in `PILOT.md` and `trade_backfill_limit_basis` in config.

Optional `trade_polling_enabled` defaults to true. Explicit false is echoed in
each run's manifest config/hash and intentionally omits Data API requests,
`fills` and `trade_polls`; missing rows are not evidence of zero trades. Neither
poll watermarks nor same-directory continuous trade-history bounds advance while
disabled. A later enabled run uses each market's last successful poll, not deferred
run ends, for its backfill target; the capture-end fallback applies only when
there is no successful market history. Existing page-cap/truncation limits
still apply. CLOB books, WS, settings, stop rules and rotation config equality
are unchanged. The passive `data_trades` HTTP-date summary has zero observations
when no trade request has been made in that process.

Recovery chronologically replays complete persisted transitions, including their
episode-start provenance and last Gamma observation, even when normalized rows
and checkpoints were not persisted. Historical book observations tied to one
raw response replay atomically, so a missing-token swap cannot invent a healthy
interval and reset the absence episode.

`python -m pmliq.annotate_backfill --data-dir <checkout>/data --dry-run` detects
historical first polls whose lower bound is newer than the prior capture end,
whose one-page oldest trade is newer too, whose flag says not truncated, and
whose matching raw response says `has_more=true`. Without raw evidence it does
not guess. Omit `--dry-run` only when authorized to write exclusive, idempotent
`run_annotations/<run_id>.<condition_id>.backfill.json` files. These contain the
run/condition, poll-row reference (relative to data root, physical CSV line),
previous capture end, oldest fetched Unix timestamp, raw reference/SHA,
`possibly_incomplete=true` and reason. This flags **possibly incomplete** gaps,
not proven missing execution counts; it does not alter old truncation flags.

**Pilot logger pilot-0.4.0 uses the additive/override contract at the end of this
document. Do not feed pilot rows to the legacy analyze command.**

Files: `data/{fees,quotes,fills,fee_regimes,markets,gaps,runs}/date=YYYY-MM-DD/<run_id>.csv.gz` on the
private data repository's **`data` branch**, not main. Local runs use the same layout. UTF-8 gzip CSV with
header; empty cell = null (never infer zero). Numbers are decimal text;
IDs are strings, especially token IDs (do not cast to floating point).
Each file is immutable, appended as a new unique filename. Date partition is
UTC collection date, not exchange event date. Missing files/rows can mean an
empty response or endpoint failure: inspect collector logs. No completeness SLA.

## Common columns (all three tables)

| Column | Logical type | Meaning |
|---|---|---|
| run_id | string | UTC start stamp + random suffix, collection batch identifier |
| collected_at | UTC ISO-8601 timestamp | Local response/row observation time |
| condition_id | string | Polymarket market condition identifier |
| token_id | string | Outcome asset identifier; NEVER combine complementary outcomes |

## fees (one market/outcome observation per run)

| Column | Logical type / units | Meaning |
|---|---|---|
| question | string | Gamma market question |
| volume24hr | float, USD notional | Gamma rolling volume used to rank markets |
| fees_enabled | nullable boolean (`True`/`False`) | Gamma feesEnabled; null means unknown |
| fee_type | string | Gamma feeType |
| fee_schedule | JSON object or `null` | Verbatim Gamma feeSchedule, including rate (fraction), exponent, takerOnly (boolean), rebateRate (fraction) where present |
| gamma_maker_bps | float, bps | Gamma makerBaseFee raw advertised parameter |
| gamma_taker_bps | float, bps | Gamma takerBaseFee raw advertised parameter |
| maker_base_bps | float, bps | CLOB maker_base_fee raw advertised parameter |
| taker_base_bps | float, bps | CLOB taker_base_fee raw advertised parameter |
| token_base_bps | float, bps | CLOB /fee-rate base_fee raw advertised parameter |

Base fee fields are NOT actual fees charged or maker rebate revenue. Do not
multiply price by bps and claim paid fees: fee schedules can be price-dependent
and taker-only despite nonzero maker base fields. 1 bp = 0.0001.

## quotes (one market/outcome book observation per run)

| Column | Logical type / units | Meaning |
|---|---|---|
| book_timestamp | int64, Unix milliseconds | CLOB book timestamp, preserved separately from observation time |
| book_hash | string | CLOB book content hash |
| best_bid | float, price 0–1 | Maximum bid, null if no bids |
| best_ask | float, price 0–1 | Minimum ask, null if no asks |
| mid | float, price 0–1 | (best_bid + best_ask)/2, null for one-sided/crossed books |
| spread | float, price units | best_ask − best_bid, null for invalid books |
| bid_depth_1c, bid_depth_2c, bid_depth_5c | float, outcome shares | Sum bid sizes within absolute 0.01/0.02/0.05 of mid |
| ask_depth_1c, ask_depth_2c, ask_depth_5c | float, outcome shares | Sum ask sizes within absolute 0.01/0.02/0.05 of mid |

Depth is null for invalid books, zero for a valid band with no orders. This is
band depth around mid, NOT distance from each side's best price. No raw level
log was retained in the initial two runs. Logger 0.2.0 additionally retains
`bids` and `asks` JSON arrays of `{price,size}` decimal strings (full L2 snapshot,
price 0–1, size shares), enabling top sizes/microprice reconstruction. No exchange
sequence number is returned by /book; hash is a content identifier, not sequence.

## fills (recent public trade window per market/run)

| Column | Logical type / units | Meaning |
|---|---|---|
| side | enum string BUY/SELL | Public trade direction, not independently verified aggressor flag |
| size | float, outcome shares | Trade quantity |
| price | float, price 0–1 | Trade price (USD per share) |
| timestamp | int64, Unix seconds UTC | Exchange trade time |
| transaction_hash | string | Chain transaction hash; may contain multiple executions |
| trade_key | string SHA-256 | Composite of normalized trade fields and source proxy_wallet, not a native execution ID |

Wallet/profile fields are not retained; wallet contributes to the hash only.
Repeated polling produces duplicates across runs. Deduplicate by trade_key;
identical fills within one transaction can collapse, so counts are approximate.
The pilot had **19,023 raw fill rows → 4,887 unique trade_key values** across
four runs: raw recent-trade windows overlap heavily. Deduplicate across all
run files by `trade_key`, not by run_id or transaction_hash alone, before
counting trades or computing fill-weighted metrics. Preserve run_id separately
for collection provenance; a repeat observation is not a new execution.
Window capped at --trade-limit, default 100; no pagination, historical backfill,
or guarantee of complete trade coverage. Collection time is not execution time.

### Additional fill columns (logger 0.2.0 onward)

| Column | Type / units | Source and limitation |
|---|---|---|
| fill_ts | Unix seconds | Alias of timestamp; public API only supplies second precision, not ms |
| recv_ts | UTC ISO timestamp | Local normalization time, close to response receipt, not packet hardware time |
| trade_id | nullable string | Native id if returned; absent in observed public v2 payloads |
| tx_hash | nullable string | Alias of transaction_hash |
| order_id | nullable string | taker_order_id if returned; public API does not expose it |
| maker_order_ids | nullable JSON | maker_orders payload if present; public API does not expose it |
| status | nullable string | Settlement status if returned; absent publicly, not assumed confirmed |
| is_own | boolean | False for public endpoint, True for optional L2 endpoint |
| liquidity_role | nullable string | L2 trader_side (MAKER/TAKER); absent publicly |
| fee_rate_bps | nullable float, bps | Reported trade fee_rate_bps/feeRateBps if present; otherwise current CLOB taker base parameter |
| fee_source | enum reported/derived/unavailable | `derived` means configuration proxy, NOT actual applied fee or historical regime |
| fee_paid | nullable float, USDC | Only populated if response explicitly supplies fee_paid; no unsupported fee formula |
| rebate | nullable float, USDC | Only populated if response explicitly supplies rebate |

The observed public trades contain no actual fee, rebate, aggressor proof,
order IDs or settlement status. Exact charges require authenticated execution/
order/ledger reconciliation and confirmed fee formula. Do not use derived base
parameters for net-of-fee P&L. Maker rewards are not trade-specific rebates.

## Additional tables (logger 0.2.0 onward)

All have run_id and collected_at as above. `markets` and `fee_regimes` are
versioned observations, not asserted exchange-effective events.

| Table | Columns (types/units) | Semantics |
|---|---|---|
| fee_regimes | condition_id, token_id (strings); observed_at (UTC ISO); previous_config, new_config (JSON) | First observation and only changes to fees_enabled/type/schedule and CLOB maker/taker/token base bps; previous_config null initially. Timestamp bounds a change, not its exact effective time. Per-token rows allow divergent token fee rates. |
| gaps | condition_id, token_id (strings); previous_at (UTC ISO); gap_seconds, expected_seconds (float seconds) | Only emitted when observed snapshot interval exceeds configured --expected-seconds (default 100, approximate pilot cadence); first observation is not a gap. No WebSocket reconnect claims. |
| runs | logger_version (string); started_at, finished_at (UTC ISO); markets (JSON condition ID list); expected_seconds (float seconds); errors (integer failed operations) | Selection/coverage and run health, one row/run. Fatal discovery failures exit before a run file can be written; process logs remain necessary. Polling, not subscriptions. |
| markets | condition_id (string); tick_size (float price units); min_order_size (float shares); neg_risk, closed (nullable boolean); category (nullable string); end_date, closed_time (nullable API UTC strings); resolution_status (nullable string); outcome_prices, outcomes (JSON encoded strings from Gamma); rewards_min_size (float shares); rewards_max_spread (float cents); reward_rates, clob_rewards (nullable JSON arrays) | Market metadata per run; CLOB rewards.rates preserves assets_address and rewards_daily_rate (daily reward asset units, usually USDC); Gamma clobRewards preserved verbatim rather than assuming a token denomination. |

Prior observed markets remain tracked via Gamma condition_ids even after falling
out of top N / closing, until umaResolutionStatus is `resolved`. OutcomePrices
plus outcomes preserve terminal outcome evidence; prices alone do not prove
resolution. closedTime is close time, endDate is scheduled expiry, **neither is
guaranteed actual resolution time**. Exact oracle settlement time would require
oracle/on-chain resolution events. Categories use Gamma metadata, not an
invented taxonomy. If Gamma's market-level category is absent,
`category` contains the sorted, deduplicated union of nonblank event tag labels,
joined with `; `. This is a multi-label tag fallback, not a verified primary
research category. Market-level category takes precedence; no tags means null.
Historical files are immutable: old null categories are not backfilled.
Missing reward configs stay null, not zero.

Gap detection uses per-token collected_at intervals, not book timestamps or
run starts. The 100-second default is a pilot cadence assumption, not proof of
missing exchange events; normal run-duration variability can exceed it. The
threshold is configurable via --expected-seconds and recorded in runs/gaps.
Older pilot runs used 1800 seconds and are not rewritten retroactively. A future
approved 30-minute collector must explicitly use --expected-seconds 1800.

### Optional read-only authenticated collection

If all POLY_API_KEY, POLY_API_SECRET, POLY_API_PASSPHRASE and POLY_ADDRESS (L2
signer address) environment variables exist, a signed GET CLOB /data/trades
appends own fills. Otherwise skipped silently. Keys never persisted/logged.
This path is untested without Diego's credentials. Only the first trade page
is requested. API-reported trader_side is preserved; own maker leg allocations
must be reconciled with maker_orders before computing own P&L. Public and own
rows can overlap economically; filter is_own for the intended universe. Order
post/cancel timestamps, queue position and true aggressor proof require an
authenticated order lifecycle/WebSocket logger, not public trade polling.
Clock-sync offset is not measured (requires NTP/server clock instrumentation).

## Joins and realized-spread research

Join fees↔quotes/fills on `(run_id, condition_id, token_id)` for contemporaneous
collection configuration, not historical execution-time fees. Quotes/fills join
on `(condition_id, token_id)` **and time**, never on condition alone. After
deduplicating fills, select latest quote collected_at ≤ trade timestamp within
180 seconds. Select first quote collected_at ≥ trade timestamp + horizon within
180 seconds of target. Default horizon is 2 minutes; configurable. Missing
matches stay null; do not use future quotes as prevailing mids. book_timestamp
is provided to investigate stale books separately; current analysis uses
collected_at and does not guarantee the observed book was exchange-current.

With s=+1 BUY/−1 SELL: effective half-spread = s*(price−mid_before), realized
half-spread = s*(price−mid_after), signed impact = s*(mid_after−mid_before).
All are price units, not bps, and exclude fees/rebates. Double to get conventional
full spread measures. Sparse polling and unverified aggressor direction mean
these are proxies, not definitive maker P&L or causal fee effects.

## Pilot logger pilot-0.4.0 / pilot-0.4.1 contract (overrides v1 for pilot rows)

The repair emits pilot-0.4.1; job 1 remains pilot-0.4.0. Use logger_version and
git/config hashes when interpreting the schema and retention differences below.

Filter on `pilot_id`/`run_id`, never assume every file in a table has the legacy
schema. CSV parts are `data/<table>/date=YYYY-MM-DD/<run_id>-<sequence>-<random>.csv.gz`.
New jobs buffer parts for 120 seconds or 8 MiB estimated input, with final exit
flush; control records flush immediately. A killed process may lose its buffered
tail. Existing parts are never rewritten. All parts are immutable UTF-8 CSV. Null = empty CSV cell; JSON null = unknown
inside JSON cells. Boolean CSV text is `True`/`False`. UTC timestamps are
ISO-8601 with timezone. IDs/hashes are strings; hashes are SHA-256 hex. Prices
are probabilities 0–1, size is outcome shares, base fee fields are advertised
bps (not paid fees). No zero imputation. Nonfinite/invalid book levels cause
an error gap; empty, missing and crossed books stay distinguishable.

Every table below has `run_id` (UUID string), `pilot_id` (string), `collected_at`
(UTC receive/observation time). Only listed tables carry condition/token IDs;
these are strings, not display-name joins. Each table's remaining columns:

| Table | Columns, logical types/units and null semantics |
|---|---|
| quotes | `condition_id, token_id` strings; `source` enum ws_book/rest_checkpoint/rest_fallback; `sequence` nullable string, always unknown; `sequence_unknown` boolean; `bids, asks` JSON arrays of decimal-string `{price,size}`, top 20 per side sorted best first, JSON null if missing and [] if explicitly empty; `best_bid, best_ask, mid, spread` nullable floats in price units, mid/spread null if one-sided/missing/crossed; `book_incomplete` boolean; `levels_unknown` boolean; `book_crossed` boolean; `book_timestamp` nullable exchange Unix-ms value preserved; `book_hash` nullable source string. No depth-band columns in pilot rows. |
| book_events | `event_type` price_change/last_trade_price; `raw_ws_sha256` string referencing raw_ws.sha256; `event_index` zero-based integer index in the decoded raw frame array (0 for an object); `reconstruction_validated` boolean false. New rows omit the duplicated payload column. These are events, not reconstructed quote states. Event-time/asset identifiers remain inside the referenced raw payload. |
| raw_ws | `source` clob_market_ws; `payload` exact retained text frame, including whitespace; `sha256` hash of UTF-8 frame. May contain multiple events. Price-change event selection uses a per-market 10 receive-time second interval. Frames with no selected events are omitted; retained mixed frames may incidentally contain skipped events. No trimming inside retained payloads. |
| raw_http | `source` endpoint URL without credentials; `payload_base64` nullable base64 exact response-body bytes; `sha256` body hash; pilot-0.4.1 adds `payload_omitted_duplicate` boolean. A true value means resolve the bytes from the first row with the same hash in this job. Includes HTTP error bodies before status/JSON validation. |
| trade_polls | `condition_id` string; `poll_window_start, poll_window_end` UTC previous/current poll-start observation bounds (first poll equal); `returned, duplicates, new_rows` integer rows; `coverage_unknown` true; `possibly_truncated` boolean per bounded pagination rules below. Empty polls still generate a row. These bounds do not assert exchange-time/server filtering or complete pagination. |
| fills | All legacy parse_trade fields above, plus `pilot_id`; `poll_window_start, poll_window_end, poll_finished_at` UTC local observation times; `fee_unknown, fee_paid_unknown, rebate_unknown` booleans. Fees stay reported or unavailable, never schedule-imputed in pilot. `recv_ts` is local parser time; `collected_at` is injected receipt-clock time. No public aggressor-role claim. |
| fees | `condition_id, token_id` strings; `phase` start/end; `settings` JSON object defined below; `unknown_fields` JSON list of settings keys whose value is null; `excluded` boolean effective from observation; `prior_settings_unknown` boolean when the prior fee-history reference is unavailable. Replaces flat legacy fee fields in pilot only. |
| markets | `condition_id, token_id` strings; `phase` start/end; `category` nullable tag-derived string; `tick_size` nullable price increment; `min_order_size` nullable shares; `neg_risk` nullable boolean; `end_date` nullable source date/time; `taker_rebate_program_covered` nullable boolean; `taker_rebate_program_unknown` boolean; `taker_rebate_program_source` evidence/limitation string; `gamma, clob` source JSON objects retaining all returned fields, including lifecycle and rule fields. |
| pilot_fee_regimes | `condition_id` string; `previous, new` settings JSON, previous null for first observation or unknown history; `excluded_from` nullable UTC; `reason` initial/fee_or_reward_change/prior_settings_unknown; `prior_settings_unknown` boolean. Appended initially, upon an observed config difference, or to establish a fresh observation after history loss. An unknown-history row is not evidence of a settings change. Separate from legacy fee_regimes so legacy history readers remain compatible. No retrospective exclusion is silently applied. |
| gaps | `gap_type` string enum described below; `reason` string; `token_id` nullable string (null = job/endpoint/global event); `gap_start, gap_end` nullable UTC. Unknown boundary times are null; do not interpret point-event rows as zero-length known gaps. |
| crosswalk | `condition_id, token_id` strings; `outcome` YES/NO; `contract_version` nullable public CLOB exchange_version string; `contract_version_unknown` boolean; `first_seen_utc, last_seen_utc, observed_at` UTC; `fee_settings, reward_settings` JSON observations; `settings_unknown_fields` JSON key list; `active, closed, expired` nullable source booleans; `active_unknown, closed_unknown, expired_unknown` booleans; `excluded` boolean. Append observations, not mutable last-seen updates; aggregate min(first_seen)/max(last_seen) per condition/token. Expired is not inferred from end date. |

Fee-history restoration trusts a shard only after a complete gzip/CSV read. A failed
shard is untouched and produces a `metadata_missing` gap naming the file and error.
Because unreadable contents cannot identify all affected tokens, every roster token's
prior reference becomes unknown, including older readable records. Its next live
observation has `prior_settings_unknown=true` and a null regime `previous`, then
establishes a new per-token reference. Exclusions and the 20% stop remain based on
the persisted pilot-state baseline, never a restored-history comparison alone.
Older rows without `prior_settings_unknown` have unspecified history-integrity status.

Pilot books, fees and fills now cover **both frozen outcome tokens**. NO IDs are
derived from the frozen Gamma data without reselection. Per-token tables quotes,
fills, fees, markets, crosswalk and pilot_fee_regimes add `token_role` (yes/no
string). pilot_fee_regimes also adds token_id; crosswalk.outcome is YES or NO.
Baseline/first-seen settings are tracked per token; any token's fee/reward change
excludes its entire market. The global stop counts the union of contract-changed
and fee/reward-excluded markets, once per condition, against all frozen roster
markets (including excluded ones). More than 20%, not exactly 20%, stops the
job by default. The optional pilot config boolean `global_change_stop_enabled`
defaults to true without inserting a key into configs that omit it. Explicit
false suppresses only `rule_fee_reward_change_over_20_percent`, in both legacy
and continuous mode, without changing per-market exclusions, baseline comparison,
first new-terms flags, `pilot_fee_regimes` or `excluded_from`. It applies to the
same union of contract-changed and fee/reward-excluded conditions. Every check
that exceeds the threshold while disabled writes a `gaps` control marker:
`gap_type=stop_suppressed`, reason containing the stop-rule name,
`global_change_stop_enabled=false`, `changed_conditions=N` and
`roster_conditions=M`; `invalidates_sources=[]` (not a coverage outage).
No marker is emitted at or below 20%. The existing manifest config echo records
the explicit flag. No table schema changes are involved. Continuous rotation's
existing config-equality check requires the same explicit flag on both sides;
an omitted key and explicit true remain different configs for rotation purposes.
Other stop rules, including an existing durable `STOP.json`, are unchanged;
the opt-out does not clear or ignore that marker or restore excluded markets.
When disabled and every roster condition belongs to the changed/excluded union,
the collector still raises `StopPilot("no_eligible_markets")`: a distinct durable
stop with no empty capture or zero-token WS. This applies to restored state at
job start and to complete settings passes, including continuous END/START. A
stopped continuous successor retains null capture bounds. Default/true retains
the original threshold reason even when all markets have changed.
Persisted changes are checked before acquisition at job start as well as
on new observations. This revised rule applies to jobs using the updated code;
prior logs/exclusions are not rewritten. `trade_polls.filtered_non_roster_token` is the integer
count of omitted rows outside both frozen tokens (including missing IDs); raw
HTTP responses preserve them. Duplicate/new_rows counts refer to these two
tokens only. Run manifests/runs add `tokens_subscribed` integer; markets_subscribed
remains the number of markets, not the doubled token count. No complementary
book mirroring or double-counting across outcome tokens is performed.
Trade polling uses pagination.next_cursor as the next request's cursor; the first
request omits cursor. Offset/after/before are never sent. Config defaults are
trade_page_size=20, trade_page_cap=5, trade_seconds=60. Four production workers
share a five-request/second per-host limiter; same-condition polls cannot overlap.
New trade_polls columns: `pages_fetched` integer; `window_start_reached` boolean;
`endpoint_exhausted` boolean (short/empty page); `oldest_fill_ts` nullable Unix
seconds float; `oldest_fill_ts_unknown` boolean; `trade_order_unknown` boolean.
`possibly_truncated` is true when polling ends without reaching the time boundary
or exhausting results: a page cap, a repeated/stalled page, or a page error
(including request/response errors, a deadline, or a STOP exception during a page
request). It is not limited to full pages. Deadline/STOP cases write partial
results and the flagged poll before propagating the exception. Gap types add trade_page_cap, trade_pagination_stalled,
trade_pagination_incomplete, trade_order_unknown. Time-boundary completion requires
observed nonincreasing, nonmissing timestamps across pages; this is not proof of
atomic pagination or completeness. Raw pages are archived through raw_http.
On a later page failure, earlier fills and a truncated poll are still written.
`trade_polls.error_type` is a nullable exception-class string, `failed_page` a
nullable one-based page number; both are null on successful polls. trade_page_error
gaps identify the failed page. The previous poll boundary is retained for retry;
STOP/deadline exceptions propagate only after partial results are persisted.

`settings` keys: `fees_enabled` nullable boolean; `fee_type` nullable string;
`fee_schedule` nullable source JSON (rate/exponent/version/rebate fields retained,
not necessarily linear bps); `token_base_bps, maker_base_bps, taker_base_bps,
gamma_maker_bps, gamma_taker_bps` nullable advertised bps; `rewards` nullable CLOB
JSON (min_size in shares, max_spread per source, rates in source reward units);
`clob_rewards` nullable Gamma JSON; `rebate_rate` nullable source rate/fraction;
`fee_version` nullable source string. Preserve raw fields: heterogeneous reward
units/versions are not silently standardized. Crosswalk fee_settings uses these
keys except rewards/clob_rewards; reward_settings contains those two keys only.
Nested source keys are unmodified JSON, not inferred standardized columns.

No verified explicit taker-program coverage field was present in the saved
pilot metadata (6 offline CSV files inspected). OTH-004 published launch is not
evidence of a particular market's coverage, so covered remains null/unknown
true. `neg_risk`, tick/min size, category and end date nullness is explicit in
the source JSON; no false or zero defaults are used.
Only a validated public covered-market listing may change the taker rebate tag.
Positive fees or an advertised rebateRate never establish coverage by themselves.

`gaps.gap_type`: `planned_job_boundary` (duty cycle/start/end; unknown future end
null), `ws_connect`, `ws_reconnect`, `ws_drop`, `ws_error`, `ws_message_drop`,
`fallback`, `missed_poll`, `endpoint_error`, `metadata_missing`,
`rule_contract_change`, `rate_limit`, `terms_notice`, `job_deadline`, `stop`.
New-amendment REST missed polls use a 15-second cadence with 1.5× tolerance;
trade polls use 30 seconds with the same tolerance. Scheduler overruns and
absent batch tokens also emit missed_poll, separate from planned job gaps.
planned_ws_sampling records counts of intentionally unretained price_change
frames (interval_seconds, frames_not_retained, by_condition JSON in reason).
The sampler also handles array-wrapped events. It selects price_change events
per market/receive-time interval and retains their original event_index. Pure
price-change frames with no selected events are omitted. Mixed frames containing
books/trade-price or unknown events are retained exactly: sampled-out changes
can remain incidentally inside those raw bytes but have no normalized event row.
price_change_events_not_selected (integer) and by_condition (integer event counts)
count skipped normalized events; frames_not_retained counts whole omitted frames,
not events or per-condition incidences. Empty/malformed frames remain archived.
Sampling and PONG heartbeats do not invalidate WS state; genuine queue drops do.
planned_storage_budget marks an early capture end at the configured allocated
output target, not a global STOP; later jobs can still run within the global cap.
Historical repaired jobs used 10 levels per side (20 in job 1); the new
amendment below supersedes both fixed-count contracts. Event references use
raw_ws_sha256 plus event_index, not the removed book_events.payload field.
There is no assertion that a live WS connection had no missing exchange events.
After a message drop, malformed frame or reconnect, REST fallback is forced even
if socket.connected is still true: an immediate attempt, then every 15 seconds
until a valid REST snapshot resynchronizes each affected token. Successful tokens
return to rest_checkpoint independently; absent tokens cannot hold healthy tokens
in fallback. Connected status alone does not clear a token's pending resync.
REST batches are persisted independently. Failed batches emit per-token
missed_poll gaps with book_batch_error and the exception type; successful batches
are retained. Any failed/incomplete batch forces fallback until a whole subsequent
checkpoint succeeds for each affected token while connected.
Live WS processing uses bounded batches; shutdown and reconnect stop the old
socket and drain all remaining batches before discarding its queue. Queue-overflow
losses are still recorded with a count in ws_message_drop gap reasons.
`quotes.book_locked` is a boolean: both sides exist and best_bid == best_ask.
Locked books retain their observed zero spread and midpoint but are explicitly
distinguished from normal positive-spread, crossed, empty and one-sided books.

### Post-job-2 depth, source scope and job allocation amendment

Applies only to new runs using the amended config after merge; historical rows
and manifests are immutable. The following overrides the earlier quotes/gaps
contracts, including the earlier statement that no depth band is used.

- quotes.bids / quotes.asks retain **all** levels whose exact decimal price is
  within inclusive +/-0.10 USDC per share of the full two-sided mid. No fixed
  count truncates an eligible band. Sort order remains best first. Best prices,
  mid, spread, crossed/locked flags are computed from the full source book,
  before filtering; a wide spread may leave both retained arrays empty.
- quotes.band_eligibility_unknown is boolean: false for a valid two-sided
  (including locked) mid; true for missing, empty, one-sided or crossed books.
  Unknown-band rows retain at most 20 levels per available side, preserving
  missing as JSON null and explicitly empty as []; no mid is imputed. Raw
  HTTP/WS evidence remains exact and untruncated. Legacy absence means unknown.
- quotes.ws_resync_required is boolean: an operational pending-resync flag for
  WS-sourced snapshots of that token; always false for REST-sourced snapshots.
  It is not sequence validation or proof of book reconstruction. Existing book
  quality flags still apply to both sources.
- gaps.invalidates_sources is a JSON array of source-family strings: ws means
  ws_book and WS-derived book_events continuity; rest means rest_checkpoint and
  rest_fallback coverage. WS drop/error/message loss/reconnect and fallback
  notices invalidate **ws only**, never independently observed REST snapshots.
  Intentional WS sampling also precludes continuous WS reconstruction. REST
  missed-book polls invalidate rest coverage only for their token_id (all REST
  tokens if token_id is null). Planned boundaries/storage end/deadline/stop
  delimit both families' coverage. Other gaps use []. These intervals never
  retroactively invalidate a successfully recorded REST snapshot; genuine
  missing REST snapshots still remain gaps. Absent legacy scope means unknown,
  not permission to apply a WS gap to REST books.
- REST checkpoints and fallback are both 15 seconds; trades are 30 seconds.
  Missing/failed tokens remain retried and WS-resync-pending individually.
- Config job_total_storage_bytes is 28,000,000 allocated bytes per job;
  job_capture_storage_bytes is 25,000,000, reserving 3 MB for end metadata/tails.
  All files, including raw, normalized, controls and state, count. A compressed
  part that exceeds the per-job allowance less a 64 KiB terminal-evidence
  reserve raises job_size_cap_bytes=28000000, discards remaining non-control
  buffers and produces status=storage_limited with discarded_row_counts.
  This is job-local, never a durable STOP. Essential terminal control records
  are preserved, as for the global cap; exceptional control-only growth can
  exceed the allowance. The global 2 GB cap remains authoritative, using the
  measured existing-file baseline, and still creates a durable STOP.
  Any global stop (including auth/terms/rate-limit notices) takes precedence over
  a job-local cap during partial-trade persistence, socket draining or final
  flushing. The first global reason is retained in STOP.json, the final runs
  row and immutable manifest. Shared cancellation preserves job-local exception
  types; a global stop upgrades a local cancellation, never the reverse.

### Additive run annotations

`data/run_annotations/<run_id>.json` overlays quality information without changing
an immutable manifest. Job 1's record has status=fills_failed: do not interpret
fills=0 as zero activity. Fields: annotation_version integer; run_id/actions_run_id
strings; status/evidence/diagnostic_reproduction/interpretation strings;
historical_http_status nullable integer and historical_http_status_unknown boolean;
ws_loss object of integer event/frame counts; data_cap_baseline object containing
measured_data_commit SHA, tracked_files integer, apparent/allocated integer byte
totals and scope string; immutable_manifest_modified boolean false. Historical
status is unknown because job 1 did not log it; the later reproduced 400 is
reported separately. Annotations consume cap space like all other committed files.

Trigger backfills use separate immutable `<run_id>.trigger.json` files, leaving
the original quality annotation unchanged. Fields: `annotation_version` integer
1; `annotation_type` string `trigger_provenance`; `run_id`, `actions_run_id`
strings; `source` string `owner_attestation`; `annotated_at_utc` UTC timestamp;
`immutable_manifest_modified` boolean false; plus all ten trigger fields defined
below. The attestation establishes workflow_dispatch/manual=true for Actions
runs 44902364977 and 44908766904 only; it does not establish their run attempts.
Attempts and matched cron stay null with unknown=true, never guessed as 1 or
inferred from timestamps. Run from the code checkout after job 2 is committed:
`python -m pmliq.annotate_triggers --data-dir /path/to/data-checkout/data`.
Exactly two pilot manifests must be present for automatic job-2 selection;
otherwise pass its internal UUID via `--job2-run-id`. The script validates both
manifests before writing, creates files exclusively, is idempotent for identical
attestations, and refuses conflicts. It never commits or pushes.

### Runs and immutable JSON manifests

`row_counts` counts successfully written rows, not buffered submissions. On a
size-cap stop, all remaining non-control buffers are discarded once and further
non-control writes are rejected; finalization writes controls only. Optional
`discarded_row_counts` is a JSON object of table names to discarded buffered-row
counts. Quote coverage likewise counts persisted quote rows only. Raw tables
flush before normalized references, so a rejected raw part cannot leave new
references behind during finalization.

Global StopPilot failures latch a shared transport stop immediately. Trade workers
check it before each page; transport requests check it before dispatch and around
retry/rate-limit waits. Shutdown cancels queued polls and waits for already
dispatched HTTP calls, which cannot be recalled. Their received pages are retained
with truncated/error poll metadata, but no further pages are requested.

`runs` carries common columns plus the manifest fields below. A started row
reserves the full 35-minute budget; a final row updates the same run_id's state.
Count unique run_ids/reservations, never sum both rows. Variable structured
CSV values are Python string representations; **the immutable JSON manifest is
the canonical structured representation**. Started rows lack final-only columns.

`data/run_manifests/<run_id>.json` is immutable and contains:

Trigger fields below are observed only when GITHUB_ACTIONS=true; outside Actions,
all five values are null and all five unknown flags are true. Missing trigger
columns in legacy records also mean unknown, not manual=false or schedule=true.
The same trigger values are included in both started and final runs rows.
budget_used_minutes is guard-charged usage, not a billing invoice: when the
Actions gate is present it includes the greater of past usage estimates plus a
one-minute reservation for each remaining cron tick; budget_source records this
as +gate_history_and_future_ticks. The next job's 35-minute reservation is
checked separately. Gate stdout retains the observed/future components.

| Fields | Types / units / nulls |
|---|---|
| run_id, pilot_id, logger_version | strings |
| created_at_utc, started_at, finished_at | UTC timestamps; finished_at null until final row |
| trigger_event_name, trigger_event_name_unknown | nullable Actions event-name string, boolean unknown flag; exact GITHUB_EVENT_NAME |
| trigger_run_id, trigger_run_id_unknown | nullable Actions run-ID string (not the internal run UUID), boolean unknown flag; exact GITHUB_RUN_ID |
| trigger_run_attempt, trigger_run_attempt_unknown | nullable positive integer attempt, boolean unknown flag; GITHUB_RUN_ATTEMPT; no unit |
| trigger_schedule, trigger_schedule_unknown | nullable exact matched UTC cron string, boolean unknown flag; github.event.schedule passed as PILOT_TRIGGER_SCHEDULE for schedule events only; null for manual/non-schedule events |
| trigger_manual, trigger_manual_unknown | nullable boolean (event == workflow_dispatch), boolean unknown flag; false for a known non-manual event, not false for an unknown event |
| capture_started_at, capture_finished_at | final nullable UTC book-capture interval; null when no socket/capture started; metadata/budget setup is outside this interval |
| git_commit, git_commit_unknown | nullable git SHA string; explicit boolean |
| config, config_hash | full effective JSON parameters including citations/requested_minutes; canonical JSON hash |
| dependency_lock_path, dependency_lock_hash, dependency_lock_hash_unknown | requirements.txt path, nullable file-byte hash, boolean; direct pinned dependencies, not a transitive lock |
| roster_sha256, upstream_hash, raw_snapshot_sha256 | hashes of exact roster manifest file, selected list canonical JSON, original Gamma response bytes |
| markets_subscribed | integer frozen market/token count (not a claim each produced data) |
| budget_reserved_minutes, budget_used_minutes, budget_source | integer/float Actions minutes and source/unknown-coverage label; used/source absent before successful budget lookup |
| status | started/completed/deadline/stopped/failed/storage_limited |
| stop_reason, error_type | optional failure strings, absent when not applicable |
| errors | integer handled endpoint errors plus unhandled failure count; inspect gaps for transport/feed notices |
| coverage | string describing duty cycle and unknown sequence/trade completeness |
| row_counts | final JSON table→integer counts, including start/final runs and boundary gaps |
| coverage_tokens_with_quotes, coverage_tokens_without_quotes | final JSON string arrays; presence is not complete time coverage |
| excluded_markets | final JSON condition→effective exclusion UTC |
| raw_bytes | conservative cumulative on-disk byte accounting: all pre-existing files, max(apparent size, allocated blocks), plus new compressed parts rounded to 4 KiB; not uncompressed CSV bytes. Includes previous jobs and annotations. Final control/manifests can add a small tail, recounted at the next job start. |
| actual_duration_seconds | final float seconds between actual UTC start/end |

Mutable operational `data/pilot_state/<pilot_id>.json` stores byte reservations,
baseline fee/contract observations, exclusions, first seen, rule-change market
IDs, last checkpoint/job times. This is restart state, not analytical input;
immutable source logs/manifests remain authoritative. `data/STOP.json` contains
pilot_id (string), stopped_at (UTC), reason (string); existing STOP prevents all
subsequent collection until an explicit operator decision. Control logs can
slightly exceed the raw cap in order to preserve why collection stopped.

### Frozen roster manifest and raw snapshot

Continuous `--minutes` limits each logical capture, not the entire session;
`end_utc` bounds the session. Terminal END preparation uses the earlier of
that approved end and the logical span deadline. START results are provisional
until replay, WS draining and the deadline fence succeed. Their bounded staged
rows/state are committed only on admission (or a mandatory START stop).
Shutdown never replays an unadmitted START into a zero-capture deadline run;
an unused fetch remains raw evidence in the incumbent directory. An unexecuted
rotation leaves `ROTATE_TO.json` pending; an executed handoff consumes it.
Fresh-directory trade polls retain that directory's restored capture bounds,
including unknown bounds, rather than pretending it collected through B.

`data/roster/<pilot_id>.json`: `pilot_id, rule_version, rule` strings;
`built_at, created_at_utc` UTC; all code/config/dependency provenance fields above;
`snapshot_limit, snapshot_count` integers; `coverage` completeness-UNKNOWN string;
`snapshot_sha256` canonical concatenated/event-enriched market-list hash; `raw_snapshot_path` relative
path; `raw_snapshot_sha256, raw_snapshot_gzip_sha256` exact original/compressed
byte hashes; `sha256` canonical selected-list hash; `selected` array;
`excluded` array of `{condition_id: nullable string, reason: string}`;
`stratum_counts, category_mix` JSON label→integer maps. Each selected record has
`condition_id, token_id` strings, `category` nullable string, `volume24hr` float
USDC, `stratum` fee/no-fee, `gamma` raw market object, `category_rank` nullable
integer (null for no-fee); `category_unknown` boolean. Unknown volume/fee flag does not qualify and is not
coerced to zero. Roster rule parameters are included in config/config_hash.

Reward-change targeted rosters (`rule_version` `reward-change-targeted-v1`) use the same container but add `event_role` (`treated`/`comparator`) and `event_family` to every selected record. Treated records add an `event` object with `direction`, `rate_before`, `rate_after`, `rate_change` and `abs_rate_change`; comparator records instead carry `reward_terms` from the pre-change poll. `event_counts` reports selected and candidate counts by role; `change_previous_fetched_at` and `change_fetched_at` identify the reward poll bracket. Their Gamma archive is acquired by condition-id batches for rewarded markets plus `/events` detail requests for candidate event families needing category tags, so `snapshot_limit` and `snapshot_exhausted` may be absent; this is a targeted non-atomic metadata pull, not a census. Legacy generic rosters retain the original fields.

`data/roster/<pilot_id>.gamma.json.gz` now holds a gzip JSON archive of the
**exact responses of every market page and category-enrichment event request**,
including unselected candidates. Top-level `format` is pmliq-gamma-snapshot-v2;
`responses` is an ordered array. Response fields: `endpoint` string, `params`
request-parameter JSON object (limit/offset integers, filter/id strings),
`received_at` UTC, `sha256` original-body hash, `body_base64` exact bytes encoded
as base64. Missing fields are not synthesized in the raw bodies. Verify compressed
hash, decompressed archive hash, every response hash, then decoded/enriched market
list hash. The reader also accepts legacy single-response gzip JSON arrays.
Market pages request at most 100 until snapshot_limit or a short/empty page;
event summaries missing tags are enriched from `/events?id=` details before
selection. This bounded acquisition is non-atomic and not a complete census.

Additional roster manifest fields: `snapshot_format` string archive version;
`snapshot_exhausted` boolean (observed short/empty page, not proof of census);
`snapshot_requests` response metadata array with endpoint/params/received_at/sha256
(body is in archive); `supersedes` nullable object (null = first freeze, not unknown).
Supersedes fields: `manifest_path, raw_snapshot_path` preserved paths relative to
data root; `manifest_sha256, roster_sha256` original manifest-file/list hashes;
`reason` correction string. The active canonical path remains unchanged. First
freeze artifacts are preserved byte-for-byte under `data/roster/superseded/`;
the collector never globs that directory. The archived old manifest retains its
original raw path, while the new supersedes object records its relocated path.
Failed roster acquisition writes `roster/failures/<attempt>.gamma.json.gz` with
all successfully received responses before re-raising. Its immutable sibling
JSON failure manifest has code/config/dependency provenance, status, error_type,
request_that_failed (endpoint/params), response_count, archive filename, raw and
gzip SHA-256 and coverage limitation. No active roster is written on failure.
Response records add `body_valid` boolean (older archives omit it). Raw HTTP 200
bodies are recorded before JSON parsing, including failed parsing retries; the
flag becomes true only for matching parsed/raw JSON lists. Invalid bodies retain
exact bytes and hashes in the failure archive and cannot be decoded as a valid
snapshot. This flag does not certify row-level or endpoint-filter semantics.
Completed archives add acquisition_status=complete. If a malformed JSON attempt
is followed by a successful retry, replay checksum-verifies every attempt but
uses only body_valid responses. Failure archives remain ineligible for replay
when they contain invalid bodies; historical archives without these fields
retain their prior interpretation.

Reward-watcher release files are raw watcher inputs, not continuous-capture
tables. `rewards-<stamp>.json.gz` has `fetched_at` (poll start and roster-diff
time), `fetch_started_at`, `fetch_finished_at`, exact epoch variants of both fetch times, `source` and exact `rows`.
`books-<stamp>.json.gz` has the reward-fetch timestamps, `books_fetch_started_at`
and `books_fetch_finished_at`, exact epoch variants of both book-fetch times, token/book coverage lists, and `books`; each
retained book carries `requested_at` and `received_at` Unix seconds for its
batch. Files written before 27 November 2026 lack the fetch boundary fields;
their baseline contamination window is UNKNOWN, never zero. `changes-<stamp>.json.gz`
is the reward-terms diff with both poll times and before/after term values.
These files are release assets, not git objects.

Checkpoint records are `quotes.source=rest_checkpoint/rest_fallback`, not a
second book table; WS snapshots use ws_book. Join downstream fills to quotes by
condition_id AND token_id AND explicit time/coverage bounds. Never forward-fill
through planned/WS gaps or assume hash supplies sequence integrity. Pilot fills
are deduped on trade_key across persisted jobs; legacy raw overlap remains
19,023 observations → 4,887 unique, so mixed legacy/pilot inputs still need a
global trade_key dedupe. Identical public fills can collide under the composite
key; completeness and aggressor direction remain UNKNOWN. S1 book walks and
feasibility diagnostic computations are deliberately not implemented here.

## Stacked event-study synthetic dry run

`output/stacked-event-study-synthetic-dryrun/event_time.csv` is synthetic only.
`ci_lo` and `ci_hi` are the registered window-clustered percentile bounds;
`day_ci_lo` and `day_ci_hi` are the co-primary bounds resampled over UTC dates of
`t0`. Both pairs are in outcome units, ordered low to high (including after the
sign reversal at L−1), and blank for suppressed cells and the constructed L
baseline. `summary.json` reports both intervals (`ci95`, `day_ci95`), the number
of contributing days (`day_clusters`), and for activated cells the minimum,
median and maximum `windows_per_day` and the joint `different_from_zero` flag.
Activated main cells also report the secondary `sign_flip` check (day count,
method, draws, two-sided p-value, minimum p-value and a disagreement note when applicable).

## PMData exploratory tables (`pmdata-exploratory-20261105`, outside git)

Written by `scripts/pmdata_explore.py` from raw PMData files (`pmliq/pmdata.py`). Exploratory; see `research/decisions/2026-11-29-pmdata-exploratory-pipeline.md`.

`book_states_10s.parquet` — one row per market, outcome and 10-second grid point (exchange time, ns since epoch UTC). The state is the book after every L2 row with `timestamp <= t_ns`.
- `market_slug`, `outcome` (`Yes`/`No`), `date` (UTC file date), `t_ns`.
- `valid`: book synced from a `book` snapshot and no top-of-book mismatch with the exchange-reported `best_bid`/`best_ask` since; invalid rows carry no measures.
- `stale`: more than 600 s since the last L2 row (quiet book or outage, indistinguishable); stale states are excluded from trade matching.
- `best_bid`, `best_ask`, `mid`, `spread` (price units; null if a side is empty or the book is crossed), `crossed`.
- `depth_bid_band`, `depth_ask_band`: shares within ±0.05 of mid.
- `c_buy_q`, `c_sell_q`: book-walk cost of 100 shares relative to mid, before fees; null when depth < 100 (never zero).

`trade_measures.parquet` — one row per PMData WebSocket trade.
- `market_slug`, `date`, `outcome` (capitalised), `outcome_raw` (as in the file, lower case), `t_ns`, `price`, `size`, `side` (aggressor proxy), `trade_id` (tx hash, may be null or shared), `fees_enabled` (Gamma 2026-11-29 frame).
- `m0`: mid of the last valid, non-stale grid state strictly before the trade, same outcome book; `m_h` is the first such state at or after trade time + h; `eff_spread = 2d(p − m0)`; `impact_{10,60,300}s = 2d(m_h − m0)`; `realized_{h}s = 2d(p − m_h)`; d = +1 BUY, −1 SELL; null when either state is missing.

Summaries: `replay_validation.csv` (per file: rows, `book`/`price_change` counts, `checked`, `mismatch`, `resync`, `crossed_states`, `time_regressions`, `max_row_gap_s`, `row_gaps_over_600s`, `valid_share`), `book_by_market.csv`, `book_summary.csv`, `trade_by_market.csv`, `trade_summary_market_equal.csv`, `run_manifest.json`.
