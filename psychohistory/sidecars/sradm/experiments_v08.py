# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Reproducible synthetic ledger and forecasting tests; separate retrospective FDIC comparator."""
import csv,json,random
from datetime import date,timedelta
from pathlib import Path
from statistics import mean
from .risk_ledger import Ledger,Tranche,aggregate
from .backtest import Case,evaluate
ROOT=Path(__file__).parent/'data'

def ledger_demo():
    # whole dollars converted to cents; $100m pool.
    m=100_000_000
    ledger=Ledger('synthetic-pool',100*m,[Tranche('equity',5*m,'Originator'),Tranche('mezzanine',15*m,'Originator'),Tranche('senior',80*m,'Originator')])
    ledger.transfer('mezzanine','Originator','Fund A',15*m)
    ledger.transfer('senior','Originator','Bank B',60*m)
    ledger.transfer('senior','Originator','Fund C',20*m)
    before=ledger.report(); ledger.write_down(25*m)
    return {'units':'cents','before':before,'after':ledger.report(),'aggregate':aggregate([ledger]),'synthetic':True}

def fixture():
    rng=random.Random(8254); cases=[]
    for year in range(1980,2024):
        for j in range(8):
            origin=date(year,1,1); end=date(year+1,1,1)
            structural=rng.uniform(-2,2); trigger=rng.uniform(-2,2); conventional=rng.gauss(0,1)
            # Deliberately structural data-generating process, not validation of actual prediction.
            y=int(rng.random()<1/(1+__import__('math').exp(-(-1+1.3*structural+trigger+.15*conventional))))
            cases.append(Case(f'synthetic-{j}',origin,end,origin,end+timedelta(days=30),(conventional,structural,trigger),y,'synthetic fixture seed 8254'))
    return cases

def retrospective():
    with (ROOT/'fdic_annual.csv').open() as f: rows=list(csv.DictReader(f))
    # Compare next-year count forecasts, no vintage assertion. 2001–2007 warm-up.
    actual=[int(r['failures']) for r in rows]; predictions=[]
    for i in range(7,len(rows)):
        past=actual[:i]
        predictions.append(dict(year=int(rows[i]['year']),actual=actual[i],persistence=past[-1],expanding_mean=mean(past),three_year_mean=mean(past[-3:])))
    mae={key:mean(abs(p['actual']-p[key]) for p in predictions) for key in ('persistence','expanding_mean','three_year_mean')}
    assets=[float(r['failed_bank_assets_usd_bn']) for r in rows]
    asset_predictions=[]
    for i in range(7,len(rows)):
        past=assets[:i]
        asset_predictions.append(dict(year=int(rows[i]['year']),actual=assets[i],persistence=past[-1],expanding_mean=mean(past),three_year_mean=mean(past[-3:])))
    asset_mae={key:mean(abs(p['actual']-p[key]) for p in asset_predictions) for key in mae}
    return dict(mode='retrospective revised-series baseline; not strict point-in-time',predictions=predictions,mae=mae,asset_predictions_usd_bn=asset_predictions,asset_mae_usd_bn=asset_mae,warning='No structural predictors; exact historical availability unverified; no systemic crisis label.')

def main():
    for name,result in [('risk_ledger_report',ledger_demo()),('walkforward_report',evaluate(fixture(),date(2000,1,1),date(2025,1,1))),('fdic_baseline_report',retrospective())]:
        (ROOT/f'{name}.json').write_text(json.dumps(result,indent=2)+'\n')
        print(name, result.get('metrics',result.get('mae',result.get('aggregate'))))
if __name__=='__main__': main()
