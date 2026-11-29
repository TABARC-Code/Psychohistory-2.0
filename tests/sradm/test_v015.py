# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest
from dataclasses import replace
from datetime import timedelta
from psychohistory.sidecars.sradm.market_watch import screen, Record
from psychohistory.sidecars.sradm.experiments_v015 import fixture, CASES, START
from psychohistory.sidecars.sradm.recurrence import Protocol

class Watch(unittest.TestCase):
    def run_case(self,d='short_selling',rows=None,**kw):
        if rows is None:rows=fixture(d,CASES[d])
        args=dict(as_of=START+timedelta(weeks=120),current_period=119,reference_periods=119,evidence_mode='synthetic');args.update(kw)
        return screen(rows,**args)
    def test_all_domains(self):
        for d in CASES:self.assertFalse(self.run_case(d)['predictive_input_allowed'])
    def test_short_ratio(self):self.assertGreater(self.run_case()['diagnostics']['short_float']['current'],.14)
    def test_short_volume_is_not_interest(self):
        rows=[replace(r,metric='short_sale_volume') if r.metric=='short_interest' else r for r in fixture('short_selling',CASES['short_selling'])]
        self.assertEqual(self.run_case(rows=rows)['diagnostics']['short_float']['status'],'UNRESOLVED')
    def test_missing_latest(self):
        rows=[r for r in fixture('short_selling',CASES['short_selling']) if not(r.metric=='free_float' and r.period==119)]
        self.assertEqual(self.run_case(rows=rows)['diagnostics']['short_float']['status'],'UNRESOLVED')
    def test_regime_break(self):
        rows=[replace(r,regime='new') if r.period==119 else r for r in fixture('short_selling',CASES['short_selling'])]
        self.assertEqual(self.run_case(rows=rows)['diagnostics']['short_float']['status'],'UNRESOLVED')
    def test_reverse(self):self.assertEqual(self.run_case('entertainment_franchise')['diagnostics']['real_revenue']['tail'],'REVERSE_DIRECTION')
    def test_attention_not_conversion(self):
        r=self.run_case('memes')['diagnostics']; self.assertEqual(r['attention']['status'],'INVESTIGATION_CANDIDATE');self.assertEqual(r['conversion']['status'],'NO_SCREENING_THRESHOLD')
    def test_bad_denominator(self):
        rows=[replace(r,value=0) if r.metric=='free_float' and r.period==119 else r for r in fixture('short_selling',CASES['short_selling'])]
        self.assertEqual(self.run_case(rows=rows)['diagnostics']['short_float']['status'],'UNRESOLVED')
    def test_future(self):
        rows=fixture('short_selling',CASES['short_selling']);rows[-1]=replace(rows[-1],available_at=START+timedelta(weeks=121))
        with self.assertRaises(ValueError):self.run_case(rows=rows)
    def test_duplicate(self):
        rows=fixture('short_selling',CASES['short_selling'])
        with self.assertRaises(ValueError):self.run_case(rows=rows+[rows[0]])
    def test_mixed(self):
        rows=fixture('short_selling',CASES['short_selling']);rows[-1]=replace(rows[-1],entity='another')
        with self.assertRaises(ValueError):self.run_case(rows=rows)
    def test_unit(self):
        with self.assertRaises(ValueError):replace(fixture('short_selling',CASES['short_selling'])[0],unit='percent')
    def test_recurrence(self):
        r=self.run_case('habits',protocol=Protocol((4,6,8,10,12),72,24));self.assertEqual(r['diagnostics']['repeat_participation']['recurrence']['selected_period'],8)
    def test_review(self):self.assertEqual(self.run_case()['combined_review_status'],'UNRESOLVED')
    def test_invalid_fraction(self):
        r=next(r for r in fixture('memes',CASES['memes']) if r.metric=='attention_share')
        with self.assertRaises(ValueError):replace(r,value=1.01)
