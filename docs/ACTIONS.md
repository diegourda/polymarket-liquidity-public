# Unattended collection on GitHub Actions

Collection runs on GitHub Actions with no Devin session attached. Devin is
woken only by an issue labelled `devin-wake` in the private data repository.
Public watcher and capture failures send a small non-secret
`repository_dispatch` payload there with `DATA_REPO_TOKEN`; a private receiver
workflow opens or comments on the issue.

## Repository split

`diegourda/polymarket-liquidity-public` is the public code repository. GitHub
Actions usage for public repositories is not billed against the account's
private-repository minutes, so the watcher and capture workflows no longer
suppress eligible work to fit a monthly Actions allowance.

`diegourda/polymarket-liquidity` is the private data repository. Raw data,
restricted PMData files, release assets and data-bearing branches live there.
Workflows in the public repository use the `DATA_REPO_TOKEN` Actions secret only
for release and data-branch access to that private repository; public-repository
issues, cache and workflow dispatches continue to use the workflow `GITHUB_TOKEN`.
The token's Contents write permission also lets it send the failure dispatch;
it carries no issue payload or credential material.

## Workflows

| Workflow | Trigger | What it does |
|---|---|---|
| `reward-watch.yml` | cron `22,37,52,7 * * * *` (UTC), or manual | Wakes every 15 minutes because GitHub cron is best-effort, cheaply skips slots already polled, and catches up the latest missed logical poll (hourly at minute 15, all day UTC). Each real poll reads `/rewards/markets/current` (all rewarded markets, ~8,500), diffs reward terms against the previous poll, and saves the raw reward table and one public book snapshot per rewarded outcome token (~17,000 tokens, top 20 levels per side) |
| `reward-watch-chain.yml` | manual or self-dispatch | Continuously dispatches the logical watcher polls from one public runner, ensures `reward-watch-watchdog.yml` is running, and hands off to a successor before GitHub's six-hour job limit, so exact poll timing no longer depends on cron. A validation run can pass `once=true`; production runs use the default self-perpetuating mode |
| `reward-watch-watchdog.yml` | manual or self-dispatch | Independent self-perpetuating supervisor (4h50m staggered shifts) that checks every 15 minutes whether `reward-watch-chain.yml` is active or queued and restarts it if missing (backing off after 3 failures within 15 minutes). Recovers a dead chain without relying on GitHub's throttled `schedule` triggers |
| `reward-watch-backup.yml` | `workflow_run` on chain/watchdog completion, cron `16,21,26 * * * *` (UTC), or manual | Immediate event-driven recovery when either chain or watchdog finishes without a successor, plus scheduled redundancy: restarts `reward-watch-chain.yml` and `reward-watch-watchdog.yml` if missing (with crash-loop backoff), and independently retries each logical watcher slot by dispatching `reward-watch.yml` with `force=false`. If a dispatch produces no run id, it sends a private `devin-wake` alert |
| `capture.yml` | dispatched by the watcher, or manual | Freezes a targeted treated/comparator roster from the triggering reward diff, then runs the continuous collector for one window of at most 60 minutes, at any hour UTC |
| `collect.yml` | manual only | The 21-23 Nov pilot collector. Its schedule is removed; raw writes target the private data repository's `data` branch |

## Reward-change semantics

`pmliq/reward_watch.py` compares, per `condition_id`, the summed
`rate_per_day` of the market's `rewards_config`, `rewards_max_spread`,
`rewards_min_size` and `total_daily_rate`. A re-issued config with the same
terms (new `start_date`, new id) is not a change. Every change is written,
with both poll times, to `changes-<stamp>.json.gz` in the baseline release.
Daily rates drift by $1-3 between polls seconds apart, so a change is
**material** when the max spread or min size changes, or the daily rate
moves by at least $5. The flag only decides what is written and counted,
not what is stored. A **capture-eligible** primary rate event is stricter:
max spread and min size unchanged, positive prior rate, and an absolute rate
move of at least $25/day and at least 20% of the prior rate. Only a poll with
at least one such event dispatches a capture; smaller material changes and
program-rule-only changes remain stored in the change log.

A poll alerts when at least one market changes materially (`min_changed`), or
any market in `configs/watch/reward_watchlist.json` (optional,
`{"condition_ids": [...]}`) does. A capture-eligible poll opens a
`reward-change` issue with aggregate counts only (no condition IDs or reward
terms) and dispatches `capture.yml` with the change stamp. Capture runs do not
share a workflow concurrency group: independent
windows run independently rather than a newer dispatch replacing a pending
capture, and no monthly Actions-minute budget suppresses them. The capture
downloads the current and previous reward snapshots plus the full change log
from the private baseline release, freezes up to 20 eligible treated markets
(largest absolute rate moves, at most 3 per Gamma event family) and up to 40
stable rewarded comparators, with categories enriched from Gamma event tags
where needed, then collects both outcome tokens. If roster screening finds no
eligible primary rate event or fewer than 8 comparators, the run exits before
collection but still uploads the frozen roster, exclusion counts and archived
Gamma responses as its evidence shard. A manual run without a change stamp uses
the legacy generic roster and is not eligible for the registered stacked sample.

There is no capture band. By the owner decision of 11 December 2026
(`research/decisions/2026-12-11-capture-every-poll-all-day.md`) the watcher
polls at minute 15 of every hour and every capture-eligible poll dispatches a
window. Until that change, polls ran at 01:15, 05:15, 08:15 to 11:15, 14:15 and
19:15 UTC, and captures were dispatched only between 08:00 and 12:30 UTC. Poll
brackets from that period are one to six hours wide, and wider before
6 December. If `capture_band_utc` is set again in
`configs/event/reward-change.json`, a change outside the band is recorded only
in the private raw baselines.

Timing is coarse: a change happened at an unknown time between two polls (one
hour apart), and a capture starts after dispatch, so the
pre-change baseline is the previous poll's book snapshot, not continuous data.
GitHub schedules are not exact and can skip whole hours, so cron is not the
primary timing mechanism. `reward-watch-chain.yml` keeps one public-repository
runner alive in successive shifts, sleeps until each logical slot, and uses the
workflow-dispatch API (a different trigger path from cron) to start
`reward-watch.yml` with `force=false`. Before the six-hour hosted-job limit it
dispatches a verified successor and exits. This intentionally uses free public
Actions runner time rather than billed private-repository minutes. The cron
workflows remain recovery and redundancy: `pmliq/watch_schedule.py` treats a
poll as due when the latest logical slot is newer than the recovered watcher
state, so delayed runs can catch up but duplicate invocations exit before the
expensive reward and book fetches. Manual dispatches force a real poll by
default; chain and backup dispatches pass `force=false`, so duplicate
invocations still follow the logical schedule. A running chain keeps the poll
hours it loaded at start, so a change to `POLL_HOURS` reaches the chain at its
next handoff, at most 5 hours 20 minutes later. The backup dispatcher uses the
new hours at once.

## Storage

Raw data never goes to git. Following
`research/decisions/2026-11-21-post-pilot-raw-data-storage.md`, it goes to
private release assets in `diegourda/polymarket-liquidity` with SHA-256
manifests:

- `reward-baselines-YYYYMMDD-raw`, one release per UTC day of the poll stamp:
  per poll, `rewards-<stamp>.json.gz` (~0.4 MB), `books-<stamp>.json.gz`
  (~4.3 MB), `changes-<stamp>.json.gz` and `manifest-<stamp>.json`. GitHub
  allows at most 1,000 assets per release; 24 polls add 96. Polls stored before
  the daily releases began are in `reward-baselines-YYYYMM-raw`, and
  `capture.yml` looks in the daily release first and the monthly one second.
  Uploads stop when the day's release reaches `baseline_release_cap_bytes`
  (1 GB, about nine times a day of hourly polls). A poll whose baselines are
  not stored dispatches no capture, so the watcher then sends a `devin-wake`
  alert. The book file lists rewarded markets that
  `/sampling-markets` gave no tokens for and tokens with no book; neither is
  filled in. It records reward-fetch start/finish times, book-fetch
  start/finish times, and per-batch request/receipt epochs so baseline
  contamination windows are measurable; older files lack those fields, so the
  window is unknown rather than zero.
- `reward-changes-YYYYMM-raw`: fallback change-log-only assets with SHA-256
  manifests when the day's baseline cap would otherwise discard a reward
  diff. The large reward/book snapshots remain subject to that cap.
- `reward-watcher-state`: timestamped `snapshot-<stamp>.json.gz` operational
  cache assets. They hold the watcher's logical comparison state, written only
  after any capture dispatch succeeds; they are not evidence and have no
  manifest. The newest ten are kept so an interrupted upload cannot remove the
  previous recovery state.
- `reward-change-captures-YYYYMMDD-raw`, one release per UTC day of the window
  start: per window, `<pilot_id>.tar` with the whole data directory, including
  the derived config under `configs/`, and `<pilot_id>.json` with per-file
  hashes. Windows captured before the daily releases began are in
  `reward-change-captures-raw`. A completed 60-minute shard is about 67 MB and
  a shard skipped at roster freeze about 38 MB, so 24 dispatches a day store
  0.9 to 1.6 GB a day.
- `public-postchange-20261123-raw` and
  `pmdata-exploratory-20261105-raw`: preserved historical raw shards and PMData
  files. PMData raw data are not redistributable; keep the repository private.

The previous reward snapshot used for diffing lives in the public repository's
Actions cache (`reward-snapshot-*`), not in git. On a cache miss, the watcher
first restores the logical state from `reward-watcher-state`. The raw-baseline
fallback exists only for the one-time archive cutover, while the archive
watcher is still overlapping; afterwards the logical state release prevents a
post-dispatch raw baseline from being mistaken for the watcher state.

## Operating

- Start a capture by hand: Actions > Capture reward-change window > Run
  workflow, with `window_minutes` 30-60. The window starts at dispatch.
- Pause everything: disable `reward-watch-chain.yml`, `reward-watch-watchdog.yml`, `reward-watch-backup.yml` and `reward-watch.yml` in the Actions tab first, then cancel any active chain or watchdog runs.
- Rotate the data credential: create a fine-grained token limited to
  `diegourda/polymarket-liquidity` with Contents read/write, then replace
  the public repository's `DATA_REPO_TOKEN` Actions secret.
- Failures: watcher and capture failures dispatch `devin-wake` to the private
  data repository, whose receiver opens the issue; the watcher comments on its
  open failure issue instead of opening another.
