from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from psychohistory.core.models import Forecast, Observation
from psychohistory.core.store import Store
from psychohistory.core.temporal import observed_vintages
from psychohistory.core.validation import validate_observations
from psychohistory.discovery.model import propagate
from psychohistory.g1.memetics import analyse_memetic_observations
from psychohistory.g3.transmission import lagged_response
from psychohistory.pipeline import evaluate
from psychohistory.validation.harmonic import evaluate_harmonic
from psychohistory.validation.scoring import brier


def t(i):
    return datetime(2020, 1, 1, tzinfo=UTC) + timedelta(days=i)


def series(lag=0):
    return [Observation(str(i), "x", t(i), t(i+lag), float(np.cos(2*np.pi*i/10)), "a")
            for i in range(120)]


def report(rows, **kw):
    return evaluate_harmonic(rows, series="x", as_of=t(119), periods_days=[10], window=41, **kw)


def test_fixed_publication_lag_and_seasonal_baseline():
    rows = series(2)
    assert report(rows)["n"] == 0
    r = report(rows, publication_lag_days=2)
    assert r["n"] > 0 and r["rmse"]["harmonic"] < 1e-10
    assert r["rmse"]["seasonal_naive_10d"] < 1e-10
    for row in r["rows"]:
        assert datetime.fromisoformat(row["origin"]) - datetime.fromisoformat(row["training_end"]) == timedelta(days=2)
        assert row["max_training_availability"] <= row["origin"] < row["outcome_available_at"]


def test_source_selection_and_propagation_exclusion():
    rows = series()
    rows += [replace(o, observation_id="b"+o.observation_id, source="b", value=10.) for o in rows]
    with pytest.raises(ValueError, match="multiple measurement sources"):
        report(rows)
    r = report(rows, source="a")
    assert r["rmse"]["harmonic"] < 1e-10 and r["source"] == "a"
    assert all(not i.startswith("b") for row in r["rows"] for i in row["training_ids"])
    events = [replace(o, observation_id="p"+o.observation_id, source="p", evidence_role="propagation") for o in series()]
    assert report(series()+events)["source"] == "a"


def test_known_target_excluded():
    rows = series()
    rows[50] = replace(rows[50], available_at=t(48))
    r = report(rows)
    assert r["skip_reasons"]["outcome_already_known"] == 1
    assert all(row["outcome_id"] != "50" for row in r["rows"])


def test_vintage_order_independent_and_source_relative():
    a = series()[0]
    b = replace(a, observation_id="b", source="b")
    c = replace(a, observation_id="c", available_at=t(1))
    d = replace(a, observation_id="d")
    assert len(observed_vintages([a,b],t(2))) == 2
    assert observed_vintages([a,d,c],t(2)) == observed_vintages([c,d,a],t(2)) == [c]
    for rows in ([a,d,c], [c,d,a]):
        with pytest.raises(ValueError, match="ambiguous vintage"):
            observed_vintages(rows,t(2),first=True)


def test_protocol_rejected_without_data():
    with pytest.raises(ValueError):
        evaluate_harmonic([], series="x", as_of=t(119), periods_days=[0], window=41)


def test_multiple_ancestry_labels_do_not_double_subtract():
    obs = [Observation(str(i),"m",t(i),t(i),1,"s",evidence_role="propagation",
                       content_ancestry=("a","b","c","a")) for i in range(4)]
    obs.append(Observation("z","m",t(4),t(4),1,"s",evidence_role="propagation",content_ancestry=("z",)))
    r = validate_observations(obs,t(5))
    assert r["content_ancestry_clusters"] == 2 and r["shared_content_ancestry"]["a"] == 4
    resonance = analyse_memetic_observations(obs)["social_resonance"]
    assert resonance["shared_lineage_repeat_fraction"] == pytest.approx(3/5)
    assert 0 <= resonance["endogenous_reproduction_fraction"] <= 1


def test_scoring_rejects_invalid_contracts(tmp_path):
    store = Store(tmp_path/"ledger.db")
    with pytest.raises(ValueError):
        store.add_forecast(Forecast("f","e",t(0),t(1),.2,"m",1.1))
    with pytest.raises(ValueError):
        store.add_forecast(Forecast("f","e",t(1),t(0),.2,"m",.3))
    with pytest.raises(ValueError):
        store.resolve("e", .7, t(2))
    with pytest.raises(ValueError):
        brier([("f",.2,.3,1),("f",.2,.3,1)])
    with pytest.raises(ValueError):
        brier([("f",.2,float("nan"),1)])


def test_transmission_parity():
    rng = np.random.default_rng(12)
    u = rng.normal(size=(30,3))
    k = rng.normal(size=(2,3,7))
    expected = np.stack([sum(np.convolve(u[:,j],k[i,j],mode="full")[:len(u)] for j in range(3)) for i in range(2)],axis=1)
    np.testing.assert_allclose(lagged_response(u,k), expected, atol=1e-12)
    np.testing.assert_allclose(propagate(u,k), expected, atol=1e-12)


def test_ledger_evaluation_declares_unexecuted_modules(tmp_path):
    r = evaluate(Store(tmp_path/"ledger.db"), t(0))
    assert r["execution_status"] == "DEVELOPMENT_ONLY" and not r["integrated_forecast"]
    assert {"HER","SRADM","G2_STOCHASTIC_STABILITY"}.issubset(r["unified_execution"]["not_executed"])
