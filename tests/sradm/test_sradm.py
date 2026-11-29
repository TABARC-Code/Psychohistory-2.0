# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from datetime import date
from pathlib import Path
from psychohistory.sidecars.sradm.sradm import *

class TestSRADM(unittest.TestCase):
    def setUp(self):
        self.rows=load((Path(__file__).resolve().parents[2] / 'psychohistory' / 'sidecars' / 'sradm')/'data'/'ks6.csv')
    def test_strict_unknown(self):
        self.assertEqual(eligible(self.rows,date(2005,7,1)),[])
    def test_future(self):
        self.assertEqual(eligible(self.rows,date(2005,6,23),True),[])
    def test_verified(self):
        r=Exposure('a',100,date(2006,1,1),date(2005,1,1),date(2005,2,1),'test')
        self.assertEqual(eligible([r],date(2005,1,31)),[])
        self.assertEqual(eligible([r],date(2005,2,1)),[r])
    def test_peak(self):
        r=peak_window(self.rows,date(2005,7,1),4)
        self.assertEqual(r['start'],'2007-03-01')
        self.assertEqual(r['exposure'],435315567)
        self.assertAlmostEqual(r['share'],.7258,places=4)
    def test_boundary(self):
        self.assertEqual(trigger_window(self.rows,date(2007,5,1),1)['exposure'],237222299)
    def test_duplicates(self):
        with self.assertRaises(ValueError): eligible(self.rows+self.rows,date(2005,7,1),True)
    def test_missing(self):
        r=evidence_bounds([(0.5,.8),(.5,None)])
        self.assertEqual(r,{'lower':.4,'upper':.9,'coverage':.5})
    def test_zero_mad(self): self.assertIsNone(robust_z(3,[1,1,1]))
    def test_metrics(self):
        r=forecast_metrics([(.9,1),(.8,0),(.2,1),(.1,0)],.5,3,1)
        self.assertEqual(r['loss'],1)
        self.assertAlmostEqual(r['brier'],.325)
    def test_invalid(self):
        with self.assertRaises(ValueError): evidence_bounds([(.5,.3)])
        with self.assertRaises(ValueError): forecast_metrics([(1.1,1)],.5)

if __name__=='__main__': unittest.main()
