from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from psychohistory.core.models import Observation
from psychohistory.core.temporal import observed_vintages
from psychohistory.g2.harmonic import fit_harmonic, predict_harmonic
from psychohistory.g3.transmission import lagged_response
from psychohistory.validation.harmonic import evaluate_harmonic


def test_two_constituents_and_phase():
    t = np.arange(200.)
    y = 3+.01*t+2*np.cos(2*np.pi*t/10+.4)+.7*np.sin(2*np.pi*t/15)
    m = fit_harmonic(t, y, [10, 15])
    assert np.allclose([c["amplitude"] for c in m["components"]], [2, .7])
    f = np.arange(200., 220.)
    assert np.allclose(predict_harmonic(m, f), 3+.01*f+2*np.cos(2*np.pi*f/10+.4)+.7*np.sin(2*np.pi*f/15))


@pytest.mark.parametrize("periods", [[2], [90], [10, 10], [10, 10.1]])
def test_unresolved_cycles(periods):
    with pytest.raises(ValueError):
        fit_harmonic(np.arange(100.), np.zeros(100), periods)


def test_causal_transmission():
    u = np.zeros((8, 2))
    u[2, 0] = 3
    u[4, 1] = 2
    k = np.zeros((2, 2, 3))
    k[1, 0, 2] = .5
    k[0, 1, 1] = -2
    r = lagged_response(u, k)
    assert np.all(r[:4] == 0) and r[4, 1] == 1.5 and r[5, 0] == -4
    assert np.allclose(r[:5], lagged_response(u[:5], k))


def test_driver_comparator():
    t = np.arange(100.)
    d = np.random.default_rng(1).normal(size=(100, 1))
    y = 2*np.cos(2*np.pi*t/10)+3*d[:, 0]
    m = fit_harmonic(t, y, [10], d)
    assert np.allclose(predict_harmonic(m, t, d), y)
    with pytest.raises(ValueError):
        predict_harmonic(m, [100])


def T(i):
    return datetime(2020, 1, 1, tzinfo=timezone.utc)+timedelta(days=i)


def data(noise=False):
    rng = np.random.default_rng(4)
    return [Observation(str(i), "x", T(i), T(i), float(rng.normal() if noise else np.cos(2*np.pi*i/10)), "synthetic") for i in range(160)]


def test_rolling_origins_and_vintages():
    obs = data()
    obs.append(Observation("revision", "x", T(100), T(130), 10., "synthetic"))
    obs.append(Observation("future", "x", T(110), T(170), 999., "synthetic"))
    obs.append(Observation("scheduled", "x", T(190), T(10), 999., "synthetic"))
    r = evaluate_harmonic(obs, series="x", as_of=T(159), periods_days=[10], window=61, stride_days=3)
    assert r["n"] > 0 and not r["predictive_input"]
    clean = evaluate_harmonic(data(), series="x", as_of=T(159), periods_days=[10], window=61, stride_days=3)
    assert clean["rmse"]["harmonic"] < 1e-10 and clean["rmse"]["harmonic"] < clean["rmse"]["persistence"]
    for row in r["rows"]:
        assert row["max_training_availability"] <= row["origin"]
        assert "future" not in row["training_ids"] and "scheduled" not in row["training_ids"]
        if row["origin"] < T(130).isoformat():
            assert "revision" not in row["training_ids"]
    assert any("revision" in row["training_ids"] for row in r["rows"] if row["origin"] >= T(130).isoformat())
    assert observed_vintages(obs, T(159), first=True)[100].observation_id == "100"


def test_noise_never_admitted():
    r = evaluate_harmonic(data(True), series="x", as_of=T(159), periods_days=[10], window=61)
    assert r["status"] == "EXPERIMENTAL" and not r["predictive_input"] and r["null_test"] == "UNMEASURED"


def test_missing_grid_unresolved():
    r = evaluate_harmonic(data()[::2], series="x", as_of=T(159), periods_days=[10], window=61)
    assert r["status"] == "TEST_UNRESOLVED" and "rmse" not in r


def test_local_amplitude_changes():
    t = np.arange(200.)
    y = np.where(t < 100, 1., 3.)*np.cos(2*np.pi*t/10)
    a = fit_harmonic(t[:100], y[:100], [10])
    b = fit_harmonic(t[100:], y[100:], [10])
    assert np.isclose(a["components"][0]["amplitude"], 1.)
    assert np.isclose(b["components"][0]["amplitude"], 3.)


def test_ambiguous_vintage_rejected():
    obs = data()
    obs.append(Observation("other", "x", T(1), T(1), 5., "other"))
    with pytest.raises(ValueError):
        observed_vintages(obs, T(159))


def test_harmonic_cli_reads_store(tmp_path, monkeypatch, capsys):
    import json
    import sys

    from psychohistory.cli import main
    from psychohistory.core.store import Store

    path = tmp_path/"cli.db"
    store = Store(path)
    for observation in data():
        store.add_observation(observation)
    store.db.close()
    monkeypatch.setattr(sys, "argv", ["psychohistory", "--db", str(path),
                       "harmonic-evaluate", "--as-of", T(159).isoformat(), "--series", "x",
                       "--period-days", "10", "--window", "61", "--stride-days", "3"])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["n"] > 0 and report["rmse"]["harmonic"] < 1e-10
    assert not report["predictive_input"]
