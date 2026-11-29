# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from datetime import date
from psychohistory.sidecars.sradm.theory_learning import Theory,hypotheses,Protocol,learn
from psychohistory.sidecars.sradm.experiments_v016 import experiment

class TheoryLearningTests(unittest.TestCase):
    def test_search_budget(self):
        a=Theory('a',(1,),'reason','test'); b=Theory('b',(2,),'reason','test')
        self.assertEqual(len(hypotheses([a,b])),3)
        self.assertEqual(len(hypotheses([a,b],max_candidates=1)),1)
    def test_duplicate_feature(self):
        with self.assertRaises(ValueError): hypotheses([Theory('a',(1,),'a','b'),Theory('b',(1,),'a','b')])
    def test_missing_falsifier(self):
        with self.assertRaises(ValueError): Theory('a',(1,),'reason','')
    def test_overlapping_windows(self):
        with self.assertRaises(ValueError): Protocol(date(2020,1,1),date(2020,1,1),date(2021,1,1),date(2022,1,1))
    def test_stable(self):
        r=experiment('stable',0)
        self.assertEqual(r['status'],'RESEARCH_CANDIDATE'); self.assertIn('structural exposure',r['selected']); self.assertFalse(r['predictive_input_allowed'])
    def test_reversal(self):
        r=experiment('reversal',0)
        self.assertEqual(r['status'],'SUSPENDED_ON_MONITORING'); self.assertFalse(r['predictive_input_allowed'])
    def test_null(self): self.assertNotEqual(experiment('null',0)['status'],'RESEARCH_CANDIDATE')
    def test_frozen_selection(self):
        stable=experiment('stable',0); reversal=experiment('reversal',0)
        for k in ('development','selected','confirmation','protocol_sha256'): self.assertEqual(stable[k],reversal[k])
