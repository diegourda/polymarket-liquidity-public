# Bounded public pilot (implementation, not acquisition authorization)

No live requests are permitted until the lead confirms the decision is merged.
The decision record governs over the draft spec and this engineering document.
No subgraph, chain RPC, accounts, keys, private endpoints, or outcome comparisons.

## Environment and frozen roster

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# ONLY after explicit authorization:
.venv/bin/python -m pmliq roster --pilot-id public-20261121
```

The roster command makes exactly one Gamma `/markets` request: active=true,
closed=false, descending volume24hr, limit=500 (configurable 1..500). This is a
single response frame, not a complete census; universe completeness is UNKNOWN.
It does not call books, fees, trades or inspect fills/spreads. Active non-closed
binary Yes/No markets with Gamma feesEnabled boolean and volume24hr ≥ 5,000
qualify. No-fee: highest-volume 30. Fee: rank descending volume within each
category, then take the first 30 ordered by rank, category, condition ID. Thus
each category's first candidate precedes second-ranked candidates; deterministic
ties use condition ID. This makes the otherwise underspecified across-category
allocation explicit. Missing categories remain UNKNOWN, not invented labels.
The tag-derived category mix is recorded; fee/category confounding is not solved.

`data/roster/<pilot-id>.json` is immutable, opened exclusively: rerunning the same
pilot ID fails instead of silently rebuilding. It stores built_at UTC, rule and
version, snapshot hash/count/limit, selected list and its canonical JSON SHA-256,
stratum/category counts, YES token ID, volume, Gamma metadata, and exclusions.
The collector must read this file and verify its hash; it must never discover
or replace the roster. Data belongs on the separate data branch, never main.

## Offline verification

```sh
.venv/bin/ruff check pmliq tests/test_pipeline.py tests/test_roster.py
.venv/bin/python -m pytest -q tests/test_pipeline.py tests/test_roster.py
.venv/bin/python -m pytest -q tests/unit
```

Research files, scripts and tests/unit are preserved from origin/main. The
research suite uses pytest's subtests plugin, pinned in requirements.txt.
