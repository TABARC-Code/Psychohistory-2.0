import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from psychohistory.core.store import Store
from psychohistory.pipeline import evaluate
from psychohistory.sidecars.cli import main
from psychohistory.sidecars.her import HistoricalDatum
from psychohistory.sidecars.registry import HistoricalRegistry, datum_dict

T = datetime(2026, 1, 1, tzinfo=UTC)
BASE = HistoricalDatum('a', 'synthetic', 'row 1', 'A', 'count', -3000, -2900, T,
                       'observed', 2, 'count', ('parent',))
MANIFEST = {'dataset': 'synthetic', 'version': '1', 'source_url': 'urn:synthetic:fixture',
            'licence': 'test fixture', 'coverage': 'A and B', 'selection_rule': 'all fixture rows'}


def write(path, *records):
    path.write_text('\n'.join(json.dumps(datum_dict(r)) for r in records), encoding='utf-8')
    return path


def test_import_roundtrip_idempotent_and_conflicts_retained(tmp_path):
    other = replace(BASE, datum_id='b', status='disputed', value=3)
    f = write(tmp_path / 'r.jsonl', other, BASE)
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        first = reg.import_jsonl(f, MANIFEST)
        assert first == reg.import_jsonl(f, MANIFEST)
        p = reg.export(T)
        assert [x['datum_id'] for x in p['records']] == ['a', 'b']
        assert p['shared_ancestry'] == {'parent': ('a', 'b')}
        assert p['admission'] == 'NOT_ADMITTED'
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        assert reg.export(T) == p


def test_future_and_unknown_do_not_change_research_snapshot(tmp_path):
    f = tmp_path / 'r.jsonl'
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        reg.import_jsonl(write(f, BASE), MANIFEST)
        before = reg.export(T)
        future = replace(BASE, datum_id='future', available_at=T+timedelta(seconds=1))
        unknown = replace(BASE, datum_id='unknown', available_at=None)
        reg.import_jsonl(write(f, future, unknown), MANIFEST)
        assert reg.export(T) == before
        audit = reg.export(T, audit=True)
        assert audit['audit']['future_excluded_ids'] == ('future',)
        assert audit['audit']['unknown_availability_ids'] == ('unknown',)
        assert not audit['audit']['point_in_time_safe']


def test_failed_import_is_atomic_and_revisions_immutable(tmp_path):
    f = tmp_path / 'r.jsonl'
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        reg.import_jsonl(write(f, BASE), MANIFEST)
        before = reg.export(T, audit=True)
        with pytest.raises(ValueError, match='immutable'):
            reg.import_jsonl(write(f, replace(BASE, datum_id='b'), replace(BASE, value=99)), MANIFEST)
        assert reg.export(T, audit=True) == before


def test_timezone_cutoff_and_naive_rejected(tmp_path):
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        offset = timezone(timedelta(hours=3))
        reg.import_jsonl(write(tmp_path / 'r.jsonl', replace(BASE, available_at=T.astimezone(offset))), MANIFEST)
        assert len(reg.export(T)['records']) == 1
        with pytest.raises(ValueError):
            reg.export(T.replace(tzinfo=None))


def test_core_isolation_even_in_same_database(tmp_path):
    db = tmp_path / 'combined.db'
    core = Store(db)
    before = evaluate(core, T)
    with HistoricalRegistry(db) as reg:
        reg.import_jsonl(write(tmp_path / 'r.jsonl', BASE), MANIFEST)
        assert reg.export(T)['records']
    assert evaluate(core, T) == before


def test_cli_import_export(tmp_path, capsys):
    m = tmp_path / 'manifest.json'
    m.write_text(json.dumps(MANIFEST))
    f = write(tmp_path / 'r.jsonl', BASE)
    db = str(tmp_path / 'her.db')
    main(['--db', db, 'import', '--records', str(f), '--manifest', str(m)])
    assert json.loads(capsys.readouterr().out)['records'] == 1
    main(['--db', db, 'export', '--as-of', T.isoformat()])
    assert json.loads(capsys.readouterr().out)['records'][0]['datum_id'] == 'a'


def test_bad_input_rejected(tmp_path):
    f = tmp_path / 'r.jsonl'
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        f.write_text('{"datum_id":"a","datum_id":"b"}')
        with pytest.raises(ValueError, match='duplicate JSON key'):
            reg.import_jsonl(f, MANIFEST)
        with pytest.raises(ValueError):
            reg.import_jsonl(write(f, BASE), {})
        assert reg.export(T)['records'] == []


def test_synthetic_recovery_and_negative_controls():
    from psychohistory.sidecars.benchmark import run_benchmark
    report = run_benchmark()
    assert report['cases']['shared_source']['passes_demo_gate']
    assert not report['cases']['independent_local']['passes_demo_gate']
    assert not report['cases']['null']['passes_demo_gate']
    assert report['ambiguous_status'] == 'UNRESOLVED'
    assert report['empirical_validation'] == 'UNMEASURED'


@pytest.mark.parametrize('sql', [
    "UPDATE her_records SET payload='{}'",
    "UPDATE her_batches SET raw_bytes=X'00'",
    "DELETE FROM her_batch_records",
])
def test_integrity_verification(tmp_path, sql):
    with HistoricalRegistry(tmp_path / 'her.db') as reg:
        reg.import_jsonl(write(tmp_path / 'r.jsonl', BASE), MANIFEST)
        assert reg.verify()['integrity'] == 'VERIFIED'
        with reg.db:
            reg.db.execute(sql)
        with pytest.raises(ValueError, match='integrity mismatch'):
            reg.verify()
