from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json

import pytest

from psychohistory.sidecars.sradm.historical_analogy import Contract, Episode, Field, compare


C = Contract((Field('output', 'index', 'reconstruction', 'v1', 100),),
             'output', 'increase', 10, min_history=4)


def record(region, year, value, suffix='', **kwargs):
    data = {'datum_id': f'{region}-{year}{suffix}', 'source': 'archive',
            'locator': f'{region}/{year}', 'region': region, 'observable': 'output',
            'year_min': year, 'year_max': year, 'available_at': '2025-01-01T00:00:00+00:00',
            'status': 'observed', 'value': value, 'unit': 'index', 'ancestry': [f'root-{region}'],
            'observation_process': 'reconstruction', 'dating_method': 'documentary', 'vintage': 'v1'}
    data.update(kwargs)
    return data


def packet(records):
    p = {'schema': 'HER-research-v1', 'as_of': '2026-12-01T00:00:00+00:00',
         'records': records, 'shared_ancestry': {}, 'admission': 'NOT_ADMITTED', 'validation': 'UNMEASURED'}
    p['snapshot_sha256'] = sha256(json.dumps(p, sort_keys=True, ensure_ascii=False,
                                            separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    return p


def fixture():
    data, episodes = [], []
    for region, year, start, end in [('A', -500, 100, 125), ('B', -400, 105, 120),
                                     ('C', -300, 220, 210), ('D', -200, 250, 235),
                                     ('Q', 100, 103, 130)]:
        data.extend((record(region, year, start), record(region, year+10, end)))
        episodes.append(Episode(region, region, year, year, year+10, year+10))
    return data, episodes


def query(data, episodes, c=C):
    return next(r for r in compare(packet(data), episodes, c)['results'] if r['episode'] == 'Q')


def test_prior_analogues_and_counterexamples():
    data, episodes = fixture()
    result = query(data, episodes)
    assert result['history'] == ['D', 'C', 'B', 'A']
    assert [n['episode'] for n in result['neighbours']] == ['B', 'A']
    assert result['analogue'] == .75 and result['baseline'] == .5
    assert result['analogue_loss'] == .0625 and result['baseline_loss'] == .25
    assert not result['predictive_input_allowed']


def test_query_outcome_does_not_change_prediction():
    data, episodes = fixture()
    before = query(data, episodes)
    data[-1]['value'] = 95
    after = query(data, episodes)
    assert before['analogue'] == after['analogue']
    assert before['history'] == after['history']
    assert before['outcome'] != after['outcome']


def test_missing_outcome_does_not_prevent_diagnostic():
    data, episodes = fixture()
    result = query(data[:-1], episodes)
    assert result['analogue'] == .75 and result['evaluation'] == 'UNRESOLVED_OUTCOME'


@pytest.mark.parametrize('change', [{'status': 'missing', 'value': None}, {'status': 'disputed'},
                                  {'unit': 'other'}, {'observation_process': 'other'}, {'vintage': 'v2'},
                                  {'ancestry': []}, {'year_max': 101}, {'year_min': 99}])
def test_no_silent_imputation(change):
    data, episodes = fixture()
    data[-2].update(change)
    result = query(data, episodes)
    assert result['status'] == 'UNRESOLVED' and 'output' in result['errors']


def test_duplicate_measurement_unresolved():
    data, episodes = fixture()
    data.append(record('Q', 100, 105, 'revision'))
    assert query(data, episodes)['errors']['output'] == 'ambiguous records'


def test_shared_ancestry_and_same_region_are_excluded():
    data, episodes = fixture()
    data[0]['ancestry'] = ['root-Q']
    result = query(data, episodes)
    assert 'A' not in result['history'] and result['status'] == 'UNRESOLVED'
    data, episodes = fixture()
    episodes.append(Episode('same_region', 'Q', -100, -100, -90, -90))
    data.extend((record('Q', -100, 100), record('Q', -90, 150)))
    assert 'same_region' not in query(data, episodes)['history']


def test_future_and_incompatible_geometry_are_excluded():
    data, episodes = fixture()
    data.extend((record('E', 200, 103), record('E', 210, 140)))
    episodes.append(Episode('E', 'E', 200, 200, 210, 210))
    assert 'E' not in query(data, episodes)['history']
    episodes[0] = replace(episodes[0], feature_start=-501)
    assert 'A' not in query(data, episodes)['history']


def test_outcome_dependency_only_affects_scoring():
    data, episodes = fixture()
    data[-1]['ancestry'] = ['root-A']
    result = query(data, episodes)
    assert result['analogue'] == .75 and result['evaluation'] == 'DEPENDENT_OUTCOME'
    assert 'outcome' not in result


def test_snapshot_tampering_future_and_audit_refused():
    data, episodes = fixture()
    p = packet(data)
    p['records'][0]['value'] = 999
    with pytest.raises(ValueError, match='integrity'):
        compare(p, episodes, C)
    p = packet(data)
    p['audit'] = {}
    with pytest.raises(ValueError, match='without audit'):
        compare(p, episodes, C)
    data[0]['available_at'] = '2027-01-01T00:00:00+00:00'
    with pytest.raises(ValueError, match='future'):
        compare(packet(data), episodes, C)


def test_insufficient_similarity_abstains():
    data, episodes = fixture()
    assert query(data, episodes, replace(C, max_distance=.001))['reason'] == 'insufficient close analogues'


def test_decline_contract_and_deterministic_order():
    data, episodes = fixture()
    c = replace(C, direction='decrease')
    a = compare(packet(data), episodes, c)
    b = compare(packet(deepcopy(data)), reversed(episodes), c)
    assert a == b
    assert query(data, episodes, c)['outcome'] == 0


def test_native_her_registry(tmp_path):
    registry = pytest.importorskip('psychohistory.sidecars.registry')
    data, episodes = fixture()
    raw = tmp_path / 'records.jsonl'
    raw.write_text('\n'.join(json.dumps(row) for row in data), encoding='utf-8')
    manifest = dict.fromkeys(('dataset', 'version', 'source_url', 'licence', 'coverage', 'selection_rule'), 'synthetic')
    with registry.HistoricalRegistry(tmp_path / 'her.db') as db:
        db.import_jsonl(raw, manifest)
        export = db.export(registry.parse_time('2026-12-01T00:00:00+00:00'))
        assert db.verify()['integrity'] == 'VERIFIED'
        report = compare(export, episodes, C)
    assert report['metrics']['scored'] == 1
    assert report['validation'] == 'UNMEASURED'


def test_all_comparisons_and_outcome_provenance():
    data, episodes = fixture()
    result = query(data, episodes)
    assert len(result['comparisons']) == 4
    assert {r['outcome'] for r in result['comparisons']} == {0, 1}
    assert 'A--490' in result['history_evidence_ids']
    assert result['outcome_id'] == 'Q-110'


def test_unified_manifest_adapter():
    unified = pytest.importorskip('psychohistory.core.unified')
    from psychohistory.sidecars.sradm.historical_analogy import unified_report
    data, episodes = fixture()
    report = unified_report(compare(packet(data), episodes, C))
    assert report.status == unified.ModuleStatus.DIAGNOSTIC_ONLY
    assert report.module in unified.required_modules((report.module,))
    assert 'Q-110' in report.evidence_ids
    unresolved = unified_report(compare(packet(data), episodes, replace(C, max_distance=0)))
    assert unresolved.status == unified.ModuleStatus.UNRESOLVED


def test_existing_release_coverage_audit():
    from datetime import date
    from pathlib import Path
    from psychohistory.sidecars.sradm import historical_pilot
    path = Path(historical_pilot.__file__).parent / 'data' / 'cross_domain_releases.csv'
    result = historical_pilot.run(path, date(2026, 12, 1))
    assert result['records'] == 21
    assert result['comparable_annual_pairs'] == 17
    assert result['diagnostics'] == result['scored'] == 0
    assert all(r['metrics']['baseline_brier'] is None for r in result['reports'].values())
