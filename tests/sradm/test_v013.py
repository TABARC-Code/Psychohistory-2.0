# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest,json
from datetime import datetime,timedelta,timezone
from dataclasses import replace
from psychohistory.sidecars.sradm.contrarian import *

T=datetime(2026,1,1,tzinfo=timezone.utc)
class Contrarian(unittest.TestCase):
    def setUp(self):
        self.art={'domain':'energy','as_of':T.isoformat(),'admission':'CANDIDATE','predictive_input_allowed':False,'transition':{'direction':'EXPANSION'}}
        self.claim=Claim('c','analyst','Expansion continues','energy',T,'one year',('a',),'opportunity',digest(self.art))
        self.ev=[Evidence('a',T,('root-a',),'source A'),Evidence('b',T+timedelta(days=2),('root-b',),'source B')]
        self.ch=[Challenge(k,digest(self.claim),'reviewer','Alternative explanation '+k,'difference','pp',0,True,T+timedelta(days=1)) for k in RULES]
        self.fs=[Finding(digest(c),('b',),-2,0.5,'Responded to test','Rival did not pass threshold',T+timedelta(days=3)) for c in self.ch]
        self.end=T+timedelta(days=4)
    def run_review(self,ch=None,fs=None,ev=None,claim=None):return review(claim or self.claim,self.ch if ch is None else ch,self.fs if fs is None else fs,self.ev if ev is None else ev,self.end)
    def test_all_eight(self):self.assertEqual(len(questions(self.claim)),8)
    def test_reverse_questions(self):self.assertNotEqual(questions(self.claim)[0]['question'],questions(replace(self.claim,direction='stability'))[0]['question'])
    def test_review_complete_not_admitted(self):
        r=self.run_review();self.assertEqual(r['status'],'REVIEW_COMPLETE');self.assertFalse(r['predictive_input_allowed']);json.dumps(r)
        self.assertEqual(r['distinct_independent_ancestry_roots'],['root-b'])
    def test_no_review(self):self.assertEqual(self.run_review([],[])['status'],'UNRESOLVED')
    def test_missing_one(self):self.assertEqual(self.run_review(self.ch[:-1],self.fs[:-1])['status'],'UNRESOLVED')
    def test_counter_wins(self):self.assertEqual(self.run_review(fs=[replace(self.fs[0],value=2)]+self.fs[1:])['status'],'REVISION_REQUIRED')
    def test_uncertainty_overlap(self):self.assertEqual(self.run_review(fs=[replace(self.fs[0],value=0)]+self.fs[1:])['status'],'UNRESOLVED')
    def test_equal_threshold(self):self.assertEqual(self.run_review(fs=[replace(self.fs[0],value=-.5)]+self.fs[1:])['status'],'UNRESOLVED')
    def test_reused_ancestry(self):self.assertEqual(self.run_review(ev=[self.ev[0],replace(self.ev[1],ancestry=('root-a','root-b'))])['status'],'UNRESOLVED')
    def test_reused_source(self):self.assertEqual(self.run_review(ev=[self.ev[0],replace(self.ev[1],source=' Source A ')])['status'],'UNRESOLVED')
    def test_mixed_evidence(self):self.assertEqual(self.run_review(fs=[replace(self.fs[0],evidence=('a','b'))]+self.fs[1:])['status'],'UNRESOLVED')
    def test_retrospective(self):self.assertEqual(self.run_review(ev=[self.ev[0],replace(self.ev[1],available_at=T)])['status'],'UNRESOLVED')
    def test_future_original(self):
        with self.assertRaises(ValueError):self.run_review(ev=[replace(self.ev[0],available_at=self.end),self.ev[1]])
    def test_future_result(self):
        with self.assertRaises(ValueError):self.run_review(ev=[self.ev[0],replace(self.ev[1],available_at=self.end)])
    def test_self_review(self):
        with self.assertRaises(ValueError):self.run_review([replace(self.ch[0],reviewer=' Analyst ')],[])
    def test_stale_claim(self):
        with self.assertRaises(ValueError):self.run_review(claim=replace(self.claim,statement='Changed'))
    def test_changed_contract(self):
        with self.assertRaises(ValueError):self.run_review([replace(self.ch[0],threshold=1)]+self.ch[1:])
    def test_duplicate_rule(self):
        with self.assertRaises(ValueError):self.run_review(self.ch+[self.ch[0]])
    def test_missing_evidence(self):
        with self.assertRaises(ValueError):self.run_review(ev=self.ev[:1])
    def test_attach(self):self.assertEqual(attach_review(self.art,self.claim,self.ch,self.fs,self.ev,self.end)['contrarian_review']['status'],'REVIEW_COMPLETE')
    def test_changed_artifact(self):
        with self.assertRaises(ValueError):attach_review({**self.art,'transition':{}},self.claim,self.ch,self.fs,self.ev,self.end)
    def test_negative_uncertainty(self):
        with self.assertRaises(ValueError):replace(self.fs[0],uncertainty=-1)
    def test_reversed_metric(self):
        c=replace(self.ch[0],higher_supports_rival=False);f=replace(self.fs[0],challenge_digest=digest(c));self.assertEqual(self.run_review([c]+self.ch[1:],[f]+self.fs[1:])['status'],'REVISION_REQUIRED')
    def test_actual_sidecar_contract(self):
        from psychohistory.sidecars.sradm.psychohistory_sidecar import Diagnostic,sidecar
        a=sidecar([Diagnostic('share',2,'pp',T,T,('root-a',),'annual','source A')],T,'energy')
        self.assertEqual(a['contrarian_review_status'],'REQUIRED')
        c=replace(self.claim,artifact_digest=digest(a))
        r=attach_review(a,c,[],[],self.ev,self.end)
        self.assertEqual(r['contrarian_review_status'],'UNRESOLVED');self.assertFalse(r['predictive_input_allowed'])
        with self.assertRaises(ValueError):attach_review(a,c,[],[],[replace(self.ev[0],ancestry=('wrong',)),self.ev[1]],self.end)
    def test_no_admission_even_if_review_complete(self):
        r=attach_review(self.art,self.claim,self.ch,self.fs,self.ev,self.end)
        self.assertEqual(r['contrarian_review_status'],'REVIEW_COMPLETE');self.assertFalse(r['predictive_input_allowed'])
    def test_evidence_registry_hash(self):
        r=self.run_review();self.assertEqual(r['evidence_registry_digest'],digest(sorted(self.ev,key=lambda e:e.id)))
