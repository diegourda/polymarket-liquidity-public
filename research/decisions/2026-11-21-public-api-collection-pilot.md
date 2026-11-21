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

- **Window:** 2026-11-21 12:00 UTC to 2026-11-23 12:00 UTC (48 hours). This keeps one rule regime: after the 20 November maker-tier cutover and before the staged ExchangeV3 rollout (23 November 13:30 UTC). Jobs outside the window exit without collecting.
- **Schedule:** one GitHub Actions job per hour that collects for 30 minutes. Within a job: WebSocket book events, a `POST /books` checkpoint every 60 seconds (every 15 seconds if the WebSocket fails), trades every 30 seconds per market, and fees and Gamma metadata once per job.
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

`AGENTS.md` keeps raw data out of Git. Collected files go to the separate `data` branch only, never to `main`. This is a deviation the user accepted by approving a GitHub Actions pilot with no other infrastructure. Book data keeps the top 20 levels per side, gzipped, under the 2 GB cap. The four pre-decision runs collected on 2026-11-21 before this record existed are already on that branch and are labeled as such in the run logs.

## Open items

- **SRC-015 (Terms of Use) stays open.** Polymarket's Terms restrict automated access and access to Data by Capital Market Clients without written agreement, and the project has no written permission on record. The user's "yes" approves this small, free pilot. It is not a ruling on the Terms, and whether the project is a Capital Market Client affiliate is still a fact only the user can supply.
- Coverage, gap rate, and bytes per job are **UNKNOWN** until measured. The run logs record them.
