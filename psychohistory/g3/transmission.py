"""Directed exposure and delayed response; no automatic causal interpretation."""
import numpy as np


def lagged_response(shocks, kernels):
    """R[t,i] = sum(j,l) K[i,j,l] U[t-l,j]. Zero prehistory assumed.

    Kernel weights must use explicitly compatible source/response units.
    Lag zero is contemporaneous, not evidence of predictive precedence.
    """
    u, k = np.asarray(shocks, float), np.asarray(kernels, float)
    if u.ndim != 2 or k.ndim != 3 or k.shape[1] != u.shape[1] or not u.shape[1] or not k.shape[0] or k.shape[2] < 1:
        raise ValueError("shocks time x source; kernels receiver x source x lag")
    if not np.isfinite(u).all() or not np.isfinite(k).all():
        raise ValueError("finite shocks and kernels required")
    response = np.zeros((len(u), k.shape[0]))
    for lag in range(min(k.shape[2], len(u))):
        response[lag:] += u[:len(u)-lag] @ k[:, :, lag].T
    if not np.isfinite(response).all():
        raise ValueError("non-finite response; check input scales")
    return response
