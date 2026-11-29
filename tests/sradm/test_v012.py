# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest,tempfile,json,hashlib
from pathlib import Path
from dataclasses import replace
from datetime import date,timedelta
from psychohistory.sidecars.sradm.cross_domain import *

ROOT=(Path(__file__).resolve().parents[2] / 'psychohistory' / 'sidecars' / 'sradm')
class CrossDomain(unittest.TestCase):
    def r(self,y,s,v,*,domain='d',regime='r',unit='u',delay=30):
        return Observation(domain,y,date(y,12,31)+timedelta(days=delay),s,v,unit,regime,'source',f'{domain}:{y}')
    def base(self):return [self.r(2020,10,100),self.r(2021,13,120),self.r(2022,14,125)]
    def test_real_dataset(self):
        r=report(load(ROOT/'data/cross_domain_releases.csv'),date(2026,11,26));self.assertEqual(r['n_matched'],14);self.assertFalse(r['predictive_input_allowed'])
    def test_real_retail_break(self):
        r=evaluate(load(ROOT/'data/cross_domain_releases.csv'),'retail',date(2026,11,26));self.assertEqual(r['n'],5);self.assertEqual(r['excluded'][0]['target_period'],2025)
    def test_future_not_selected(self):
        rows=self.base();self.assertEqual(predict(rows,'d',rows[1].available)['origin_period'],2021)
    def test_publication_delay(self):
        rows=self.base();self.assertEqual(predict(rows,'d',rows[1].published)['status'],'UNRESOLVED')
    def test_label_maturity(self):
        rows=self.base();self.assertEqual(evaluate(rows,'d',rows[2].published)['n'],0);self.assertEqual(evaluate(rows,'d',rows[2].available)['n'],1)
    def test_joint_expansion(self):
        rows=self.base();p=predict(rows,'d',rows[1].available);self.assertEqual(p['values']['joint_gate'],16);self.assertEqual(p['direction'],'EXPANSION')
    def test_joint_contraction(self):
        rows=[self.r(2020,13,120),self.r(2021,10,100)];self.assertEqual(predict(rows,'d',rows[-1].available)['direction'],'CONTRACTION')
    def test_share_only_ablation(self):
        rows=[self.r(2020,10,100),self.r(2021,13,101)];p=predict(rows,'d',rows[-1].available);self.assertEqual(p['values']['share_only'],16);self.assertEqual(p['values']['joint_gate'],13)
    def test_opposite_sign(self):
        rows=[self.r(2020,10,120),self.r(2021,13,100)];p=predict(rows,'d',rows[-1].available);self.assertFalse(p['joint_gate_active'])
    def test_revision_ignored(self):
        rows=self.base();rev=replace(rows[1],published=rows[1].published+timedelta(days=1),share=99);self.assertEqual(predict(rows+[rev],'d',rows[-1].available)['values'],predict(rows,'d',rows[-1].available)['values'])
    def test_conflicting_vintage(self):
        rows=self.base();self.assertRaises(ValueError,select,rows+[replace(rows[1],share=99)],'d',rows[-1].available)
    def test_gap(self):
        rows=[self.r(2020,10,100),self.r(2022,13,120)];self.assertEqual(predict(rows,'d',rows[-1].available)['status'],'UNRESOLVED')
    def test_regime(self):
        rows=self.base();rows[-1]=replace(rows[-1],regime='new');self.assertEqual(evaluate(rows,'d',rows[-1].available)['n'],0);self.assertEqual(predict(rows,'d',rows[-1].available)['status'],'UNRESOLVED')
    def test_units(self):
        rows=self.base();rows[-1]=replace(rows[-1],unit='new');self.assertEqual(evaluate(rows,'d',rows[-1].available)['n'],0)
    def test_other_domains_not_mixed(self):
        rows=self.base();rows[-1]=replace(rows[-1],domain='other');self.assertEqual(evaluate(rows,'d',date(2024,1,1))['n'],0)
    def test_bounded(self):
        rows=[self.r(2020,90,100),self.r(2021,99,120)];self.assertEqual(predict(rows,'d',rows[-1].available)['values']['drift'],100)
    def test_commitment(self):
        rows=self.base();p=commitment(rows,'d',rows[-1].available);self.assertEqual(p['forecast']['target_period'],2023);self.assertFalse(p['forecast']['independent_timestamp']);self.assertEqual(p['sha256'],hashlib.sha256(json.dumps(p['forecast'],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest())
    def test_no_target_ancestry(self):
        rows=self.base();p=evaluate(rows,'d',rows[-1].available)['scored'][0];self.assertNotIn(p['target_ancestry'],p['ancestry'])
    def test_invalid_measure(self):self.assertRaises(ValueError,self.r,2020,101,100)
    def test_exact_threshold(self):
        rows=[self.r(2020,10,100),self.r(2021,12,120)];self.assertTrue(predict(rows,'d',rows[-1].available)['joint_gate_active'])
    def test_settle_maturity(self):
        rows=self.base();r=commitment(rows,'d',rows[1].available);self.assertEqual(settle_commitment(r,rows,rows[2].published)['status'],'IMMATURE');self.assertEqual(settle_commitment(r,rows,rows[2].available)['absolute_errors_pp']['joint_gate'],2)
    def test_settle_incompatible(self):
        rows=self.base();r=commitment(rows,'d',rows[1].available);rows[-1]=replace(rows[-1],regime='changed');self.assertEqual(settle_commitment(r,rows,rows[-1].available)['status'],'UNRESOLVED')
    def test_settle_tampering(self):
        rows=self.base();r=commitment(rows,'d',rows[1].available);r['forecast']['values']['joint_gate']=99;self.assertRaises(ValueError,settle_commitment,r,rows,rows[-1].available)
