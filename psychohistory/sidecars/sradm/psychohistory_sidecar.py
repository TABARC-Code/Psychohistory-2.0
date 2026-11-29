# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Candidate sidecar envelope; deliberately no predictive output or promotion path."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

@dataclass(frozen=True)
class Diagnostic:
    feature_id: str
    value: float
    unit: str
    effective_at: datetime
    available_at: datetime
    ancestry: tuple[str,...]
    horizon: str
    source: str
    uncertainty: str='UNMEASURED'
    def __post_init__(self):
        if not all((self.feature_id,self.unit,self.source,self.horizon,self.ancestry)) or not all(isinstance(a,str) and a.strip() for a in self.ancestry): raise ValueError('Missing measurement metadata')
        if not isfinite(self.value): raise ValueError('Finite value required')
        if any(d.utcoffset() is None for d in (self.effective_at,self.available_at)): raise ValueError('Time zone required')
        if self.effective_at>self.available_at: raise ValueError('Future realised observation')


def sidecar(diagnostics, as_of, domain, *, synthetic=False):
    if as_of.utcoffset() is None or not domain: raise ValueError('Timezone and domain required')
    rows=list(diagnostics)
    if len({r.feature_id for r in rows})!=len(rows): raise ValueError('Duplicate feature IDs')
    if any(r.available_at>as_of for r in rows): raise ValueError('Future evidence rejected')
    return {'sidecar_id':'SRADM','domain':domain,'as_of':as_of.isoformat(),'admission':'CANDIDATE','synthetic':synthetic,
            'observation_contracts':[], 'feature_contracts':[], 'null_models':[], 'benchmark_models':[],
            'ancestry_edges':[{'feature_id':r.feature_id,'parent':a} for r in rows for a in sorted(set(r.ancestry))],
            'output':{'signal':{'values':{r.feature_id:{'value':r.value,'unit':r.unit,'source':r.source,'effective_at':r.effective_at.isoformat(),'available_at':r.available_at.isoformat()} for r in rows},'uncertainty':{r.feature_id:r.uncertainty for r in rows},'status':'SYNTHETIC' if synthetic else ('UNRESOLVED' if not rows else 'CANDIDATE_DIAGNOSTIC')},'vector':{'feature_ids':[r.feature_id for r in rows],'ancestry':{r.feature_id:list(dict.fromkeys(r.ancestry)) for r in rows},'horizons':{r.feature_id:r.horizon for r in rows}}},
            'predictive_input_allowed':False,'contrarian_review_status':'REQUIRED','recurrence_review_status':'REQUIRED','combined_review_status':'UNRESOLVED','validation':{'brier':'UNMEASURED','calibration':'UNMEASURED','false_alert_rate':'UNMEASURED','lead_time_advantage':'UNMEASURED'}}


def admission_review(report, *, synthetic, authenticated_vintages=False, registered_outcome=False, independent_holdout=False, valid_null=False, multiplicity_corrected=False):
    """Research checklist only. Cannot grant admission, even if caller asserts criteria."""
    reasons=[]
    for ok,reason in [(not synthetic,'synthetic evidence'),(authenticated_vintages,'vintages unverified'),(registered_outcome,'outcome unregistered'),(independent_holdout,'independent holdout absent'),(valid_null,'null unresolved'),(multiplicity_corrected,'multiplicity unresolved')]:
        if not ok: reasons.append(reason)
    if report.get('status')!='EVALUATED' or not (report.get('gain',0)>0 and report.get('gain_over_base_rate',0)>0): reasons.append('positive incremental gain over both baselines not established')
    bounds=report.get('block_sensitivity') or {}
    if not bounds.get('lower',0)>0: reasons.append('positive gain not robust in descriptive block sensitivity')
    reasons.append('independent Psychohistory admission review required; prototype cannot authorise prediction')
    return {'status':'TEST_UNRESOLVED','predictive_input_allowed':False,'reasons':reasons}
