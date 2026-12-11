# Collection: poll and capture at every hour, all day UTC — 2026-12-11

**Disposition:** Operational collection change decided by the repository owner on 11 December 2026: "Extend polling and captures to every poll, all day UTC. Raise the storage cap first so captures never stop silently." It changes no registered research parameter of the [stacked reward-change identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md). Thresholds, the 60-minute window, roster sizes, comparator rules, eligibility screens, minimums and inference are unchanged. No outcome data were opened. Gate 0 and Gate 2 remain **OPEN**.

## Problem

Captures were dispatched only at the four polls between 08:00 and 12:30 UTC. A settings-only count over all rewarded markets on 6–10 December found:

- 209 large rate cuts pass the registered ±24 h settings screen;
- 201 of them fall in poll brackets outside the band;
- 192 fall in the two brackets that end at 19:15 and 01:15 UTC.

The count is in the collection accounting audit of 11 December (`research/audits/2026-12-11-stacked-collection-accounting.md`, in the companion research PR). A bracket that is not captured cannot be recaptured. The band was a scheduling default taken from changes seen on 23–25 November. It is not a registered parameter.

## Decision

1. **Polls.** The watcher polls at minute 15 of every hour, all day UTC (`pmliq/watch_schedule.py`, `POLL_HOURS`). Before, it polled at 01:15, 05:15, 08:15 to 11:15, 14:15 and 19:15.
2. **Captures.** The event template has no capture band (`capture_band_utc: null`). Every poll with at least one capture-eligible rate event dispatches a 60-minute window. Each of the 46 poll pairs of 6–11 December held at least 47 such events, so in practice every poll dispatches.
3. **Storage, raised first.** Two limits would have stopped collection.

   | Limit | State on 11 December | At 24 polls a day | Change |
   |---|---|---|---|
   | GitHub: at most 1,000 assets per release | Monthly baseline release, 4 assets per poll, 248 assets | Full after 188 more polls, about 8 days. A 31-day month needs 2,976 assets. | One baseline release per UTC day, `reward-baselines-YYYYMMDD-raw`: 96 assets a day |
   | The same limit | One capture release, 2 assets per dispatch, 64 assets | Full after about 20 days | One capture release per UTC day, `reward-change-captures-YYYYMMDD-raw`: at most 48 assets a day |
   | Project cap `raw_cap_bytes`: 2 GB per monthly baseline release | 291 MB after 62 polls | About 113 MB a day, 3.5 GB in 31 days | New key `baseline_release_cap_bytes`: 1 GB per daily release, about nine times a day of hourly polls |

4. **No silent stop.** When the cap blocks a poll's baselines, that poll dispatches no capture. The watcher used to write only a workflow warning. It now also sends a `devin-wake` alert.
5. **Backup dispatcher.** Its cron covers every hour.

`raw_cap_bytes` stays at 2 GB. The collector validates it for each capture window (`pmliq/pilot_config.py`).

Old releases stay as they are. Nothing is moved or deleted. `capture.yml` looks for a poll's files in the daily release first and in the monthly release second, so the first window after the change finds its previous poll.

## Consequences

1. **Bracket width.** Poll brackets become 60 minutes wide at every hour. On the regular schedule of 6–11 December they were one to six hours wide. Before 6 December polls were irregular and brackets were up to 1,259 minutes wide.
2. **Screen resolution.** The registered ±24 h settings screen now sees 24 poll pairs a day, not 8. A rate that moves and moves back between two sparse polls was invisible before and can be seen now. Windows before and after this change are therefore screened at different resolution. The rule itself is unchanged. How the two periods are reported belongs in the pre-outcome record on the sample close.
3. **Storage volume.** A completed 60-minute shard is 64 to 72 MB (17 windows of 6–11 December). A shard skipped at roster freeze is about 38 MB. Twenty-four dispatches a day store 0.9 GB a day if every one is skipped and 1.6 GB a day if every one completes, so up to about 50 GB a month of private release assets. GitHub states no limit on the total size of a release.
4. **Venue load.** Polls go from 8 to 24 a day. The watcher's requests stay sequential and 0.2 seconds apart, so at most 50 per 10 seconds. The documented limits are 500 per 10 seconds for `/books` and 300 for `GET /rewards/markets/current`. Capture windows run at more hours, each with unchanged pacing.
5. **Public issues.** Each dispatch opens a `reward-change` issue in the public repository with the diff table. That becomes up to 24 issues a day. Whether the table stays public belongs in the data-rights record.
6. **Releases.** The private repository gains two releases, and two tags, a day.
7. **Data rights.** The owner's decision of the same date extends the owner-scoped internal-use position to the watcher and capture collection. Its record is in the companion research PR.

## Sources

- GitHub Docs, "About releases", section "Storage and bandwidth quotas": at most 1,000 assets per release, each file under 2 GiB, no limit on the total size of a release. <https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases>, accessed 11 December 2026.
- Polymarket Documentation, "Rate Limits". <https://docs.polymarket.com/quickstart/introduction/rate-limits>, accessed 11 December 2026.
- Asset counts and sizes: release asset lists of the private data repository, read on 11 December 2026 at 17:49 UTC. Names, sizes and hashes only.

## Verification and limits

- `tests/test_reward_watch.py`: 33 passed. The tests cover the hourly slots, the roll-over at midnight, the absent band and the workflow text.
- The changed workflow steps were run locally against a stub of the `gh` CLI. Four store cases: a new day, a second poll of a day, a poll two seconds before midnight, and a reached cap. Five lookup cases: the cutover, the same day, across midnight, an old poll, and a missing poll, which fails with an error. Three uploads: two dated shard ids and one without a date. All behaved as described above. The stub scripts are not committed.
- The workflows were **not** run on GitHub. A run from the branch would write to the production releases.
- A running polling chain keeps the poll hours it loaded at start. After the merge it uses the old hours until its next handoff, at most 5 hours 20 minutes later. The backup dispatcher uses the new hours from the first minute 16 after the merge. To switch at once, cancel the active `reward-watch-chain.yml` run. The backup workflow restarts it.
- The one-time raw-baseline fallback in `reward-watch.yml` inspects every `reward-baselines-*` release. With daily releases that list grows by one a day. The fallback runs only when no watcher-state snapshot can be read.

## Rollback

Restore `POLL_HOURS`, set `capture_band_utc` to `["08:00", "12:30"]` and restore the backup cron. The daily releases stay valid, and the lookup finds both kinds.
