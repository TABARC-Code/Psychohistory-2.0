"""Cross-domain screening. Diagnostics only; no trade signals or predictive admission."""
from itertools import pairwise
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from statistics import median
from . import recurrence as _recurrence
from .recurrence import Observation, evaluate
from .contrarian import digest, _aware

Protocol = _recurrence.Protocol

@dataclass(frozen=True)
class Metric:
    unit: str
    low: float = 0
    high: float = float('inf')

METRICS = {
    'short_interest':Metric('shares'), 'free_float':Metric('shares'),
    'average_daily_volume':Metric('shares/day'), 'borrow_fee':Metric('annual_fraction'),
    'short_sale_volume':Metric('shares'), 'financial_stress':Metric('fraction',0,1),
    'attention_share':Metric('fraction',0,1), 'repeat_users':Metric('people'),
    'eligible_users':Metric('people'), 'real_spend':Metric('constant_currency'),
    'opening_outlets':Metric('outlets'), 'closed_outlets':Metric('outlets'),
    'new_outlets':Metric('outlets'), 'unit_margin':Metric('fraction',-1,1),
    'returning_audience':Metric('people'), 'total_audience':Metric('people'),
    'real_revenue':Metric('constant_currency'), 'unique_creators':Metric('accounts'),
    'original_posts':Metric('posts'), 'total_posts':Metric('posts'),
    'active_communities':Metric('communities'), 'conversion_share':Metric('fraction',0,1),
}

@dataclass(frozen=True)
class Rule:
    name:str
    numerator:str
    denominator:str|None
    direction:int
    question:str

PROFILES = {
 'short_selling':(
    Rule('short_float','short_interest','free_float',1,'Is short exposure hedged, or is the free float estimate stale?'),
    Rule('days_to_cover','short_interest','average_daily_volume',1,'Could volume expand, or is the historical average unrepresentative?'),
    Rule('borrow_pressure','borrow_fee',None,1,'Is the fee specific to one lender or temporary supply friction?'),
    Rule('financial_stress','financial_stress',None,1,'Are cash flow, hedges or refinancing capacity omitted?'),
 ),
 'habits':(
    Rule('repeat_participation','repeat_users','eligible_users',1,'Is repeat use habitual or induced by promotion, seasonality or cohort selection?'),
    Rule('real_spending','real_spend',None,1,'Does spending reflect volume rather than price or substitution?'),
 ),
 'commercial_franchise':(
    Rule('closure_pressure','closed_outlets','opening_outlets',1,'Are closures caused by planned relocation or reclassification?'),
    Rule('expansion','new_outlets','opening_outlets',1,'Are openings sustainable or cannibalising existing outlets?'),
    Rule('margin_pressure','unit_margin',None,-1,'Does the margin cover comparable outlet cohorts and costs?'),
 ),
 'entertainment_franchise':(
    Rule('audience_retention','returning_audience','total_audience',-1,'Is a falling returning-audience share caused by healthy new audience growth?'),
    Rule('real_revenue','real_revenue',None,-1,'Are release cadence, distribution and pricing comparable?'),
 ),
 'memes':(
    Rule('attention','attention_share',None,1,'Could platform sampling, advertising or bots explain the spike?'),
    Rule('creator_breadth','unique_creators',None,1,'Are apparent creators duplicate or coordinated accounts?'),
    Rule('originality','original_posts','total_posts',1,'Do original-post classifications capture remixes and duplicates?'),
    Rule('community_breadth','active_communities',None,1,'Are communities genuinely distinct rather than mirrored?'),
    Rule('conversion','conversion_share',None,1,'Does attention cause behaviour, or does a common event cause both?'),
 ),
}

@dataclass(frozen=True)
class Record:
    domain:str; entity:str; metric:str; period:int; cadence:str; regime:str
    value:float; unit:str; effective_at:datetime; available_at:datetime
    source:str; ancestry:tuple[str,...]
    def __post_init__(self):
        _aware(self.effective_at); _aware(self.available_at)
        if self.domain not in PROFILES or self.metric not in METRICS:raise ValueError('Unknown domain or metric')
        m=METRICS[self.metric]
        if type(self.period) is not int or not isfinite(self.value) or not m.low<=self.value<=m.high or self.unit!=m.unit:raise ValueError('Invalid measurement')
        if self.effective_at>self.available_at or self.cadence not in ('day','week','month','quarter','year','report_slot'):raise ValueError('Invalid chronology or cadence')
        if not all(isinstance(s,str) and s.strip() for s in (self.entity,self.regime,self.source)) or not self.ancestry or not all(isinstance(s,str) and s.strip() for s in self.ancestry):raise ValueError('Missing provenance')

BOUNDED={'repeat_participation','audience_retention','originality'}

def screen(records, *, as_of, current_period, reference_periods, protocol=None, evidence_mode):
    """Explicit period slots must be supplied by caller on a consistent calendar.
    No future data, revisions, unit or regime mixing; no silent fallback to older periods.
    Rank scores are descriptive only. Recurrence uses existing fixed-period evaluator.
    """
    _aware(as_of)
    if evidence_mode not in ('synthetic','retrospective','dated'):raise ValueError('Explicit evidence mode required')
    if type(current_period) is not int or type(reference_periods) is not int or reference_periods<4:raise ValueError('Invalid reference window')
    records=list(records)
    if not records:raise ValueError('No records')
    if len({(r.domain,r.entity,r.cadence) for r in records})!=1:raise ValueError('Mixed entity, domain or cadence')
    if any(r.available_at>as_of or r.period>current_period for r in records):raise ValueError('Future evidence')
    lookup={}
    for r in records:
        key=(r.metric,r.period)
        if key in lookup:raise ValueError('Duplicate or revised metric slot')
        lookup[key]=r
    domain,entity,cadence=records[0].domain,records[0].entity,records[0].cadence
    results={}
    for rule in PROFILES[domain]:
        def value(p, rule=rule):
            a=lookup.get((rule.numerator,p)); b=lookup.get((rule.denominator,p)) if rule.denominator else None
            if a is None or (rule.denominator and (b is None or b.value<=0 or a.regime!=b.regime or a.effective_at!=b.effective_at)):return None
            val=a.value/b.value if b else a.value
            if rule.name in BOUNDED and val>1:return None
            rs=(a,b) if b else (a,)
            return val,a.regime,max(r.available_at for r in rs),tuple(sorted({x for r in rs for x in r.ancestry})),tuple(sorted({r.source for r in rs}))
        cur=value(current_period)
        row={'counterargument':rule.question,'direction':rule.direction,'status':'UNRESOLVED','recurrence_review':'REQUIRED'}
        if cur is None:
            results[rule.name]={**row,'reason':'Current measurement absent, incompatible or invalid'};continue
        vals=[value(p) for p in range(current_period-reference_periods,current_period)]
        if any(v is None or v[1]!=cur[1] for v in vals):
            results[rule.name]={**row,'reason':'Incomplete or incompatible reference window','current':cur[0]};continue
        ref=[v[0] for v in vals]; rank=sum(rule.direction*(cur[0]-v)>0 for v in ref)/len(ref)
        reverse_rank=sum(rule.direction*(cur[0]-v)<0 for v in ref)/len(ref)
        row.update(status='INVESTIGATION_CANDIDATE' if max(rank,reverse_rank)>=.95 else 'NO_SCREENING_THRESHOLD',tail='EXPECTED_DIRECTION' if rank>=.95 else 'REVERSE_DIRECTION' if reverse_rank>=.95 else 'NEITHER',reverse_empirical_rank=reverse_rank,current=cur[0],reference_median=median(ref),signed_empirical_rank=rank,ancestry=sorted({x for v in vals+[cur] for x in v[3]}),sources=sorted({x for v in vals+[cur] for x in v[4]}))
        if protocol:
            obs=[Observation(p,v[0],v[2],rule.name,v[1],'|'.join(v[4]),digest(v[3])) for p,v in zip(range(current_period-reference_periods,current_period+1),vals+[cur])]
            if evidence_mode=='dated' and any(a.available_at>=b.available_at for a,b in pairwise(obs)):
                row['recurrence']={'status':'UNRESOLVED_RELEASE_ORDER'}
            else:row['recurrence']=evaluate(obs,protocol,as_of,evidence_mode=evidence_mode)
        results[rule.name]=row
    return {'domain':domain,'entity':entity,'cadence':cadence,'as_of':as_of.isoformat(),'current_period':current_period,'evidence_mode':evidence_mode,'data_digest':digest(sorted(records,key=lambda r:(r.metric,r.period))),'diagnostics':results,'combined_review_status':'UNRESOLVED','contrarian_review_status':'REQUIRED','recurrence_review_status':'REQUIRED','predictive_input_allowed':False,'limitations':'Descriptive rank only; no calibrated false-alert rate. Supplied calendar, regimes, provenance and proxy validity require verification.'}
