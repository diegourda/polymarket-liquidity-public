# Phase 2 Feasibility Scope

**Packet:** `P2-FEASIBILITY-SCOPE-v0.1`
**Prepared:** 2026-11-16 UTC
**Status:** Draft for review. Not executable. No data request or download is authorized.

## Objective and decision boundary

Prepare a small test of whether permitted public records can support the Phase 2 checks for on-chain fills, quote-reward links, and historical books. Keep market selection fixed before looking at fees, reward amounts, fill rates, or other outcomes. Record unknown coverage and rights clearly.

The user asked to execute Phase 2. That authorizes Phase 2 preparation. It does not remove the existing limits on collection, accounts, subscriptions, cloud setup, or spending. The exact Phase 2 sample is not yet frozen because Phase 1 has no approved market crosswalk or raw receipts. This packet is therefore a proposed, non-executable scope. Any retrieval requires the Phase 1 review, exact market identifiers, written source-rights support where required, and separate explicit approval of the final packet hash.

## Execution record

```text
OBJECTIVE: Prepare a bounded, reviewable Phase 2 feasibility scope.
SCIENTIFIC DEPENDENCY / ASSUMPTION: Phase 1 market links and lifecycle dates must be reviewed before the sample is frozen. The April 28 date is a reported upgrade anchor, not proof of the actual deployment time.
FILES TO READ: AGENTS.md; CLAUDE.md; Phase 2 context, research, validation, and plan; Phase 1 plan and summaries; research status, source registry, and gate-sequencing decision.
PROPOSED CHANGE: Add this scope packet with a clearly synthetic trace, candidate source routes, caps, denominators, rights status, and unresolved items.
DATA PROVENANCE: Local research records and public technical documentation read on 2026-11-16. No market-data endpoint, archive catalog, RPC method, or data download was used.
ACCEPTANCE TESTS: `git hash-object -- research/audits/phase2-feasibility-scope.md`; manual check that IDs and historical settings are not invented.
EXPECTED OUTPUTS: A versioned scope packet and a user checkpoint before any acquisition work.
RISKS / FAILURE MODES: Missing Phase 1 IDs, wrong venue or exchange version, incomplete receipt coverage, quote rewards confused with maker rebates, archive terms unclear, and snapshots mistaken for persistence.
```

## Phase 1 review and available inputs

| Phase 1 item | Current record | Relevance to this packet |
|---|---|---|
| 01-01 collector decision | Complete. User chose “Go: prepare only.” No setup, subscription, download, collection, or spend was authorized. | Live collection is outside this scope. |
| 01-02 policy/source review | Complete and approved within its limits. Gate 0 remains open; historical market-level settings and parts of the chronology remain unknown. | Use this as context only. It does not identify Phase 2 sample markets. |
| 01-03 literature review | Complete and approved within its limits. Direct payment-to-fill evidence remains a feasibility question; independent review is still pending. | Do not treat the proposed S2 match as established or novel. |
| 01-04 metadata scope | Proposal prepared; user review and written rights clarification are pending. Its summary records no Gamma request. The current proposal SHA-256 is `203aa60a25e2d77699a704164b594aec2a6fe5d9c9f610c3816ee1c1dd0a6145`. | No metadata IDs or receipts are available. |
| 01-05 identification work | Not started. | Not needed to run a descriptive feasibility check; no treatment definition may be built while Gate 0 is open. |

Phase 1 artifacts needed to freeze a real market sample are absent: `research/market_policy_crosswalk.csv`, approved receipt manifests under `data/manifests/`, and raw receipt bytes. The 01-04 proposal is not a substitute for those artifacts. No approved Phase 1 market IDs, event IDs, condition IDs, outcome token IDs, lifecycle intervals, or raw manifest hashes are available. Mark each as `UNKNOWN`; do not substitute a title, slug, current API field, or guessed ID.

Gate 0 remains open. The independent review required by Phase 1 decision D13 has not happened. No Phase 2 treatment or comparison is defined here.

## Synthetic trace: one market from identifiers to a proposed fill check

This is a made-up trace to show the evidence chain. It is not a Polymarket market and none of its labels may be used in a request.

| Link | Synthetic value | Required evidence for a real row |
|---|---|---|
| Native event | `SYNTHETIC-EVENT-PRE` | Phase 1 source receipt containing the native event ID and source pointer. |
| Market | `SYNTHETIC-MARKET-PRE` | Confirmed International market ID linked to the event by source evidence, not by display name alone. |
| Condition | `SYNTHETIC-CONDITION-01` | Source field or receipt establishing the market-to-condition link. |
| Outcomes | `SYNTHETIC-YES-TOKEN` and `SYNTHETIC-NO-TOKEN` | Source evidence for both outcome token IDs and their outcome labels. |
| Venue and version | `UNKNOWN` | A reviewed crosswalk row plus the deployed emitter and ABI evidence for the selected interval. The date alone does not establish the version. |
| Proposed source | Polygon chain 137 JSON-RPC; `eth_getLogs` for a verified exchange emitter and `OrderFilled` event, followed by `eth_getTransactionReceipt` for selected transactions. | Exact approved interval, block bounds, emitter address, event ABI, permitted RPC endpoint, and any token filter supported by indexed event fields. |
| Rights record | `UNKNOWN — no request approved` | Provider access terms and permitted retention/use for the exact project purpose. Public visibility alone is not treated as permission. |
| Expected receipt | Raw JSON-RPC response bytes with status, request metadata, byte count, and SHA-256; decoded logs retain block, transaction, log index, emitter, topics, and data. A complete transaction receipt preserves all logs for that transaction. | Exact request/response provenance and a pinned ABI/deployment source. |
| Feasibility result | `UNKNOWN — no market record or receipt was requested` | Manually reconciled receipt evidence. V1 `OrderFilled` asset IDs and amounts, and V2 token ID, side, amounts, maker/taker, and fee fields are candidate fields only; role and fee meaning still require receipt-level validation. |

Official interface references: [V1 trading interface](https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/interfaces/ITrading.sol) and [V2 trading interface](https://github.com/Polymarket/ctf-exchange-v2/blob/main/src/exchange/interfaces/ITrading.sol). These describe event fields; they do not prove that a synthetic market used either contract or that a particular log is a passive fill. `OrdersMatched` is an aggregate record and must not be counted as a second fill when reconciling individual `OrderFilled` events.

**Tracer disposition:** The evidence trail is defined, but every market-specific link and the resulting feasibility outcome remain unknown. No substitution with current market settings is allowed.

## Proposed sample and time windows

Use the Phase 1 market sample first. Freeze all real market and token IDs, documented lifecycle times, and source pointers before looking at fees, incentives, fill counts, prices, or other outcomes. The Phase 1 sample rule itself is recorded in [the pending Phase 1 metadata scope](phase1-metadata-scope.md); its candidate IDs are not yet known.

The date windows below are version-probe anchors, not policy cutoffs. SRC-009 records a planned April 28, 2026 upgrade at about 11:00 UTC, but the cited source does not establish the actual completion time or when the markets reopened. Therefore the date does not prove which contract emitted a record. Verify the emitter address, deployed code, and event interface for each receipt.

| Probe | UTC selection window | Market and interval rule | Current status |
|---|---|---|---|
| Before-anchor probe | 2026-04-27 00:00:00 through 2026-04-28 00:00:00 | Reuse a Phase 1 market with a source-documented active lifecycle on this date. For each market, use its first UTC-aligned 15-minute interval that intersects that lifecycle; clip the interval to the documented start/end. | No market ID or lifecycle is available; not frozen. Contract version is unknown until emitter evidence is checked. |
| Transition day | 2026-04-28 00:00:00 through 2026-04-29 00:00:00 | Exclude from the first probe. | Excluded because the source gives only a planned transition time and does not verify actual completion. |
| After-anchor probe | 2026-04-29 00:00:00 through 2026-04-30 00:00:00 | Apply the same Phase 1 reuse and first-active-interval rule. | No market ID or lifecycle is available; not frozen. Contract version is unknown until emitter evidence is checked. |

If no Phase 1 market has a documented active interval on one side, first check whether another already-selected Phase 1 market has an eligible interval on that side. Only after that check, propose at most one added market for each uncovered gap: V1 fills, V2 fills, reward-link fields, and historical depth. Reuse an added market across gaps when the evidence supports it. Choose additions using documented coverage first, then closest Phase 1 group and launch period, then stable ID. Do not inspect outcome differences during selection. If the cap cannot cover a gap, report it as unknown and request separate approval for the smallest useful follow-up.

No Phase 2 market addition is named here. The Phase 1 crosswalk and receipts needed to apply the selection rule do not exist in the reviewed workspace. Exact event, market, condition, token, UTC interval, block, and slug fields therefore remain `UNKNOWN`.

## Candidate fill source and request

### Candidate chain and contract allowlist

The proposed network is Polygon PoS mainnet, chain ID 137. Polygon's documentation lists public JSON-RPC endpoints, including `https://polygon.drpc.org`; the endpoint's current limits and terms still need review before any request. Official Polymarket deployment documentation lists these candidate emitters:

| Protocol candidate | Contract address | Status for this packet |
|---|---|---|
| V1 standard CTF exchange | `0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E` | Address listed in the official [V1 exchange README](https://github.com/Polymarket/ctf-exchange/blob/main/README.md). Repository is archived; verify source revision and deployed code before decoding. |
| V1 NegRisk exchange | `UNKNOWN` | No address was verified from the official V1 source reviewed. Do not query an address from a third-party list. |
| V2 standard CTF exchange | `0xE111180000d2663C0091e4f400237545B87B996B` | Address listed in the official [V2 exchange README](https://github.com/Polymarket/ctf-exchange-v2/blob/main/README.md). Verify deployed code and ABI before decoding. |
| V2 NegRisk exchange | `0xe2222d279d744050d28e00520010520000310F59` | Address listed in the official V2 exchange README. Verify deployed code and ABI before decoding. |

These are deployment candidates, not a market-to-contract crosswalk. A market must be confirmed as Polymarket International, linked to its condition and outcome tokens by reviewed evidence, and tied to the actual emitter for the selected interval. The V1/V2 interface files are on mutable branches; before a future approved request, record immutable source commit IDs, ABI hashes, deployed bytecode evidence, and the official market-version link. Do not infer version from April 27 or April 29 alone.

### Proposed calls and receipt handling

For each approved 15-minute market interval, map its UTC bounds to Polygon block bounds using the approved RPC source. Query `eth_getLogs` using only a verified exchange address and the `OrderFilled` topic for the pinned ABI. Apply token filters only when the ABI marks the token field as an indexed topic; otherwise retrieve within the approved small interval and filter decoded records locally. For up to two qualifying transactions per verified version, selected in ascending block number, transaction index, then transaction hash, fetch `eth_getTransactionReceipt` and preserve the complete receipt. The selection order does not depend on fee values or trade outcomes.

Retain the raw RPC request and response bytes. For each returned log, preserve its emitter, block number and hash, transaction hash and index, log index, topics, and data before decoding. Decode with the pinned ABI and preserve the raw fields. Reconcile `OrderFilled` rows with the full transaction receipt; use `OrdersMatched` only as an aggregate check and never count it as another fill. Report maker/taker roles and fee units only when a receipt and the verified ABI support that interpretation. The interface fields are candidate evidence, not proof of venue, passivity, or economic meaning.

**Fill source rights:** The chain is publicly readable, but the RPC provider's terms, request limits, and permission for the proposed automated use and retention have not been reviewed. Public visibility does not itself settle those points. Cost ceiling is `$0`; no account, paid RPC plan, or credential is approved.

## Quote-reward records

This stream stays **documentation-only**. The reviewed official material does not establish a public historical endpoint that returns all quote-reward payments with recipient, market/condition, reward type, and earning interval. The official SDK's `GET /rewards/user` path is for an authenticated user. The public `GET /rebates/current?date={date}&maker_address={address}` route reports execution-based maker fee rebates; it is not evidence of quote-based liquidity rewards. Do not combine the two mechanisms or infer a quote-reward record from a token transfer alone.

If a public or user-authorized source with the required fields is later documented, and its rights and exact market frame are approved, the proposed limit is one documented earning day and at most 25 records in stable provider order. Preserve payout date separately from earning interval, amount/currency separately from any market allocation, and recipient address type separately from any wallet mapping. Do not call a partial page the full population. Without evidence that the source covers the full earning day, keep the denominator `UNKNOWN` and report only the observed record count and field support.

The minimum direct-link evidence is a verified quote-reward payment identity, supported recipient or wallet mapping, confirmed International market/condition ID, documented earning interval `[start, end)` in UTC, and a verified maker-side fill for that same market and interval. Wallet overlap alone is not a direct link. Missing, ambiguous, unmatched, or wrong-mechanism records remain separate categories.

## Historical order-book candidates

The official Polymarket [book documentation](https://docs.polymarket.com/market-data/prices-order-books) describes the current `/book?token_id=` endpoint. It does not document historical books on that page. A current book cannot answer what depth existed in April 2026.

The candidate archive is PMData's documented per-market daily L2 file route:

```text
https://api.pmdata.dev/v1/polymarket/l2/{YYYY}/{MM}/{DD}/{market_slug}.parquet
```

This route is a candidate only. PMData's [coverage page](https://pmdata.dev/docs/historical-data-details/polymarket) says crypto UpDown data begins 2026-02-01 and other Polymarket markets begin 2026-05-01. The proposed April 27 and April 29 dates could therefore be covered only for crypto UpDown markets under the published coverage description. No Phase 1 IDs are available to determine whether an eligible market is an UpDown market. The provider file uses a slug in its route, so the file contents must be linked back to the reviewed native IDs; a slug alone is not a crosswalk.

The published [L2 schema](https://pmdata.dev/docs/schemas/polymarket/l2) describes full-book `book` rows and `price_change` deltas, with event and local receive timestamps. The reviewed schema does not show a sequence number or explicit gap flag. It does not establish a fixed sampling cadence; cadence is `UNKNOWN` until a permitted file is inspected. Keep provider row order and both timestamps. Use a full snapshot only for hypothetical execution cost at that recorded time, and only if the required bid or ask depth exists. Do not infer quote persistence, recovery, or any between-snapshot path. Do not reconstruct deltas across an unknown gap. A one-token, 15-minute analysis window may still require a full market-day file; its minimum response size is not documented here. The proposed limit is one unique licensed file or bounded payload total, for one named token and one window of at most 15 minutes. Choose the eligible window before inspecting book outcomes.

PMData's [pricing page](https://pmdata.dev/pricing) lists a limited free trial and paid plans with a personal-use license. The research team's exact access, retention, and publication rights are unresolved, and use of a trial would require an account or API key. No account or key was created. No price above `$0` is authorized. If no documented no-cost route, acceptable rights, and bounded file size can be confirmed before the request, hold this stream. Vike's [archive catalog](https://vike.io/data/polymarket/historical-data) starts on 2026-07-25, after both probe dates, so it is not an April candidate; its stated use limits also need review before any later use.

The PMData catalog documentation lists `https://public-data.pmdata.dev/v1/polymarket/markets.parquet`. This is a data endpoint, and it was not queried or downloaded. It cannot be used to fill the current Phase 1 identifier gap without separate approval. The Vike catalog describes personal use and restricts passing data to others; it states that commercial use needs a written agreement. That does not change its lack of April coverage.

## Proposed limits and stop rules

These are maximum ceilings, not authorization to retrieve data.

| Limit | Fills | Rewards | Books | Total |
|---|---:|---:|---:|---:|
| Request attempts, including retries | 12 | 12 | 12 | 36 |
| Retained response-body bytes, including error, retry, and partial bodies | 4 MiB | 4 MiB | 4 MiB | 12 MiB |
| Concurrent requests | 1 | 1 | 1 | 1 |
| Retry per transient failure | 1 | 1 | 1 | 1 |
| Spend, subscriptions, account setup, cloud setup, live collector | `$0`; none | `$0`; none | `$0`; none | `$0`; none |

Before reading a response body, compare a trustworthy `Content-Length` with the remaining stream and total byte allowances. If it is absent or smaller than the eventual body, read only through a byte-counting stream that cannot retain more than the remaining cap. Count bytes as received, including error bodies and retry bodies. If a response reaches the cap, keep a partial receipt only if the source terms permit it, mark it `truncated` and incomplete, hash the exact retained bytes, and do not parse it as complete. If a rights or access refusal occurs, do not retry. Honor `Retry-After` for an allowed transient retry. Count every network attempt against the cap; do not follow a redirect to another host. If terms prohibit retaining a failure or partial body, retain only permitted request metadata and record why the body is absent.

Stop a stream at the first unresolved right, endpoint, identifier, version, lifecycle, size, cost, or completeness condition. Do not raise any cap, use a paid source, create an account or API key, start a collector, query a private endpoint, or expand the market set without a revised scope and separate approval.

## Denominators and reporting rules

| Stream | Planned unit and denominator | Reported counts | Rule when coverage is incomplete |
|---|---|---|---|
| Fills | Approved native market × verified contract version × probe-day interval. The candidate interval must be fully mapped to a documented lifecycle and an exact block range before querying. | Planned strata, attempted calls, complete block/log responses, matching `OrderFilled` logs, selected complete receipts, ambiguous links, and missing or failed intervals. | Two receipts per version are a hand check, not a market-wide fill sample. Do not report a fill frequency or share unless the full approved interval and its denominator are known. |
| Quote rewards | One approved market frame × one documented earning day, only if a permitted source proves the day is complete. | All inspected records up to the 25-record cap; field support for payment identity, recipient, reward type, market, earning period, amount, wallet mapping, and same-interval maker fill; unmatched and ambiguous reasons. | If the source is partial, paginated beyond the cap, or does not establish the earning-day population, label the denominator `UNKNOWN`; do not report a population match rate. |
| Books | One reviewed token × one market × one clipped 15-minute UTC window. | File/request status, rows and timestamps in the window, snapshots, deltas, available bid/ask levels, depth, and documented gap evidence. | Missing files, unknown lifecycle, truncated bodies, or unmarked gaps remain unknown. Snapshots support only the recorded instants, not persistence or recovery. |

The market selection denominator is also unknown until the Phase 1 sample is reviewed and its IDs are available. Preserve unavailable strata instead of silently replacing them or treating them as zero. No market is selected based on the presence or size of rewards, fees, fills, or prices.

## Rights, access, and preservation

| Source | Access and rights status | Packet disposition |
|---|---|---|
| Polymarket market and terms documentation | Public documentation was read. The current [Terms of Use](https://polymarket.com/tos) restrict some automated data gathering and extraction; the relationship between those terms and the documented public API does not resolve permission for this project. | No Gamma, CLOB, reward, or other Polymarket data request. Written clarification or permission and separate user approval are required where applicable. |
| Polygon RPC | Public endpoint is listed in Polygon documentation. Provider terms, request limits, and this project's automated-use and retention rights have not been confirmed. | No RPC request until endpoint terms and the approved scope are recorded. |
| PMData | Historical catalog and schema documentation were read. Coverage is a provider claim, not a checked file. Exact project, team, retention, and publication rights are unresolved; API key/account and cost path are not approved. | No catalog query, API call, or file download. A file that cannot fit the cap is held. |
| Vike | Catalog dates do not cover the proposed April windows. Its documented use terms are narrower than general redistribution. | Excluded from this probe; no request. |

For any later approved receipt, preserve original bytes before parsing, with a unique run ID, source and rights record, approved scope SHA-256, sanitized request and filters, UTC request/receipt/event times, status, exact byte count and SHA-256, schema and key/order/null rules, version/ABI or archive schema, row and market counts, missingness and quality flags, code/config/environment hashes, and upstream Phase 1 receipt hashes. Keep restricted raw bytes out of Git. Do not overwrite a prior run. If retention is not allowed, do not save the raw body and do not treat the stream as satisfying the raw-preservation requirement.

Before any request, assign each permitted source a `source_id` in `research/source_registry.md` and record its access, retention, and reuse terms. The inline links in this draft are source pointers, not a substitute for the registry entry or a rights decision.

## Documentation reviewed on 2026-11-16

Only public documentation and source pages were opened. No API method, RPC call, archive catalog, market catalog, archive file, or data download was requested.

- The Phase 1 market scope and source status: [Phase 1 scope](phase1-metadata-scope.md), [research source registry](../source_registry.md), and SRC-009, [Exchange Upgrade: April 28, 2026](https://help.polymarket.com/en/articles/14762452-polymarket-exchange-upgrade-april-28-2026).
- Exchange event interfaces and deployments: [V1 interface](https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/interfaces/ITrading.sol), [V1 deployment README](https://github.com/Polymarket/ctf-exchange/blob/main/README.md), [V2 interface](https://github.com/Polymarket/ctf-exchange-v2/blob/main/src/exchange/interfaces/ITrading.sol), and [V2 deployment README](https://github.com/Polymarket/ctf-exchange-v2/blob/main/README.md).
- [Polygon RPC endpoint documentation](https://docs.polygon.technology/pos/reference/rpc-endpoints).
- [Polymarket order-book documentation](https://docs.polymarket.com/market-data/prices-order-books), [liquidity-reward documentation](https://docs.polymarket.com/programs/liquidity-rewards), [maker-rebate documentation](https://docs.polymarket.com/programs/maker-rebates), and the official SDK's [authenticated reward-user action](https://github.com/Polymarket/py-sdk/blob/main/src/polymarket/_internal/actions/rewards.py).
- PMData [Polymarket historical coverage](https://pmdata.dev/docs/historical-data-details/polymarket), [L2 schema](https://pmdata.dev/docs/schemas/polymarket/l2), [market catalog schema](https://pmdata.dev/docs/schemas/polymarket/markets-catalog), and [pricing and license summary](https://pmdata.dev/pricing).
- [Vike historical archive catalog](https://vike.io/data/polymarket/historical-data) and [Polymarket Terms of Use](https://polymarket.com/tos).

## Pending review and approval

Phase 1 review is incomplete because the 01-04 market-metadata scope awaits user review and written rights clarification, and no Phase 1 market IDs or raw receipts exist. Gate 0 and the independent review remain open. The Phase 2 packet is not an exact acquisition scope yet: market IDs, interval blocks, reward endpoint, RPC terms, archive rights, and bounded file size are unresolved.

**Current decision status:** No Phase 2 scope approval for acquisition is recorded. No pilot request is authorized. Before acquisition, review the Phase 1 outputs, complete the exact Phase 2 market/version/window list from reviewed evidence, record applicable source rights, and approve a final version tied to its SHA-256. Any later user approval of this draft alone must not be treated as approval to collect data.
