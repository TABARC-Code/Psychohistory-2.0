# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from dataclasses import replace
from datetime import date,timedelta
from psychohistory.sidecars.sradm.risk_ledger import Ledger,Tranche,aggregate
from psychohistory.sidecars.sradm.backtest import Case,evaluate
from psychohistory.sidecars.sradm.experiments_v08 import ledger_demo,retrospective

class LedgerTests(unittest.TestCase):
    def make(self): return Ledger('p',100,[Tranche('junior',20,'A'),Tranche('senior',80,'B')])
    def test_transfer_conserves(self):
        l=self.make(); l.transfer('senior','B','C',40); self.assertEqual(l.outstanding,100); self.assertEqual(l.report()['holders']['C'],40)
    def test_priority(self):
        l=self.make(); self.assertEqual(l.write_down(25),{'A':20,'B':5}); self.assertEqual(l.outstanding,75)
    def test_partial_transfer_and_rounding(self):
        l=self.make(); l.transfer('senior','B','C',39); l.write_down(20); a=l.write_down(1); self.assertEqual(a,{'B':1,'C':0}); self.assertTrue(l.reconcile())
    def test_repeated_losses(self):
        l=self.make(); l.write_down(19); l.write_down(81); self.assertEqual(l.outstanding,0); self.assertEqual(sum(l.report()['losses'].values()),100)
    def test_oversell_atomic(self):
        l=self.make(); before=l.report(); self.assertRaises(ValueError,l.transfer,'senior','B','C',81); self.assertEqual(l.report(),before)
    def test_excess_loss_atomic(self):
        l=self.make(); before=l.report(); self.assertRaises(ValueError,l.write_down,101); self.assertEqual(l.report(),before)
    def test_duplicate_underlying(self): self.assertRaises(ValueError,aggregate,[self.make(),self.make()])
    def test_incomplete_partition(self): self.assertRaises(ValueError,Ledger,'p',100,[Tranche('junior',20,'A')])
    def test_duplicate_tranche(self): self.assertRaises(ValueError,Ledger,'p',100,[Tranche('x',20,'A'),Tranche('x',80,'B')])
    def test_invalid_money(self): self.assertRaises(ValueError,Tranche,'x',1.2,'A')
    def test_report_isolation(self):
        l=self.make(); r=l.report();r['positions']['senior']['B']=0;self.assertEqual(l.outstanding,100)
    def test_demo(self): self.assertEqual(sum(ledger_demo()['after']['losses'].values()),2_500_000_000)

class EvaluationTests(unittest.TestCase):
    def fixture(self):
        return [Case('a',date(y,1,1),date(y+1,1,1),date(y,1,1),date(y+1,2,1),(float(y%3),float(y%2)),y%2,'test') for y in range(2000,2010)]
    def run_eval(self,rows,**kwargs): return evaluate(rows,date(2006,1,1),date(2012,1,1),minimum=3,**kwargs)
    def test_future_feature_rejected(self):
        r=self.fixture()[0]; self.assertRaises(ValueError,replace,r,feature_available=r.origin+timedelta(days=1))
    def test_premature_label_rejected(self):
        r=self.fixture()[0]; self.assertRaises(ValueError,replace,r,label_available=r.origin)
    def test_future_outcome_unavailable(self):
        r=self.fixture(); a=self.run_eval(r); self.assertEqual(a['predictions'][0]['training_count'],5)
    def test_future_label_perturbation(self):
        r=self.fixture(); a=self.run_eval(r); r[-1]=replace(r[-1],outcome=1-r[-1].outcome); b=self.run_eval(r); self.assertEqual([x['probabilities'] for x in a['predictions']],[x['probabilities'] for x in b['predictions']])
    def test_same_day_other_entity_excluded(self):
        r=self.fixture(); a=self.run_eval(r); r.append(replace(r[6],entity='b',outcome=1-r[6].outcome)); b=self.run_eval(r); self.assertEqual(a['predictions'][0]['probabilities'],b['predictions'][0]['probabilities'])
    def test_embargo(self):
        a=self.run_eval(self.fixture());b=self.run_eval(self.fixture(),embargo_days=400);self.assertLess(b['predictions'][0]['training_count'],a['predictions'][0]['training_count'])
    def test_unmatured_skipped(self):
        a=evaluate(self.fixture(),date(2006,1,1),date(2008,1,1),minimum=3);self.assertEqual(len(a['predictions']),1);self.assertEqual(len(a['skipped']),2)
    def test_duplicate(self):
        r=self.fixture();self.assertRaises(ValueError,self.run_eval,r+[r[0]])
    def test_common_scoring_set(self):
        r=self.run_eval(self.fixture()); n=len(r['predictions']);self.assertEqual(len(r['metrics']),4)
        for m in r['metrics'].values():self.assertEqual(sum(m[k] for k in ['tp','fp','tn','fn']),n)
    def test_real_data_retrospective(self):
        r=retrospective();self.assertEqual(len(r['predictions']),16);self.assertEqual(r['predictions'][0]['actual'],25);self.assertEqual(r['asset_predictions_usd_bn'][-1]['actual'],548.7)
if __name__=='__main__':unittest.main()
