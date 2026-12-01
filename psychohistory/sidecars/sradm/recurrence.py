"""Historical recurrence diagnostic. No causal identification or predictive admission."""
from itertools import pairwise
from dataclasses import dataclass, asdict
from datetime import datetime
from math import sin, cos, pi, isfinite
from statistics import mean
from . import contrarian as _contrarian
from .contrarian import digest, _aware

@dataclass(frozen=True)
class Observation:
    period: int
    value: float
    available_at: datetime
    series: str
    regime: str
    source: str
    ancestry: str
    def __post_init__(self):
        _aware(self.available_at)
        if type(self.period) is not int or not isfinite(self.value) or not all(isinstance(x,str) and x.strip() for x in (self.series,self.regime,self.source,self.ancestry)):
            raise ValueError('Invalid observation metadata')

@dataclass(frozen=True)
class Protocol:
    periods: tuple[int,...]
    train_size: int
    validation_size: int
    minimum_gain: float = .05
    def __post_init__(self):
        if not self.periods or len(set(self.periods))!=len(self.periods) or any(type(p) is not int or p<3 for p in self.periods): raise ValueError('Unique integer candidate periods >= 3 required')
        if any(type(n) is not int or n<1 for n in (self.train_size,self.validation_size)) or not 0<=self.minimum_gain<1: raise ValueError('Invalid protocol')

# Small least-squares normal system, pivoted elimination. No third-party dependencies.
def fit(rows, y):
    n=len(rows[0]); a=[[sum(r[i]*r[j] for r in rows) for j in range(n)]+[sum(r[i]*v for r,v in zip(rows,y))] for i in range(n)]
    for i in range(n):
        k=max(range(i,n),key=lambda j:abs(a[j][i])); a[i],a[k]=a[k],a[i]
        v=a[i][i]
        if abs(v)<1e-10: raise ValueError('Singular model')
        a[i]=[x/v for x in a[i]]
        for j in range(n):
            if j!=i:
                v=a[j][i]; a[j]=[x-v*z for x,z in zip(a[j],a[i])]
    return [r[-1] for r in a]

def features(t,p,scale):
    return [1,t/scale]+([] if p is None else [sin(2*pi*t/p),cos(2*pi*t/p)])

def harmonic(y,p):
    scale=len(y); b=fit([features(t,p,scale) for t in range(scale)],y)
    return lambda t:sum(a*c for a,c in zip(b,features(t,p,scale)))

def ar1(y):
    try: a,b=fit([[1,v] for v in y[:-1]],y[1:])
    except ValueError: a,b=mean(y),0
    return lambda last:a+b*last

def mae(y,p):return mean(abs(a-b) for a,b in zip(y,p))

def evaluate(rows, protocol, as_of, *, evidence_mode):
    """Fixed origin, period chosen on internal validation; identical one-step holdout.
    Observations are release-labelled; retrospective/synthetic modes cannot be promoted.
    'dated' mode uses only earlier available training and lagged observations; caller
    attests release metadata, not authenticated by this function.
    """
    _aware(as_of)
    if evidence_mode not in ('synthetic','retrospective','dated'): raise ValueError('Explicit evidence mode required')
    rows=sorted(rows,key=lambda r:r.period)
    if not rows: raise ValueError('No observations')
    if any(r.available_at>as_of for r in rows): raise ValueError('Future evidence')
    if len({(r.series,r.regime) for r in rows})!=1 or any(b.period!=a.period+1 for a,b in pairwise(rows)): raise ValueError('Incompatible regime or irregular/duplicate periods')
    n=protocol.train_size; v=protocol.validation_size; k=n-v
    base={'evidence_mode':evidence_mode,'as_of':as_of.isoformat(),'protocol':asdict(protocol),'protocol_digest':digest(protocol),'series':rows[0].series,'regime':rows[0].regime,'ancestry':sorted({r.ancestry for r in rows}),'data_digest':digest(rows),'predictive_input_allowed':False}
    if k<4 or n>=len(rows):return {**base,'status':'INSUFFICIENT_HISTORY'}
    if evidence_mode=='dated' and any(a.available_at>=b.available_at for a,b in pairwise(rows)):raise ValueError('Dated replay requires strictly ordered release times')
    y=[r.value for r in rows]; h=len(y)-n
    eligible=[p for p in protocol.periods if k>=3*p and v>=p and h>=2*p]
    if not eligible:return {**base,'status':'INSUFFICIENT_CYCLES','eligible_periods':[]}
    # No holdout outcomes used to select candidate period. Holdout length is protocol metadata.
    models={p:harmonic(y[:k],p) for p in eligible}
    scores={p:mae(y[k:n],[model(t) for t in range(k,n)]) for p,model in models.items()}
    p=min(eligible,key=lambda p:(scores[p],p)); trend=harmonic(y[:n],None); cyc=harmonic(y[:n],p); ar=ar1(y[:n]); constant=mean(y[:n])
    predictions={name:[] for name in ('cycle','trend','persistence','mean','ar1','seasonal_naive')}
    for t in range(n,len(y)):
        for name,val in [('cycle',cyc(t)),('trend',trend(t)),('persistence',y[t-1]),('mean',constant),('ar1',ar(y[t-1])),('seasonal_naive',y[t-p])]:predictions[name].append(val)
    actual=y[n:]; losses={name:mae(actual,pr) for name,pr in predictions.items()}
    rival=min((name for name in losses if name!='cycle'),key=lambda name:losses[name]); rival_loss=losses[rival]
    # Compare on both halves against all baselines. Descriptive, not a statistical test.
    mid=h//2; blocks=[]
    for a,b in ((0,mid),(mid,h)):
        l={name:mae(actual[a:b],pr[a:b]) for name,pr in predictions.items()}; blocks.append(l)
    gain=(rival_loss-losses['cycle'])/rival_loss if rival_loss>0 else None
    coherent=all(l['cycle']<min(val for name,val in l.items() if name!='cycle') for l in blocks)
    status='CYCLE_CANDIDATE' if gain is not None and gain>=protocol.minimum_gain and coherent else 'RECURRENCE_UNRESOLVED'
    return {**base,'status':status,'selected_period':p,'validation_mae':scores,'holdout_size':h,'mae':losses,'strongest_rival':rival,'relative_gain':gain,'both_halves_win':coherent,'block_mae':blocks,'predictions':predictions,'actual':actual,'limitations':'Fixed harmonic recurrence vs descriptive comparators; no valid statistical null, causal proof, independently authenticated vintages or admission.'}

# Historical recurrence is a ninth review gate, not a replacement for eight legacy tests.
Claim = _contrarian.Claim
Evidence = _contrarian.Evidence
Challenge = _contrarian.Challenge
Finding = _contrarian.Finding

def recurrence_question(claim):
    return {'mechanism':'recurrence','claim_digest':digest(claim),'question':'What historical mechanisms recur, and what comparable episodes did not recur? Could an apparent cycle instead be trend, autocorrelation, coincidence, a measurement break or a changed regime?','required':'Compare matched recurrence and non-recurrence episodes; test chronology, alternatives and changed conditions.'}

def attach_recurrence_review(artifact,claim,challenge,finding,evidence,as_of):
    """Binds ninth review to an existing, claim-bound eight-part review. No promotion."""
    _aware(as_of)
    prev=artifact.get('contrarian_review',{})
    if artifact.get('predictive_input_allowed') is not False or prev.get('claim_digest')!=digest(claim) or artifact.get('recurrence_review') is not None:raise ValueError('Missing, mismatched or already extended review')
    if datetime.fromisoformat(prev['review_as_of'])>as_of:raise ValueError('Review chronology reversed')
    evidence=list(evidence)
    # Reuse v0.13 review rules via a dedicated challenge contract bound to the original claim.
    if challenge is None and finding is not None: raise ValueError('Orphan finding')
    row={**recurrence_question(claim),'status':'UNRESOLVED','reason':'Registered independent recurrence counter-test required'}
    if challenge is not None:
        if not isinstance(challenge,RecurrenceChallenge) or challenge.claim_digest!=digest(claim) or challenge.reviewer.strip().casefold()==claim.author.strip().casefold() or not claim.as_of<=challenge.registered_at<=as_of:raise ValueError('Invalid recurrence challenge')
        row['challenge']=asdict(challenge)
        if finding is not None:
            if finding.challenge_digest!=digest(challenge) or not challenge.registered_at<=finding.assessed_at<=as_of:raise ValueError('Invalid recurrence finding')
            ev={e.id:e for e in evidence}
            if len(ev)!=len(evidence):raise ValueError('Duplicate evidence')
            old={e['id']:e for e in prev['evidence_registry']}
            for i in claim.evidence:
                if i not in ev or i not in old or digest(ev[i])!=digest(old[i]):raise ValueError('Original evidence changed')
            if any(i not in ev or ev[i].available_at>finding.assessed_at for i in finding.evidence):raise ValueError('Missing/future evidence')
            roots={a for i in claim.evidence for a in ev[i].ancestry}; sources={ev[i].source.strip().casefold() for i in claim.evidence}
            independent=all(not roots.intersection(ev[i].ancestry) and ev[i].source.strip().casefold() not in sources for i in finding.evidence)
            prospective=all(ev[i].available_at>challenge.registered_at for i in finding.evidence)
            d=(finding.value-challenge.threshold)*(1 if challenge.higher_supports_rival else -1)
            row.update(finding=asdict(finding),independent=independent,prospective=prospective,evidence_registry_digest=digest(sorted(evidence,key=lambda e:e.id)))
            if d-finding.uncertainty>0:row.update(status='CHALLENGED',reason='Counter-test supports rival; revise claim')
            elif independent and prospective and d+finding.uncertainty<0:row.update(status='SURVIVED_TEST',reason='Specified independent recurrence counter-test survived')
    status='REVISION_REQUIRED' if 'REVISION_REQUIRED'==prev.get('status') or row['status']=='CHALLENGED' else 'REVIEW_COMPLETE' if prev.get('status')=='REVIEW_COMPLETE' and row['status']=='SURVIVED_TEST' else 'UNRESOLVED'
    import json
    result={**artifact,'recurrence_review':row,'recurrence_review_status':row['status'],'combined_review_status':status,'predictive_input_allowed':False}
    return json.loads(json.dumps(result,default=lambda x:x.isoformat(),allow_nan=False))

@dataclass(frozen=True)
class RecurrenceChallenge:
    claim_digest:str
    reviewer:str
    rival:str
    metric:str
    unit:str
    threshold:float
    higher_supports_rival:bool
    registered_at:datetime
    def __post_init__(self):
        _aware(self.registered_at)
        if not all(isinstance(s,str) and s.strip() for s in (self.claim_digest,self.reviewer,self.rival,self.metric,self.unit)) or not isfinite(self.threshold) or type(self.higher_supports_rival) is not bool:raise ValueError('Invalid recurrence challenge contract')
