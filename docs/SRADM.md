# SRADM 0.17 — structural discovery and adaptive theory research

The Structural Risk and Anomaly Detection Mechanism is a candidate sidecar of Psychohistory. It includes point-in-time evidence ingestion, structural anomalies, dependency networks, behaviour, risk ownership, historical evaluation, recurrence, market and cultural profiles, and adaptive theory evaluation. It does not replace G1, G2, G3 or the core predictor. Its outputs are not admitted predictive features.

## Research workflow

1. Specify a stable outcome contract, measurement regime, evidence ancestry and dates. Register explanatory features and explicit falsifiers with `registered_theories` or `Theory`. Civilisational and narrative registrations are research hypotheses, not empirically fitted causal models.
2. Reserve separate confirmation and monitoring windows in a `ResearchRegistry` (separate SQLite file). Use `reserve` before the candidate evaluation. For prospective mode the recorded registration must precede the confirmation date. The register refuses overlapping windows under the same contract and refuses overwriting a recorded evaluation. It does not authenticate timestamps or prevent reuse outside that database.
3. Generate bounded combinations with `theory_learning.hypotheses`, then run `research.candidate` with matured `backtest.Case` records and `contrarian.Evidence` per case. The candidate binds source, release dates and ancestry to case digests; all available-at claims remain externally auditable. Record the result with `ResearchRegistry.record`.
4. Register and evaluate eight contrarian challenges plus the historical recurrence challenge. Use `research.review_candidate` to recompute the full review against the candidate and its original evidence. A successful counterargument demands revision; an absent or inconclusive test remains unresolved. Repeated evidence across tests is not additional independent confirmation. Even a complete review remains non-predictive.
5. Compare theories with both a conventional logistic baseline and a smoothed event base rate. The selection uses development data only, the frozen model must improve on later confirmation data and subsequent monitoring, and reversal suspends the candidate. A failed theory remains in the research register.

## Interfaces and units

- `discovery`, `contradiction`, `network`, `consequences`: anomaly screens and conditional dependency scenarios, not automatic causal identification.
- `behaviour`, `risk_ledger`: synthetic households/institutions and integer principal accounting; not calibrated loss forecasts.
- `ledger_bridge`, `ledger_transitions`: read-only native SQLite measurement diagnostics. Propagation observations are excluded from scalar measurements and remain with G1. Shared content ancestry does not erase distinct propagation events or prove independent factual support.
- `market_watch`, `recurrence`: short interest (not daily short volume), habits, franchise economics, entertainment audiences, memetic attention, and fixed-period cycle comparisons. Irregular/unknown regimes require separate evidence; recurrence is not assumed.
- `research`, `theory_learning`, `contrarian`: registered hypotheses, evidence-bound research evaluations and nine-part counter-tests. Status `RESEARCH_REVIEW_COMPLETE` refers only to conditional procedural review; no output grants production admission.

## Reproduction

From the repository root, run `python -m pytest tests/sradm -q` or `python -m pytest -q` for the whole suite. Example synthetic experiment: `python -m psychohistory.sidecars.sradm.experiments_v016`. Dataset inputs and release notes are in `psychohistory/sidecars/sradm/data`. Historical experiment scripts are available to regenerate descriptive reports; the existing frozen patent forecast refuses replacement if the regenerated record differs. Source credentials must be supplied externally; no live monitoring is enabled.

All synthetic experiments are software checks, not real-world accuracy claims. Retrospective data and source proxies require independent validation, especially release dates, outcome contracts, causal relationships and calibration. The candidate sidecar cannot modify the core predictor, change recorded production forecasts or admit itself.
