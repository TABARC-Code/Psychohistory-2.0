"""Point-in-time rolling-origin continuous-value candidate evaluation."""
from collections import Counter
from dataclasses import replace
from datetime import UTC, timedelta
from math import ceil, isfinite

import numpy as np

from ..core.temporal import observed_vintages
from ..g2.harmonic import fit_harmonic, predict_harmonic


def evaluate_harmonic(observations, *, series, as_of, periods_days, window,
                      horizon_days=1, stride_days=1, source=None, publication_lag_days=0):
    """Predeclared periods/window, UTC daily grid and first stored release outcomes.

    A fixed publication lag moves the last training effective date back from
    the forecast origin. Actual publication times are still checked individually.
    No automatic admission, period selection, null test or uncertainty claim.
    """
    if not all(type(v) is int and v > 0 for v in (window, horizon_days, stride_days)) or window < 4:
        raise ValueError("positive integer window, horizon and stride required")
    if type(publication_lag_days) is not int or publication_lag_days < 0:
        raise ValueError("non-negative integer publication lag required")
    if as_of.utcoffset() is None:
        raise ValueError("explicit timestamp offset required")
    as_of = as_of.astimezone(UTC)
    periods = np.asarray(periods_days, dtype=float)
    if periods.ndim != 1 or not len(periods):
        raise ValueError("predeclared periods required")
    t = np.arange(window, dtype=float)
    # Reject an invalid protocol, even when no observations are available.
    fit_harmonic(t, np.zeros(window), periods)
    obs = []
    for o in observations:
        if o.series != series or o.evidence_role != "measurement" or (source is not None and o.source != source):
            continue
        if o.available_at.utcoffset() is None or o.effective_at.utcoffset() is None:
            raise ValueError("explicit observation offsets required")
        if o.available_at <= as_of and o.effective_at <= as_of:
            obs.append(replace(o, effective_at=o.effective_at.astimezone(UTC),
                               available_at=o.available_at.astimezone(UTC)))
    sources = sorted({o.source for o in obs})
    if len(sources) > 1:
        raise ValueError("multiple measurement sources; specify source explicitly")
    if source is None and sources:
        source = sources[0]
    first = observed_vintages(obs, as_of, first=True)
    outcomes = {o.effective_at: o for o in first}
    rows, reasons = [], Counter()
    seasonal = [int(p) for p in periods if float(p).is_integer()]
    step = timedelta(days=stride_days)
    lag = timedelta(days=publication_lag_days)
    horizon = timedelta(days=horizon_days)
    if first:
        origin = first[0].effective_at + timedelta(days=window-1) + lag
        end = min(as_of, first[-1].effective_at) - horizon
        while origin <= end:
            target = origin + horizon
            train_end = origin - lag
            visible = {o.effective_at: o for o in observed_vintages(obs, origin)}
            grid = [train_end-timedelta(days=i) for i in range(window-1, -1, -1)]
            actual = outcomes.get(target)
            reason = None
            if actual is None:
                reason = "missing_outcome"
            elif actual.available_at <= origin:
                reason = "outcome_already_known"
            elif any(d not in visible for d in grid):
                reason = "missing_or_unreleased_training"
            if reason is not None:
                reasons[reason] += 1
                origin += step
                continue
            train = [visible[d] for d in grid]
            y = [o.value for o in train]
            if not all(o.value is not None and isfinite(o.value) and 0 < o.quality <= 1 for o in [*train, actual]):
                reasons["invalid_measurement"] += 1
                origin += step
                continue
            try:
                fit = fit_harmonic(t, y, periods)
                trend = fit_harmonic(t, y)
                ahead = horizon_days + publication_lag_days
                future = [window-1+ahead]
                prediction = float(predict_harmonic(fit, future)[0])
                baseline = float(predict_harmonic(trend, future)[0])
            except (ValueError, np.linalg.LinAlgError):
                reasons["unresolved_fit"] += 1
                origin += step
                continue
            row = {"origin": origin.isoformat(), "target": target.isoformat(),
                   "training_end": train_end.isoformat(),
                   "max_training_availability": max(o.available_at for o in train).isoformat(),
                   "training_ids": [o.observation_id for o in train],
                   "outcome_id": actual.observation_id, "outcome_available_at": actual.available_at.isoformat(),
                   "actual": actual.value, "harmonic": prediction, "trend": baseline, "persistence": y[-1]}
            for p in seasonal:
                # Last same-phase observed value at or before training_end.
                row[f"seasonal_naive_{p}d"] = y[window-1+ahead-ceil(ahead/p)*p]
            rows.append(row)
            origin += step
    result = {"status": "EXPERIMENTAL" if rows else "TEST_UNRESOLVED", "predictive_input": False,
              "series": series, "source": source, "as_of": as_of.isoformat(),
              "periods_days": periods.tolist(), "window": window, "publication_lag_days": publication_lag_days,
              "horizon_days": horizon_days, "stride_days": stride_days, "n": len(rows),
              "skipped": sum(reasons.values()), "skip_reasons": dict(reasons),
              "outcome_policy": "earliest_stored_release", "null_test": "UNMEASURED",
              "multiplicity": "UNMEASURED", "calibration": "UNMEASURED", "rows": rows}
    if rows:
        comparators = ["harmonic", "trend", "persistence", *(f"seasonal_naive_{p}d" for p in seasonal)]
        result["rmse"] = {k: float(np.sqrt(np.mean([(r[k]-r["actual"])**2 for r in rows]))) for k in comparators}
    return result
