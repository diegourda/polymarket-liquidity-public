# Phase 1 market-metadata scope proposal

**Prepared:** 2026-11-16 UTC
**Status:** Draft for user review only. No Gamma request has been made.
**Purpose:** Select at most 16 International CLOB markets for a small, dated policy-evidence check. This proposal does not define treatment, settle Gate 0, or authorize collection.

## Decision required before any request

The current Polymarket Terms of Use are effective 2026-08-11. They prohibit use of data-mining tools, robots, crawlers, or similar data-gathering and extraction tools to scrape or remove data from Polymarket interfaces. The same Terms refer to access through an API and set additional limits for capital-market clients and market-data distributors. The developer documentation says market data is public and needs no authentication. These documents do not establish that this automated research pull is permitted.

**Severity: BLOCKER for collection.** **Evidence:** the current Terms' prohibited-conduct section covers automated gathering and extraction, while the developer documentation describes public API access. **Potential bias:** no direction can be assigned; if only some categories or periods can be collected, the resulting sample may have unknown coverage and selection bias. **Resolution:** obtain written clarification or permission that covers the limited research use, or use a source with documented rights. Record the response and access limits in the run manifest.

**Stop rule:** Do not make a Gamma request unless the project first records written Polymarket clarification or permission that covers this limited research use, and the user separately approves collection after reviewing this exact scope. User approval alone does not settle the Terms issue. If permission is refused or cannot be obtained, do not collect; record the metadata coverage as unknown and take the limitation to Gate 0.

This document proposes the sample and technical limits for review. It is not a request for data, a message to Polymarket, or permission to use any endpoint.

## Proposed sample

Use `startDate` in UTC as a sample-selection field. These windows select records only; they are not policy cutoffs. The February 18 policy date has no stated timezone in the source ledger, so the UTC selection windows must not be read as proof of the policy's exact effective time.

| Group | Slot | UTC launch-date window | Selection rule |
|---|---|---|---|
| 5-minute crypto | Latest before reported boundary | 2026-02-17 00:00:00 through 23:59:59.999 | Latest `startDate`; ties by stable market ID ascending |
| 5-minute crypto | First boundary date | 2026-02-18 00:00:00 through 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| 5-minute crypto | Early post-boundary | 2026-02-19 00:00:00 through 2026-02-21 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| 15-minute crypto | Latest before reported boundary | 2026-02-17 00:00:00 through 23:59:59.999 | Latest `startDate`; ties by stable market ID ascending |
| 15-minute crypto | First boundary date | 2026-02-18 00:00:00 through 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| 15-minute crypto | Early post-boundary | 2026-02-19 00:00:00 through 2026-02-21 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| NCAAB | Latest before reported boundary | 2026-02-17 00:00:00 through 23:59:59.999 | Latest `startDate`; ties by stable market ID ascending |
| NCAAB | First boundary date | 2026-02-18 00:00:00 through 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| NCAAB | Early post-boundary | 2026-02-19 00:00:00 through 2026-02-21 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| Serie A | Latest before reported boundary | 2026-02-17 00:00:00 through 23:59:59.999 | Latest `startDate`; ties by stable market ID ascending |
| Serie A | First boundary date | 2026-02-18 00:00:00 through 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| Serie A | Early post-boundary | 2026-02-19 00:00:00 through 2026-02-21 23:59:59.999 | Earliest `startDate`; ties by stable market ID ascending |
| Sports | Later window 1 | 2026-06-05 through 2026-07-20 UTC | Earliest `startDate`; ties by stable market ID ascending |
| Sports | Later window 2 | 2026-07-21 through 2026-08-06 UTC | Earliest `startDate`; ties by stable market ID ascending |
| Sports | Later window 3 | 2026-08-07 through 2026-10-21 UTC | Earliest `startDate`; ties by stable market ID ascending |
| Sports | Later window 4 | 2026-10-22 through 2026-11-08 UTC | Earliest `startDate`; ties by stable market ID ascending |

This gives 12 February slots and 4 later Sports slots. Candidate IDs and their selection order must be written and hashed before any detail response is opened. If a slot has no eligible record, name it unavailable. Replace it only with the next record in the same group and window under the same ordering. Do not move a record between windows.

Classify groups only from returned group fields such as category, tags, series, or sport metadata. A question, title, or slug alone is not enough to classify or link a market. If fields do not distinguish 5-minute from 15-minute crypto, NCAAB from other sports, or Serie A from other soccer, mark that slot unknown. Do not inspect fee or reward values during selection.

## Proposed routes and selectors

Subject to the rights stop rule above, use only these read-only Gamma routes:

1. **Discovery:** `GET https://gamma-api.polymarket.com/markets`
   - Use `start_date_min` and `start_date_max` for each date window in the table.
   - Use both `closed=false` and `closed=true` so open and closed markets are included. The market-list API does not allow an unqualified `closed=any` request.
   - Use `limit=100` and `offset=0, 100, 200, ...` only when another page is needed. Use `order=startDate` where supported, but apply the final stable-ID tie-break locally after all records in that window are checked.
   - Read group fields and `startDate` only for selection. The API list response can also contain fee and reward fields; the selection step must use a field allow-list and must not display or use policy values before the candidate list is frozen.
2. **Selected-market detail:** `GET https://gamma-api.polymarket.com/markets/{market_id}` for at most 16 selected stable IDs. Do not use a title or slug as a replacement for a missing ID.

The API documentation lists `start_date_min`, `start_date_max`, `closed`, `limit`, and `offset` for the market list, and states that `closed=any` requires an identifier. It documents market IDs and detail-by-ID. The documented date-filter semantics do not state whether boundaries are inclusive, so send each query with a one-second outer buffer and apply the exact UTC table window locally to the returned `startDate` value. If the API does not return enough fields to classify the group and launch date without examining policy values, stop and report the slot as unknown.

## Request, record, and byte limits

- At most **40 HTTP request attempts total**, including retries, across discovery and detail routes.
- At most **16 unique detail records**, one for each selected slot. Failed attempts still count against the 40-attempt cap.
- At most **8 MiB total response-body bytes** across all attempts. Count bytes before parsing or decompression; include success and error bodies. Preserve response headers and content-encoding with each receipt.
- One request at a time. At most one retry per transient failure, counted inside the same 40 attempts. Honor `Retry-After`. Do not retry a rights, access, or permission denial.
- Count redirects as separate HTTP request attempts; do not follow a redirect to another host. Do not send credentials, cookies, or authentication headers.
- If a response would exceed the remaining byte allowance, preserve only bytes received up to the cap, mark the receipt incomplete, do not parse it, and stop. Do not overwrite partial or failed receipts on a rerun.
- If a cap is reached before each relevant date window has been completely paged, report uncovered windows as unknown. Do not claim a complete frame, replace from another window, or request a larger cap without a revised scope and new approval.

## Preservation and historical-claim rules

Before the first approved request, create a unique run ID and record this scope document's approved SHA-256. Save each exact response body before parsing, with request URL and query, HTTP status, receipt time in UTC, response headers, byte count, and SHA-256. Keep raw receipts out of Git. The manifest must record source, rights basis, request/query, event and retrieval times, timezone, schema, counts, missingness, configuration/code versions, and the scope approval hash. Never overwrite a prior run.

Keep returned current market values at their retrieval time. Do not assign them to February or another historical interval unless a dated source supports that interval. Preserve original market, event, condition, outcome, and protocol-version identifiers. A missing field stays `UNKNOWN`; a source-reported zero stays zero. Conflicting dated claims stay `DISPUTED`. No joining by display name alone.

## Offline example (synthetic only; no API call)

Suppose a made-up discovery row contains `id="demo-market-001"`, `startDate="2026-02-18T12:00:00Z"`, and a machine-readable NCAAB group field. The selection file records only that ID, group, UTC date, selection rule, and discovery receipt hash. A later made-up detail receipt contains `feesEnabled=true`, but has no supported historical interval. The crosswalk can record `feesEnabled_current=true` at the retrieval time; it must keep February `fee_enabled=UNKNOWN` and `valid_from=UNKNOWN`. The current value alone does not prove the February setting.

For this one-row synthetic check, coverage counts are `checked=1`, `verified=0`, `disputed=0`, `unknown=1`. The known denominator is one synthetic checked row, so the counts reconcile; do not report a share for a wider eligible-market group whose denominator is unknown. This example is made up and contains no Polymarket market record.

## Sources checked on 2026-11-16

- [Polymarket Discover Markets](https://docs.polymarket.com/market-data/discover-markets) says market data is public and needs no authentication. [GET list markets](https://docs.polymarket.com/api-reference/markets/list-markets) documents the market-list filters, pagination, and response fields.
- [Polymarket API overview](https://docs.polymarket.com/api-reference/predictions/overview): route index for read-only market details.
- [Polymarket market details](https://docs.polymarket.com/market-data/market-details): market identifiers, current state, and detail fields.
- [Polymarket Terms of Use](https://polymarket.com/tos): effective 2026-08-11; restrictions on data gathering/extraction and API data use.

The API route descriptions are primary technical documentation, not evidence of historical policy and not a substitute for written data-rights clarification.
