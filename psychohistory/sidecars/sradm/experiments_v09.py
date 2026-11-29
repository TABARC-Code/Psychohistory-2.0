# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Synthetic negative control, regime shift and entity holdout; not empirical testing."""
import json, random
from pathlib import Path
from datetime import date,timedelta
from dataclasses import asdict
from math import exp
from .backtest import Case
from .falsification import Protocol,frozen_evaluate
from .psychohistory_sidecar import admission_review


def generate(mode, seed=918):
    rng=random.Random(seed); rows=[]
    for year in range(1980,2024):
        for j in range(12):
            b,s,t=[rng.gauss(0,1) for _ in range(3)]
            if mode=='negative_control': effect=0
            elif mode=='regime_reversal' and year>=2000: effect=-1.5*s-t
            else: effect=1.5*s+t
            y=int(rng.random()<1/(1+exp(-(-.7+.9*b+effect))))
            origin=date(year,1,1); end=date(year+1,1,1)
            rows.append(Case(f'synthetic-{j}',origin,end,origin,end+timedelta(days=30),(b,s,t),y,'synthetic predeclared fixture'))
    return rows


def main():
    p=Protocol(date(2000,1,1),date(2025,1,1),(0,),(1,2),('synthetic-10','synthetic-11'))
    report={'synthetic':True,'protocol':asdict(p),'experiments':{}}
    for mode in ('structural_signal','negative_control','regime_reversal'):
        r=frozen_evaluate(generate(mode),p); r['admission']=admission_review(r,synthetic=True); report['experiments'][mode]=r
        print(mode,r['scores'],r['gain'],r['block_sensitivity'])
    Path(__file__).with_name('data').joinpath('falsification_report.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
def null_replication():
    from statistics import median
    p=Protocol(date(2000,1,1),date(2025,1,1),(0,),(1,2),('synthetic-10','synthetic-11'),draws=400)
    rows=[]
    for seed in range(1000,1030):
        x=frozen_evaluate(generate('negative_control',seed),p)
        rows.append({'seed':seed,'gain':x['gain'],'block_lower':x['block_sensitivity']['lower']})
    report={'synthetic':True,'seeds':rows,'positive_gain':sum(x['gain']>0 for x in rows),'positive_lower_bound':sum(x['block_lower']>0 for x in rows),'median_gain':median(x['gain'] for x in rows),'warning':'Not a formal false discovery rate: selected synthetic null, finite seeds and descriptive intervals.'}
    Path(__file__).with_name('data').joinpath('null_replication_report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    main()
    null_replication()
