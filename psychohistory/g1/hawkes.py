"""Stationary exponential Hawkes candidate for a simple point process."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit


def fit_exponential_hawkes(events,T):
    e = np.asarray(events,float)
    if e.ndim != 1 or not np.isfinite(e).all() or not np.isfinite(T) or T <= 0:
        raise ValueError('finite event times and positive observation duration required')
    e = np.sort(e)
    if np.any(e < 0) or np.any(e > T) or np.any(np.diff(e) <= 0):
        raise ValueError('events must be distinct and within the observation window')
    if len(e) < 5:
        return {'status':'UNRESOLVED','reason':'need >=5 events'}
    e = e/T

    def params(z):
        mu, beta = np.exp(z[:2])
        n = expit(z[2])
        return mu,n*beta,beta,n

    def nll(z):
        mu,alpha,beta,n = params(z)
        # Exponential history can be accumulated recursively in O(n).
        h = 0.
        ll = np.log(mu)
        for gap in np.diff(e):
            h = np.exp(-beta*gap)*(1+h)
            ll += np.log(mu+alpha*h)
        integral = mu+n*np.sum(-np.expm1(-beta*(1-e)))
        return integral-ll

    r = minimize(nll, [np.log(len(e)*.5),0.,-1.], bounds=[(-20,20),(-20,20),(-20,12)], method='L-BFGS-B')
    if not r.success or not np.isfinite(r.fun):
        return {'status':'UNRESOLVED','reason':str(r.message)}
    mu,alpha,beta,n = params(r.x)
    mu,alpha,beta = mu/T,alpha/T,beta/T
    ll = -r.fun-len(e)*np.log(T)
    if not np.isfinite([mu,alpha,beta,n,ll]).all():
        return {'status':'UNRESOLVED','reason':'non-finite parameter estimates'}
    boundary = bool(n >= .999 or abs(r.x[0]) > 19.99 or abs(r.x[1]) > 19.99 or r.x[2] < -19.99)
    return {'status':'UNRESOLVED' if boundary else 'VALID','mu':float(mu),'alpha':float(alpha),'beta':float(beta),
            'branching_ratio':float(n),'log_likelihood':float(ll),'boundary_warning':boundary}
