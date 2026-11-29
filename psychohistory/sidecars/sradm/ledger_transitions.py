# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Execute annual transition diagnostics directly on the native read-only ledger."""
from datetime import timezone
from math import isfinite,log
from .ledger_bridge import read_observations
from .psychohistory_sidecar import Diagnostic,sidecar


def annual_transition(path, as_of, domain, share_series, volume_series, volume_unit, *, share_threshold=2., volume_threshold=.05, min_quality=.0):
    if not all((domain,share_series,volume_series,volume_unit)) or share_series==volume_series or not (isfinite(share_threshold) and isfinite(volume_threshold) and share_threshold>0 and volume_threshold>0 and 0<=min_quality<=1):raise ValueError('Invalid transition contract')
    # Only original/first-release records. Native units are supplied by caller.
    rows=read_observations(path,as_of); selected={}
    for r in rows:
        if r.series not in (share_series,volume_series) or r.vintage not in ('first','first_release') or r.revision_type!='none':continue
        t=r.effective_at.astimezone(timezone.utc)
        if (t.month,t.day)!=(12,31):raise ValueError('Annual period must use UTC year end')
        key=(r.series,t.year)
        if key in selected and selected[key]!=r:raise ValueError('Multiple original releases for period')
        selected[key]=r
    years=sorted({y for _,y in selected}); status='UNRESOLVED'; ds=[]; detail={}
    if len(years)>=2 and years[-1]-years[-2]==1:
        a,b=years[-2:]; keys=[(s,y) for s in (share_series,volume_series) for y in (a,b)]
        if all(k in selected and selected[k].quality>=min_quality for k in keys):
            s0,s1,v0,v1=[selected[k] for k in keys]
            if not(0<=s0.value<=100 and 0<=s1.value<=100 and v0.value>0 and v1.value>0):raise ValueError('Invalid share or volume')
            d=s1.value-s0.value; g=log(v1.value)-log(v0.value)
            status='EXPANSION' if d>=share_threshold and g>=volume_threshold else 'CONTRACTION' if d<=-share_threshold and g<=-volume_threshold else 'NO_THRESHOLD_CROSSING' if abs(d)<share_threshold and abs(g)<volume_threshold else 'MIXED'
            for name,val,unit,pair in [('share_change',d,'percentage_points',(s0,s1)),('log_volume_growth',g,'log_ratio',(v0,v1))]:
                ancestry=tuple(sorted({a for r in pair for a in (*r.ancestry,r.observation_id)})); ds.append(Diagnostic(f'{domain}:{name}',val,unit,max(r.effective_at for r in pair),max(r.available_at for r in pair),ancestry,'annual_transition','; '.join(sorted({r.source for r in pair}))))
            detail={'periods':[a,b],'share_change_pp':d,'log_volume_growth':g,'volume_unit':volume_unit,'source_observation_ids':[r.observation_id for r in (s0,s1,v0,v1)]}
    result=sidecar(ds,as_of,domain);result['transition']={'direction':status,**detail,'warning':'First-release annual comparison. Share and volume may share evidence; not independent, not causal. Caller must verify series semantics and units.'};return result
