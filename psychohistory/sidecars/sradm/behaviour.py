"""Monthly household/bank simulation. Synthetic conditional scenarios, not forecasts."""
from dataclasses import dataclass, asdict
from math import isfinite, expm1, log1p, ceil
from random import Random
from pathlib import Path
import argparse, json, copy


def bounded(x): return max(0., min(1., x))
def nonneg(x):
    if not isfinite(x) or x < 0: raise ValueError('Expected finite nonnegative input')

def unit(x):
    if not isfinite(x) or not 0 <= x <= 1: raise ValueError('Expected fraction in [0,1]')

def payment(balance, annual_rate, months):
    nonneg(balance); nonneg(annual_rate)
    if not isinstance(months,int) or months < 1: raise ValueError('Invalid term')
    r=annual_rate/12
    return balance/months if r==0 else balance*r/(-expm1(-months*log1p(r)))

@dataclass
class Household:
    id: str
    bank: str
    balance: float
    home: float
    income: float
    essentials: float
    savings: float
    rate: float
    term: int
    reset_month: int | None
    margin: float=0.02
    reset_cap: float=0.04
    lifetime_cap: float=0.14
    tolerance: int=3
    employed: bool=True
    status: str='active'
    missed: int=0
    instalment: float=0.
    def __post_init__(self):
        for x in (self.balance,self.home,self.income,self.essentials,self.savings,self.rate,self.margin,self.reset_cap,self.lifetime_cap): nonneg(x)
        if not self.id or not self.bank or self.balance<=0 or self.home<=0 or self.income<=0 or self.rate>self.lifetime_cap or not isinstance(self.term,int) or self.term<1 or not isinstance(self.tolerance,int) or self.tolerance<1 or (self.reset_month is not None and (not isinstance(self.reset_month,int) or self.reset_month<1)) or self.status!='active' or self.missed!=0 or self.instalment!=0: raise ValueError('Invalid initial household')
        self.instalment=payment(self.balance,self.rate,self.term)

@dataclass
class Bank:
    id: str
    cash: float
    deposits: float
    emergency_debt: float=0.
    tightening: float=0.
    def __post_init__(self):
        for x in (self.cash,self.deposits,self.emergency_debt): nonneg(x)
        unit(self.tightening)
        if not self.id: raise ValueError('Missing bank id')

@dataclass(frozen=True)
class Month:
    benchmark: float=.04
    house_growth: float=0.
    job_loss: float=.005
    rehire: float=.2
    withdrawal: float=0.
    def __post_init__(self):
        nonneg(self.benchmark); unit(self.job_loss); unit(self.rehire); unit(self.withdrawal)
        if not isfinite(self.house_growth) or self.house_growth<=-1: raise ValueError('Invalid house price growth')

@dataclass(frozen=True)
class Policy:
    unemployment_income: float=.55
    sale_recovery: float=.75
    prepay_rate: float=.003
    capital_target: float=.08
    cash_target: float=.08
    job_feedback: float=.06
    deposit_feedback: float=.08
    emergency_limit: float=0.
    aid: float=0.
    def __post_init__(self):
        for x in (self.unemployment_income,self.sale_recovery,self.prepay_rate,self.capital_target,self.cash_target,self.job_feedback,self.deposit_feedback): unit(x)
        nonneg(self.emergency_limit); nonneg(self.aid)
        if self.capital_target==0 or self.cash_target==0: raise ValueError('Targets must be positive')


def simulate(households,banks,months,policy=Policy(),*,seed=42):
    """Closed loan/deposit ledger, open economy boundary; synchronous lagged bank response.

    Cash payments and sale/refinance proceeds come from outside modelled banks.
    No new loan origination, actual interbank transfers, or resolution. Accrual on
    unpaid interest is capitalised as a modelling convention, not accounting advice.
    """
    hs=sorted(copy.deepcopy(list(households)),key=lambda h:h.id)
    bank_list=list(banks); bs={b.id:copy.deepcopy(b) for b in bank_list}; months=list(months)
    if not hs or not bs or len(bs)!=len(bank_list) or len({h.id for h in hs})!=len(hs) or any(h.bank not in bs for h in hs) or not 1<=len(months)<=600: raise ValueError('Invalid population/horizon')
    rng=Random(seed); initial_n=len(hs); initial_balance=sum(h.balance for h in hs)
    def loan_totals():
        loans=dict.fromkeys(bs,0.)
        for h in hs: loans[h.bank]+=h.balance
        return loans
    def snapshot(loans):
        return {k:{'cash': b.cash, 'loans': loans[k], 'deposits': b.deposits, 'emergency_debt': b.emergency_debt, 'equity': b.cash+loans[k]-b.deposits-b.emergency_debt, 'tightening': b.tightening} for k,b in bs.items()}
    initial=snapshot(loan_totals()); history=[]; cum_loss=0.; cum_default_exposure=0.
    for t,m in enumerate(months,1):
        before=snapshot(loan_totals()); flows={k:{'interest': 0., 'payments': 0., 'prepayments': 0., 'recovery': 0., 'loss': 0., 'default_exposure': 0., 'withdrawal': 0., 'withdrawal_requested': 0., 'support': 0.} for k in bs}
        events={'default': 0, 'prepaid': 0, 'matured': 0, 'reset': 0, 'short_payment': 0}; payment_ratios=[]; aid_total=0.; unmet_essentials=0.
        # Common random draws by sorted household/month; even exited households consume draws.
        for h in hs:
            job_draw,prepay_draw=rng.random(),rng.random()
            if h.status!='active': continue
            b=bs[h.bank]; f=flows[h.bank]; lag=before[h.bank]['tightening']
            h.home*=1+m.house_growth
            if h.employed: h.employed=job_draw>=bounded(m.job_loss+policy.job_feedback*lag)
            else: h.employed=job_draw<m.rehire*(1-lag)
            if h.reset_month==t:
                target=m.benchmark+h.margin
                h.rate=max(0.,min(h.lifetime_cap,h.rate+h.reset_cap,max(h.rate-h.reset_cap,target)))
                h.instalment=payment(h.balance,h.rate,h.term); events['reset']+=1
            # Competing exit: voluntary prepayment before monthly interest accrual.
            if h.home>=h.balance and prepay_draw<policy.prepay_rate*(1-lag):
                f['prepayments']+=h.balance; b.cash+=h.balance; h.balance=0.; h.status='prepaid'; events['prepaid']+=1; continue
            income=h.income*(1 if h.employed else policy.unemployment_income)
            payment_ratios.append(h.instalment/income if income>0 else None)
            aid=policy.aid if not h.employed else 0.; aid_total+=aid
            unmet_essentials+=max(0.,h.essentials-h.savings-income-aid)
            h.savings=max(0.,h.savings+income+aid-h.essentials)
            interest=h.balance*h.rate/12; f['interest']+=interest; h.balance+=interest
            due=h.balance if h.term<=1 else min(h.instalment,h.balance)
            paid=min(due,h.savings); h.savings-=paid; h.balance-=paid; b.cash+=paid; f['payments']+=paid
            h.term=max(1,h.term-1)
            if due-paid>1e-7:
                h.missed+=1; events['short_payment']+=1
            else: h.missed=0
            if h.balance<=1e-7:
                # Any numerical remainder is recognised as a tiny write-off.
                f['loss']+=h.balance; h.balance=0.; h.status='matured'; events['matured']+=1
            elif h.missed>=h.tolerance:
                exposure=h.balance; recovery=min(exposure,h.home*policy.sale_recovery)
                f['recovery']+=recovery; f['loss']+=exposure-recovery; f['default_exposure']+=exposure
                b.cash+=recovery; h.balance=0.; h.status='default'; events['default']+=1
        loans=loan_totals()
        for k,b in bs.items():
            f=flows[k]; lag=before[k]['tightening']
            requested=b.deposits*bounded(m.withdrawal+policy.deposit_feedback*lag)
            f['withdrawal_requested']=requested
            support=min(max(0.,requested-b.cash),max(0.,policy.emergency_limit-b.emergency_debt))
            b.cash+=support; b.emergency_debt+=support; f['support']=support
            out=min(b.cash,requested); b.cash-=out; b.deposits-=out; f['withdrawal']=out
            assets=b.cash+loans[k]; equity=assets-b.deposits-b.emergency_debt
            cap=equity/assets if assets else (0. if equity<0 else 1.)
            liquidity=b.cash/b.deposits if b.deposits else 1.
            b.tightening=bounded(max(1-cap/policy.capital_target,1-liquidity/policy.cash_target,1. if requested-out>1e-7 else 0.))
        after=snapshot(loans); errors={}
        for k,f in flows.items():
            a,z=after[k],before[k]
            expected_cash=z['cash']+f['payments']+f['prepayments']+f['recovery']+f['support']-f['withdrawal']
            expected_loans=z['loans']+f['interest']-f['payments']-f['prepayments']-f['recovery']-f['loss']
            errors[k]=max(abs(a['cash']-expected_cash),abs(a['loans']-expected_loans),abs(a['deposits']-(z['deposits']-f['withdrawal'])),abs(a['emergency_debt']-(z['emergency_debt']+f['support'])),abs(a['equity']-(z['equity']+f['interest']-f['loss'])))
            if errors[k]>1e-8*max(1,z['cash']+z['loans']): raise ArithmeticError('Ledger reconciliation failed')
        cum_loss+=sum(f['loss'] for f in flows.values()); cum_default_exposure+=sum(f['default_exposure'] for f in flows.values())
        counts={s:sum(h.status==s for h in hs) for s in ('active','default','prepaid','matured')}
        ratios=sorted(x for x in payment_ratios if x is not None)
        history.append({'month': t, 'events': events, 'counts': counts, 'unemployed_active': sum(h.status=='active' and not h.employed for h in hs), 'payment_income_p90': ratios[max(0,ceil(.9*len(ratios))-1)] if ratios else None, 'zero_income_payment_ratios': sum(x is None for x in payment_ratios), 'cumulative_credit_loss': cum_loss, 'cumulative_default_exposure': cum_default_exposure, 'aid': aid_total, 'unmet_essentials': unmet_essentials, 'banks': after, 'flows': flows, 'unmet_withdrawals': sum(f['withdrawal_requested']-f['withdrawal'] for f in flows.values()), 'max_ledger_error': max(errors.values())})
    return {'seed': seed, 'initial_households': initial_n, 'initial_principal': initial_balance, 'initial_banks': initial, 'policy': asdict(policy), 'history': history, 'warning': 'Synthetic conditional simulation; event rates are not calibrated forecasts. External cash flows, no new lending or resolution.'}


def synthetic_population(n=600,seed=1729,*,fragile_initial=False):
    if not isinstance(n,int) or not 2<=n<=100000: raise ValueError('Invalid population size')
    r=Random(seed); hs=[]
    for i in range(n):
        vulnerable=r.random()<.35; bank='A' if vulnerable or r.random()<.35 else 'B'
        income=r.uniform(2600,4300) if vulnerable else r.uniform(4500,8000)
        principal=r.uniform(130000,210000); ltv=r.uniform(.86,1.02) if vulnerable else r.uniform(.5,.8)
        hs.append(Household(str(i),bank,principal,principal/ltv,income,income*r.uniform(.50,.67),income*r.uniform(.2,1.5) if vulnerable else income*r.uniform(2,7),.05 if vulnerable else .055,300,r.randint(5,10) if vulnerable else None,tolerance=r.randint(2,4)))
    banks=[]
    for k in ('A','B'):
        total=sum(h.balance for h in hs if h.bank==k); cash_ratio=.06 if fragile_initial else .10; equity_ratio=(.045 if fragile_initial else .09) if k=='A' else .11; banks.append(Bank(k,total*cash_ratio,total*(1+cash_ratio-equity_ratio)))
    return hs,banks


def experiment(n=600,seed=42,*,fragile_initial=False):
    hs,bs=synthetic_population(n,fragile_initial=fragile_initial)
    base=[Month(benchmark=.035) for _ in range(24)]
    shock=[Month(benchmark=.085 if t>=5 else .035,house_growth=-.015 if 5<=t<=16 else 0.,job_loss=.035 if 5<=t<=16 else .005,rehire=.10 if 5<=t<=16 else .2,withdrawal=.025 if 5<=t<=12 else 0.) for t in range(1,25)]
    return {'baseline': simulate(hs,bs,base,seed=seed), 'shock': simulate(hs,bs,shock,seed=seed), 'liquidity_support': simulate(hs,bs,shock,Policy(emergency_limit=5_000_000),seed=seed), 'household_aid': simulate(hs,bs,shock,Policy(aid=900),seed=seed), 'no_job_deposit_feedback': simulate(hs,bs,shock,Policy(job_feedback=0,deposit_feedback=0),seed=seed)}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--households',type=int,default=600); p.add_argument('--seed',type=int,default=42); p.add_argument('--output',type=Path); p.add_argument('--fragile-initial',action='store_true'); a=p.parse_args()
    result=json.dumps(experiment(a.households,a.seed,fragile_initial=a.fragile_initial),indent=2,allow_nan=False)
    if a.output: a.output.write_text(result+'\n')
    else: print(result)
