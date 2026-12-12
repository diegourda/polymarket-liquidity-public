# Polymarket International liquidity incentives

Does paying for displayed quotes buy real, executable liquidity in prediction markets?

Start with the [current research status](research/STATUS.md), the [manuscript draft](paper/manuscript/), and the [editable historical brief](research/audits/coauthor-decisions-current.md). Legacy binary PDFs from the 19 November sprint were removed from Git; regenerate them locally only if needed.

[Research status](research/STATUS.md) | [Manuscript draft](paper/manuscript/README.md) | [Editable brief](research/audits/coauthor-decisions-current.md) | [Research roadmap](.planning/ROADMAP.md)

## Research record

- **Evidence behind the numbers.** The [claim register](research/claim_evidence.csv) gives the sample, dates, calculation and caveat for each of 18 findings. The [literature matrix](research/literature_matrix.csv), [source registry](research/source_registry.md) and [novelty assessment](research/novelty_memo.md) distinguish prior results from this project's contribution.
- **Quote rewards and executions.** Start with the [payment-first protocol](research/audits/2026-11-19-reward-pilot-selection.md) and the [evidence on what recipients executed](research/audits/2026-11-19-post-payout-follow-up.md). The [July settlement audit](research/audits/2026-11-19-observed-mint.md) separately reconciles an actual purchase and fee.
- **What a trader could execute.** The [100-share book study](research/audits/2026-11-19-published-100-share-books.md) distinguishes displayed availability from observed trades. The [July fee comparison](research/identification_cards/s1-fees-and-maker-rebates.md#july-sports-fees-and-maker-pool-funding), [August interruption](research/audits/2026-11-19-august-window-and-books.md), [October waiver](research/audits/2026-11-19-october-fee-holiday.md) and [sweep review](research/audits/2026-11-19-resilience-review.md) document which comparisons and recovery measures remain feasible.
- **November maker tiers.** The [dated protocol](research/identification_cards/2026-11-19-november-prospective-protocol.md) fixes the proposed observation rule. The [pre-launch score analysis](research/identification_cards/2026-11-19-maker-score-from-aggregates.md) explains what one published week can establish about the 200,000-point threshold.

The [research catalogue](research/file-catalogue.md) includes the remaining audits, dated decisions, previous brief editions, run manifests, replay scripts and tests. Run the offline unit suite with `python -m pytest tests/unit` with pytest and its subtests support installed. Replaying historical sources additionally requires the corresponding permitted input files and matching hashes. Raw responses and private exports are excluded from Git.

To regenerate the current PDF with Python and ReportLab (tested with 5.0.1), run `python scripts/render_diego_decisions.py` from the repository root.

## pmliq collector

The self-contained public read-only pilot is documented in [docs/PILOT.md](docs/PILOT.md),
with table contracts in [docs/LOG_FORMAT.md](docs/LOG_FORMAT.md). Its window has
closed and its schedule is removed. Unattended reward watching and
watcher-triggered capture windows on GitHub Actions are documented in
[docs/ACTIONS.md](docs/ACTIONS.md).
Collection files belong only on the `data` branch of the private
`diegourda/polymarket-liquidity` repository, never main. Polygon settlement
receipt decoding and public-trade matching are documented in
[docs/POLYGON_FILLS.md](docs/POLYGON_FILLS.md). The research record above remains authoritative for scientific claims.
Acquisition bounds and cited, explicitly uncertain regime boundaries live in
`configs/pilot/public.json`; `python -m pmliq pilot` reads only a previously frozen
roster and enforces a 30-minute/1,800-Actions-minute/2-GB ceiling with durable STOP
markers. This is implementation, not permission to dispatch or collect.
