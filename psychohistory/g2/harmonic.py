"""Candidate harmonic regression. Periods use the same time unit as t."""
import numpy as np


def _design(t, periods, centre, scale, drivers=None):
    t = np.asarray(t, dtype=float)
    cols = [np.ones(len(t)), (t-centre)/scale]
    for period in periods:
        angle = 2*np.pi*(t-centre)/period
        cols.extend([np.cos(angle), np.sin(angle)])
    if drivers is not None:
        cols.extend(np.asarray(drivers, dtype=float).T)
    return np.column_stack(cols)


def fit_harmonic(times, values, periods=(), drivers=None):
    """Fit local trend, harmonics and known origin-aligned drivers.

    No period search or significance claim. Refit on trailing windows for
    locally varying amplitude and phase; estimates remain experimental.
    """
    t, y, p = (np.asarray(v, dtype=float) for v in (times, values, periods))
    if t.ndim != 1 or y.shape != t.shape or p.ndim != 1 or len(t) < 4:
        raise ValueError("aligned one-dimensional inputs, >=4 observations required")
    if not all(np.isfinite(v).all() for v in (t, y, p)) or np.any(np.diff(t) <= 0) or np.any(p <= 0):
        raise ValueError("finite, increasing times and positive periods required")
    if drivers is not None:
        drivers = np.asarray(drivers, dtype=float)
        if drivers.ndim != 2 or len(drivers) != len(t) or not np.isfinite(drivers).all():
            raise ValueError("drivers must be a finite, aligned matrix")
    span = t[-1]-t[0]
    dt = np.diff(t)
    if len(p):
        if not np.allclose(dt, dt[0], rtol=1e-6, atol=1e-9):
            raise ValueError("regular sampling required; irregular spectral inference unresolved")
        if np.any(p <= 2*dt[0]) or np.any(3*p > span):
            raise ValueError("need periods above Nyquist limit and >=3 observed cycles")
        if len(p) > 1 and np.min(np.diff(np.sort(1/p))) < 1/span:
            raise ValueError("frequencies not separated at window resolution")
    x = _design(t, p, t[-1], span, drivers)
    if len(t) < 2*x.shape[1] or np.linalg.matrix_rank(x) < x.shape[1] or np.linalg.cond(x) > 1e6:
        raise ValueError("insufficient or ill-conditioned design")
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    components = []
    for k, period in enumerate(p):
        c, s = coef[2+2*k:4+2*k]
        components.append({"period": float(period), "amplitude": float(np.hypot(c, s)),
                           "phase_at_reference_rad": float(np.arctan2(-s, c))})
    return {"status": "EXPERIMENTAL", "reference_time": float(t[-1]), "scale": float(span),
            "periods": p.tolist(), "coefficients": coef.tolist(), "components": components,
            "frequency_resolution": float(1/span), "driver_count": 0 if drivers is None else drivers.shape[1]}


def predict_harmonic(model, times, drivers=None):
    t = np.asarray(times, dtype=float)
    if t.ndim != 1 or not np.isfinite(t).all():
        raise ValueError("finite one-dimensional prediction times required")
    if model["driver_count"]:
        if drivers is None or np.asarray(drivers).shape != (len(t), model["driver_count"]) or not np.isfinite(drivers).all():
            raise ValueError("provide known origin-aligned drivers")
    elif drivers is not None:
        raise ValueError("model has no drivers")
    return _design(t, model["periods"], model["reference_time"], model["scale"], drivers) @ model["coefficients"]
