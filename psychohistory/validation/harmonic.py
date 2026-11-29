"""Point-in-time rolling-origin continuous-value candidate evaluation."""
from datetime import timedelta

import numpy as np

from ..core.temporal import observed_vintages
from ..g2.harmonic import fit_harmonic, predict_harmonic


def evaluate_harmonic(observations, *, series, as_of, periods_days, window, horizon_days=1, stride_days=1):
    """Predeclared periods/window; exact daily grid; first release outcomes.

    No automatic admission, period selection, null test or uncertainty claim.
    Input observations may contain later vintages; each origin filters again.
    """
    if not all(type(v) is int and v > 0 for v in (window, horizon_days, stride_days)) or window < 4 or not len(periods_days):
        raise ValueError("positive integer window, horizon, stride and declared periods required")
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("explicit timestamp offset required")
    obs = [o for o in observations if o.series == series and o.available_at <= as_of and o.effective_at <= as_of]
    first = observed_vintages(obs, as_of, first=True)
    outcomes = {o.effective_at: o for o in first}
    rows = []
    skipped = 0
    if first:
        start = first[0].effective_at + timedelta(days=window-1)
        end = as_of - timedelta(days=horizon_days)
        origin = start
        while origin <= end:
            target = origin + timedelta(days=horizon_days)
            visible = {o.effective_at: o for o in observed_vintages(obs, origin)}
            grid = [origin-timedelta(days=i) for i in range(window-1, -1, -1)]
            if target not in outcomes or any(t not in visible for t in grid):
                skipped += 1
                origin += timedelta(days=stride_days)
                continue
            train = [visible[t] for t in grid]
            y = [o.value for o in train]
            try:
                t = np.arange(window, dtype=float)
                fit = fit_harmonic(t, y, periods_days)
                trend = fit_harmonic(t, y)
                future = [window-1+horizon_days]
                prediction = float(predict_harmonic(fit, future)[0])
                baseline = float(predict_harmonic(trend, future)[0])
            except ValueError:
                skipped += 1
                origin += timedelta(days=stride_days)
                continue
            actual = outcomes[target]
            rows.append({"origin": origin.isoformat(), "target": target.isoformat(),
                         "max_training_availability": max(o.available_at for o in train).isoformat(),
                         "training_ids": [o.observation_id for o in train],
                         "outcome_id": actual.observation_id, "outcome_available_at": actual.available_at.isoformat(),
                         "actual": actual.value, "harmonic": prediction, "trend": baseline, "persistence": y[-1]})
            origin += timedelta(days=stride_days)
    result = {"status": "EXPERIMENTAL" if rows else "TEST_UNRESOLVED", "predictive_input": False,
              "series": series, "as_of": as_of.isoformat(), "periods_days": list(periods_days), "window": window,
              "horizon_days": horizon_days, "stride_days": stride_days, "n": len(rows), "skipped": skipped,
              "null_test": "UNMEASURED", "multiplicity": "UNMEASURED", "calibration": "UNMEASURED", "rows": rows}
    if rows:
        result["rmse"] = {k: float(np.sqrt(np.mean([(r[k]-r["actual"])**2 for r in rows]))) for k in ("harmonic", "trend", "persistence")}
    return result
