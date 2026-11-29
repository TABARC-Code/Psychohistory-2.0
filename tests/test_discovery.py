import numpy as np
import pytest
from psychohistory.discovery.model import fit_harmonics, predict_harmonics, propagate, reconstruct, discrepancy


def test_harmonics_holdout():
    t = np.arange(200.)
    y = 2 + 3*np.cos(2*np.pi*t/12) + .7*np.sin(2*np.pi*t/17)
    fit = fit_harmonics(t[:140], y[:140], [1/12,1/17])
    np.testing.assert_allclose(predict_harmonics(fit,t[140:]),y[140:],atol=1e-10)


def test_causal_propagation():
    u = np.zeros((8,1))
    u[2,0] = 2
    np.testing.assert_allclose(propagate(u, [[[0,.5,1]]])[:,0], [0,0,0,1,2,0,0,0])


def test_inverse():
    K = np.array([[1,0],[0,1],[1,1.]])
    result = reconstruct(K@[2,3], K, np.eye(3), 0)
    np.testing.assert_allclose(result['amplitudes'],[2,3])
    assert result['status']=='EXPERIMENTAL'


def test_ambiguous_inverse():
    K = np.ones((3,2))
    assert reconstruct(np.ones(3),K,np.eye(3))['status']=='UNRESOLVED'


def test_discrepancy():
    assert discrepancy(.8,.2)==pytest.approx(.6)
    with pytest.raises(ValueError):
        discrepancy(1.1,.2)
