# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from psychohistory.sidecars.sradm.consequences import Link,propagate,ablate
from psychohistory.sidecars.sradm.ledger_transitions import annual_transition
from psychohistory.sidecars.sradm.experiments_v011 import T,NODES,links
try:
    from psychohistory.core.store import Store
    from psychohistory.core.models import Observation
except ImportError:Store=None

class Consequences(unittest.TestCase):
    def l(self,i,s,t,lo,hi,lag=1,when=T,status='documented'):
        return Link(i,s,t,lo,hi,lag,when,('root',),'mechanism','falsifier',status)
    def run_graph(self,ls,**kw):return propagate({'a':'A','b':'B','c':'C'},ls,'a',.1,T,**kw)
    def test_delayed_signed(self):
        r=self.run_graph([self.l('x','a','b',.5,.5,2),self.l('y','b','c',-.4,-.4,3)])
        self.assertEqual(r['results']['c']['first_reachable_step'],5);self.assertAlmostEqual(r['history'][5]['c']['midpoint'],-.02);self.assertTrue(r['results']['c']['cross_domain'])
    def test_interval_negative(self):
        r=self.run_graph([self.l('x','a','b',-.8,-.2),self.l('y','b','c',-.5,.5)])
        self.assertAlmostEqual(r['history'][2]['c']['lower'],-.04);self.assertAlmostEqual(r['history'][2]['c']['upper'],.04)
    def test_cancellation_ancestry(self):
        r=self.run_graph([self.l('x','a','b',1,1),self.l('y','b','c',-1,-1),self.l('z','a','c',1,1,2)])
        self.assertEqual(r['history'][2]['c']['midpoint'],0);self.assertEqual(r['results']['c']['links'],['x','y','z']);self.assertEqual(r['results']['c']['ancestry'],['root'])
    def test_feedback(self):
        r=self.run_graph([self.l('x','a','b',1,1),self.l('y','b','a',.5,.5)],horizon=4)
        self.assertAlmostEqual(r['history'][4]['a']['midpoint'],.025)
    def test_future(self):
        r=self.run_graph([self.l('x','a','b',1,1,when=T+timedelta(days=1))]);self.assertEqual(r['excluded']['x'],'future_evidence');self.assertNotIn('b',r['results'])
    def test_hypothesis_default(self):
        r=self.run_graph([self.l('x','a','b',1,1,status='hypothesis')]);self.assertEqual(r['excluded']['x'],'hypothesis');self.assertFalse(r['predictive_input_allowed'])
    def test_hypothesis_opt_in(self):
        r=self.run_graph([self.l('x','a','b',1,1,status='hypothesis')],include_hypotheses=True);self.assertIn('b',r['results'])
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.run_graph([self.l('x','a','b',1,1),self.l('y','a','b',.5,.5)])
    def test_ablation(self):
        r=ablate(NODES,links(),'alternative_capability',.1,T,include_hypotheses=True);self.assertGreater(r['conditional_link_removal_delta']['a']['switching'],0)
    def test_invalid_lag(self):
        with self.assertRaises(ValueError):self.l('x','a','b',1,1,0)
    def test_unknown_node(self):
        with self.assertRaises(ValueError):self.run_graph([self.l('x','a','unknown',1,1)])
    def test_short_horizon(self):
        self.assertNotIn('b',self.run_graph([self.l('x','a','b',1,1,lag=2)],horizon=1)['results'])
    def test_negative_impulse(self):
        r=propagate({'a':'A','b':'B'},[self.l('x','a','b',.2,.8)],'a',-.1,T);self.assertAlmostEqual(r['history'][1]['b']['lower'],-.08);self.assertAlmostEqual(r['history'][1]['b']['upper'],-.02)

@unittest.skipIf(Store is None,'Native repository required')
class LedgerTransitions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'db';self.store=Store(self.p)
    def tearDown(self):self.store.db.close();self.tmp.cleanup()
    def add(self,y,s,v,*,delay=30,vintage='first',quality=1.,suffix=''):
        t=datetime(y,12,31,tzinfo=timezone.utc);self.store.add_observation(Observation(f'{y}:{s}:{suffix}',s,t,t+timedelta(days=delay),v,'source',vintage=vintage,quality=quality,ancestry=(f'root:{y}',)))
    def base(self):
        for y,s,v in [(2020,20,100),(2021,25,120)]:self.add(y,'s',s);self.add(y,'v',v)
    def read(self,**kw):return annual_transition(self.p,T,'domain','s','v','units',**kw)
    def test_native_expansion_read_only(self):
        self.base();before=self.p.read_bytes();r=self.read();self.assertEqual(r['transition']['direction'],'EXPANSION');self.assertEqual(before,self.p.read_bytes());self.assertFalse(r['predictive_input_allowed']);self.assertEqual(len(r['output']['vector']['feature_ids']),2)
    def test_revision_excluded(self):
        self.base();self.add(2021,'s',5,vintage='revised',suffix='revision');self.assertEqual(self.read()['transition']['share_change_pp'],5)
    def test_missing_latest(self):
        self.base();self.add(2022,'s',40);self.assertEqual(self.read()['transition']['direction'],'UNRESOLVED')
    def test_future(self):
        self.base();self.add(2024,'s',90,delay=90);self.assertEqual(self.read()['transition']['periods'],[2020,2021])
    def test_duplicate(self):
        self.base();self.add(2021,'s',25,suffix='duplicate');self.assertRaises(ValueError,self.read)
    def test_quality(self):
        self.add(2020,'s',20,quality=.2);self.add(2020,'v',100);self.add(2021,'s',30);self.add(2021,'v',150);self.assertEqual(self.read(min_quality=.5)['transition']['direction'],'UNRESOLVED')
    def test_bad_share(self):
        self.add(2020,'s',120);self.add(2020,'v',100);self.add(2021,'s',30);self.add(2021,'v',150);self.assertRaises(ValueError,self.read)
