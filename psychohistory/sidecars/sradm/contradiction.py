"""Lagged relationship screening with a chronological fit/calibration split."""
from collections import defaultdict
from itertools import permutations
from math import isfinite, log
from statistics import mean
from datetime import date
from pathlib import Path
import argparse, json
from .discovery import snapshot, load_csv
from .sradm import shift_month, robust_z


def by_adjust(pvalues):
    """Benjamini-Yekutieli adjustment; requires valid marginal p-values."""
    if any(not isfinite(p) or not 0 <= p <= 1 for p in pvalues.values()):
        raise ValueError('Invalid p-value')
    ordered = sorted(pvalues, key=lambda k:(pvalues[k],k))
    m=len(ordered); harmonic=sum(1/i for i in range(1,m+1)); out={}; bound=1.
    for i in range(m,0,-1):
        key=ordered[i-1]; bound=min(bound,pvalues[key]*m*harmonic/i); out[key]=bound
    return out


def transform(data, mode):
    if mode == 'level': return {d:v for d,v in data.items() if v is not None}
    if mode not in ('difference','log_change','yoy_log_change'): raise ValueError('Unknown transform')
    result={}
    for d,v in data.items():
        prior=data.get(shift_month(d,-12 if mode=='yoy_log_change' else -1))
        if v is None or prior is None: continue
        if mode=='difference': result[d]=v-prior
        elif v>0 and prior>0: result[d]=log(v)-log(prior)
    return result


def screen(rows, as_of, pairs, *, fit=24, calibration=24, max_age=2, threshold=3., alpha=.05):
    """All screening scores are exploratory; time-series exchangeability is not assumed."""
    if fit<4 or calibration<4 or max_age<0 or not isfinite(threshold) or threshold<=0 or not 0<alpha<1:
        raise ValueError('Invalid screening settings')
    data=defaultdict(dict)
    for r in snapshot(rows,as_of):
        if r.period.day!=1: raise ValueError('Monthly first-of-month observations required')
        data[r.series][r.period]=r.value
    pairs=list(pairs); results=[]; pvalues={}; cache={}
    if len(pairs)>10000 or len({p['id'] for p in pairs})!=len(pairs): raise ValueError('Invalid test family')
    for pair in pairs:
        key=pair['id']; x=pair['x']; y=pair['y']; lag=pair.get('lag',0)
        if x==y or not isinstance(lag,int) or not 0<=lag<=24: raise ValueError('Invalid relationship')
        mode=pair.get('transform','difference')
        for s in (x,y):
            if (s,mode) not in cache: cache[s,mode]=transform(data[s],mode)
        xd,yd=cache[x,mode],cache[y,mode]
        aligned={d:(xd[shift_month(d,-lag)],v) for d,v in yd.items() if shift_month(d,-lag) in xd}
        r={'id': key, 'x': x, 'y': y, 'lag': lag, 'transform': mode, 'status': 'insufficient_evidence', 'causal_status': 'unidentified'}
        results.append(r)
        if not aligned: continue
        end=max(aligned); age=(as_of.year-end.year)*12+as_of.month-end.month
        r.update(period=str(end),age_months=age)
        if age>max_age: r['status']='stale'; continue
        dates=[shift_month(end,-i) for i in range(fit+calibration,0,-1)]
        if any(d not in aligned for d in dates): continue
        train=[aligned[d] for d in dates[:fit]]; cal=[aligned[d] for d in dates[fit:]]
        mx=mean(a for a,b in train); my=mean(b for a,b in train)
        var=sum((a-mx)**2 for a,b in train)
        if var==0: r['status']='constant_predictor'; continue
        slope=sum((a-mx)*(b-my) for a,b in train)/var; intercept=my-slope*mx
        residual=lambda ab, intercept=intercept, slope=slope:ab[1]-(intercept+slope*ab[0])
        errors=[residual(ab) for ab in cal]; actual=residual(aligned[end]); z=robust_z(actual,errors)
        p=(1+sum(abs(e)>=abs(actual) for e in errors))/(len(errors)+1)
        pvalues[key]=p
        r.update(slope=slope,intercept=intercept,observed=aligned[end][1],expected=aligned[end][1]-actual,residual=actual,
                 robust_z=z,rank_tail=p,fit_end=str(dates[fit-1]),calibration_end=str(dates[-1]),
                 predictor_extrapolation=not min(a for a,b in train)<=aligned[end][0]<=max(a for a,b in train),
                 status='zero_mad' if z is None else ('investigate' if abs(z)>=threshold else 'no_signal'))
    # Unavailable tests count as p=1 in the declared family. These adjusted ranks
    # are descriptive, NOT guaranteed FDR control for serially dependent observations.
    adjusted=by_adjust({r['id']:pvalues.get(r['id'],1.) for r in results})
    for r in results:
        if r['id'] in pvalues:
            r['adjusted_rank_tail']=adjusted[r['id']]; r['rank_pass']=adjusted[r['id']]<=alpha
    return sorted(results,key=lambda r:(r['status']!='investigate',-abs(r.get('robust_z') or 0),r['id']))


def all_pairs(series, lags=(0,1), mode='difference'):
    series=sorted(set(series)); lags=tuple(lags)
    if len(series)*(len(series)-1)*len(lags)>10000: raise ValueError('Test family exceeds cap')
    return [{'id': f'{x}|{y}|{lag}', 'x': x, 'y': y, 'lag': lag, 'transform': mode} for x,y in permutations(series,2) for lag in lags]


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--csv',type=Path,required=True); p.add_argument('--as-of',type=date.fromisoformat,required=True); p.add_argument('--pairs',type=Path); p.add_argument('--fit',type=int,default=24); p.add_argument('--calibration',type=int,default=24)
    a=p.parse_args(); rows=load_csv(a.csv); eligible=snapshot(rows,a.as_of)
    pairs=json.loads(a.pairs.read_text()) if a.pairs else all_pairs(r.series for r in eligible)
    print(json.dumps({'as_of': str(a.as_of), 'source': 'local_csv_unverified', 'evidence_hashes': sorted({r.digest for r in eligible}), 'findings': screen(rows,a.as_of,pairs,fit=a.fit,calibration=a.calibration), 'warning': 'Exploratory relationship breakdowns; rank adjustment is descriptive, not validated FDR or causation.'},indent=2,allow_nan=False))

if __name__=='__main__': main()
