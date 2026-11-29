# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from datetime import date, datetime, timezone, timedelta
from dataclasses import replace
from psychohistory.sidecars.sradm.falsification import Protocol,frozen_evaluate,paired_blocks
from psychohistory.sidecars.sradm.experiments_v09 import generate
from psychohistory.sidecars.sradm.psychohistory_sidecar import Diagnostic,sidecar,admission_review

class FalsificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=Protocol(date(2000,1,1),date(2025,1,1),(0,),(1,2),('synthetic-10','synthetic-11'),draws=100)
        cls.rows=generate('structural_signal');cls.result=frozen_evaluate(cls.rows,cls.p)
    def test_positive_fixture(self): self.assertGreater(self.result['gain'],0)
    def test_regime_failure(self): self.assertLess(frozen_evaluate(generate('regime_reversal'),self.p)['gain'],0)
    def test_holdout(self): self.assertEqual({r['entity'] for r in self.result['predictions']},set(self.p.held_entities));self.assertEqual(self.result['n_train'],190)
    def test_frozen_cutoff(self): self.assertLess(self.result['latest_training_label'],str(self.p.cutoff))
    def test_future_labels_do_not_change_predictions(self):
        changed=[replace(r,outcome=1-r.outcome) if r.origin>=self.p.cutoff else r for r in self.rows]
        b=frozen_evaluate(changed,self.p)
        self.assertEqual([r['probabilities'] for r in self.result['predictions']],[r['probabilities'] for r in b['predictions']])
    def test_duplicate(self): self.assertRaises(ValueError,frozen_evaluate,self.rows+[self.rows[0]],self.p)
    def test_invalid_group(self): self.assertRaises(ValueError,replace,self.p,candidate=(0,2))
    def test_ablation(self): self.assertEqual(set(self.result['ablation_gain']),{'without_1','without_2'})
    def test_insufficient(self): self.assertEqual(frozen_evaluate(self.rows[:10],self.p)['status'],'UNRESOLVED')
    def test_blocks_insufficient(self): self.assertIsNone(paired_blocks([{'origin':'a','loss_gain':.3}]))
    def test_blocks_constant(self):
        b=paired_blocks([{'origin':str(i),'loss_gain':.2} for i in range(12)],3,100); self.assertAlmostEqual(b['lower'],.2);self.assertAlmostEqual(b['upper'],.2)
    def test_baseline_same_cases(self): self.assertEqual(self.result['n_test'],48)
    def test_synthetic_rejected(self): self.assertIn('synthetic evidence',admission_review(self.result,synthetic=True)['reasons'])
    def test_gate_never_promotes(self):
        r=admission_review(self.result,synthetic=False,authenticated_vintages=True,registered_outcome=True,independent_holdout=True,valid_null=True,multiplicity_corrected=True)
        self.assertFalse(r['predictive_input_allowed'])

class SidecarTests(unittest.TestCase):
    def setUp(self):
        self.t=datetime(2005,7,1,tzinfo=timezone.utc);self.d=Diagnostic('x',.7,'share',self.t,self.t,('raw:1','raw:1'),'4 months','fixture')
    def test_no_hazard(self):
        r=sidecar([self.d],self.t,'finance',synthetic=True); self.assertNotIn('hazard',r['output']);self.assertEqual(r['admission'],'CANDIDATE');self.assertEqual(r['validation']['brier'],'UNMEASURED')
    def test_future(self): self.assertRaises(ValueError,sidecar,[replace(self.d,available_at=self.t+timedelta(days=1))],self.t,'finance')
    def test_naive_date(self): self.assertRaises(ValueError,replace,self.d,available_at=self.t.replace(tzinfo=None))
    def test_ancestry(self): self.assertEqual(len(sidecar([self.d],self.t,'finance')['ancestry_edges']),1)
    def test_duplicate(self): self.assertRaises(ValueError,sidecar,[self.d,self.d],self.t,'finance')
    def test_empty(self): self.assertEqual(sidecar([],self.t,'finance')['output']['signal']['status'],'UNRESOLVED')
    def test_unavailable_not_zero(self): self.assertEqual(sidecar([],self.t,'finance')['output']['signal']['values'],{})
