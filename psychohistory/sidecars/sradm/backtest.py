# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Walk-forward comparison on provenance-labelled feature and outcome records."""
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite
from statistics import mean, pstdev
from .sradm import forecast_metrics

@dataclass(frozen=True)
class Case:
    entity: str
    origin: date
    horizon_end: date
    feature_available: date
    label_available: date
    features: tuple
    outcome: int
    source: str
    def __post_init__(self):
        if not self.entity or not self.source or not self.features: raise ValueError('Missing case metadata')
        if not self.feature_available <= self.origin < self.horizon_end <= self.label_available:
            raise ValueError('Invalid point-in-time ordering')
        if type(self.outcome) is not int or self.outcome not in (0,1): raise ValueError('Binary outcome required')
        if not all(isfinite(x) for x in self.features): raise ValueError('Missing or non-finite features')


def sigmoid(x):
    return 1/(1+exp(-max(-700,min(700,x))))


def fit_logistic(train, indices):
    # Fixed settings; fold-local normalisation and regularisation. Not tuned on test.
    columns=[[r.features[j] for r in train] for j in indices]
    centres=[mean(c) for c in columns]; scales=[pstdev(c) or 1 for c in columns]
    def vector(xs): return [1]+[(xs[j]-m)/s for j,m,s in zip(indices,centres,scales)]
    vectors=[vector(r.features) for r in train]; weights=[0.]*(len(indices)+1)
    for _ in range(300):
        grad=[0.]*len(weights)
        for v,r in zip(vectors,train):
            error=sigmoid(sum(a*b for a,b in zip(v,weights)))-r.outcome
            for k,x in enumerate(v): grad[k]+=error*x
        weights=[w-.1*(g/len(train)+(.1*w if k else 0)) for k,(w,g) in enumerate(zip(weights,grad))]
    return lambda features: sigmoid(sum(a*b for a,b in zip(vector(features),weights)))


def evaluate(cases, test_start, evaluation_as_of, minimum=12, threshold=.5, embargo_days=0):
    from datetime import timedelta
    rows=sorted(cases,key=lambda r:(r.origin,r.entity))
    if not rows or minimum<2 or embargo_days<0 or not 0<=threshold<=1 or test_start>evaluation_as_of: raise ValueError('Invalid evaluation settings')
    if len({(r.entity,r.origin) for r in rows})!=len(rows): raise ValueError('Duplicate forecast case')
    n=len(rows[0].features)
    if any(len(r.features)!=n for r in rows): raise ValueError('Feature schema mismatch')
    if n<2: raise ValueError('Conventional feature plus structural features required')
    predictions=[]; skipped=[]; fitted={}
    for r in rows:
        if r.origin<test_start or r.origin>evaluation_as_of: continue
        if r.label_available>evaluation_as_of:
            skipped.append(dict(entity=r.entity,origin=str(r.origin),reason='unmatured outcome')); continue
        cutoff=r.origin-timedelta(days=embargo_days)
        train=[q for q in rows if q.origin<r.origin and q.horizon_end<=cutoff and q.label_available<=cutoff]
        if len(train)<minimum or len({q.outcome for q in train})<2:
            skipped.append(dict(entity=r.entity,origin=str(r.origin),reason='insufficient training or classes')); continue
        if cutoff not in fitted:
            fitted[cutoff]={name:fit_logistic(train,indices) for name,indices in [('conventional',[0]),('hybrid',range(n)),('structural_only',range(1,n))]}
        p={'base_rate':(sum(q.outcome for q in train)+1)/(len(train)+2),**{name:model(r.features) for name,model in fitted[cutoff].items()}}
        predictions.append(dict(entity=r.entity,origin=str(r.origin),horizon_end=str(r.horizon_end),outcome=r.outcome,training_count=len(train),latest_training_label=str(max(q.label_available for q in train)),probabilities=p))
    metrics={}
    if predictions:
        for name in predictions[0]['probabilities']:
            pairs=[(p['probabilities'][name],p['outcome']) for p in predictions]
            metrics[name]=forecast_metrics(pairs,threshold)
    return dict(predictions=predictions,skipped=skipped,metrics=metrics,threshold=threshold,minimum=minimum,embargo_days=embargo_days,warning='Feature availability is asserted by input provenance. No automatic proof of historical authenticity or causal identification.')
