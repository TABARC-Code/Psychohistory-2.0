# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest, json
from datetime import date
from psychohistory.sidecars.sradm.discovery import Observation, snapshot, parse_fred, discover, shift_month
D=date(2005,12,31)
def row(s,month,value,vintage=D):
    return Observation(s,date(2005,month,1),vintage,value,'fixture','a'*64)
RULE=dict(id='r',numerator='x',direction=1,hypothesis='test',falsifier='test')
class DiscoveryTests(unittest.TestCase):
    def test_revision(self):
        rows=[row('x',1,1),row('x',1,999,date(2006,1,1))]
        self.assertEqual(snapshot(rows,D)[0].value,1)
    def test_latest_version(self):
        self.assertEqual(snapshot([row('x',1,1,date(2005,2,1)),row('x',1,2)],D)[0].value,2)
    def test_conflict(self):
        with self.assertRaises(ValueError): snapshot([row('x',1,1),row('x',1,2)],D)
    def test_future_period(self):
        with self.assertRaises(ValueError): row('x',5,3,date(2005,2,1))
    def test_anomaly(self):
        rows=[row('x',i,i%3) for i in range(1,12)]+[row('x',12,20)]
        self.assertEqual(discover(rows,D,[RULE])[0]['status'],'investigate')
    def test_missing(self):
        self.assertEqual(discover([],D,[RULE])[0]['status'],'insufficient_evidence')
    def test_stale(self):
        self.assertEqual(discover([row('x',i,i) for i in range(1,10)],D,[RULE])[0]['status'],'stale')
    def test_zero_mad(self):
        self.assertEqual(discover([row('x',i,1) for i in range(1,13)],D,[RULE])[0]['status'],'zero_mad')
    def test_ratio_missing(self):
        self.assertEqual(discover([row('x',i,i) for i in range(1,13)],D,[dict(RULE,denominator='y')])[0]['status'],'insufficient_evidence')
    def test_auto(self):
        rows=[row('other',i,i%3+1) for i in range(1,12)]+[row('other',12,-20)]
        self.assertEqual(discover(rows,D,[],scan_unregistered=True)[0]['status'],'investigate')
    def payload(self):
        return dict(realtime_start=str(D),realtime_end=str(D),offset=0,count=1,observations=[dict(realtime_start=str(D),realtime_end=str(D),date='2005-01-01',value='.')])
    def test_fred_missing(self):
        self.assertIsNone(parse_fred(json.dumps(self.payload()).encode(),'x',D)[0].value)
    def test_wrong_vintage(self):
        with self.assertRaises(ValueError): parse_fred(json.dumps(self.payload()).encode(),'x',date(2006,1,1))
    def test_partial_response(self):
        with self.assertRaises(ValueError): parse_fred(json.dumps(dict(self.payload(),count=2)).encode(),'x',D)
    def test_row_vintage(self):
        p=self.payload(); p['observations'][0]['realtime_end']='2006-01-01'
        with self.assertRaises(ValueError): parse_fred(json.dumps(p).encode(),'x',D)
    def test_no_leakage(self):
        rows=[row('x',i,i%3+1) for i in range(1,13)]
        before=discover(rows,D,[RULE]); after=discover(rows+[row('x',12,999,date(2006,1,1))],D,[RULE])
        self.assertEqual(before,after)
