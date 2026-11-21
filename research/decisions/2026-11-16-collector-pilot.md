# Collector pilot decision record

**Date:** 2026-11-16  
**Status:** Awaiting user decision  
**Question:** Should the project prepare a one-week, read-only capture of Polymarket order-book events for a narrow BTC 5-minute market group?

## Scope and decision boundary

This record compares preparing a short live-sample pilot with waiting for Phase 2 evidence. The user selected **Go: prepare only** on 2026-11-16. This choice authorizes preparation of the pilot assessment only. It does not authorize cloud setup, API access, subscriptions, collection, or downloads. Setup and collection each require separate explicit user approval.

The research purpose would be to test whether live public book events can support a narrowly scoped measure of displayed depth and hypothetical cost to walk the book, and whether quotes remain displayed across observed events. These are not actual fills. The capture would not establish the fill probability of an arbitrary passive order.

## Candidate group and documented data path

**Candidate:** BTC 5-minute crypto markets on Polymarket International, tracking each launched market in that recurring group during one continuous seven-day window. This is a candidate for a small feasibility pilot because repeated short-duration markets provide repeated observations in one product family. The choice does not imply that every scheduled market exists, trades, or has sufficient depth.

1. Polymarket's official [market discovery documentation](https://docs.polymarket.com/market-data/discover-markets) describes finding current markets and their identifiers. A future approved setup would use documented identifiers to select the target group.
2. The official [real-time data documentation](https://docs.polymarket.com/market-data/realtime-data) describes a market stream subscribed by outcome asset ID. It documents full book events with bid/ask levels, price-change events, last-trade events, and timestamps. These fields could support reconstruction of observed book states while the stream is available.
3. The official [prices and order books documentation](https://docs.polymarket.com/market-data/prices-order-books) documents current order-book and price data. The reviewed documentation does not establish a historical event-stream archive or a way to recover missed changes. Availability before the first capture, after disconnects, or for already closed markets is therefore **UNKNOWN**.

The possible measures are displayed depth and hypothetical executable quantity/cost at preselected price bands or order sizes, plus observed quote persistence between feed events. A stream's book updates do not prove continuous availability at all intervening instants. They also do not reveal actual execution of a hypothetical order. If sequence integrity, timestamps, or reconnect recovery cannot be validated, affected states must be marked unavailable rather than patched across gaps.

## Cost of waiting and likely coverage

- **Data that may be lost:** a live stream records events from the time collection begins. Waiting cannot recover the missed event history from the reviewed official documentation. This is a risk, not a claim that an archive definitely does not exist.
- **One-week market count — planning estimate, not observed coverage:** if one BTC 5-minute market were launched every five minutes without interruption, seven days contain `7 × 24 × 12 = 2,016` launch slots. Actual markets launched, concurrent markets, and markets with usable books are **UNKNOWN**. The estimate is only a schedule-based upper planning count; it is not a coverage forecast.
- **Coverage risk:** medium to high until measured. The feed is event-based, and every disconnection, delayed subscription, identifier change, quiet book, or schema change can reduce usable states. Coverage and gap rates cannot be estimated from the docs alone. A useful coverage report would need live connection uptime, subscribed identifiers, received event counts, timestamp gaps, and book-resynchronization results.
- **Expected work — estimate:** roughly 13–26 person-hours for a minimal, one-group pilot: 4–8 hours to implement and review a collector and integrity logging; 7–14 hours for daily monitoring (1–2 hours/day); and 2–4 hours to stop, checksum, transfer, and inspect the sample. This is a planning estimate, not a measured engineering quote. It excludes later research analysis and any time needed to resolve legal/data-use questions.

## Bytes and direct infrastructure cost

No measured event rate or message-size distribution is available, so a point estimate would be false precision. For capacity planning only, assume 1–10 received events/second, 1 kB per stored raw event on average, seven days (604,800 seconds), and a 2× allowance for metadata and operating headroom. This gives approximately **0.6–6.0 GB** of raw event bytes before headroom and **1.2–12.1 GB** with headroom. These event-rate and size assumptions are unverified; actual bytes could be outside the range. Record exact raw bytes and measure observed rates during any separately approved pilot.

For a price reference only, DigitalOcean's official [Droplet pricing page](https://www.digitalocean.com/pricing/droplets) lists a 2 GiB, one-vCPU Basic Droplet at **$12/month**, with 50 GiB SSD and 2,000 GiB transfer in the reviewed price table. The [billing documentation](https://docs.digitalocean.com/products/droplets/details/pricing/) says bundled CPU Droplets are billed per second, capped at 672 hours per month, and remain billable while powered off. At the stated monthly price, seven days of running time is approximately **$3.00** (`$12 × 168/672`) if created and destroyed as planned. Treat that as a dated estimate, not a quote or approved spend. It excludes tax, currency conversion, any paid backup or external archive, staff time, and a larger instance if 50 GiB is insufficient. The site also documents per-second billing with a 60-second minimum; rates may change before use.

Storage would be limited to a short-lived pilot copy until a retention and replication decision is made. Do not assume that the raw feed can be retained indefinitely, republished, or shared. No cloud account or service has been selected or created.

## Data use, retention, and replication rights

**UNKNOWN / requires review before setup or collection.** Polymarket's [Terms of Use](https://polymarket.com/tos), effective August 11, 2026 on the reviewed page, prohibit certain scraping/data-gathering uses and restrict access to Data for specified capital-markets entities and data distributors absent written agreement. They also prohibit some redistribution and commercial exploitation. The project has not established whether its proposed research collection, storage, retention, and possible replication materials are permitted under the applicable terms. The terms page is not treated here as legal advice or as a project-specific authorization. The project must confirm the applicable use/retention rules, including any need for written permission, before collection. Preserve source links and access date; do not publish raw payloads unless rights are established.

## Decision options for the user

| Option | What it means | Main trade-off |
|---|---|---|
| **Go** | Record that a pilot is worth preparing. This alone does not authorize setup or collection; each needs separate approval. | Preserves the chance to observe future live events, while spending time to answer rights, cost, and reliability questions. |
| **No-go** | Close this pilot assessment for now. | Avoids setup and collection work; any live history missed while waiting may be unrecoverable. |
| **Defer** | Continue Phase 1 and revisit on a stated trigger, such as Phase 2 evidence about historical books or a written data-use answer. | Buys time for evidence, but live events during the delay may be lost. |

**User-selected option:** Go: prepare only (2026-11-16). Prepare the feasibility assessment for a potential pilot, while keeping setup and collection out of scope until separately approved.
**Owner:** project owner/user.  
**Preparation conditions:** Before any setup request, resolve the applicable data-use, retention, and replication terms; check whether historical order-book data exist; and update the coverage, event-rate, storage, and cost estimates with evidence where available. Unknowns and estimates in this record remain explicitly unverified until then. Any setup or collection requires separate explicit approval.
**Revisit trigger:** Reassess the preparation decision if Phase 2 establishes material historical-book availability, written clarification of permitted collection/retention, or materially changes the expected coverage or cost. None of these findings grants setup or collection approval.

## Separate approvals still required

1. **Setup approval:** explicit approval of a named provider, budget ceiling, access method, security settings, and short retention plan before provisioning any service.
2. **Collection approval:** separate explicit approval of the market scope, dates, event fields, collection duration, rate/reconnect rules, and data-rights basis before subscribing or saving market events.

Neither approval is granted by this assessment or by selecting “Go: prepare only” above. The decision is not permission to create an account, provision infrastructure, subscribe to an API or stream, collect or download data, or incur a charge.

## Unresolved points

- Does an official historical source or archive cover the candidate markets and the relevant dates? **UNKNOWN.**
- What market count, message frequency, gap rate, disk use, and effective cost will a bounded live pilot actually produce? **UNKNOWN.**
- Does the current Terms of Use permit this research collection and the intended retention/replication under the project's circumstances, or is written permission needed? **UNKNOWN; resolve before setup or collection.**
- Can the public stream provide sufficient timing and resynchronization evidence to validate reconstructed states across reconnects? **UNKNOWN.**
- Which infrastructure provider and maximum spend, if any, will the user approve? **No provider selected; no spend approved.**
- User's choice: **Go: prepare only**, recorded 2026-11-16. The preparation conditions and revisit trigger are stated above. Setup and collection approval remain **not granted**.

## Sources checked

All accessed 2026-11-16. Links are to primary documentation or the provider's official pricing/terms pages.

- Polymarket, [Discover Markets](https://docs.polymarket.com/market-data/discover-markets): current market discovery and identifiers. Does not itself establish historical coverage.
- Polymarket, [Real-Time Data](https://docs.polymarket.com/market-data/realtime-data): public market-stream event types and documented book fields.
- Polymarket, [Prices and Order Books](https://docs.polymarket.com/market-data/prices-order-books): current books and price endpoints; no historical stream guarantee was found in the reviewed page.
- Polymarket, [Terms of Use](https://polymarket.com/tos): current data access, collection, and redistribution restrictions; project-specific applicability unresolved.
- DigitalOcean, [Droplet Pricing](https://www.digitalocean.com/pricing/droplets): listed Basic plan sizes and monthly prices used for the infrastructure estimate.
- DigitalOcean, [Droplet Pricing Documentation](https://docs.digitalocean.com/products/droplets/details/pricing/): billing rules used in the seven-day arithmetic.

