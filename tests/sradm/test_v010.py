# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest,tempfile,sqlite3
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from psychohistory.sidecars.sradm.transitions import Release,transition,replay,read_releases
from psychohistory.sidecars.sradm.ledger_bridge import bridge
try:
    from psychohistory.core.store import Store
    from psychohistory.core.models import Observation
except ImportError:Store=None
class TestTransition(unittest.TestCase):
    def r(self,y,s,v):return Release(y,date(y+1,4,1),s,v,'source',str(y))
    def test_expansion(self):self.assertEqual(transition([self.r(2020,20,100),self.r(2021,30,120)],date(2022,4,1))['direction'],'EXPANSION')
    def test_contraction(self):self.assertEqual(transition([self.r(2020,30,120),self.r(2021,20,100)],date(2022,4,1))['direction'],'CONTRACTION')
    def test_mixed(self):self.assertEqual(transition([self.r(2020,20,120),self.r(2021,30,100)],date(2022,4,1))['direction'],'MIXED')
    def test_future(self):self.assertEqual(transition([self.r(2020,20,100),self.r(2021,30,120)],date(2022,3,1))['status'],'UNRESOLVED')
    def test_gap(self):self.assertEqual(transition([self.r(2020,20,100),self.r(2022,30,120)],date(2023,4,1))['status'],'UNRESOLVED')
    def test_conflict(self):
        with self.assertRaises(ValueError):transition([self.r(2020,20,100),self.r(2020,30,100)],date(2021,4,1))
    def test_revision(self):
        rows=[self.r(2020,20,100),Release(2020,date(2022,3,1),90,200,'source','revision'),self.r(2021,30,120)]
        self.assertEqual(transition(rows,date(2022,4,1))['share_change_pp'],10)
    def test_replay(self):
        r=replay(read_releases((Path(__file__).resolve().parents[2] / 'psychohistory' / 'sidecars' / 'sradm')/'data/renewable_releases.csv'),date(2025,12,31));self.assertEqual(len(r['predictions']),3);self.assertEqual(r['admission'],'TEST_UNRESOLVED')
@unittest.skipIf(Store is None,'Psychohistory repo required')
class TestBridge(unittest.TestCase):
    def test_actual_store(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'ledger.db';store=Store(p);t=datetime(2024,1,1,tzinfo=timezone.utc)
            store.add_observation(Observation('a','series',t,t,1.,'source',ancestry=('root',)))
            store.add_observation(Observation('b','series',t,t+timedelta(days=1),2.,'source',ancestry=('root',)))
            before=p.read_bytes();r=bridge(p,t,'energy',{'series':'GW','missing':'GW'});self.assertEqual(r['output']['signal']['values']['series']['value'],1.);self.assertFalse(r['predictive_input_allowed']);self.assertEqual(r['missing_series'],['missing']);self.assertEqual(before,p.read_bytes());store.db.close()
    def test_offset(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'ledger.db';store=Store(p);t=datetime(2024,1,1,tzinfo=timezone.utc)
            a=datetime(2024,1,1,1,tzinfo=timezone(timedelta(hours=2)))
            store.add_observation(Observation('a','s',a,a,1.,'source',ancestry=('root',)))
            self.assertIn('s',bridge(p,t,'energy',{'s':'GW'})['output']['signal']['values']);store.db.close()
    def test_ancestry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'ledger.db';store=Store(p);t=datetime(2024,1,1,tzinfo=timezone.utc)
            store.add_observation(Observation('a','s',t,t,1.,'source'))
            with self.assertRaises(ValueError):bridge(p,t,'energy',{'s':'GW'})
            store.db.close()
