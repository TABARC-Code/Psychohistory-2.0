# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
from datetime import date,timedelta
from random import Random
from pathlib import Path
import json
from .backtest import Case,sigmoid
from .theory_learning import Theory,Protocol,hypotheses,learn

def experiment(mode,seed):
    rng=Random(seed); start=date(2000,1,1); rows=[]
    for t in range(240):
        d=start+timedelta(days=30*t)
        for i in range(4):
            x,z,w=[rng.gauss(0,1) for _ in range(3)]
            coefficient=0 if mode=='null' else (-2.8 if mode=='reversal' and t>=180 else 2.8)
            y=int(rng.random()<sigmoid(.6*x+coefficient*z))
            rows.append(Case(str(i),d,d+timedelta(days=10),d,d+timedelta(days=12),(x,z,w),y,'synthetic'))
    p=Protocol(*(start+timedelta(days=30*t) for t in (90,140,180,241)),minimum=40)
    ts=hypotheses([Theory('structural exposure',(1,),'Exposure may predict transitions','Exposure adds no held-out value'),Theory('unrelated narrative',(2,),'Attention may predict transitions','Attention adds no held-out value')])
    return learn(rows,ts,p)

if __name__=='__main__':
    from collections import Counter
    report={}
    for mode in ('stable','null','reversal'):
        runs=[experiment(mode,seed) for seed in range(12)]
        report[mode]={'status_counts':dict(Counter(r['status'] for r in runs)),'runs':runs}
    (Path(__file__).resolve().parent / 'data/theory_learning_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print({k:v['status_counts'] for k,v in report.items()})
