import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from psychohistory.sidecars.sradm.backtest import Case
from psychohistory.sidecars.sradm.theory_learning import Theory, Protocol
from psychohistory.sidecars.sradm.contrarian import Evidence, Claim, Challenge, Finding, RULES, digest
from psychohistory.sidecars.sradm.recurrence import RecurrenceChallenge
from psychohistory.sidecars.sradm.research import candidate, review_candidate, ResearchRegistry, registered_theories
from psychohistory.sidecars.sradm.ledger_bridge import read_observations
UTC = timezone.utc

def dt(d):
    return datetime.combine(d, datetime.min.time(), UTC)

def fixture():
    t = date(2000, 1, 1)
    rows = []
    evidence = {}
    for i in range(80):
        d = t + timedelta(days=i * 4)
        row = Case(str(i), d, d + timedelta(days=1), d, d + timedelta(days=2), (0.0, float(i % 2) * 4 - 2), i % 2, 'sample')
        rows.append(row)
        evidence[row.entity, row.origin] = Evidence(str(i), dt(row.label_available), (f'root-{i}',), 'sample')
    p = Protocol(*(t + timedelta(days=i * 4) for i in (20, 40, 60, 81)), minimum=10)
    theories = (Theory('exposure', (1,), 'possible association', 'no gain'),)
    as_of = dt(p.evaluation_as_of)
    a = candidate(rows, theories, p, domain='market', outcome_contract='event:v1', author='analyst', as_of=as_of, evidence_mode='synthetic', case_evidence=evidence)
    return (rows, evidence, p, theories, as_of, a)

class ResearchTests(unittest.TestCase):

    def test_candidate(self):
        _, _, _, _, _, a = fixture()
        self.assertEqual(a['theory_evaluation']['status'], 'RESEARCH_CANDIDATE')
        self.assertFalse(a['predictive_input_allowed'])
        self.assertEqual(len(a['case_evidence']), 80)

    def test_future_evidence(self):
        rows, e, p, ts, t, _ = fixture()
        k = next(iter(e))
        e[k] = replace(e[k], available_at=t + timedelta(days=1))
        with self.assertRaises(ValueError):
            candidate(rows, ts, p, domain='market', outcome_contract='event:v1', author='analyst', as_of=t, evidence_mode='synthetic', case_evidence=e)

    def test_future_labels_excluded(self):
        rows, e, p, ts, t, a = fixture()
        d = p.evaluation_as_of + timedelta(days=2)
        rows.append(Case('future', d, d + timedelta(days=1), d, d + timedelta(days=2), (0.0, 0.0), 1, 'sample'))
        b = candidate(rows, ts, p, domain='market', outcome_contract='event:v1', author='analyst', as_of=t, evidence_mode='synthetic', case_evidence=e)
        self.assertEqual(a, b)

    def test_source_mismatch(self):
        rows, e, p, ts, t, _ = fixture()
        k = next(iter(e))
        e[k] = replace(e[k], source='other')
        with self.assertRaises(ValueError):
            candidate(rows, ts, p, domain='market', outcome_contract='event:v1', author='analyst', as_of=t, evidence_mode='synthetic', case_evidence=e)

    def test_review_requires_nine(self):
        _, e, _, _, t, a = fixture()
        ev = list(e.values())
        c = Claim('c', 'analyst', 'Theory has predictive value', 'market', t, 'test', tuple((x.id for x in ev)), 'mixed', digest(a))
        result = review_candidate(a, c, [], [], None, None, ev, t)
        self.assertEqual(result['research_disposition'], 'AWAITING_REVIEW')
        self.assertFalse(result['predictive_input_allowed'])

    def test_ninth_can_block(self):
        _, e, _, _, t, a = fixture()
        ev = list(e.values())
        later = t + timedelta(days=2)
        c = Claim('c', 'analyst', 'Theory has predictive value', 'market', t, 'test', tuple((x.id for x in ev)), 'mixed', digest(a))
        challenges = [Challenge(k, digest(c), 'reviewer', 'rival', 'error', 'unit', 0.0, True, t) for k in RULES]
        new = Evidence('independent', t + timedelta(days=1), ('unrelated-root',), 'other source')
        ev.append(new)
        fs = [Finding(digest(ch), (new.id,), -2.0, 0.1, 'response', 'assessment', later) for ch in challenges]
        rc = RecurrenceChallenge(digest(c), 'reviewer', 'nonrecurrence', 'error', 'unit', 0.0, True, t)
        rf = Finding(digest(rc), (new.id,), 2.0, 0.1, 'response', 'assessment', later)
        result = review_candidate(a, c, challenges, fs, rc, rf, ev, later)
        self.assertEqual(result['research_disposition'], 'REVISION_REQUIRED')
        rf = replace(rf, value=-2.0)
        result = review_candidate(a, c, challenges, fs, rc, rf, ev, later)
        self.assertEqual(result['research_disposition'], 'RESEARCH_REVIEW_COMPLETE')
        self.assertFalse(result['predictive_input_allowed'])

    def test_changed_evidence_rejected(self):
        _, e, _, _, t, a = fixture()
        ev = list(e.values())
        c = Claim('c', 'analyst', 'Theory has predictive value', 'market', t, 'test', tuple((x.id for x in ev)), 'mixed', digest(a))
        ev[0] = replace(ev[0], ancestry=('changed',))
        with self.assertRaises(ValueError):
            review_candidate(a, c, [], [], None, None, ev, t)

    def test_registry_no_reuse_or_overwrite(self):
        _, _, p, ts, t, a = fixture()
        with TemporaryDirectory() as d:
            r = ResearchRegistry(Path(d) / 'research.db')
            r.reserve('x', 'event:v1', p, ts, mode='synthetic', registered_at=t)
            self.assertEqual(r.record('x', a, recorded_at=t), digest(a))
            with self.assertRaises(ValueError):
                r.reserve('y', 'event:v1', p, ts, mode='synthetic', registered_at=t)
            with self.assertRaises(ValueError):
                r.record('x', a, recorded_at=t)

    def test_registry_rejects_late_prospective(self):
        _, _, p, ts, t, _ = fixture()
        with TemporaryDirectory() as d:
            r = ResearchRegistry(Path(d) / 'research.db')
            with self.assertRaises(ValueError):
                r.reserve('x', 'event:v1', p, ts, mode='prospective', registered_at=t)

    def test_theory_templates(self):
        self.assertEqual(registered_theories('civilisation', ['baseline', 'knowledge_access'])[0].features, (1,))
        self.assertEqual(registered_theories('narrative', ['baseline']), ())

    def test_propagation_excluded_from_measurements(self):
        from psychohistory.core.store import Store
        from psychohistory.core.models import Observation
        with TemporaryDirectory() as d:
            p = Path(d) / 'ledger.db'
            s = Store(p)
            t = dt(date(2020, 1, 1))
            s.add_observation(Observation('m', 'metric', t, t, 1.0, 'source', ancestry=('r',)))
            s.add_observation(Observation('p', 'metric', t, t, 100.0, 'source', ancestry=('r',)))
            columns = {r[1] for r in s.db.execute('PRAGMA table_info(observations)')}
            if 'evidence_role' not in columns:
                s.db.execute("ALTER TABLE observations ADD COLUMN evidence_role TEXT DEFAULT 'measurement'")
            s.db.execute("UPDATE observations SET evidence_role='propagation' WHERE observation_id='p'")
            s.db.commit()
            s.db.close()
            self.assertEqual([r.observation_id for r in read_observations(p, t)], ['m'])
if __name__ == '__main__':
    unittest.main()
