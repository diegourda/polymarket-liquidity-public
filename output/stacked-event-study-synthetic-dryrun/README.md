# SYNTHETIC / BLIND DRY RUN — NOT REAL RESULTS

Everything in this directory is generated from a synthetic data-generating
process by `scripts/run_stacked_event_study.py --synthetic`. It is a blind dry
run of the stacked reward-change event-study pipeline. No real or private data
were read, and none of these numbers is a result about Polymarket.

* Controlling protocol: `research/identification_cards/2026-11-27-stacked-reward-change-event-study.md` (the card controls; the code only
  operationalizes it). Gate 0 and Gate 2 remain open.
* `summary.json` is deterministic for a fixed seed; `run_manifest.json` is the
  only file with timestamps and git state.
* `event_time.csv`, `window_contrasts.csv`, `tables/` and `figures/` are derived
  from `summary.json` and the CSVs and carry the same synthetic watermark.
* Regenerate: `python scripts/run_stacked_event_study.py --synthetic
  --overwrite-synthetic`, then `python scripts/render_event_study_tables.py`.
