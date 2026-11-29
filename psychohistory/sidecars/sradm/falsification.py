# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Frozen-split, paired falsification of candidate feature groups. No causal claims."""
from dataclasses import dataclass
from datetime import date
from math import isfinite
from statistics import mean
from random import Random
from .backtest import fit_logistic

@dataclass(frozen=True)
class Protocol:
    cutoff: date
    evaluation_as_of: date
    conventional: tuple[int,...]
    candidate: tuple[int,...]
    held_entities: tuple[str,...]=()
    minimum: int=20
    block_size: int=3
    draws: int=2000
    seed: int=912
    def __post_init__(self):
        both=self.conventional+self.candidate
        if not self.conventional or not self.candidate or len(set(both))!=len(both) or any(type(i)!=int or i<0 for i in both): raise ValueError('Disjoint nonnegative feature groups required')
        if self.cutoff>=self.evaluation_as_of or self.minimum<2 or self.block_size<1 or self.draws<100: raise ValueError('Invalid protocol')


def paired_blocks(rows, block_size=3, draws=2000, seed=912):
    """Moving blocks of whole forecast dates, preserving within-date dependence.
    Descriptive sensitivity interval, not proof of frequentist coverage."""
    grouped={}
    for r in rows:
        grouped.setdefault(r['origin'],[]).append(r['loss_gain'])
    dates=sorted(grouped); n=len(dates)
    if n<2*block_size: return None
    rng=Random(seed); sims=[]
    for _ in range(draws):
        sampled=[]
        while len(sampled)<n:
            start=rng.randrange(n-block_size+1)
            sampled.extend(dates[start:start+block_size])
        sims.append(mean(x for d in sampled[:n] for x in grouped[d]))
    sims.sort()
    return {'lower':sims[int(.025*draws)],'upper':sims[min(draws-1,int(.975*draws))],'dates':n,'block_size':block_size,'draws':draws,'interpretation':'descriptive moving-block sensitivity; stationarity and dependence assumptions unverified'}


def frozen_evaluate(cases, protocol):
    p=protocol; rows=sorted(cases,key=lambda r:(r.origin,r.entity))
    if len({(r.entity,r.origin) for r in rows})!=len(rows): raise ValueError('Duplicate cases')
    if not rows or len({len(r.features) for r in rows})!=1 or max(p.conventional+p.candidate)>=len(rows[0].features): raise ValueError('Feature schema mismatch')
    train=[r for r in rows if r.origin<p.cutoff and r.label_available<p.cutoff and r.entity not in p.held_entities]
    test=[r for r in rows if p.cutoff<=r.origin<=p.evaluation_as_of and r.label_available<=p.evaluation_as_of and (not p.held_entities or r.entity in p.held_entities)]
    if len(train)<p.minimum or len({r.outcome for r in train})!=2 or not test: return {'status':'UNRESOLVED','reason':'insufficient eligible training or test data','n_train':len(train),'n_test':len(test)}
    groups={'baseline':p.conventional,'candidate_only':p.candidate,'augmented':p.conventional+p.candidate}
    if len(p.candidate)>1:
        for i in p.candidate: groups[f'without_{i}']=p.conventional+tuple(j for j in p.candidate if i!=j)
    models={k:fit_logistic(train,v) for k,v in groups.items()}
    base_rate=(sum(r.outcome for r in train)+1)/(len(train)+2)
    predictions=[]
    for r in test:
        probs={k:f(r.features) for k,f in models.items()}; probs['base_rate']=base_rate
        losses={k:(v-r.outcome)**2 for k,v in probs.items()}
        predictions.append({'entity':r.entity,'origin':str(r.origin),'outcome':r.outcome,'probabilities':probs,'losses':losses,'loss_gain':losses['baseline']-losses['augmented']})
    scores={k:mean(r['losses'][k] for r in predictions) for k in predictions[0]['losses']}
    return {'status':'EVALUATED','n_train':len(train),'n_test':len(test),'latest_training_label':str(max(r.label_available for r in train)),'held_entities':list(p.held_entities),'scores':scores,'gain':scores['baseline']-scores['augmented'],'gain_over_base_rate':scores['base_rate']-scores['augmented'],'ablation_gain':{k:v-scores['augmented'] for k,v in scores.items() if k.startswith('without_')},'block_sensitivity':paired_blocks(predictions,p.block_size,p.draws,p.seed),'predictions':predictions}
