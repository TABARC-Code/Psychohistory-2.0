# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
import csv,json,random
from datetime import datetime,timezone,timedelta
from math import sin,pi
from pathlib import Path
from .recurrence import Observation,Protocol,evaluate
T=datetime(2026,11,29,tzinfo=timezone.utc)
P=Protocol((4,6,8,10,12),72,24)
def synthetic(mode,seed):
    rng=random.Random(seed); out=[]; last=0
    for t in range(120):
        noise=rng.gauss(0,.55)
        if mode=='cycle':v=0.03*t+4*sin(2*pi*t/8)+noise
        elif mode=='phase_break':v=0.03*t+4*sin(2*pi*t/8+(pi if t>=72 else 0))+noise
        elif mode=='trend':v=.1*t+noise
        elif mode=='persistent_noise':last=.85*last+noise;v=last
        else:raise ValueError(mode)
        out.append(Observation(t,v,T-timedelta(days=120-t),mode,'synthetic','generator',f'{seed}:{t}'))
    return out

def run():
    reports={mode:[evaluate(synthetic(mode,seed),P,T,evidence_mode='synthetic') for seed in range(40)] for mode in ('cycle','phase_break','trend','persistent_noise')}
    summary={m:{'runs':len(rs),'cycle_candidates':sum(r['status']=='CYCLE_CANDIDATE' for r in rs),'correct_period_8':sum(r['selected_period']==8 for r in rs),'mean_gain':sum(r['relative_gain'] for r in rs if r['relative_gain'] is not None)/len(rs)} for m,rs in reports.items()}
    fdic={}
    rows=list(csv.DictReader(open(Path(__file__).resolve().parent / 'data/fdic_annual.csv')))
    for key in ('failures','failed_bank_assets_usd_bn'):
        data=[Observation(int(r['year']),float(r[key]),T,key,'retrospective_series',r['source'],'fdic-annual-compiled') for r in rows]
        fdic[key]=evaluate(data,Protocol((3,4,5,6,8,10,12,16),15,4),T,evidence_mode='retrospective')
    result={'summary':summary,'examples':{m:rs[0] for m,rs in reports.items()},'fdic':fdic,'limitations':'All generated experiments use fixed arbitrary settings; no statistical false positive guarantee. FDIC release dates unknown; retrospective only.'}
    (Path(__file__).resolve().parent / 'data/recurrence_report.json').write_text(json.dumps(result,indent=2,allow_nan=False)); print(json.dumps({'summary':summary,'fdic':{k:v['status'] for k,v in fdic.items()}},indent=2))
if __name__=='__main__':run()
