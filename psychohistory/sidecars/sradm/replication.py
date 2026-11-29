# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Paired random-seed sensitivity. Not parameter uncertainty or empirical validation."""
import argparse, json
from statistics import mean, median
from pathlib import Path
from .behaviour import experiment


def replicate(n=600, runs=30, first_seed=42, *, fragile_initial=False):
    if not isinstance(runs,int) or not 2<=runs<=1000: raise ValueError('Invalid run count')
    records=[]
    for seed in range(first_seed,first_seed+runs):
        ex=experiment(n,seed,fragile_initial=fragile_initial)
        records.append(dict(seed=seed,scenarios={name:dict(defaults=r['history'][-1]['counts']['default'],credit_loss=r['history'][-1]['cumulative_credit_loss'],unmet_request_flow=sum(h['unmet_withdrawals'] for h in r['history']),aid_flow=sum(h['aid'] for h in r['history']),negative_equity=any(b['equity']<0 for h in r['history'] for b in h['banks'].values())) for name,r in ex.items()}))
    def stats(values): return dict(min=min(values),median=median(values),mean=mean(values),max=max(values))
    names=records[0]['scenarios']; summary={}
    for name in names:
        summary[name]=dict(defaults=stats([r['scenarios'][name]['defaults'] for r in records]),credit_loss=stats([r['scenarios'][name]['credit_loss'] for r in records]),unmet_request_flow=stats([r['scenarios'][name]['unmet_request_flow'] for r in records]),negative_equity_runs=sum(r['scenarios'][name]['negative_equity'] for r in records),paired_default_difference_vs_shock=stats([r['scenarios'][name]['defaults']-r['scenarios']['shock']['defaults'] for r in records]))
    return dict(population_seed=1729,households=n,runs=runs,fragile_initial=fragile_initial,summary=summary,records=records,warning='Fixed synthetic population and parameters, varying behavioural draws only; not forecast confidence intervals. Unmet requests may recur across months.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--households',type=int,default=600); p.add_argument('--runs',type=int,default=30); p.add_argument('--first-seed',type=int,default=42); p.add_argument('--fragile-initial',action='store_true'); p.add_argument('--output',type=Path); a=p.parse_args()
    out=json.dumps(replicate(a.households,a.runs,a.first_seed,fragile_initial=a.fragile_initial),indent=2,allow_nan=False)
    if a.output: a.output.write_text(out+'\n')
    else: print(out)
