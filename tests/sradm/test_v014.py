# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from dataclasses import replace
from datetime import timedelta
from psychohistory.sidecars.sradm.experiments_v014 import T,P,synthetic
from psychohistory.sidecars.sradm.recurrence import *
from psychohistory.sidecars.sradm.contrarian import attach_review, RULES

class RecurrenceTests(unittest.TestCase):
    def test_period(self):
        r=evaluate(synthetic('cycle',0),P,T,evidence_mode='synthetic');self.assertEqual(r['selected_period'],8);self.assertFalse(r['predictive_input_allowed'])
    def test_holdout_does_not_select(self):
        x=synthetic('cycle',0);a=evaluate(x,P,T,evidence_mode='synthetic');b=evaluate(x[:72]+[replace(r,value=r.value+50) for r in x[72:]],P,T,evidence_mode='synthetic');self.assertEqual(a['selected_period'],b['selected_period']);self.assertEqual(a['validation_mae'],b['validation_mae'])
    def test_phase_break(self):self.assertEqual(evaluate(synthetic('phase_break',0),P,T,evidence_mode='synthetic')['status'],'RECURRENCE_UNRESOLVED')
    def test_insufficient(self):self.assertEqual(evaluate(synthetic('cycle',0)[:72],P,T,evidence_mode='synthetic')['status'],'INSUFFICIENT_HISTORY')
    def test_too_long(self):self.assertEqual(evaluate(synthetic('cycle',0),Protocol((40,),72,24),T,evidence_mode='synthetic')['status'],'INSUFFICIENT_CYCLES')
    def test_future(self):
        x=synthetic('cycle',0);x[-1]=replace(x[-1],available_at=T+timedelta(days=1))
        with self.assertRaises(ValueError):evaluate(x,P,T,evidence_mode='dated')
    def test_gap(self):
        with self.assertRaises(ValueError):evaluate(synthetic('cycle',0)[:20]+synthetic('cycle',0)[21:],P,T,evidence_mode='synthetic')
    def test_regime(self):
        x=synthetic('cycle',0);x[-1]=replace(x[-1],regime='new')
        with self.assertRaises(ValueError):evaluate(x,P,T,evidence_mode='synthetic')
    def test_duplicates(self):
        x=synthetic('cycle',0)
        with self.assertRaises(ValueError):evaluate(x+[x[-1]],P,T,evidence_mode='synthetic')
    def test_dated_order(self):
        x=synthetic('cycle',0);x[0]=replace(x[0],available_at=T)
        with self.assertRaises(ValueError):evaluate(x,P,T,evidence_mode='dated')
    def test_bad_period(self):
        with self.assertRaises(ValueError):Protocol((2,),72,24)
    def test_forecasts_aligned(self):
        r=evaluate(synthetic('cycle',0),P,T,evidence_mode='synthetic');self.assertTrue(all(len(v)==48 for v in r['predictions'].values()))

class NinthReview(unittest.TestCase):
    def setUp(self):
        self.art={'domain':'energy','as_of':T.isoformat(),'admission':'CANDIDATE','predictive_input_allowed':False}
        self.c=Claim('c','a','cycle persists','energy',T,'year',('e',),'mixed',digest(self.art))
        self.ev=[Evidence('e',T,('r',),'A'),Evidence('b',T+timedelta(days=2),('s',),'B')]
        self.ch=[Challenge(k,digest(self.c),'b','alternative','metric','unit',0,True,T+timedelta(days=1)) for k in RULES]
        self.fs=[Finding(digest(c),('b',),-2,.5,'response','review',T+timedelta(days=3)) for c in self.ch]
        self.end=T+timedelta(days=4)
        self.a=attach_review(self.art,self.c,self.ch,self.fs,self.ev,self.end)
        self.r=RecurrenceChallenge(digest(self.c),'b','not cyclic','loss','units',0,True,T+timedelta(days=1))
        self.f=Finding(digest(self.r),('b',),-2,.5,'response','review',T+timedelta(days=3))
    def run_gate(self,ch='default',f='default',ev=None,a=None):return attach_recurrence_review(a or self.a,self.c,self.r if ch=='default' else ch,self.f if f=='default' else f,self.ev if ev is None else ev,self.end)
    def test_eight_insufficient(self):self.assertEqual(self.a['combined_review_status'],'UNRESOLVED')
    def test_missing_ninth(self):self.assertEqual(self.run_gate(None,None)['combined_review_status'],'UNRESOLVED')
    def test_pass(self):
        r=self.run_gate();self.assertEqual(r['combined_review_status'],'REVIEW_COMPLETE');self.assertFalse(r['predictive_input_allowed'])
    def test_rival(self):self.assertEqual(self.run_gate(f=replace(self.f,value=2))['combined_review_status'],'REVISION_REQUIRED')
    def test_same_source(self):self.assertEqual(self.run_gate(ev=[self.ev[0],replace(self.ev[1],source='A')])['combined_review_status'],'UNRESOLVED')
    def test_changed_evidence(self):
        with self.assertRaises(ValueError):self.run_gate(ev=[replace(self.ev[0],source='C'),self.ev[1]])
    def test_stale(self):
        with self.assertRaises(ValueError):self.run_gate(ch=replace(self.r,threshold=1))
    def test_self(self):
        with self.assertRaises(ValueError):self.run_gate(ch=replace(self.r,reviewer='a'))
    def test_overlap(self):self.assertEqual(self.run_gate(f=replace(self.f,value=0))['combined_review_status'],'UNRESOLVED')
    def test_earlier_challenge_preserved(self):
        a=attach_review(self.art,self.c,self.ch,[replace(self.fs[0],value=2)]+self.fs[1:],self.ev,self.end)
        self.assertEqual(self.run_gate(a=a)['combined_review_status'],'REVISION_REQUIRED')
    def test_missing_old_review(self):
        with self.assertRaises(ValueError):self.run_gate(a=self.art)
