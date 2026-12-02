"""Exact-transition OU likelihood; diagnostic, not a calibrated event probability."""
import numpy as np
from scipy.optimize import minimize


def fit_ou(times, values):
    t, x = np.asarray(times,float), np.asarray(values,float)
    if t.ndim != 1 or x.shape != t.shape or not np.isfinite(t).all() or not np.isfinite(x).all() or np.any(np.diff(t) <= 0):
        raise ValueError('finite aligned observations and strictly increasing times required')
    if len(x) < 4:
        return {'status':'UNRESOLVED','reason':'need >=4 observations'}
    scale = float(np.std(x))
    step = float(np.median(np.diff(t)))
    centre = float(np.mean(x))
    if not np.isfinite(scale) or scale <= 0 or not np.isfinite(step) or step <= 0 or not np.isfinite(centre):
        return {'status':'UNRESOLVED','reason':'degenerate observation scale'}
    dt = np.diff(t)/step
    x = (x-centre)/scale
    prev, nxt = x[:-1], x[1:]

    def nll(z):
        a, mu, sigma = np.exp(z[0]), z[1], np.exp(z[2])
        e = np.exp(-a*dt)
        m = mu+(prev-mu)*e
        v = sigma*sigma/(2*a)*(-np.expm1(-2*a*dt))
        return .5*np.sum(np.log(2*np.pi*v)+(nxt-m)**2/v)

    bounds = [(-20,20),(None,None),(-20,20)]
    r = minimize(nll, [np.log(.1),0.,0.], bounds=bounds, method='L-BFGS-B')
    if not r.success or not np.isfinite(r.fun):
        return {'status':'UNRESOLVED','reason':str(r.message)}
    a, mu, sigma = np.exp(r.x[0])/step, centre+r.x[1]*scale, np.exp(r.x[2])*scale/np.sqrt(step)
    likelihood = -r.fun-(len(x)-1)*np.log(scale)
    recovery = 1/a
    if not np.isfinite([a,mu,sigma,likelihood,recovery]).all() or min(a,sigma) <= 0:
        return {'status':'UNRESOLVED','reason':'non-finite parameter estimates'}
    boundary = bool(r.x[0] < -9 or abs(r.x[0]) > 19.99 or abs(r.x[2]) > 19.99)
    return {'status':'UNRESOLVED' if boundary else 'VALID','a':float(a),'mu':float(mu),'sigma':float(sigma),
            'recovery_time':float(recovery),'log_likelihood':float(likelihood),'boundary_warning':boundary}
