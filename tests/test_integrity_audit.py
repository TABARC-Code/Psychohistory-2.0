from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import math

import numpy as np
import pytest

from psychohistory.core.models import Forecast, Observation
from psychohistory.core.store import Store
from psychohistory.core.temporal import observed_vintages
from psychohistory.core.unified import IncompleteUnifiedRun, ModuleReport, ModuleStatus, required_modules, validate_unified_run
from psychohistory.core.validation import validate_observations
from psychohistory.discovery.model import reconstruct, harmonic_basis
from psychohistory.g1.hawkes import fit_exponential_hawkes
from psychohistory.g1.memetics import analyse_memetic_observations
from psychohistory.g2.ou import fit_ou
from psychohistory.g23.gate import coupling_gate
from psychohistory.g3.spectral import laplacian_metrics
from psychohistory.sidecars.her_report import report_her
from psychohistory.sidecars.registry import HistoricalRegistry
from psychohistory.validation.scoring import brier

T = datetime(2026,1,1,tzinfo=UTC)


def obs(id_, ancestry=(), **kwargs):
    return Observation(id_, 'x', T, T, 1., 'source', ancestry=ancestry, **kwargs)


def test_shared_ancestry_no_double_subtraction():
    rows = [obs('a', ('x','x')), obs('b', ('x','y')), obs('c', ('y',))]
    result = validate_observations(rows,T)
    assert result['informational_breadth_upper_bound'] == 2
    assert result['measurement_ancestry_clusters'] == 1
    assert result['shared_measurement_ancestry'] == {'x':2,'y':2}
    assert validate_observations(rows[::-1],T) == result


def test_memetic_reuse_bounded_and_no_origin_claim():
    rows = [obs(str(i), ('a','b','c','d'), evidence_role='propagation') for i in range(3)]
    result = analyse_memetic_observations(rows)['social_resonance']
    assert result['shared_lineage_repeat_fraction'] == pytest.approx(2/3)
    assert result['endogenous_origin_status'] == 'UNRESOLVED'


def test_nonfinite_observation_rejected():
    assert not validate_observations([replace(obs('a'),value=math.inf)],T)['valid']


@pytest.mark.parametrize('gain', [math.nan, math.inf, -math.inf, True, 0, -1, None])
def test_gate_rejects_invalid_gain(gain):
    assert coupling_gate(out_of_sample_gain=gain,valid_null=True,identifiable=True,multiplicity_corrected=True)['status'] == 'TEST_UNRESOLVED'


def test_gate_requires_boolean_checks():
    assert coupling_gate(out_of_sample_gain=.1,valid_null='false',identifiable=True,multiplicity_corrected=True)['status'] == 'TEST_UNRESOLVED'
    assert coupling_gate(out_of_sample_gain=.1,valid_null=True,identifiable=True,multiplicity_corrected=True)['status'] == 'ADMITTED'


@pytest.mark.parametrize('p,b,y', [(math.nan,.4,1),(.5,math.inf,1),(1.1,.4,0),(.5,.4,.6),(.5,-1,1)])
def test_brier_rejects_invalid_rows(p,b,y):
    with pytest.raises(ValueError):
        brier([('f',p,b,y)])


def test_brier_rejects_duplicate_id():
    row = ('f',.3,.4,1)
    with pytest.raises(ValueError):
        brier([row,row])


def test_store_does_not_coerce_invalid_outcome(tmp_path):
    s = Store(tmp_path/'core.db')
    with pytest.raises(ValueError):
        s.resolve('event',.9,T)
    with pytest.raises(ValueError):
        s.add_forecast(Forecast('f','event',T,T+timedelta(days=1),.2,'m',2.))
    with pytest.raises(ValueError):
        s.add_forecast(Forecast('f','event',T,T,.2,'m'))
    assert s.scored() == []


def test_vintage_choice_independent_of_input_order():
    early = obs('early')
    tied = replace(early,observation_id='tie',value=4.)
    late = replace(early,observation_id='late',available_at=T+timedelta(days=1))
    cutoff = T+timedelta(days=2)
    assert observed_vintages([early,tied,late],cutoff) == [late]
    assert observed_vintages([late,tied,early],cutoff) == [late]
    with pytest.raises(ValueError):
        observed_vintages([late,early,tied],cutoff,first=True)


def test_her_registered_but_never_admitted():
    reports = {name:ModuleReport(name,ModuleStatus.ZERO_EVIDENCE) for name in required_modules()}
    assert report_her(None,T).status == ModuleStatus.UNAVAILABLE
    reports.pop('HER')
    with pytest.raises(IncompleteUnifiedRun):
        validate_unified_run(reports)
    reports['HER'] = ModuleReport('HER',ModuleStatus.ADMITTED)
    with pytest.raises(IncompleteUnifiedRun):
        validate_unified_run(reports)


def test_her_export_checks_integrity(tmp_path):
    path = tmp_path/'records.jsonl'
    raw = {'datum_id':'a','source':'fixture','locator':'row 1','region':'A','observable':'count',
           'year_min':-2000,'year_max':-1900,'available_at':T.isoformat(),'status':'observed','value':2,'unit':'count'}
    path.write_text(json.dumps(raw),encoding='utf-8')
    manifest = {'dataset':'fixture','version':'1','source_url':'urn:fixture','licence':'fixture','coverage':'A','selection_rule':'all'}
    with HistoricalRegistry(tmp_path/'her.db') as r:
        assert report_her(r,T).status == ModuleStatus.ZERO_EVIDENCE
        r.import_jsonl(path,manifest)
        assert report_her(r,T).evidence_ids == ('a',)
        with r.db:
            r.db.execute("DELETE FROM her_batch_records")
        with pytest.raises(ValueError,match='integrity mismatch'):
            r.export(T)


def test_invalid_inverse_and_graph():
    with pytest.raises(ValueError):
        reconstruct([1,2],np.eye(2),[[1,2],[2,1]])
    with pytest.raises(ValueError):
        reconstruct([],np.empty((0,1)),np.empty((0,0)))
    with pytest.raises(ValueError):
        laplacian_metrics([[0,-1],[-1,0]])
    with pytest.raises(ValueError):
        harmonic_basis([1e308],[1e308])


def test_ou_inputs_and_degenerate_data():
    with pytest.raises(ValueError):
        fit_ou([0,1,1,2],[1,2,3,4])
    assert fit_ou(range(8),np.ones(8))['status'] == 'UNRESOLVED'


def test_hawkes_invalid_window_and_duplicate_events():
    with pytest.raises(ValueError):
        fit_exponential_hawkes([0,1,1,2,3],4)
    with pytest.raises(ValueError):
        fit_exponential_hawkes([0,1,2,3,5],4)
    with pytest.raises(ValueError):
        fit_exponential_hawkes([0,1,2,3,4],0)
    fit = fit_exponential_hawkes([.2,.5,.9,1.,1.15,1.8,2.5,3.7],4.)
    assert fit['status'] in ('VALID','UNRESOLVED')
    if 'branching_ratio' in fit:
        assert 0 < fit['branching_ratio'] < 1
