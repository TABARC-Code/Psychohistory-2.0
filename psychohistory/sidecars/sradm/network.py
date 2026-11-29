# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Conditional, provenance-gated stress networks. No causal identification or probabilities."""
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path
import argparse, json

@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    low: float
    high: float
    available_from: date | None
    evidence: str
    status: str = 'hypothesis'
    def __post_init__(self):
        if not self.source or not self.target or not self.evidence or self.status not in ('hypothesis','documented','estimated'):
            raise ValueError('Incomplete link metadata')
        if not all(isfinite(x) for x in (self.low,self.high)) or not -1<=self.low<=self.high<=1:
            raise ValueError('Invalid signed sensitivity interval')


def clip(x): return max(0.,min(1.,x))


def simulate(nodes, edges, shock, as_of, *, steps=8, include_hypotheses=False, interventions=None):
    """Synchronous recurrence, persistent forcing, bounded stress; interval envelope.

    Interval arithmetic over-approximates attainable states (shared paths ignored).
    Intervention is a fixed node stress each step, not an inferred do-effect.
    """
    nodes=list(nodes); edges=list(edges); interventions=interventions or {}
    if not nodes or len(nodes)!=len(set(nodes)) or any(not n for n in nodes) or not isinstance(steps,int) or not 1<=steps<=1000:
        raise ValueError('Invalid network or horizon')
    for values in (shock,interventions):
        if any(k not in nodes or not isfinite(v) or not 0<=v<=1 for k,v in values.items()): raise ValueError('Invalid forcing or intervention')
    if any(e.source not in nodes or e.target not in nodes for e in edges): raise ValueError('Unknown node')
    if len({(e.source,e.target) for e in edges})!=len(edges): raise ValueError('Duplicate directed link')
    active=[]; excluded=[]
    for e in edges:
        reason='unknown_availability' if e.available_from is None else ('future_evidence' if e.available_from>as_of else ('hypothesis' if e.status=='hypothesis' and not include_hypotheses else None))
        if reason: excluded.append(dict(source=e.source,target=e.target,reason=reason))
        else: active.append(e)
    incoming={n:[e for e in active if e.target==n] for n in nodes}
    def frame(t, state): return dict(step=t,nodes={n:dict(lower=state[n][0],midpoint=state[n][1],upper=state[n][2]) for n in nodes})
    state={n:(0.,0.,0.) for n in nodes}; history=[frame(0,state)]
    for t in range(1,steps+1):
        next_state={}
        for n in nodes:
            if n in interventions: next_state[n]=(interventions[n],)*3; continue
            lo=mid=hi=shock.get(n,0.)
            for e in incoming[n]:
                a,b,c=state[e.source]; products=[w*x for w in (e.low,e.high) for x in (a,c)]
                lo+=min(products); hi+=max(products); mid+=(e.low+e.high)/2*b
            next_state[n]=(clip(lo),clip(mid),clip(hi))
        state=next_state; history.append(frame(t,state))
    gain=max(sum(max(abs(e.low),abs(e.high)) for e in incoming[n]) for n in nodes)
    return dict(as_of=str(as_of),active_edges=len(active),included=[dict(source=e.source,target=e.target,low=e.low,high=e.high,status=e.status,evidence=e.evidence,available_from=str(e.available_from)) for e in active],excluded=excluded,conditional_on_included_graph=True,
        max_incoming_gain=gain,contraction_sufficient=gain<1,history=history,
        warning='Normalised conditional stress, not loss or probability; excluded links are unknown, not safe. Intervals are conditional on supplied sensitivities.')


def load_graph(path):
    obj=json.loads(path.read_text()); edges=[]
    for raw in obj['edges']:
        r=dict(raw); r['available_from']=date.fromisoformat(r['available_from']) if r.get('available_from') else None; edges.append(Edge(**r))
    return obj['nodes'],edges,obj['shock'],obj.get('interventions',{})


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--graph',required=True,type=Path); p.add_argument('--as-of',required=True,type=date.fromisoformat); p.add_argument('--steps',type=int,default=8); p.add_argument('--include-hypotheses',action='store_true'); a=p.parse_args()
    nodes,edges,shock,intervention=load_graph(a.graph)
    base=simulate(nodes,edges,shock,a.as_of,steps=a.steps,include_hypotheses=a.include_hypotheses)
    alternate=simulate(nodes,edges,shock,a.as_of,steps=a.steps,include_hypotheses=a.include_hypotheses,interventions=intervention)
    print(json.dumps(dict(input='local_graph_unverified',base=base,intervention=alternate),indent=2,allow_nan=False))

if __name__=='__main__': main()
