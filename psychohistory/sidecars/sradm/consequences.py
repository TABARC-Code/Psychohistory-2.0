# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Finite-horizon signed impulse propagation, conditional on a supplied scenario.

Not causal discovery from observations, calibrated forecasting or a probability model.
Each edge is a transmission coefficient in a common normalised impact scale.
"""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

@dataclass(frozen=True)
class Link:
    id: str
    source: str
    target: str
    low: float
    high: float
    lag: int
    available_at: datetime
    ancestry: tuple[str, ...]
    mechanism: str
    falsifier: str
    status: str = 'hypothesis'

    def __post_init__(self):
        if not all((self.id,self.source,self.target,self.mechanism,self.falsifier,self.ancestry)) or any(not isinstance(a,str) or not a.strip() for a in self.ancestry):
            raise ValueError('Missing link contract')
        if not isinstance(self.lag,int) or isinstance(self.lag,bool) or self.lag<1 or not -1<=self.low<=self.high<=1:
            raise ValueError('Invalid lag or coefficient interval')
        if self.available_at.utcoffset() is None or self.status not in ('hypothesis','documented','estimated'):
            raise ValueError('Invalid link provenance')


def product(a,b):
    ends=[x*y for x in (a[0],a[2]) for y in (b[0],b[2])]
    return min(ends),a[1]*b[1],max(ends)


def propagate(nodes, links, origin, amplitude, as_of, *, horizon=8, include_hypotheses=False, omit=()):
    """One impulse at step zero. Delayed feedback can revisit nodes.

    Dynamic programming sums walks, not independent evidence. Intervals are
    conservative conditional envelopes; correlated parameter choices can widen them.
    Values are normalised signed impacts, not actual units, probabilities or losses.
    """
    nodes=dict(nodes); links=list(links); omit=set(omit)
    if not nodes or any(not n or not d for n,d in nodes.items()) or origin not in nodes or not isfinite(amplitude) or not -1<=amplitude<=1:
        raise ValueError('Invalid scenario')
    if as_of.utcoffset() is None or not isinstance(horizon,int) or isinstance(horizon,bool) or not 1<=horizon<=120:raise ValueError('Invalid cutoff or horizon')
    if len(nodes)>500 or len(links)>5000:raise ValueError('Scenario too large')
    if len({e.id for e in links})!=len(links) or len({(e.source,e.target,e.lag) for e in links})!=len(links):raise ValueError('Duplicate link or transmission channel')
    if any(e.source not in nodes or e.target not in nodes for e in links) or omit-{e.id for e in links}:raise ValueError('Unknown node or omitted link')
    active=[]; excluded={}
    for e in links:
        reason=('future_evidence' if e.available_at>as_of else 'omitted' if e.id in omit else 'hypothesis' if e.status=='hypothesis' and not include_hypotheses else None)
        if reason:excluded[e.id]=reason
        else:active.append(e)
    zero=(0.,0.,0.); history=[{n:zero for n in nodes} for _ in range(horizon+1)]
    history[0][origin]=(amplitude,)*3
    # A separate reachability trace preserves ancestry even under cancelling effects.
    trace=[{n:set() for n in nodes} for _ in history]; reachable=[{n:False for n in nodes} for _ in history]; reachable[0][origin]=True
    for t in range(1,horizon+1):
        for e in active:
            if t<e.lag or not reachable[t-e.lag][e.source]:continue
            reachable[t][e.target]=True
            trace[t][e.target].update(trace[t-e.lag][e.source]);trace[t][e.target].add(e.id)
            w=(e.low,(e.low+e.high)/2,e.high)
            term=product(w,history[t-e.lag][e.source]);old=history[t][e.target]
            history[t][e.target]=tuple(a+b for a,b in zip(old,term))
            if not all(map(isfinite,history[t][e.target])):raise ValueError('Unbounded numerical scenario')
    by_id={e.id:e for e in active}; results={}
    for n in nodes:
        reached=[t for t in range(horizon+1) if reachable[t][n]]
        if not reached:continue
        total=tuple(sum(history[t][n][j] for t in reached) for j in range(3))
        ids=sorted(set().union(*(trace[t][n] for t in reached)))
        results[n]={'domain':nodes[n],'first_reachable_step':reached[0],'peak_absolute_midpoint':max(abs(history[t][n][1]) for t in reached),'cumulative_impact':dict(zip(('lower','midpoint','upper'),total)), 'links':ids,'ancestry':sorted({a for i in ids for a in by_id[i].ancestry}),'cross_domain':nodes[n]!=nodes[origin]}
    return {'status':'CONDITIONAL_SCENARIO','predictive_input_allowed':False,'as_of':as_of.isoformat(),'origin':origin,'amplitude':amplitude,'horizon':horizon,'results':results,'excluded':excluded,'active_links':[{'id':e.id,'source':e.source,'target':e.target,'lag':e.lag,'low':e.low,'high':e.high,'status':e.status,'available_at':e.available_at.isoformat(),'ancestry':list(e.ancestry),'mechanism':e.mechanism,'falsifier':e.falsifier} for e in active], 'history':[{n:dict(zip(('lower','midpoint','upper'),s)) for n,s in frame.items()} for frame in history], 'warning':'Conditional additive impulse response on supplied graph. No causal identification, evidence independence, probability, or empirical calibration. Unreachable nodes are unresolved, not safe. Feedback counts repeated transmissions; cumulative values may exceed one.'}


def ablate(nodes,links,origin,amplitude,as_of,**kwargs):
    links=list(links); base=propagate(nodes,links,origin,amplitude,as_of,**kwargs); result={}
    for e in base['active_links']:
        alt=propagate(nodes,links,origin,amplitude,as_of,**kwargs,omit=(e['id'],))
        result[e['id']]={n: v['cumulative_impact']['midpoint']-alt['results'].get(n,{}).get('cumulative_impact',{}).get('midpoint',0.) for n,v in base['results'].items()}
    return {'base':base,'conditional_link_removal_delta':result,'warning':'Scenario sensitivity, not estimated causal contribution; link effects are not additive.'}
