"""Synthetic HER/ICOR/DHIM integration check; no historical performance claims."""
import numpy as np

from ..discovery.model import propagate, reconstruct


def run_benchmark():
    n = 48
    impulse = np.zeros((n, 2))
    impulse[3, :] = 1
    kernels = np.zeros((3, 2, 16))
    for region in range(3):
        for source in range(2):
            delay = (region + 1) * (source + 1)
            lag = np.arange(16 - delay)
            kernels[region, source, delay:] = (1 + .3 * region) * np.exp(-lag / 7) * np.cos(lag * (.4 + .2 * source))
    templates = []
    for j in range(2):
        u = np.zeros_like(impulse)
        u[:, j] = impulse[:, j]
        templates.append(propagate(u, kernels).ravel())
    design = np.column_stack(templates)
    train = np.tile([True, True, False], n)
    holdout = ~train
    rng = np.random.default_rng(24)
    covariance = np.eye(int(train.sum())) * .05**2
    cases = {}
    for name, y in {
        'shared_source': 1.4 * design[:, 0],
        'independent_local': np.column_stack((np.sin(np.arange(n)), np.zeros(n), np.cos(np.arange(n)))).ravel() * .3,
        'null': np.zeros(n * 3),
    }.items():
        y = y + rng.normal(0, .05, size=y.size)
        fit = reconstruct(y[train], design[train], covariance, penalty=.1)
        prediction = design[holdout] @ fit['amplitudes']
        error = float(np.mean((y[holdout] - prediction)**2))
        baseline = float(np.mean(y[holdout]**2))
        gain = 1 - error / baseline if baseline > 0 else None
        cases[name] = {'candidate_amplitudes': fit['amplitudes'].tolist(),
                       'holdout_mse': error, 'null_mse': baseline, 'relative_gain': gain,
                       'passes_demo_gate': bool(fit['status'] != 'UNRESOLVED' and gain is not None and gain > .2)}
    ambiguous = reconstruct(design[train, 0], np.repeat(design[train, :1], 2, axis=1), covariance)
    return {'kind': 'SYNTHETIC_ONLY', 'seed': 24, 'held_out_region': 2,
            'cases': cases, 'ambiguous_status': ambiguous['status'],
            'admission': 'NOT_ADMITTED', 'empirical_validation': 'UNMEASURED'}
