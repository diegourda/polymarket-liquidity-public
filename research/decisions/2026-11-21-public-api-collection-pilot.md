# Public read-only API collection pilot — 2026-11-21

**Disposition:** Approved by the user (Diego) on 2026-11-21 for this pilot only.
**Question put to the user:** May the project run a small, free collection pilot on Polymarket's public read-only APIs, recorded as a new decision in `research/decisions/`?
**Answer recorded:** "yes" (2026-11-21 11:14 UTC).
**Collector:** `pmliq` package in this repository (`python -m pmliq collect`), run by `.github/workflows/collect.yml`.

## What this decision authorizes

A bounded, unauthenticated collection of public market data from these documented endpoints:

| Source | Endpoint | Fields used |
|---|---|---|
| Gamma API | `GET /markets`, `GET /events` | market and event identifiers, category/tags, lifecycle and resolution fields, reward parameters |
| CLOB API | `GET /markets/{condition_id}`, `GET /fee-rate`, `GET /book` or `POST /books` | fee settings, order-book snapshots with `hash` and `timestamp` |
| Data API | `GET /v2/trades?condition=...` | public trades |
| Orderbook subgraph | public GraphQL endpoint, read-only, only if reachable with no account or API key | on-chain fill events (maker, taker, fee) |

Limits:

- **Duration:** at most 72 hours, ending no later than 2026-11-24 12:00 UTC (`PILOT_END_UTC`). Jobs after that time exit without collecting.
- **Schedule:** one GitHub Actions job per hour, each collecting for about 15 minutes. Book snapshots every 30 seconds within a job; trades every 60 seconds; fees and metadata once per job.
- **Sample:** a fixed roster built once by rule before any fills are examined: up to 40 zero-fee markets by 24-hour volume, each matched to the fee-enabled market in the same category with the nearest 24-hour volume. A shortfall below 30 pairs is recorded, not filled by relaxing the rule.
- **Cost:** zero. GitHub Actions free minutes only (about 1,150 of the 2,000 monthly private-repository minutes). No accounts, subscriptions, credentials, wallets, cloud services or spending.
- **Rate:** within documented public rate limits, with backoff on errors.
- **No orders, no authenticated endpoints, no own-account data.**

## What it does not authorize

- Any collection after the end date, any expansion of the roster, or any other source.
- Authenticated (L2) access, including own-fill collection.
- Any change to Gate 0, treatments, comparisons, outcomes or identification. The pilot is a data-feasibility check. Gate 0 remains OPEN.
- Publication or redistribution of collected data.

## Storage and the raw-data rule

`AGENTS.md` keeps raw data out of Git. Collected files go to the separate `data` branch only, never to `main`. This is a deviation the user accepted by approving a GitHub Actions pilot with no other infrastructure. Snapshots store top of book, depth bands, hash and timestamp, with full book levels on every fifth snapshot, to keep the branch small. The four pre-decision runs collected on 2026-11-21 before this record existed are already on that branch and are labeled as such in the run logs.

## Open items

- **SRC-015 (Terms of Use) stays open.** Polymarket's Terms restrict automated access and access to Data by Capital Market Clients without written agreement, and the project has no written permission on record. The user's "yes" approves this small, free pilot. It is not a ruling on the Terms, and whether the project is a Capital Market Client affiliate is still a fact only the user can supply.
- Subgraph reachability without an account is **UNKNOWN** until checked.
- Coverage, gap rate, and bytes per job are **UNKNOWN** until measured. The run logs record them.
