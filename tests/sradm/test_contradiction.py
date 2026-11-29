# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from datetime import date
from psychohistory.sidecars.sradm.discovery import Observation
from psychohistory.sidecars.sradm.sradm import shift_month
from psychohistory.sidecars.sradm.contradiction import screen,by_adjust,all_pairs,transform
D=date(2005,12,31)
def rows(anomaly=True):
    out=[]
    for i in range(60):
        d=shift_month(date(2001,1,1),i); x=10+i%11; y=2*x+((i*7)%5-2)*.2+(30 if anomaly and i==59 else 0)
        for s,v in [('x',x),('y',y)]: out.append(Observation(s,d,d,v,'synthetic','a'*64))
    return out
P=[dict(id='x-y',x='x',y='y',transform='level')]
class TestContradiction(unittest.TestCase):
    def test_anomaly(self):
        r=screen(rows(),D,P)[0]; self.assertEqual(r['status'],'investigate'); self.assertEqual(r['causal_status'],'unidentified'); self.assertGreater(r['residual'],25)
    def test_no_anomaly(self): self.assertEqual(screen(rows(False),D,P)[0]['status'],'no_signal')
    def test_vintage(self):
        data=rows(); data.append(Observation('y',date(2005,12,1),date(2006,1,1),0,'synthetic','b'*64)); self.assertEqual(screen(data,D,P),screen(rows(),D,P))
    def test_split(self):
        r=screen(rows(),D,P)[0]; self.assertLess(r['fit_end'],r['calibration_end']); self.assertLess(r['calibration_end'],r['period'])
    def test_gap(self): self.assertEqual(screen([r for r in rows() if r.period!=date(2004,3,1)],D,P)[0]['status'],'insufficient_evidence')
    def test_stale(self): self.assertEqual(screen(rows(),date(2006,4,1),P)[0]['status'],'stale')
    def test_adjust(self):
        r=by_adjust({'a':.01,'b':.04,'c':.03}); self.assertAlmostEqual(r['a'],.055); self.assertAlmostEqual(r['b'],.0733333333333); self.assertAlmostEqual(r['c'],r['b'])
        self.assertEqual(by_adjust({}),{})
    def test_family(self):
        self.assertEqual(len(all_pairs(['x','y','z'])),12)
        with self.assertRaises(ValueError): screen(rows(),D,P+P)
    def test_transform_gap(self):
        self.assertEqual(transform({date(2005,1,1):1,date(2005,3,1):3},'difference'),{})
    def test_no_future_target(self):
        r=screen(rows(),date(2005,11,30),P)[0]; self.assertEqual(r['period'],'2005-11-01'); self.assertEqual(r['status'],'no_signal')
