# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
from datetime import datetime, timedelta, timezone
from math import sin, pi
from random import Random
from pathlib import Path
import json
from .market_watch import Record, METRICS, screen
from .recurrence import Protocol

START=datetime(2020,1,1,tzinfo=timezone.utc)

def fixture(domain, values, n=120):
    rng=Random(15); rows=[]
    for p in range(n):
        date=START+timedelta(weeks=p)
        for metric,(base,amplitude,shock) in values.items():
            x=base+amplitude*sin(2*pi*p/8)+rng.uniform(-.02,.02)*abs(amplitude)+(shock if p==n-1 else 0)
            rows.append(Record(domain,'synthetic_example',metric,p,'week','fixed synthetic regime',x,METRICS[metric].unit,date,date+timedelta(days=1),'synthetic generator',(f'{domain}-fixture',)))
    return rows

CASES={
 'short_selling':{'short_interest':(100,8,60),'free_float':(1000,0,0),'average_daily_volume':(20,1,-5),'borrow_fee':(.04,.01,.1),'financial_stress':(.2,.02,0)},
 'habits':{'repeat_users':(400,40,150),'eligible_users':(1000,0,0),'real_spend':(1000,100,0)},
 'commercial_franchise':{'opening_outlets':(100,0,0),'closed_outlets':(4,1,7),'new_outlets':(6,1,6),'unit_margin':(.15,.02,-.12)},
 'entertainment_franchise':{'returning_audience':(500,40,-150),'total_audience':(1000,0,0),'real_revenue':(1000,80,200)},
 'memes':{'attention_share':(.02,.005,.04),'unique_creators':(200,20,0),'original_posts':(400,40,-150),'total_posts':(1000,0,500),'active_communities':(20,2,0),'conversion_share':(.1,.01,0)},
}
if __name__=='__main__':
    out={}
    for domain,values in CASES.items():
        rows=fixture(domain,values)
        out[domain]=screen(rows,as_of=START+timedelta(weeks=120),current_period=119,reference_periods=119,protocol=Protocol((4,6,8,10,12),72,24),evidence_mode='synthetic')
        print(domain,[(k,v.get('tail'),v.get('recurrence',{}).get('status')) for k,v in out[domain]['diagnostics'].items()])
    with open(Path(__file__).resolve().parent / 'data/market_watch_report.json','w') as f:json.dump(out,f,indent=2,allow_nan=False)
