# Polygon settlement fills

`pmliq.polygon_fills` matches public Polymarket trade rows to Polygon transaction receipts and decodes exchange settlement batches. It recognizes:

- CTF Exchange V2 `0xE111180000d2663C0091e4f400237545B87B996B`
- Neg Risk CTF Exchange V2 `0xe2222d279d744050d28e00520010520000310F59`
- Protocol V2 ExchangeV3 `0xe3333700cA9d93003F00f0F71f8515005F6c00Aa`

All three emit the same `OrderFilled`, `OrdersMatched` and `FeeCharged` event signatures. `OrdersMatched` explicitly identifies the taker order hash and taker wallet. The aggregate taker `OrderFilled` immediately precedes it; earlier passive `OrderFilled` legs whose indexed counterparty is that wallet are the maker legs. The indexed `maker` field in `OrderFilled` is the wallet that signed each order, so on the aggregate taker leg it is the taker wallet, not a maker-role claim.

## Quantities and fees

Amounts remain in raw six-decimal exchange units. For the aggregate taker order:

- The aggregate `takerAmountFilled` is the asset the taker receives: shares for a BUY or gross collateral for a SELL.
- The aggregate `makerAmountFilled` is the offered input. In a mint or merge route some input can be returned unspent, so it is not always executed shares or executed collateral cost.
- The loader reconstructs `matched_shares_raw` and `matched_consideration_raw` from the passive legs and balances them against the aggregate output. Public-trade matching uses those execution amounts, not the unadjusted offered input.
- Public trade `size` and `price` are gross quantity and gross price. They do not include the chain fee.
- The per-order `fee` field is the payer-level charged amount in raw exchange units. BUY fees are collateral paid in addition to gross cost; SELL fees are deducted from gross proceeds.
- `FeeCharged` names the receiver, not the payer. The loader uses it only as an accounting check: the sum of `FeeCharged` amounts in a batch must equal the sum of the batch's per-order fee fields.

ExchangeV3 token ids are PositionManager position ids, not Conditional Tokens ERC1155 ids. The public trade API and the exchange event still use the same id, so exact token matching is valid, but crosswalks must not treat those ids as legacy CTF position ids.

## Usage

Input CSV needs `transaction_hash`, `token_id`, `side`, `size` and `price` columns:

```bash
.venv/bin/python -m pmliq.polygon_fills fills.csv matches.jsonl
```

The default endpoint is PublicNode's keyless Polygon RPC (`https://polygon-bor-rpc.publicnode.com`). Receipts are requested in JSON-RPC batches. A row is reported as matched only when exactly one aggregate taker order in the transaction agrees on token, side, size and gross price. Multiple same-sized executions in one transaction remain ambiguous rather than being assigned arbitrarily. The CLI refuses to overwrite an existing output file.

## Validation evidence and source availability

A 4 December 2026 held public-fill sample (`rwc-20261204T0845Z-r47300272564-1`, 1,244 distinct transaction hashes) matched 1,244 of 1,244 rows exactly on transaction hash, token id, side, gross size and gross price: 659 CTF Exchange V2, 535 Neg Risk CTF Exchange V2 and 50 ExchangeV3. In that sample, 1,038 matched rows had nonzero taker fees and 2 had a nonzero maker fee; every decoded batch's per-order fee fields summed exactly to its `FeeCharged` events. Raw rows and receipts are not committed here.

Source spot checks on 6 December 2026:

- PublicNode keyless RPC served batched `eth_getTransactionReceipt` and `eth_getLogs` without an account or paid plan.
- `polygon-rpc.com`, Ankr, Blast, dRPC and 1RPC public endpoints did not serve the probe without authentication or access approval.
- Etherscan's unified explorer API requires an API key (a free key is still an account dependency); Polygonscan's legacy keyless API probe did not complete successfully.
- Polymarket's legacy Goldsky orderbook subgraph is explicitly paused/deprecated after the V2 migration. Community V2 subgraphs exist, but they are unofficial and their ExchangeV3 coverage is not established; this loader therefore treats direct receipts as primary evidence.

## Caveats

- Receipt decoding verifies settlement roles and charged fees, not off-chain order-entry time, quote reward eligibility, or who ultimately receives later incentive payments.
- Public trade rows can collapse identical simultaneous fills because the public API exposes no native execution id in observed payloads.
- A transaction may contain several settlement batches. The loader decodes all complete batches but refuses ambiguous exact duplicates.
- The loader validates receipt internal consistency and the emitter's deployment block, not chain finality. Treat very recent blocks as reorg-risky and independently verify material transactions.
- Fees are operator-supplied match parameters whose bounds the exchange validates; the chain receipt proves the charged amount, not that the operator applied the advertised schedule. Interpretation as USDC/pUSD units depends on the exchange collateral system; do not convert or compare them to a fee schedule without a dated market-level fee rule.
