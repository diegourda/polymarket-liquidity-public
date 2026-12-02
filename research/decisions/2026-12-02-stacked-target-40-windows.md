# Stacked reward-change target: 40 contributing windows — 2026-12-02

**Mode:** pre-outcome collection and analysis decision. Recorded before any reward-change event outcome data (spreads, depths, book-walk costs, fill markouts or resilience statistics) are opened. The only inputs are the registered identification card, roster-size and operational metadata, and the synthetic power simulation; no observed event outcome enters the decision.

## Decision

Adopt **40 contributing independent event-window clusters** as the target for the first pooled cut-direction outcome read of the stacked reward-change study. Plan dispatch at about **45 windows** so that ordinary eligibility and coverage losses still leave about 40 contributing windows.

The registered minimums in the 27 November identification card remain the hard floor: 24 independent event-window clusters, 60 eligible treated market-events, 12 market-family clusters, at least 8 eligible comparators in each contributing window, and complete lifecycle/news/interference screens. This decision does not relax those minimums. It does mean that reaching 24 clusters is not, by itself, the target for opening the pooled outcome read; any proposal to read earlier requires a new dated decision record made before outcomes are opened.

A **contributing window** means a window that satisfies every identification-card eligibility rule for the direction being estimated. A dispatched window that is skipped, incomplete, contaminated, short of comparators, or otherwise fails a screen does not count toward the target.

## Basis

The outcome-blind synthetic power study (`research/audits/2026-11-29-stacked-power-simulation.md`) finds:

- at the registered 24 clusters, baseline power is about 0.39 for a 0.2 SD effect, 0.65 for 0.3 SD, 0.87 for 0.4 SD and 0.96 for 0.5 SD;
- detecting a 0.3 SD effect with 80% power needs about 40 to 48 clusters under the baseline scenario, and about 64 when the window intraclass correlation is 0.20;
- dispatching 24 windows leaves only about 24 contributing windows on average and fails to satisfy the complete set of registered minimums in about 11–13% of baseline replications, so dispatch slack is needed;
- adding treated markets inside a window helps less than adding independent windows, because window shocks and comparator noise do not shrink with more treated markets.

The 40-window target is therefore a power and interpretability target, not a claim that 40 windows identify a causal effect or guarantee adequate power under adverse dependence.

## Operational consequences

1. Continue collecting independent watcher-dispatched windows toward 40 contributing clusters, with about 45 dispatches as the planning allowance.
2. Report accumulation as counts of dispatched, skipped, failed-screen and contributing windows only; do not report outcome magnitudes while accumulating them.
3. Keep cuts and increases separate. This target is for the primary cut-direction read; it is not a pooled sign-flipped target.
4. Do not treat the first 24 contributing clusters as a preliminary result. The registered bootstrap is close to nominal only around 24 or more clusters in the simulation, but power at 24 is concentrated on effects of roughly 0.4 SD or larger.
5. Reassess only through a new pre-outcome decision record if capture completion, event frequency, dependence assumptions or the scientific target effect changes. No post-outcome precision or sign information may be used to revise the target.

## Limits

The simulation's effect sizes and dependence parameters are assumptions, not estimates. A conversion from SD units to cents of the Q=100 cost measure remains unavailable without an outcome-blind variance source. The target does not solve endogenous reward allocation, news or lifecycle confounding, spillovers, selection into capture, or few-cluster inference; Gates 0 and 2 and all registered falsification checks still control interpretation.
