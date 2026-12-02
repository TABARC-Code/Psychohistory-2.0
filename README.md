# Psychohistory 2.4 — executable research engine

This repository implements the Psychohistory 2.4 specification as an auditable point-in-time analysis system. It is a research framework, not a claim that historical or social systems are deterministically predictable.

## Non-negotiable rules

1. **Measurement Validity:** an unquantified, unidentified or unvalidated quantity is not yet a measurement.
2. **Evidence Independence:** distinct labels do not imply independent evidence.
3. **Network Inference:** a locally valid/significant result is not automatically a globally valid discovery.
4. Every evaluation is point-in-time. `available_at > as_of` is future information and is rejected.
5. Unknown validation statistics remain `UNMEASURED`; the engine never fabricates Brier scores, calibration, false-alert rates or lead time.
6. Experimental modules do not become predictive inputs merely by producing a statistic.

## Install and run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
psychohistory evaluate --as-of 2026-10-06T17:00:00+00:00
```

## Implemented in v0.1.1

The runnable spine includes SQLite vintage storage, point-in-time reconstruction, observation ancestry, revision and transaction-pipeline metadata, immutable forecast IDs, matured-outcome scoring, base-rate/persistence baselines, exact-transition OU estimation, exponential Hawkes estimation, Laplacian fragmentation metrics, Brier/Brier-skill scoring and a conservative G23 admission gate.

G23, anchors and domain sidecars remain **experimental**. Their presence in the repository is not empirical validation.

## Canonical specification

The complete mathematical specification is maintained as a versioned project artifact. Binary canonical documents are intentionally not injected through the GitHub text-content connector; implementation changes must state which specification contract they implement and must not silently upgrade candidate models to validated evidence.

## GitHub Actions

`CI` runs tests on Python 3.11/3.12. `Scheduled evaluation` can run daily or manually and uploads the JSON evaluation as an artifact. It does not download arbitrary live data: source adapters must preserve publication time, vintage and provenance before they are admitted.


## Memetic evidence semantics

G1 treats repeated or copied content as claim-relative evidence. Shared content ancestry reduces independence for truth, origin and attribution claims, but distinct reproductions remain observations of propagation, penetration, synchronisation, mutation, topology and coordination. Memetic social-resonance diagnostics treat repetition, parody, mutation, persistence, independent recreation and cross-community spread as behavioural telemetry; they do not equate repetition with endorsement or claim to directly measure a collective subconscious.

Coordination and attribution are separate inference stages. A coordination result cannot by itself establish domestic or foreign-state manipulation. See `specification/MEMETIC_EVIDENCE_ADDENDUM.md`.

## Historical intelligence research

The historical guide reconstructs a monthly observation window, retrieves non-overlapping precedents whose outcomes were already known, and records opposing outcomes as counterexamples. It uses separate state and trajectory distance gates and abstains when evidence is insufficient. It never changes production forecast probabilities.

```bash
psychohistory --db registry/psychohistory.db historical-guide --as-of 2026-11-29T00:00:00+00:00 --series SERIES --source SOURCE
```

See [historical inference](docs/HISTORICAL_INTELLIGENCE.md).

## Independent historical evidence (HER)

HER retains historical observations, contradictions, uncertain dates and explicit missingness in a separate SQLite registry. Source recovery (ICOR), structural discrepancy (ICSD) and harmonic propagation (DHIM) are experimental diagnostics, not forecast inputs. See [HER](specification/HER_Sidecar.md).

```bash
psychohistory-her --db registry/her.db import --records examples/her/records.jsonl --manifest examples/her/manifest.json
psychohistory-her --db registry/her.db verify
psychohistory-her --db registry/her.db export --as-of 2026-11-29T00:00:00+00:00
psychohistory-her benchmark
```

## Harmonic influence and delayed transmission

The experimental G2 harmonic estimator separates predeclared periodic constituents from a local trend. G3 supports directed finite-lag shock response using supplied kernels. Rolling-origin evaluation compares harmonic forecasts with trend and persistence without admitting new predictive inputs.

```bash
psychohistory --db registry/psychohistory.db harmonic-evaluate --as-of 2026-10-06T17:00:00+00:00 --series SERIES --period-days 7 30 --window 120
```

The command requires an already populated regular daily series with matching UTC effective timestamps. See [the harmonic integration specification](specification/Tidal_Mathematics_Integration.md). No domain performance or causal coupling has been established. Outcome scoring is restricted to the evaluation cutoff and selects one earliest eligible matured release per forecast.

## Structural discovery and adaptive research

SRADM 0.17 is available as a candidate research sidecar. It links structural analysis, historical recurrence and adaptive theory evaluation to nine-part contrarian review, without admitting its outputs into production forecasts. See [SRADM](docs/SRADM.md).


### Evidence and evaluation boundaries

Use `harmonic-evaluate --source SOURCE --publication-lag-days N` for a source-specific daily series with a fixed release lag. The report includes skip reasons and integer-period seasonal-naive comparators. G1 connected ancestry counts are grouping diagnostics, not a proof of independence or endogenous reproduction. The default ledger evaluator is explicitly development-only and identifies registered families it has not executed; it is not the complete integrated predictor.
