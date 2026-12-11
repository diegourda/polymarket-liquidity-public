# Owner decisions of 11 December 2026: collection, exclusions and design

**Mode:** dated record of the decisions the repository owner gave in chat on 11 December 2026 UTC, in three rounds. Each decision is stated in the owner's words or as the recommendation the owner accepted. **No reward-change event outcome data were opened** for any of them. No registered parameter of the [27 November identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) changes. Gate 0 and Gate 2 remain **OPEN**. This record authorises no outcome read.

**What the owner decided on:** a read-only triage of open decisions (a chat handoff of 11 December, not a repository file), the [collection accounting audit](../audits/2026-12-11-stacked-collection-accounting.md) and the [adversarial review](../audits/2026-12-11-stacked-adversarial-review-proposed.md).

## Round 1 — after the triage

The triage listed 17 decisions, each with options and a recommendation. The owner answered: "take its recommendations on all 17 except these", and gave five decisions in his own words. He added: "nothing gets unblinded until decision 1 has its own record".

| # | Subject | Decision | Carried out |
|---|---|---|---|
| 1 | Target, cluster unit and sample close | Owner: "(b), and make day-clustered the co-primary interval, since 40 brackets over 14 days is really 14 clusters". Option (b) keeps the registered estimate and interval and adds, by a new pre-outcome record, a sample-closing rule, a day-clustered interval and a target in days. | [Sample-close and inference record](2026-12-11-stacked-sample-close-and-inference.md) |
| 2 | Blind eligibility count | Owner: "approve now, private metadata only, run it first". | Accounting audit, section 3 |
| 3 | The 4 December 08:45 window | Owner: "(b), exclude and disclose, keep the receipt counts in the paper as validation". | "Excluded windows" below |
| 4 | Uncommitted literature work in the shared checkout | Accepted: one pull request from a new branch on `main`. | Not here. It belongs to the literature work. |
| 5 | Citation-audit proposals | Accepted with conditions. Give the proposed claim rows the next free ids. Drop or cite `mackinnon2018`. Correct "David" to "Doruk" Cengiz in L49. Read the full texts before submission, and before the placebo and small-cluster sentences enter the manuscript. | Not here |
| 6 | A second, small-sample interval | Accepted: pre-specify a labelled secondary report in the record of decision 1. | The sign-flip check of the sample-close and inference record |
| 7 | Claim rows LIT-16 to LIT-20 | Accepted. LIT-16 and LIT-19 stay PROPOSED until the journal texts are read. LIT-17 and LIT-18 are held. LIT-20 is held until the rate-limited half of the search is run again. | Not here |
| 8 | Ranked sources L69 to L77 | Accepted. Adopt the four treatment classes. Cite the peer-reviewed sources (L69, L70 and L72, with L10 and L16) and L71 as a working paper. Add the proposed L48 limitation note and the LIT-13 source update. | Not here |
| 9 | Gate 0 independent review | Owner: "(c) review agent now, human before submission, skip the follow-up email since they ghosted". | Not yet. The agent that wrote the audits cannot be that reviewer. |
| 10 | Data rights | Owner: "(a) only, polymarket won't answer". | "Data rights" below |
| 11 | Gate 2 record | Accepted: record an interim direction now, then commission the Gate 2 packet. | "Interim direction" below. The packet is not written. |
| 12 | Lifecycle, news and interference screen | Accepted: a rule-based screen on stored lifecycle and metadata fields, plus a dated news rule. | Not yet. No procedure is written. |
| 13 | Open items of the 8 and 11 December records | Accepted. (a) A builder design note and a named independent reviewer, after decisions 1 to 3. (b) The check of the 11 December rules against the card is part of the adversarial review. (c) The two readings that record made itself (rule 1 item 8; amendment A item 4) are confirmed as written. (d) The legacy windows of 26 and 27 November are left to the builder's metadata check. | (c) is recorded by this row. (a) Not yet. (b) The review did not check the rules one by one, so that check is still open. (d) The accounting audit finds that no legacy window can contribute a market. |
| 14 | Stop rules and analysis-plan index | Accepted: commission both. | [Stop rule](2026-12-11-stacked-stop-rule.md). The index is not written. |
| 15 | Engineering base | Accepted: a Linux test-and-lint workflow and a compile route for the manuscript. | Not yet |
| 16 | Stale documents | Accepted: bring them up to date, with a new owner brief, the capture-budget text, the MEAS-06 quoting fix and one gate vocabulary. | Not yet |
| 17 | Timestamp and ledger | Accepted: a third-party timestamp of the card and decision records before any read; name who keeps the policy ledger current during collection. | File hashes are in the sample-close and inference record. No external deposit yet. No keeper is named. |

## Round 2 — after the accounting audit and the review

The owner's message, in full:

1. "Capture hours. Extend polling and captures to every poll, all day UTC. Raise the storage cap first so captures never stop silently. Open this as its own PR in the public repo and do it first, since missed brackets cannot be recaptured."
2. "Design. Keep the stacked card and the ±24 h rule. Draft a new identification card for a watcher-snapshot design, and record it before anyone opens those books."
3. "Decision 1 record. Re-base the target on contributing windows, not brackets. Make the day-clustered interval co-primary, add a sign-flip check, and state that the placebo rule uses the day-clustered interval."
4. "Stop criteria. Write a dated stop rule in contributing windows, distinct days and themes."
5. "Gamma archive. Approved, whitelisted read of the five metadata fields only."
6. "PMData variance. Skip it."
7. "Commit. One PR with both audits, the scripts moved into `scripts/` with tests, the STATUS.md entry and a dated record of today's decisions, including the 4 December exclusion. Delete the temp reward tables afterwards."
8. "30 November window. Exclude it from every count, because a venue-wide cut leaves no untouched comparators."

He closed with: "Gate 0 and Gate 2 stay open."

| # | Carried out in |
|---|---|
| 1 | Pull request #40 and its record `research/decisions/2026-12-11-capture-every-poll-all-day.md` |
| 2 | [Draft watcher-snapshot card](../identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md). The registered text of the stacked card is unchanged. |
| 3 | [Sample-close and inference record](2026-12-11-stacked-sample-close-and-inference.md) |
| 4 | [Stop rule](2026-12-11-stacked-stop-rule.md) |
| 5 | Accounting audit, addendum; `scripts/blind_metadata_fetch.py --gamma` |
| 6 | Nothing is done. Section 8 of the accounting audit stays a proposal that was not taken up. |
| 7 | The pull request that carries this record |
| 8 | "Excluded windows" below; `configs/stacked/window_exclusions.json` |

## Round 3 — four choices for the records

Before writing the records the agent asked four questions and showed the settings evidence for each. The owner chose:

1. **Stop rule and sample close: "8 weeks, 24/12/8".** First read at 40 contributing cut windows on at least 20 UTC days. Stop date 5 February 2027: stop the stacked study unless it holds at least 24 contributing windows, on at least 12 UTC days, in at least 8 themes. Interim check 8 January 2027: stop early if fewer than 8 windows or fewer than 5 days.
2. **Two co-primary intervals: "Both must exclude zero".**
3. **Venue-wide brackets: "25% rule, both directions".** Exclude any window whose bracket shows the total displayed rate over all rewarded markets changing by 25% or more, up or down. It applies to past and future windows.
4. **Themes: "Gamma event family".** The stop rule counts registered Gamma event families. No new grouping is defined.

## Excluded windows

Both windows below, and every window the venue-wide rule excludes, are out of the stacked sample and out of every count of it. The list is in `configs/stacked/window_exclusions.json`. The accounting script reads it. The panel builder must read it too, and must apply the venue-wide rule.

### 4 December 08:45 UTC, `rwc-20261204T0845Z-r47300272564-1`

- **What was read.** The public fills of this window were used to validate settlement-receipt matching: transaction hash, token id, side, size and price of 1,244 fills ([`docs/POLYGON_FILLS.md`](../../docs/POLYGON_FILLS.md), validation dated 6 December 2026).
- **Why it matters.** The window is a targeted capture window of this study, so those rows are post-change data. That record says no study outcome was computed from them. The repository cannot prove it.
- **Decision.** The window is excluded. The receipt counts stay in the manuscript as validation of the receipt matcher. They are not study results.
- **Still to do.** The manuscript sentence that no outcome data were opened must name this exception.

### 30 November 09:55 UTC, `rwc-20261130T0955Z`

- **Decision.** Excluded by the owner's decision 8 of round 2.
- **Settings evidence.** Between `L` (29 November 21:47) and `t0` (30 November 09:54) the total displayed rate over all rewarded markets fell from $202,548 to $99,370 a day, a fall of 50.9%. Markets listed at both polls lost $41,757 a day in cuts and gained $8,426 in increases. Markets that entered or left the list account for a further net fall of $69,846. The bracket holds 257 large cuts, 75 large increases and 206 rule changes.
- **Weight in the audit.** This window held 20 of the 21 eligible cut events.

### The venue-wide rule

- **Rule.** Take the sum of the registered `rate_per_day` over every market on the rewarded list, at `L` and at `t0`. A window is venue-wide when that sum changes by 25% or more of its value at `L`, up or down. Exactly 25% counts.
- **Source.** Reward tables only. No outcome is used.
- **Code.** `venue_wide` in `scripts/blind_collection_accounting.py`, tested in `tests/unit/test_blind_collection_accounting.py`.
- **History.** Five of the 76 stored poll pairs up to 11 December 14:15 UTC meet the rule. The largest change below the threshold is 21.9%.

| Bracket (UTC) | Total displayed rate ($/day) | Change | Cuts and increases in markets listed at both polls ($/day) | Entries and exits ($/day) |
|---|---|---|---|---|
| 29 Nov 21:47 → 30 Nov 09:54 | 202,548 → 99,370 | −50.9% | −41,757 and +8,426 | −69,846 |
| 2 Dec 15:38 → 20:48 | 130,463 → 349,388 | +167.8% | −14,092 and +223,243 | +9,774 |
| 2 Dec 20:48 → 3 Dec 14:42 | 349,388 → 107,834 | −69.1% | −21,415 and +8,469 | −228,609 |
| 6 Dec 14:15 → 19:15 | 104,413 → 265,477 | +154.3% | −4,404 and +7,117 | +158,350 |
| 6 Dec 19:15 → 7 Dec 01:15 | 265,477 → 94,525 | −64.4% | −14,110 and +6,069 | −162,911 |

- Only the first bracket was captured. Among the brackets of the other 21 captured targeted windows the largest change is 8.9%.
- **Limits.** The rule looks at one bracket at a time, so a change spread over adjacent brackets is not caught. Four of the five brackets are driven by markets entering or leaving the rewarded list, or by a large rise that is reversed at the next bracket. What those programs are is UNKNOWN in the project record.

### Counts after the exclusions

At the 11 December 14:15 UTC poll, under the registered ±24 h settings screen and before any lifecycle, book-support or cost-support screen:

| Quantity | Before the exclusions | After |
|---|---|---|
| Completed targeted windows that can be used | 19 | 18 |
| Contributing cut windows, upper bound | 2 | 1 |
| Eligible cut events, upper bound | 21 | 1 |
| Gamma event families of those events | 9 | 1 |
| UTC days of those windows | 2 | 1 |
| Eligible increases | 0 | 0 |

## Private metadata that was read

- **Round 1, decision 2.** Reward tables, change logs and poll manifests; shard manifests; from each capture tar the frozen roster and the window config; `capture.yml` run metadata. Details are in section 1 of the accounting audit.
- **Round 2, decision 5.** The Gamma archive of each of the 32 capture shards. Each archive was hash-checked against its shard manifest and reduced in memory to one registered metadata-eligibility result per condition id. That result uses five fields: `active`, `closed`, `outcomes`, `feesEnabled` and `volume24hr`. No other field of a Gamma market object was kept, printed or written.
- **Never read.** Watcher book snapshots, capture books, quotes, trades, fills, raw frames, run manifests and `STOP.json`.
- **Code.** `scripts/blind_metadata_fetch.py`, tested in `tests/unit/test_blind_metadata_fetch.py`.

## Data rights

The owner's decision is "(a) only, polymarket won't answer". Option (a) extends the existing owner-scoped position to the collection that has run since 25 November 2026.

- **Scope added.** The reward watcher (the reward table and one book snapshot per rewarded token at each poll, at every hour once pull request #40 is merged) and the watcher-triggered capture windows; and internal analysis of those data.
- **Conditions, unchanged.** Free, public, read-only access. Internal analysis only. No redistribution of raw data. No relaxation of rate limits or terms.
- **What this is.** An owner scope decision in the line of the [21 November sign-offs](2026-11-21-gate0-owner-signoffs.md) and the [scope-widening decision](2026-11-21-src015-scope-widening.md). It is not written permission from the venue and not a legal determination. The owner chose not to ask the venue.
- **Open point for the owner.** Each capture dispatch opens a public `reward-change` issue that lists condition ids with their reward terms before and after. On 11 December there were 26 such issues with 2,315 table rows, and all-day capture will add up to 24 issues a day. Whether that list should stay public is not decided here.

## Interim direction

Until a Gate 2 record says otherwise, the stacked reward-change study of the 27 November card is the working design. Studies S1, S2 and S3 of decision D3 in `research/STATUS.md` are parked: no work is planned on them. The watcher-snapshot card of this date is a draft of a second candidate design and is not registered.

This is a direction for work. It is not a Gate 2 decision, and Gate 2 stays **OPEN**. The Gate 2 packet is still to be written. It must also dispose of the August and November designs and of the open question on 100 passive shares.

## Limits and independence

- The owner made every decision. The agent that wrote the two audits also wrote this record and the records it points to. Independence is limited (AGENTS.md §1).
- The triage is not a repository file. Its 17 items are restated in the table above from the chat handoff.
- Rows marked "Not here" or "Not yet" are accepted decisions with no work done in this pull request.
