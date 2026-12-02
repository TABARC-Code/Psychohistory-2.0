"""Experimental harmonic and inverse structural diagnostics. No calibrated hazards."""
import numpy as np
from scipy.optimize import lsq_linear


def harmonic_basis(t, frequencies):
    t = np.asarray(t, float)
    f = np.asarray(frequencies, float)
    if t.ndim != 1 or f.ndim != 1 or not np.isfinite(t).all() or not np.isfinite(f).all() or np.any(f <= 0):
        raise ValueError('finite one-dimensional times and positive frequencies required')
    with np.errstate(over='ignore', invalid='ignore'):
        phase = 2 * np.pi * t[:, None] * f[None, :]
    if not np.isfinite(phase).all():
        raise ValueError('non-finite harmonic phase')
    return np.column_stack((np.ones(len(t)), np.cos(phase), np.sin(phase)))


def fit_harmonics(t, y, frequencies):
    """Fit pre-registered frequencies on training data only; use predict_harmonics for holdouts."""
    t, y, f = np.asarray(t, float), np.asarray(y, float), np.asarray(frequencies, float)
    H = harmonic_basis(t, f)
    if y.shape != t.shape or not np.isfinite(y).all() or len(t) < H.shape[1] or np.linalg.matrix_rank(H) < H.shape[1]:
        raise ValueError('unidentified harmonic fit')
    condition = float(np.linalg.cond(H))
    if condition > 1e8:
        raise ValueError('ill-conditioned harmonic fit')
    coef = np.linalg.lstsq(H, y, rcond=None)[0]
    return {'frequencies': f.copy(), 'coef': coef, 'status': 'EXPERIMENTAL', 'condition': condition}


def predict_harmonics(fit, t):
    return harmonic_basis(t, fit['frequencies']) @ fit['coef']


def propagate(inputs, kernels):
    """Discrete causal convolution: kernels[receiver,source,lag], inputs[time,source]."""
    u, k = np.asarray(inputs, float), np.asarray(kernels, float)
    if u.ndim != 2 or k.ndim != 3 or k.shape[1] != u.shape[1] or not all(k.shape) or not len(u) or not np.isfinite(u).all() or not np.isfinite(k).all():
        raise ValueError('invalid causal convolution inputs')
    out = np.zeros((len(u), k.shape[0]))
    for i in range(k.shape[0]):
        for j in range(k.shape[1]):
            out[:, i] += np.convolve(u[:, j], k[i,j], mode='full')[:len(u)]
    return out


def reconstruct(residual, design, covariance, penalty=0.1):
    """Whitened non-negative ridge inverse; candidate source amplitudes, not probabilities."""
    r, K, C = (np.asarray(x, float) for x in (residual, design, covariance))
    if r.ndim != 1 or K.ndim != 2 or K.shape[0] != len(r) or C.shape != (len(r), len(r)) or not len(r) or not K.shape[1] or not np.isfinite(penalty) or penalty < 0 or not all(np.isfinite(x).all() for x in (r,K,C)) or not np.allclose(C,C.T,rtol=1e-10,atol=0):
        raise ValueError('invalid inverse problem')
    try:
        L = np.linalg.cholesky(C)
    except np.linalg.LinAlgError as exc:
        raise ValueError('covariance must be positive definite') from exc
    A, b = np.linalg.solve(L,K), np.linalg.solve(L,r)
    rank = np.linalg.matrix_rank(A)
    condition = float(np.linalg.cond(A))
    z = lsq_linear(np.vstack((A,np.sqrt(penalty)*np.eye(K.shape[1]))), np.r_[b,np.zeros(K.shape[1])], bounds=(0,np.inf))
    if not z.success or not np.isfinite(z.x).all():
        raise RuntimeError('inverse optimisation failed')
    return {'amplitudes': z.x, 'whitened_residual': b-A@z.x, 'rank': int(rank), 'condition': condition, 'status': 'UNRESOLVED' if rank < K.shape[1] or condition > 1e8 else 'EXPERIMENTAL'}


def discrepancy(independent, consensus):
    """Same outcome, horizon, vintage and as-of must be checked by caller."""
    p, q = float(independent), float(consensus)
    if not (0 <= p <= 1 and 0 <= q <= 1):
        raise ValueError('probabilities must lie in [0,1]')
    return p-q
