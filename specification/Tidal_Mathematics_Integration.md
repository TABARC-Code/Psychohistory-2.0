# Psychohistory 2.4 — harmonic influence and delayed transmission

Experimental extension to the canonical specification of 6 October 2026. No celestial influence on human behaviour is assumed. The three measurement, evidence-independence and network-inference principles remain binding.

| Canonical sections | Extension |
|---|---|
| 42–43, G2 | Local harmonic regression, retaining OU and stochastic quasi-cycle comparators |
| 46, G3 | Directed finite-memory response kernels, distinct from exposure edges |
| 47, G23 | Phase synchronisation and resonance are candidate mechanisms; gate unchanged |
| 56–58 | Local amplitudes and reference-time phases for conditional recurrence |
| 59, 124 | Signed delayed receiving-node responses |
| 77–82 | Point-in-time rolling evaluation with auditable training and outcome identifiers |

## Harmonic estimator

    X_i(t) = b0 + b1 (t-r)/W
           + sum_k [c_k cos(2 pi (t-r)/P_k) + s_k sin(2 pi (t-r)/P_k)]
           + beta' Z(t) + epsilon(t)

r is the final training time, W the training span and P_k the predeclared period. Amplitude is sqrt(c_k²+s_k²); phase at r is atan2(-s_k,c_k). Align reference times before comparing phase, and treat phase as unresolved when amplitude is indistinguishable from zero. Numerical estimates alone do not establish identifiability. Z is optional origin-aligned known drivers; coefficients are conditional associations, not causal estimates. Future drivers must be known at origin or forecast independently. The CLI uses no drivers.

Ordinary least squares requires regular sampling, periods greater than twice the sampling interval, three observed cycles, frequency separation >= 1/W, sufficient observations, full rank and acceptable conditioning. These are conservative heuristics rather than sufficient scientific evidence. Trailing-window refits allow varying amplitude and phase, but frequency is fixed. A state-space variable-frequency phase model remains a candidate. Beat period for two stationary frequencies is 1/|f1-f2|; interference is not independent evidence.

## Delayed transmission

    R_i[t] = sum_j sum_l K[i,j,l] U_j[t-l]

U is time by source, K receiver by source by lag, R time by receiver. Signed kernel coefficients use compatible units, with zero prehistory assumed. Lag zero is contemporaneous, not predictive precedence. Supplied kernels are evaluated, not estimated causally. Potential attenuation beta/(1+D)^alpha uses measured dependency or network distance D and a learned candidate alpha. Resonance requires a fitted stable response model, uncertainty and common-driver controls. No inverse-cube social law or planetary predictor.

## Evaluation

The rolling daily-grid evaluator freezes periods, window, stride and horizon. Training uses latest then-visible vintages; scoring uses earliest stored release available by evaluation cutoff. Missing observations are skipped. First stored release is not guaranteed to be the true first release unless source coverage is complete. Compare RMSE with persistence and matched local trend. Record training IDs and availability, outcome ID and timing. Overlapping origins do not imply independent evidence. No automatic admission.

Before admission, preregister periods, windows, lags, targets, horizons and minimum effects; use nested temporal splits and untouched holdouts; compare seasonal-naive, autoregressive and matched-driver baselines; test stochastic and common-driver-preserving nulls with block-aware resampling and multiplicity corrections. Quantify forecast and phase uncertainty. Null tests, multiplicity and calibration remain UNMEASURED. G23 gate unchanged.

Physical benchmark sources: https://tidesandcurrents.noaa.gov/ ; https://api.tidesandcurrents.noaa.gov/api/prod/ ; https://environment.data.gov.uk/flood-monitoring/doc/tidegauge . Use hourly or finer sampling for semidiurnal tides; the daily CLI is unsuitable. NS_TIDE: DOI 10.1175/JTECH-D-12-00016.1. Publication-vintaged societal candidates: https://alfred.stlouisfed.org/ . Physical controls are not evidence of human periodicity. No live adapter or domain validation is included.

Engine 0.1.1 normalises stored timestamps to UTC, handles mixed legacy offsets, and scores each forecast once using its earliest eligible matured release at the requested evaluation cutoff. Explicit offsets remain required for store query cutoffs. This policy does not replace a domain-specific outcome contract.


## Point-in-time evaluation refinements

A scalar series is evaluated within a single named measurement source; propagation events are not scalar training values. A fixed, predeclared publication lag d gives training endpoint r = origin - d and target = origin + horizon. Each release is still checked against origin. All instants are normalised to UTC. Already-known targets, invalid values and missing or unpublished observations are excluded and skip reasons are reported. Integer periods also receive a same-phase seasonal-naive comparator using the latest observation no later than r; all RMSEs share the same target cohort. The protocol is checked before reading results. Source quality and first-release completeness remain external responsibilities. This is descriptive rolling evaluation, not an independent holdout or causal test.

The discovery propagation interface delegates to the G3 finite-lag kernel so HER synthetic controls and core transmission use the same numerical operation. The discovery harmonic fit and SRADM recurrence protocol remain separate comparators with different model assumptions and validation rules.
