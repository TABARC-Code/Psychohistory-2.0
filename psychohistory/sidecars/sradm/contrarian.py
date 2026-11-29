# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Mandatory claim-level counterargument review; no predictive promotion.

Review authorship and evidence provenance are supplied assertions, not authenticated
identities. Tests are scalar, explicit decision rules, not causal proof.
"""
from dataclasses import dataclass, asdict
from datetime import datetime
from hashlib import sha256
from math import isfinite
import json

RULES = {
 'structural': ('Are apparent weaknesses actually adaptations or redundancy?', 'Compare capacity and recovery under the claimed stress with the strongest adaptive alternative.'),
 'incentives': ('Could non-financial or opposing incentives dominate the proposed behaviour?', 'Compare observed choices under the proposed and rival incentive models.'),
 'behaviour': ('Could heterogeneous groups adapt, substitute or respond in the opposite direction?', 'Test response distributions and adaptation against the proposed collective response.'),
 'accumulation': ('Is apparent accumulation really mitigation, absorption or a change of ownership?', 'Reconcile exposure stocks, genuine mitigation and transferred risk over time.'),
 'triggers': ('Could the trigger be anticipated, delayed, neutralised or too weak?', 'Compare event response with buffered and no-trigger scenarios.'),
 'contagion': ('Could redundancy, buffers or alternative links interrupt propagation?', 'Compare downstream effects with and without credible safeguards or alternative paths.'),
 'contradiction': ('Could reporting delays, measurement breaks or an obsolete baseline explain the discrepancy?', 'Recompute on compatible vintages and compare alternative baseline explanations.'),
 'threshold': ('Could the alleged threshold move, or fail to mark instability?', 'Test outcomes around the threshold across plausible regimes and capacity estimates.'),
}

def _nonempty(*items):
    if any(not isinstance(s,str) or not s.strip() for s in items): raise ValueError('Nonempty text required')
def _aware(t):
    if not isinstance(t,datetime) or t.utcoffset() is None: raise ValueError('Timezone-aware timestamp required')
def _ids(ids):
    if not isinstance(ids,tuple) or not ids or len(set(ids))!=len(ids): raise ValueError('Unique nonempty tuple required')
    _nonempty(*ids)
def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,default=lambda x:x.isoformat() if isinstance(x,datetime) else asdict(x)).encode()).hexdigest()

@dataclass(frozen=True)
class Evidence:
    id: str
    available_at: datetime
    ancestry: tuple[str,...]
    source: str
    def __post_init__(self):
        _nonempty(self.id,self.source); _aware(self.available_at); _ids(self.ancestry)

@dataclass(frozen=True)
class Claim:
    id: str
    author: str
    statement: str
    domain: str
    as_of: datetime
    horizon: str
    evidence: tuple[str,...]
    direction: str
    artifact_digest: str
    def __post_init__(self):
        _nonempty(self.id,self.author,self.statement,self.domain,self.horizon,self.artifact_digest)
        _aware(self.as_of); _ids(self.evidence)
        if self.direction not in ('risk','opportunity','stability','mixed'): raise ValueError('Unknown claim direction')
        if len(self.artifact_digest)!=64 or any(c not in '0123456789abcdef' for c in self.artifact_digest): raise ValueError('Invalid artifact digest')

@dataclass(frozen=True)
class Challenge:
    mechanism: str
    claim_digest: str
    reviewer: str
    rival: str
    metric: str
    unit: str
    threshold: float
    # Higher score supports the rival if True, otherwise lower score supports rival.
    higher_supports_rival: bool
    registered_at: datetime
    def __post_init__(self):
        _nonempty(self.claim_digest,self.reviewer,self.rival,self.metric,self.unit)
        _aware(self.registered_at)
        if self.mechanism not in RULES or not isfinite(self.threshold) or type(self.higher_supports_rival) is not bool: raise ValueError('Invalid test contract')

@dataclass(frozen=True)
class Finding:
    challenge_digest: str
    evidence: tuple[str,...]
    value: float
    uncertainty: float # nonnegative half-width in the metric units; supplied by analyst
    response: str # original analyst's written response to this specific result
    reviewer_response: str # independent reviewer's disposition rationale
    assessed_at: datetime
    def __post_init__(self):
        _nonempty(self.challenge_digest,self.response,self.reviewer_response); _ids(self.evidence); _aware(self.assessed_at)
        if not isfinite(self.value) or not isfinite(self.uncertainty) or self.uncertainty<0: raise ValueError('Invalid result or uncertainty')
        if not all(isfinite(v) for v in (self.value-self.uncertainty,self.value+self.uncertainty)): raise ValueError('Nonfinite bounds')

STABILITY_QUESTIONS = {
 'structural':'What concealed weaknesses or single points of failure could invalidate apparent resilience?',
 'incentives':'Could incentives reward deterioration while headline measures look healthy?',
 'behaviour':'Could vulnerable groups respond differently from the stable aggregate?',
 'accumulation':'Could deferred or transferred exposure conceal increasing system-wide risk?',
 'triggers':'What scheduled or unscheduled event could undermine apparent stability?',
 'contagion':'Could shared dependencies bypass the apparent safeguards?',
 'contradiction':'Which granular records contradict reported stability?',
 'threshold':'Could local capacities already be exceeded despite aggregate headroom?',
}
OPPORTUNITY_QUESTIONS = {
 'structural':'Could infrastructure or compatibility constraints prevent the opportunity scaling?',
 'incentives':'Could incumbent incentives or switching costs outweigh the expected benefit?',
 'behaviour':'Could potential adopters reject, delay or abandon the new behaviour?',
 'accumulation':'Could hidden costs or liabilities accumulate as adoption expands?',
 'triggers':'Could the anticipated adoption catalyst fail to materialise?',
 'contagion':'Could bottlenecks or isolated networks prevent diffusion across domains?',
 'contradiction':'Could apparent growth reflect measurement change, hype or a shrinking denominator?',
 'threshold':'Could the viability or adoption threshold be higher than estimated?',
}

def questions(claim):
    reverse={'risk':'Investigate resilience and mitigation.','opportunity':'Investigate barriers, substitution and failure to adopt.','stability':'Investigate concealed deterioration and missed triggers.','mixed':'Investigate rival explanations in both directions.'}[claim.direction]
    return [{'mechanism':k,'question':(STABILITY_QUESTIONS[k] if claim.direction=='stability' else OPPORTUNITY_QUESTIONS[k] if claim.direction=='opportunity' else q),'suggested_test':t,'direction_check':reverse,'claim_digest':digest(claim)} for k,(q,t) in RULES.items()]

def review(claim, challenges, findings, evidence, as_of):
    """Fail closed. Same-root evidence can be useful but cannot independently clear a challenge.
    Later evidence is permitted for later review of a claim, never for rewriting its origin.
    A prospective test requires registration strictly before result evidence availability.
    """
    _aware(as_of)
    if as_of<claim.as_of: raise ValueError('Review precedes claim')
    ch=list(challenges); fs=list(findings); ev=list(evidence)
    def unique(items,key):
        out={}
        for item in items:
            k=key(item)
            if k in out: raise ValueError('Duplicate review record')
            out[k]=item
        return out
    by_id=unique(ev,lambda r:r.id); by_rule=unique(ch,lambda r:r.mechanism); by_test=unique(fs,lambda r:r.challenge_digest)
    cd=digest(claim)
    if any(c.claim_digest!=cd or c.reviewer.strip().casefold()==claim.author.strip().casefold() or not claim.as_of<=c.registered_at<=as_of for c in ch): raise ValueError('Invalid claim binding, reviewer separation or registration date')
    if set(by_test)-{digest(c) for c in ch}: raise ValueError('Orphan or stale findings')
    def fetch(ids,cutoff):
        if any(i not in by_id or by_id[i].available_at>cutoff for i in ids): raise ValueError('Missing or future evidence')
        return [by_id[i] for i in ids]
    original=fetch(claim.evidence,claim.as_of)
    roots={a for e in original for a in e.ancestry}; sources={e.source.strip().casefold() for e in original}
    rows=[]; review_roots=set()
    for q in questions(claim):
        k=q['mechanism']; c=by_rule.get(k); f=by_test.get(digest(c)) if c else None
        row={**q,'status':'UNRESOLVED','reason':'challenge or tested response absent'}
        if c: row.update(challenge=asdict(c))
        if f:
            if not c.registered_at<=f.assessed_at<=as_of: raise ValueError('Invalid assessment date')
            records=fetch(f.evidence,f.assessed_at)
            independent=[e for e in records if not roots.intersection(e.ancestry) and e.source.strip().casefold() not in sources and e.id not in claim.evidence]
            review_roots.update(a for e in independent for a in e.ancestry)
            prospective=all(e.available_at>c.registered_at for e in records)
            lo,hi=f.value-f.uncertainty,f.value+f.uncertainty
            rival=lo>c.threshold if c.higher_supports_rival else hi<c.threshold
            survives=hi<c.threshold if c.higher_supports_rival else lo>c.threshold
            row.update(finding=asdict(f),bounds=[lo,hi],independent_evidence_ids=[e.id for e in independent],prospective=prospective,observed_test_direction='RIVAL_SUPPORTED' if rival else 'PRIMARY_SURVIVES_TEST' if survives else 'INDETERMINATE')
            if rival:
                row.update(status='CHALLENGED',reason='Specified counter-test favours rival; revise or withdraw claim')
            elif len(independent)!=len(records): row['reason']='Result evidence is not wholly independent of original claim; separate independent test required'
            elif not prospective: row['reason']='Retrospective test; independent prospective test still required'
            elif survives: row.update(status='SURVIVED_TEST',reason='Primary claim survived this specified independent counter-test')
            else: row['reason']='Uncertainty overlaps decision threshold'
        rows.append(row)
    status='REVISION_REQUIRED' if any(r['status']=='CHALLENGED' for r in rows) else 'REVIEW_COMPLETE' if all(r['status']=='SURVIVED_TEST' for r in rows) else 'UNRESOLVED'
    return json.loads(json.dumps({'claim_digest':cd,'claim':asdict(claim),'review_as_of':as_of,'status':status,'reviews':rows,'distinct_independent_ancestry_roots':sorted(review_roots),'evidence_registry_digest':digest(sorted(ev,key=lambda e:e.id)),'evidence_registry':[asdict(e) for e in sorted(ev,key=lambda e:e.id)],'predictive_input_allowed':False,'limitations':'Authorship, source ancestry, measurement validity and uncertainty supplied, not authenticated. Tests are conditional; review completion is not causal proof or predictive admission.'},default=lambda x:x.isoformat(),allow_nan=False))

def attach_review(artifact,claim,challenges,findings,evidence,as_of):
    if digest(artifact)!=claim.artifact_digest: raise ValueError('Artifact changed; register a new claim and review')
    if artifact.get('predictive_input_allowed') is not False or artifact.get('admission')!='CANDIDATE': raise ValueError('Only non-predictive candidate artifacts accepted')
    if artifact.get('domain')!=claim.domain or artifact.get('as_of')!=claim.as_of.isoformat(): raise ValueError('Artifact domain/date mismatch')
    if artifact.get('contrarian_review') is not None: raise ValueError('Already reviewed artifact')
    evidence=list(evidence)
    represented={a for e in evidence if e.id in claim.evidence for a in (e.id,*e.ancestry)}
    required={edge['parent'] for edge in artifact.get('ancestry_edges',[])}
    if not required.issubset(represented): raise ValueError('Claim evidence does not cover artifact ancestry')
    result=review(claim,challenges,findings,evidence,as_of)
    return {**artifact,'contrarian_review':result,'contrarian_review_status':result['status'],'recurrence_review_status':'REQUIRED','combined_review_status':'REVISION_REQUIRED' if result['status']=='REVISION_REQUIRED' else 'UNRESOLVED','predictive_input_allowed':False}
