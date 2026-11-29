# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import unittest, math
from psychohistory.sidecars.sradm.behaviour import Household,Bank,Month,Policy,payment,simulate,synthetic_population,experiment

class BehaviourTests(unittest.TestCase):
    def hh(self,**kw):
        values=dict(id='H',bank='B',balance=1200,home=2000,income=500,essentials=100,savings=0,rate=0,term=12,reset_month=None)
        values.update(kw); return Household(**values)
    def month(self,**kw):
        values=dict(job_loss=0,rehire=1); values.update(kw); return Month(**values)
    def policy(self,**kw):
        values=dict(prepay_rate=0,job_feedback=0,deposit_feedback=0); values.update(kw); return Policy(**values)
    def run_one(self,h=None,b=None,months=None,p=None):
        return simulate([h or self.hh()],[b or Bank('B',500,1000)],months or [self.month()],p or self.policy())
    def test_zero_rate(self): self.assertEqual(payment(1200,0,12),100)
    def test_payment_standard(self): self.assertAlmostEqual(payment(150000,.06,360),899.3257877,places=5)
    def test_maturity_reconciles(self):
        r=self.run_one(months=[self.month()]*12); h=r['history'][-1]
        self.assertEqual(h['counts']['matured'],1); self.assertAlmostEqual(h['banks']['B']['cash'],1700); self.assertAlmostEqual(h['banks']['B']['equity'],700)
    def test_reset_cap(self):
        r=self.run_one(h=self.hh(reset_month=1,reset_cap=.03),months=[self.month(benchmark=.2)]); f=r['history'][0]['flows']['B']; self.assertAlmostEqual(f['interest'],3); self.assertEqual(r['history'][0]['events']['reset'],1)
    def test_lifetime_cap(self):
        r=self.run_one(h=self.hh(reset_month=1,reset_cap=.1,lifetime_cap=.01),months=[self.month(benchmark=.2)]); self.assertAlmostEqual(r['history'][0]['flows']['B']['interest'],1)
    def test_default_recovery(self):
        r=self.run_one(h=self.hh(home=1000,income=100,essentials=100,tolerance=1)); h=r['history'][0]; self.assertEqual(h['counts']['default'],1); self.assertEqual(h['flows']['B']['recovery'],750); self.assertEqual(h['cumulative_credit_loss'],450); self.assertEqual(h['banks']['B']['equity'],250)
    def test_prepay_competes(self):
        r=self.run_one(p=self.policy(prepay_rate=1)); h=r['history'][0]; self.assertEqual(h['counts']['prepaid'],1); self.assertEqual(h['counts']['default'],0); self.assertEqual(h['flows']['B']['interest'],0)
    def test_underwater_no_prepay(self):
        r=self.run_one(h=self.hh(home=500),p=self.policy(prepay_rate=1)); self.assertEqual(r['history'][0]['counts']['active'],1)
    def test_support_is_debt_not_equity(self):
        h=self.run_one(b=Bank('B',0,1000),months=[self.month(withdrawal=1)],p=self.policy(emergency_limit=500))['history'][0]; self.assertEqual(h['flows']['B']['support'],500); self.assertEqual(h['banks']['B']['emergency_debt'],500); self.assertEqual(h['banks']['B']['equity'],200); self.assertEqual(h['unmet_withdrawals'],400)
    def test_support_limit_cumulative(self):
        r=self.run_one(b=Bank('B',0,1000),months=[self.month(withdrawal=1)]*2,p=self.policy(emergency_limit=500)); self.assertEqual(r['history'][1]['flows']['B']['support'],0)
    def test_aid_reduces_shortfall(self):
        h=self.hh(income=100,essentials=100,tolerance=1)
        r=self.run_one(h=h,months=[self.month(job_loss=1)],p=self.policy(aid=200)); self.assertEqual(r['history'][0]['counts']['active'],1); self.assertEqual(r['history'][0]['aid'],200)
    def test_zero_income_ratio(self):
        r=self.run_one(months=[self.month(job_loss=1)],p=self.policy(unemployment_income=0)); self.assertIsNone(r['history'][0]['payment_income_p90']); self.assertEqual(r['history'][0]['zero_income_payment_ratios'],1)
    def test_feedback_lag(self):
        r=self.run_one(b=Bank('B',0,1200),months=[self.month()]*2,p=self.policy(job_feedback=1)); self.assertEqual(r['history'][0]['unemployed_active'],0); self.assertEqual(r['history'][1]['unemployed_active'],1)
    def test_seed_and_input_order(self):
        hs,bs=synthetic_population(30); ms=[Month()]*3; self.assertEqual(simulate(hs,bs,ms),simulate(list(reversed(hs)),bs,ms)); self.assertEqual(hs[0].status,'active')
    def test_duplicate_bank(self):
        with self.assertRaises(ValueError): simulate([self.hh()],[Bank('B',0,0),Bank('B',0,0)],[self.month()])
    def test_invalid_inputs(self):
        for f in [lambda:Month(house_growth=-1),lambda:Policy(aid=float('nan')),lambda:self.hh(balance=-1),lambda:payment(1,.01,0)]:
            with self.assertRaises(ValueError): f()
    def test_all_ledgers_reconcile(self):
        for r in experiment(80).values():
            for h in r['history']:
                self.assertEqual(sum(h['counts'].values()),80); self.assertLess(h['max_ledger_error'],1e-5)
                for b in h['banks'].values():
                    self.assertGreaterEqual(b['cash'],0); self.assertAlmostEqual(b['equity'],b['cash']+b['loans']-b['deposits']-b['emergency_debt'])
    def test_distinct_endpoints(self):
        r=self.run_one(h=self.hh(home=10000,income=100,essentials=100,tolerance=1)); h=r['history'][0]; self.assertEqual(h['counts']['default'],1); self.assertEqual(h['cumulative_credit_loss'],0)

class ReplicationTests(unittest.TestCase):
    def test_replication_paired(self):
        from psychohistory.sidecars.sradm.replication import replicate
        r=replicate(20,3,9)
        self.assertEqual([x['seed'] for x in r['records']],[9,10,11]); self.assertEqual(r['summary']['shock']['paired_default_difference_vs_shock']['max'],0)
        self.assertEqual(r,replicate(20,3,9))

if __name__=='__main__': unittest.main()
