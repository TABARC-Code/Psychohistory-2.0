from dataclasses import replace
from datetime import datetime, timezone, timedelta
import pytest
from psychohistory.sidecars.her import HistoricalDatum, evidence_packet

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
BASE = HistoricalDatum('a', 'catalogue', 'row 10', 'region A', 'artefact count', -3100, -2900, NOW, 'observed', 2, 'count', ('survey1',))


def test_neutral_packet_retains_disagreement_and_shared_ancestry():
    other = replace(BASE, datum_id='b', status='disputed', value=9)
    p = evidence_packet([other, BASE], NOW)
    assert p['records'] == (BASE, other)
    assert p == evidence_packet([BASE, other], NOW)
    assert p['shared_ancestry'] == {'survey1': ('a', 'b')}
    assert p['admission'] == 'NOT_ADMITTED'


def test_cutoff_and_unknown_availability():
    p = evidence_packet([BASE, replace(BASE, datum_id='b', available_at=None), replace(BASE, datum_id='c', available_at=NOW+timedelta(days=1))], NOW)
    assert p['records'] == (BASE,)
    assert p['unknown_availability_ids'] == ('b',)
    assert p['future_excluded_ids'] == ('c',)


def test_missing_is_not_zero():
    missing = replace(BASE, datum_id='b', status='missing', value=None)
    zero = replace(BASE, datum_id='c', value=0)
    assert evidence_packet([missing, zero], NOW)['records'] == (missing, zero)
    with pytest.raises(ValueError):
        replace(BASE, status='missing', value=0)
    with pytest.raises(ValueError):
        replace(BASE, status='surveyed_absence', value=None)


def test_invalid_chronology_and_duplicate_id():
    with pytest.raises(ValueError):
        replace(BASE, year_min=100)
    with pytest.raises(ValueError):
        replace(BASE, year_min=True)
    with pytest.raises(ValueError):
        evidence_packet([BASE, BASE], NOW)
    with pytest.raises(ValueError):
        evidence_packet([BASE], NOW.replace(tzinfo=None))


def test_surveyed_absence_is_explicit_and_not_measurement():
    absent = replace(BASE, status='surveyed_absence', value=None, observation_process='surveyed trench; detection limit unquantified')
    assert evidence_packet([absent], NOW)['records'][0].value is None
