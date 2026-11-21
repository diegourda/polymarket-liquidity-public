# Polymarket liquidity research

Self-contained Python 3.11+ research collector comparing advertised maker/taker
fee parameters with quoted spreads, depth and recent trades. No auth, trading,
wallet connection or credentials required. This is not a causal fee study.

## Run

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pmliq collect --top 50 --trade-limit 100
.venv/bin/python -m pmliq analyze --horizon-minutes 2
.venv/bin/python -m pytest -q
.venv/bin/ruff check pmliq tests
```

Run from this directory (no installation framework needed). Outputs are
append-only gzip CSV partitions under `data/`, ignored on code branches.
Analysis writes `reports/first_read.md`. Repeated collections are required for
forward mids; analysis deduplicates overlapping recent-trade windows. Use
`--data-dir PATH` for both commands and `--output PATH` for analysis.

## Public endpoint mapping (probed 2026-11-21 UTC)

* Gamma `GET /markets?active=true&closed=false&order=volume24hr&ascending=false&limit=N`
  at https://gamma-api.polymarket.com: 200, active top daily-volume markets,
  token IDs, feesEnabled, makerBaseFee/takerBaseFee and feeSchedule.
* CLOB https://clob.polymarket.com `GET /markets/{conditionId}`: 200,
  maker_base_fee/taker_base_fee. `GET /fee-rate?token_id=...`: 200,
  `base_fee`. `GET /fee_rate_bps?token_id=...`: 404 (not used).
* CLOB `GET /book?token_id=...`: 200; bids/asks may be reverse-sorted,
  so best prices are explicitly max/min. Both outcome books are sampled.
* https://data-api.polymarket.com `GET /trades?limit=1` and
  `/trades?market={conditionId}&limit=5`: **410, v1 retired**.
  `GET /v2/trades?condition={conditionId}&limit=N`: **200**, `data` array,
  snake_case fields, pagination metadata. `/v2/trades?market=...`: **400**
  explicitly requests `condition` (or condition_id/conditionId) instead.
  Filter results are validated against requested condition.
* CLOB `/trades?market=...`: **401**, requires auth; `/live-activity?market=...`:
  **404**. Neither is used. Data API `/v2/` root is 404, not a discovery endpoint.

Sequential requests pause at least 0.15s (`--interval` configurable), timeout
after 25s and retry transport errors/429/5xx up to three attempts with backoff.
Individual config/book/trade failures are logged and skipped, not converted to
zero fees/depth. Gamma discovery failure or no collected quotes fails the run.
Books, fees and fills are not atomic snapshots. Fee fields are base parameters;
`feeSchedule.takerOnly` and nonlinear schedules preclude treating them as actual
maker vs taker charges.

## Schema and research handoff

**[docs/LOG_FORMAT.md](docs/LOG_FORMAT.md)** documents every column, type, units,
keys, timestamp semantics, data-branch layout, deduplication and time joins for
the Quant Research Bot. Prices are 0–1; fees are advertised bps; depth/size are
outcome shares. The report states sample coverage and unmatched proxy counts.

## Schedule and data branch

`.github/workflows/collect.yml` ships **workflow_dispatch only**. The 30-minute
cron is commented out pending the **Phase 2 acquisition scope decision** in
Diego's existing research project. Do not enable recurring collection or run
additional manual acquisition until that scope is approved. The local cron
below is a dormant example, not an installed schedule.
After approval and code merge to main/default branch, enable Actions and allow the
workflow contents write permission. GitHub cron is best-effort, not exact.
It checks out code from main, restores data from the separate `data` branch,
collects, and commits **only data/** there (creates an orphan branch if absent).
Main stays code-only; no secrets beyond the built-in GITHUB_TOKEN are needed.
Concurrency serializes this workflow's data pushes; external data writers may
cause a safe non-fast-forward failure (never force-push). Workflow execution
has not been tested on GitHub. No data is pushed during initial development.

To retrieve data without changing code branches:

```sh
git fetch origin data
git archive origin/data data | tar -x
python -m pmliq analyze
```

Local cron alternative (adjust absolute path; log rotation is your responsibility):

```cron
*/30 * * * * cd /home/ubuntu/repos/polymarket-liquidity && .venv/bin/python -m pmliq collect >> collect.log 2>&1
```

Tests are offline fixtures covering book parsing, empty/crossed/error cases,
trade keys, time-aligned metrics, append-only storage and retries. Initial real
samples stay local in ignored data/; the committed report summarizes them.

Logger 0.2.0 adds full L2 snapshot JSON, observed fee-regime changes, gap markers,
per-run health/coverage and market/rewards/resolution metadata. Previously
observed markets continue to be queried until Gamma reports resolved.
`--expected-seconds` (default 100, matching the approximate pilot run cadence)
controls gap marking, not scheduling. If a future approved schedule uses
30-minute polling, explicitly set `--expected-seconds 1800`. See LOG_FORMAT.md for
all additional columns and unavailable fields. Actual per-fill fees/rebates
are not present in public trades: derived base bps are explicitly flagged and
never treated as actual paid fees. Optional read-only own trades require
POLY_API_KEY, POLY_API_SECRET, POLY_API_PASSPHRASE and POLY_ADDRESS; absent
credentials skip this path. Authentication is unverified without credentials.
Default analysis uses public fills only, avoiding own/public double counts.
