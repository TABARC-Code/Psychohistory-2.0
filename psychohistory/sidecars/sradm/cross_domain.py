# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Dated, matched cross-domain replay; no production prediction or statistical admission."""
from dataclasses import dataclass
from datetime import date,timedelta
from math import isfinite,log
from statistics import mean
import csv,hashlib,json

MODELS=('persistence','drift','expanding_drift','share_only','volume_only','joint_gate')
SHARE_THRESHOLD=2.0
VOLUME_THRESHOLD=.05

@dataclass(frozen=True)
class Observation:
    domain:str
    period:int
    published:date
    share:float
    volume:float
    unit:str
    regime:str
    source:str
    ancestry:str
    def __post_init__(self):
        if not all((self.domain,self.unit,self.regime,self.source,self.ancestry)) or self.published<=date(self.period,12,31):raise ValueError('Invalid metadata')
        if not (isfinite(self.share) and 0<=self.share<=100 and isfinite(self.volume) and self.volume>0):raise ValueError('Invalid measurement')
    @property
    def available(self):
        # Date-only source: allow the whole reported local publication day to elapse.
        return self.published+timedelta(days=2)


def load(path):
    with open(path,newline='',encoding='utf-8') as f:
        rows=[]
        for r in csv.DictReader(f):
            volume=float(r['volume'])
            if r['denominator']:
                den=float(r['denominator'])
                if not isfinite(den) or den<=0 or volume>den:raise ValueError('Invalid denominator')
                if r['share']:raise ValueError('Ambiguous share definition')
                share=100*volume/den
            else:share=float(r['share'])
            rows.append(Observation(r['domain'],int(r['period']),date.fromisoformat(r['published']),share,volume,r['unit'],r['regime'],r['source'],r['ancestry']))
        return rows


def select(rows,domain,as_of):
    found={}
    for r in sorted((r for r in rows if r.domain==domain and r.available<=as_of),key=lambda r:(r.period,r.available)):
        if r.period in found and found[r.period].available==r.available and found[r.period]!=r:raise ValueError('Conflicting first editions')
        found.setdefault(r.period,r)
    return list(found.values())


def comparable(*rows):
    return len({(r.domain,r.unit,r.regime) for r in rows})==1 and all(b.period==a.period+1 and b.available>a.available for a,b in zip(rows,rows[1:]))


def predict(rows,domain,as_of):
    h=select(rows,domain,as_of)
    if len(h)<2 or not comparable(*h[-2:]):return {'status':'UNRESOLVED','predictive_input_allowed':False}
    a,b=h[-2:];d=b.share-a.share;g=log(b.volume)-log(a.volume)
    # Restrict expanding drift to contiguous observations within this regime.
    segment=[b]
    for r in reversed(h[:-1]):
        if not comparable(r,segment[-1]):break
        segment.append(r)
    base=segment[-1];trend=(b.share-base.share)/(b.period-base.period)
    clip=lambda x:min(100,max(0,x))
    drift=clip(b.share+d)
    s=abs(d)>=SHARE_THRESHOLD-1e-12; v=abs(g)>=VOLUME_THRESHOLD-1e-12
    coherent=d*g>0
    gate=s and v and coherent
    values={'persistence':b.share,'drift':drift,'expanding_drift':clip(b.share+trend),'share_only':drift if s else b.share,'volume_only':drift if v and coherent else b.share,'joint_gate':drift if gate else b.share}
    return {'status':'CANDIDATE_RESEARCH','domain':domain,'origin':as_of.isoformat(),'origin_period':b.period,'target_period':b.period+1,'regime':b.regime,'unit':b.unit,'share_change_pp':d,'log_volume_growth':g,'joint_gate_active':gate,'direction':('EXPANSION' if d>0 else 'CONTRACTION') if gate else 'NO_JOINT_SIGNAL','values':values,'ancestry':sorted({r.ancestry for r in segment}),'predictive_input_allowed':False}


def evaluate(rows,domain,cutoff):
    selected=select(rows,domain,cutoff);scored=[];excluded=[]
    for a,b,c in zip(selected,selected[1:],selected[2:]):
        if not comparable(a,b,c):
            excluded.append({'target_period':c.period,'reason':'measurement_break_or_nonconsecutive_release'});continue
        p=predict(rows,domain,b.available)
        if p.get('origin_period')!=b.period:
            excluded.append({'target_period':c.period,'reason':'origin_not_latest_available'});continue
        p['observed']=c.share;p['label_available']=c.available.isoformat();p['target_ancestry']=c.ancestry
        p['absolute_errors']={m:abs(p['values'][m]-c.share) for m in MODELS};scored.append(p)
    mae={m:mean(r['absolute_errors'][m] for r in scored) for m in MODELS} if scored else {}
    gains={m:mae[m]-mae['joint_gate'] for m in MODELS if m!='joint_gate'} if scored else {}
    return {'domain':domain,'n':len(scored),'scored':scored,'excluded':excluded,'mae_pp':mae,'gain_vs_baselines_pp':gains,'joint_signals':sum(p['joint_gate_active'] for p in scored),'predictive_input_allowed':False}


def report(rows,cutoff):
    domains=sorted({r.domain for r in rows if r.available<=cutoff});results=[evaluate(rows,d,cutoff) for d in domains];valid=[r for r in results if r['n']]
    macro={m:mean(r['mae_pp'][m] for r in valid) for m in MODELS} if valid else {}
    return {'status':'EXPLORATORY_RETROSPECTIVE','cutoff':cutoff.isoformat(),'thresholds':{'share_pp':SHARE_THRESHOLD,'log_volume_growth':VOLUME_THRESHOLD},'domains':results,'n_matched':sum(r['n'] for r in results),'equal_domain_mae_pp':macro,'predictive_input_allowed':False,'warning':'No independent holdout. Case selection retrospective; original release estimates can differ in survey vintage. Domains share macro shocks; no significance or calibration claims. Share and volume are dependent. Energy is a previously examined development case.'}


def commitment(rows,domain,cutoff):
    p=predict(rows,domain,cutoff)
    if p.get('status')!='CANDIDATE_RESEARCH':return p
    p['outcome_contract']='Next annual release share, same measurement regime and unit, using its initial estimate; score all six models on absolute percentage-point error. If a definition changes, mark unresolved.'
    p['status']='FROZEN_RESEARCH_FORECAST';p['independent_timestamp']=False
    return {'forecast':p,'sha256':hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()}


def settle_commitment(record,rows,as_of):
    """Score a locally frozen forecast against a matured, comparable first edition."""
    p=record['forecast']; digest=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    if digest!=record['sha256']:raise ValueError('Forecast integrity mismatch')
    if p.get('status')!='FROZEN_RESEARCH_FORECAST' or set(p['values'])!=set(MODELS) or p['target_period']!=p['origin_period']+1:raise ValueError('Invalid forecast contract')
    origin=date.fromisoformat(p['origin'])
    if as_of<origin:raise ValueError('Settlement cutoff predates origin')
    h=select(rows,p['domain'],as_of); target=next((r for r in h if r.period==p['target_period']),None)
    if target is None:return {'status':'IMMATURE','predictive_input_allowed':False}
    if target.available<=origin or target.regime!=p['regime'] or target.unit!=p['unit']:
        return {'status':'UNRESOLVED','reason':'target predates origin or incompatible measurement','predictive_input_allowed':False}
    return {'status':'SCORED_RESEARCH_FORECAST','observed':target.share,'target_ancestry':target.ancestry,'target_available':target.available.isoformat(),'absolute_errors_pp':{m:abs(p['values'][m]-target.share) for m in MODELS},'predictive_input_allowed':False}
