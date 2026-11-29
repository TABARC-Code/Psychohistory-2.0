# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from datetime import date
from psychohistory.sidecars.sradm.network import Edge,simulate
D=date(2005,12,31)
def edge(a,b,lo=.5,hi=.5,when=D,status='documented'):
    return Edge(a,b,lo,hi,when,'synthetic fixture',status)
class TestNetwork(unittest.TestCase):
    def test_delay(self):
        r=simulate(['a','b','c'],[edge('a','b'),edge('b','c')],{'a':.8},D,steps=3)
        self.assertEqual(r['history'][1]['nodes']['b']['midpoint'],0)
        self.assertEqual(r['history'][3]['nodes']['c']['midpoint'],.2)
    def test_gate(self):
        r=simulate(['a','b','c','d'],[edge('a','b',when=None),edge('a','c',when=date(2006,1,1)),edge('a','d',status='hypothesis')],{'a':1},D)
        self.assertEqual(r['active_edges'],0)
        self.assertEqual({x['reason'] for x in r['excluded']},{'unknown_availability','future_evidence','hypothesis'})
    def test_opt_in(self):
        r=simulate(['a','b'],[edge('a','b',status='hypothesis')],{'a':1},D,include_hypotheses=True)
        self.assertEqual(r['history'][-1]['nodes']['b']['midpoint'],.5)
    def test_interval(self):
        r=simulate(['a','b'],[edge('a','b',.2,.8)],{'a':.5},D)
        self.assertEqual(r['history'][-1]['nodes']['b'],dict(lower=.1,midpoint=.25,upper=.4))
    def test_signed(self):
        r=simulate(['a','b'],[edge('a','b',-.8,-.2)],{'a':.5,'b':.6},D)
        z=r['history'][-1]['nodes']['b']; self.assertAlmostEqual(z['lower'],.2); self.assertAlmostEqual(z['upper'],.5)
    def test_intervention(self):
        r=simulate(['a','b'],[edge('a','b')],{'a':1},D,interventions={'a':.2})
        self.assertEqual(r['history'][-1]['nodes']['b']['midpoint'],.1)
    def test_cycle(self):
        r=simulate(['a','b'],[edge('a','b',.8,1),edge('b','a',.8,1)],{'a':.4},D,steps=20)
        self.assertFalse(r['contraction_sufficient']); self.assertEqual(r['history'][-1]['nodes']['a']['upper'],1)
    def test_duplicate(self):
        with self.assertRaises(ValueError): simulate(['a','b'],[edge('a','b'),edge('a','b')],{},D)
    def test_invalid(self):
        with self.assertRaises(ValueError): edge('a','b',.9,.1)
        with self.assertRaises(ValueError): simulate(['a'],[],{'b':1},D)
        with self.assertRaises(ValueError): simulate(['a'],[],{'a':float('nan')},D)
    def test_enclosure(self):
        import random
        rng=random.Random(27); nodes=['a','b','c']; edges=[edge('a','b',-.5,.8),edge('b','c',.3,.9),edge('c','a',-.3,.4)]
        forcing={'a':.5,'b':.3}; bounds=simulate(nodes,edges,forcing,D)
        for _ in range(30):
            exact=[edge(e.source,e.target,w,w) for e in edges for w in [rng.uniform(e.low,e.high)]]
            result=simulate(nodes,exact,forcing,D)
            for a,b in zip(bounds['history'],result['history']):
                for n in nodes:
                    self.assertLessEqual(a['nodes'][n]['lower']-1e-12,b['nodes'][n]['midpoint'])
                    self.assertGreaterEqual(a['nodes'][n]['upper']+1e-12,b['nodes'][n]['midpoint'])
