# Research log contract (v1)

Files: `data/{fees,quotes,fills,fee_regimes,markets,gaps,runs}/date=YYYY-MM-DD/<run_id>.csv.gz` on the
**data branch**, not main. Local runs use the same layout. UTF-8 gzip CSV with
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
