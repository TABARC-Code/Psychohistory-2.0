# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Signed transition diagnostics, not event probabilities or causal identification."""
from dataclasses import dataclass
from datetime import date
from math import isfinite, log
import csv

@dataclass(frozen=True)
class Release:
    period: int
    available: date
    share: float
    additions: float
    source: str
    ancestry: str
    def __post_init__(self):
        if self.available <= date(self.period,12,31) or not self.source or not self.ancestry:
            raise ValueError('Missing or invalid release provenance')
        if not isfinite(self.share) or not 0 <= self.share <= 100 or not isfinite(self.additions) or self.additions <= 0:
            raise ValueError('Invalid measurement')

def read_releases(path):
    with open(path,newline='',encoding='utf-8') as f:
        return [Release(int(r['period']),date.fromisoformat(r['available']),float(r['share']),float(r['additions']),r['source'],r['ancestry']) for r in csv.DictReader(f)]

def first_releases(rows, as_of):
    found={}
    for r in sorted(rows,key=lambda r:(r.period,r.available)):
        if r.available>as_of: continue
        if r.period in found and r.available==found[r.period].available and r!=found[r.period]:
            raise ValueError('Conflicting release records')
        found.setdefault(r.period,r)
    return list(found.values())

def transition(rows, as_of, *, share_threshold=2., volume_threshold=.05):
    if not (isfinite(share_threshold) and isfinite(volume_threshold) and share_threshold>0 and volume_threshold>0): raise ValueError('Invalid thresholds')
    eligible=first_releases(rows,as_of)
    if len(eligible)<2 or eligible[-1].period-eligible[-2].period!=1:
        return {'status':'UNRESOLVED','predictive_input_allowed':False}
    a,b=eligible[-2:]; delta=b.share-a.share; growth=log(b.additions/a.additions)
    if delta>=share_threshold and growth>=volume_threshold: direction='EXPANSION'
    elif delta<=-share_threshold and growth<=-volume_threshold: direction='CONTRACTION'
    elif abs(delta)<share_threshold and abs(growth)<volume_threshold: direction='NO_THRESHOLD_CROSSING'
    else: direction='MIXED'
    return dict(status='CANDIDATE_DIAGNOSTIC',direction=direction,period=b.period,share_change_pp=delta,log_volume_growth=growth,ancestry=sorted({a.ancestry,b.ancestry}),predictive_input_allowed=False,
                falsifier='Test denominator effects, capacity versus actual output, reporting revisions, and independent evidence of substitution. No causal claim.')

def replay(rows, evaluation_as_of):
    eligible=first_releases(rows,evaluation_as_of); predictions=[]
    # Equal matched origins; forecast next annual release value, not next 365 days.
    for a,b,c in zip(eligible,eligible[1:],eligible[2:]):
        if not(a.period+1==b.period==c.period-1 and a.available<=b.available<c.available):continue
        now=first_releases(rows,b.available)
        if now[-1].period!=b.period:continue
        p=b.share; drift=min(100,max(0,b.share+(b.share-a.share)))
        diagnostic=transition(rows,b.available)
        gated=drift if diagnostic.get('direction') in ('EXPANSION','CONTRACTION') else p
        predictions.append(dict(origin=str(b.available),target_period=c.period,label_available=str(c.available),observed=c.share,persistence=p,drift=drift,gated_drift=gated,diagnostic=diagnostic))
    mae={k:sum(abs(r[k]-r['observed']) for r in predictions)/len(predictions) for k in ('persistence','drift','gated_drift')} if predictions else {}
    return dict(status='EXPLORATORY_REPLAY',predictions=predictions,mae_percentage_points=mae,admission='TEST_UNRESOLVED',warning='Manually transcribed reported values; source editions differ; small hindsight-selected case, threshold-gated drift is an exploratory heuristic, not a validated structural forecast; no independent holdout.')
