# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Chronological theory selection, confirmation and monitoring. Research only."""
from dataclasses import dataclass, asdict
from datetime import date
from hashlib import sha256
from itertools import combinations
import json
from statistics import mean
from .backtest import fit_logistic

@dataclass(frozen=True)
class Theory:
    name: str
    features: tuple[int, ...]
    explanation: str
    falsifier: str
    def __post_init__(self):
        if not all((self.name,self.features,self.explanation,self.falsifier)) or len(set(self.features))!=len(self.features) or any(type(i) is not int or i<0 for i in self.features):
            raise ValueError('Invalid theory')

def hypotheses(registered,max_order=2,max_candidates=32):
    """Combine registered explanations; this does not identify causal mechanisms."""
    entries=tuple(registered)
    if not entries or not 1<=max_order<=3 or max_candidates<1 or any(len(t.features)!=1 for t in entries) or len({t.features for t in entries})!=len(entries) or len({t.name for t in entries})!=len(entries):
        raise ValueError('Invalid registrations or search budget')
    result=[]
    for k in range(1,min(max_order,len(entries))+1):
        for s in combinations(entries,k):
            if len(result)>=max_candidates: return tuple(result)
            result.append(Theory(' + '.join(t.name for t in s),tuple(i for t in s for i in t.features),'; '.join(t.explanation for t in s),'No incremental held-out gain; '+ '; '.join(t.falsifier for t in s)))
    return tuple(result)

@dataclass(frozen=True)
class Protocol:
    development_start: date
    confirmation_start: date
    monitoring_start: date
    evaluation_as_of: date
    baseline: tuple[int,...]=(0,)
    minimum: int=24
    min_gain: float=.005
    def __post_init__(self):
        if not self.development_start<self.confirmation_start<self.monitoring_start<self.evaluation_as_of or self.minimum<2 or not 0<self.min_gain<1 or not self.baseline or len(set(self.baseline))!=len(self.baseline) or any(type(i) is not int or i<0 for i in self.baseline): raise ValueError('Invalid protocol')

def learn(cases,theories,p):
    """One-shot research replay. Caller must reserve genuinely untouched windows."""
    rows=sorted(cases,key=lambda r:(r.origin,r.entity)); ts=tuple(theories)
    if not rows or not ts or len({t.name for t in ts})!=len(ts) or len({(r.entity,r.origin) for r in rows})!=len(rows): raise ValueError('Missing or duplicate cases/theories')
    n=len(rows[0].features)
    if any(len(r.features)!=n for r in rows) or max(p.baseline)>=n or any(set(t.features)&set(p.baseline) or max(t.features)>=n for t in ts): raise ValueError('Incompatible feature schema')
    train=[r for r in rows if r.origin<p.development_start and r.label_available<p.development_start]
    dev=[r for r in rows if p.development_start<=r.origin<p.confirmation_start and r.label_available<p.confirmation_start]
    conf=[r for r in rows if p.confirmation_start<=r.origin<p.monitoring_start and r.label_available<p.monitoring_start]
    mon=[r for r in rows if p.monitoring_start<=r.origin<=p.evaluation_as_of and r.label_available<=p.evaluation_as_of]
    config=json.dumps({'protocol':asdict(p),'theories':[asdict(t) for t in ts]},sort_keys=True,default=str)
    out={'protocol_sha256':sha256(config.encode()).hexdigest(),'protocol':json.loads(config),'counts':dict(train=len(train),development=len(dev),confirmation=len(conf),monitoring=len(mon)),'predictive_input_allowed':False,'contrarian_review':'REQUIRED','status':'UNRESOLVED','selected':None}
    if len(train)<p.minimum or len({r.outcome for r in train})<2: return out
    baseline=fit_logistic(train,p.baseline); rate=(sum(r.outcome for r in train)+1)/(len(train)+2)
    models={t.name:fit_logistic(train,p.baseline+t.features) for t in ts}
    def scores(group,model):
        if len(group)<p.minimum or len({r.outcome for r in group})<2: return None
        b=mean((baseline(r.features)-r.outcome)**2 for r in group); c=mean((model(r.features)-r.outcome)**2 for r in group); a=mean((rate-r.outcome)**2 for r in group)
        return dict(baseline=b,base_rate=a,theory=c,gain=min(b,a)-c)
    dev_scores={name:scores(dev,m) for name,m in models.items()}; out['development']=dev_scores
    if any(s is None for s in dev_scores.values()): return out
    eligible=[name for name,s in dev_scores.items() if s['gain']>=p.min_gain]
    if not eligible: out['status']='NO_CANDIDATE'; return out
    winner=min(eligible,key=lambda name:(-dev_scores[name]['gain'],name)); out['selected']=winner
    c=scores(conf,models[winner]); out['confirmation']=c
    if c is None: out['status']='AWAITING_CONFIRMATION'; return out
    if c['gain']<p.min_gain: out['status']='REJECTED_ON_CONFIRMATION'; return out
    m=scores(mon,models[winner]); out['monitoring']=m
    if m is None: out['status']='AWAITING_MONITORING'
    elif m['gain']<p.min_gain: out['status']='SUSPENDED_ON_MONITORING'
    else: out['status']='RESEARCH_CANDIDATE'
    return out
