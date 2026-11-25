# Unattended collection on GitHub Actions

Collection runs on GitHub Actions with no Devin session attached. Devin is
woken only by an issue labelled `devin-wake`, which a workflow opens when it
fails.

## Workflows

| Workflow | Trigger | What it does | Billed minutes |
|---|---|---|---|
| `reward-watch.yml` | cron `15 8-11 * * *` and `15 1,5,14,19 * * *` (UTC), or manual | Polls `/rewards/markets/current` (all rewarded markets, ~8,500), diffs reward terms against the previous poll, saves the raw reward table and one public book snapshot per rewarded outcome token (~17,000 tokens, top 20 levels per side) | ~2 per poll, ~480 per month |
| `capture.yml` | dispatched by the watcher, or manual | Freezes a fresh roster, then runs the continuous collector for one window of at most 120 minutes inside the 08:00-12:30 UTC band | window + ~20 per capture |
| `collect.yml` | manual only | The 21-23 Nov pilot collector. Its 15-minute schedule is removed because idle gate ticks still bill a minute each | 0 when idle |

## Budget: free allowance only

The repository is private, so Actions minutes come from the account's free
monthly allowance. Nothing here may bill overage.

- `capture.yml` checks two limits before installing anything, using
  `pmliq/actions_minutes.py`: month-to-date minutes for the whole repository
  plus the planned window must stay under `budget_ceiling_minutes` (1,800),
  and `capture.yml`'s own minutes must stay under a paced share of
  `monthly_capture_minutes` (1,200, about 20 hours): the budget accrued so
  far this month plus one window, so a busy first week cannot spend the
  month. Windows are at most 120 minutes, about 8 captures a month, roughly
  one every 3-4 days. If either limit would be exceeded, the run skips.
- The watcher runs the capture-budget check before dispatching, so a spent
  budget costs no extra runner start.
- Each job is counted rounded up to a whole minute, as GitHub bills it; a job
  still running counts as 360 minutes. The workflow token cannot read the
  account billing API, so other repositories' usage is UNKNOWN; the 1,800
  ceiling leaves 200 minutes of the 2,000-minute free tier for them.
- Expected month: ~480 watcher + up to 1,200 capture = ~1,680 minutes. The
  original 24 hours of capture a month was cut to 20 to pay for the
  per-poll book baselines.

## Reward-change semantics

`pmliq/reward_watch.py` compares, per `condition_id`, the summed
`rate_per_day` of the market's `rewards_config`, `rewards_max_spread`,
`rewards_min_size` and `total_daily_rate`. A re-issued config with the same
terms (new `start_date`, new id) is not a change. Every change is written,
with both poll times, to `changes-<stamp>.json.gz` in the baseline release.
Daily rates drift by $1-3 between polls seconds apart, so a change is
**material** when the max spread or min size changes, or the daily rate
moves by at least $5 (the 24-25 Nov changes, e.g. 100→90 and 385→365,
all qualify). The flag only decides alerting, not what is stored.

A poll alerts when at least one market changes materially (`min_changed`), or any market in
`configs/watch/reward_watchlist.json` (optional, `{"condition_ids": [...]}`)
does. An alert inside the band, with no capture running and capture budget
left, opens a `reward-change` issue with the diff and dispatches
`capture.yml`. Outside the band the change is recorded in the run artifact
and the raw baselines only.

Timing is coarse: a change happened at an unknown time between two polls
(one hour apart inside the band), and a capture starts at dispatch, so the
pre-change baseline is the previous poll's book snapshot, not continuous data.
The band comes from the dispatcher's observation that changes so far landed
about 08:20-11:30 UTC; it is a scheduling default to revisit with data.

## Storage

Raw data never goes to git. Following
`research/decisions/2026-11-21-post-pilot-raw-data-storage.md`, it goes to
private release assets with SHA-256 manifests:

- `reward-baselines-YYYYMM-raw`: per poll, `rewards-<stamp>.json.gz`
  (~0.4 MB), `books-<stamp>.json.gz` (~4.3 MB), `changes-<stamp>.json.gz`
  and `manifest-<stamp>.json`.
  About 1.1 GB a month; uploads stop when the release reaches
  `raw_cap_bytes` (2 GB). The book file lists rewarded markets that
  `/sampling-markets` gave no tokens for (98 of 8,536 on 25 Nov) and tokens
  with no book; neither is filled in.
- `reward-change-captures-raw`: per window, `<pilot_id>.tar` with the whole
  data directory, including the derived config under `configs/`, and
  `<pilot_id>.json` with per-file hashes.

The previous reward snapshot used for diffing lives in the Actions cache
(`reward-snapshot-*`), not in git.

## Operating

- Start a capture by hand: Actions > Capture reward-change window > Run
  workflow, with `window_minutes` 30-120. The window starts at dispatch.
- Pause everything: disable `reward-watch.yml` in the Actions tab.
- Failures: every workflow opens a `devin-wake` issue on failure; the watcher
  comments on its open failure issue instead of opening another.
