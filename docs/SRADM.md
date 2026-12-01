# SRADM 0.18 — structural discovery and adaptive theory research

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


## Historical mechanism recognition

`historical_analogy.compare(snapshot, episodes, contract)` consumes the non-audit HER research export. It compares reconstructed historical states, including astronomical years before 1 CE, without presenting modern archaeological or economic reconstructions as information available during the original episode.

Each `Field` specifies observable, unit, observation process, vintage and a fixed positive distance scale. Each `Episode` specifies a region and two non-overlapping intervals; each `Contract` defines an observable change, direction and threshold, distance radius and minimum sample sizes. Feature and outcome windows must have identical duration and separation across compared episodes. Measurements must have exactly one observed record with documented ancestry wholly contained in the specified window. Missing, disputed, ambiguous or boundary-crossing evidence is unresolved. No implicit imputation or change of measurement regime is performed.

For a query with feature vector x and historical state z, the distance is sqrt(mean(((x_j-z_j)/scale_j)^2)). Each eligible historical episode must finish before the query feature interval begins. One most recent eligible episode per other region is retained, greedily excluding shared evidence IDs and ancestry. Among these, the nearest registered number of cases within the fixed radius supplies a smoothed empirical event fraction (events+1)/(cases+2). The reference is the same smoothed fraction across all eligible prior cases. Both are compared on identical resolved query outcomes using Brier loss. Outcomes outside the radius are retained as contrasts. The query label is not used to select neighbours; shared query-outcome ancestry prevents scoring. These are descriptive diagnostic fractions, not calibrated probabilities.

Results bind the HER snapshot, contract and episode manifest hashes and preserve evidence IDs. `unified_report` adapts the result to a `ModuleReport` under the optional `SRADM_HISTORICAL_ANALOGY` registration. It does not alter the core pipeline or admit predictions. The nine-part contrarian review remains required for substantive claims.

The historical data selection, scales and thresholds must be declared before examining held-out outcomes. Region labels and recorded ancestry only approximate independence; shared research methods, geography and shocks can remain dependent. Reconstructed values carry historical uncertainty and source selection bias, and an internally hashed snapshot does not authenticate source evidence or timestamp the research protocol. Multiple historical analogues cannot establish causation. Civilisational growth and decline must be separate outcome contracts, not a single civilisation score.

Run `python -m psychohistory.sidecars.sradm.historical_pilot` to audit the previously collected retail, patent and renewable-capacity releases. The 21 records yield 17 comparable annual pairs but no eligible independent cross-region analogue diagnostics or scored outcomes. Retail survey regimes are separated. This is a coverage result, not an accuracy result. The data remain retrospective transcriptions rather than independently authenticated vintages.

For deeper historical evidence, the published [Navigating Polycrisis dataset](https://doi.org/10.5061/dryad.mkkwh715m) (Hoyer et al., 2023) includes over 150 pre-industrial crisis cases. The archive distinguishes observed, inferred and unknown binary codes; the latter two must not silently become observed values. It samples crises rather than an unbiased population of societies, so non-crisis comparisons are also necessary. The [Maddison Project Database 2023](https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023) offers reconstructed long-run GDP and population series, not direct measures of societal cohesion or knowledge. These datasets have not been ingested.
