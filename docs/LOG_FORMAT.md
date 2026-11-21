# Research log contract (v1)

Files: `data/{fees,quotes,fills}/date=YYYY-MM-DD/<run_id>.csv.gz` on the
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
log is retained; finer depth reconstruction is impossible.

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
Window capped at --trade-limit, default 100; no pagination, historical backfill,
or guarantee of complete trade coverage. Collection time is not execution time.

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
