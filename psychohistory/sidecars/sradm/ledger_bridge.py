# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Read-only bridge to Psychohistory 2.4 SQLite schema; no prediction writes."""
import sqlite3,json
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from math import isfinite
from .psychohistory_sidecar import Diagnostic,sidecar

def read_observations(path,as_of):
    from psychohistory.core.models import Observation
    if as_of.utcoffset() is None: raise ValueError('Timezone required')
    uri=Path(path).resolve(strict=True).as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        columns={r[1] for r in db.execute('PRAGMA table_info(observations)')}
        optional={'evidence_role':"'measurement'",'content_ancestry':"'[]'",'carrier':'NULL','actor_id':'NULL','community_id':'NULL','semantic_variant':'NULL'}
        projection=','.join(name if name in columns else default for name,default in optional.items())
        rows=db.execute('SELECT observation_id,series,effective_at,available_at,value,source,vintage,revision_type,quality,pipeline_position,ancestry,'+projection+' FROM observations').fetchall()
    eligible=[]
    for r in rows:
        effective,available=map(datetime.fromisoformat,r[2:4])
        if effective.utcoffset() is None or available.utcoffset() is None: raise ValueError('Naive ledger timestamp')
        if available>as_of:continue
        if r[11] == 'propagation':continue
        if r[11] not in (None,'measurement'):raise ValueError('Unknown evidence role')
        ancestry=json.loads(r[10]);
        if not isinstance(ancestry,list) or not ancestry or any(not isinstance(a,str) or not a.strip() for a in ancestry):raise ValueError('Unresolved ancestry')
        if effective>available or not isinstance(r[4],(int,float)) or not isfinite(r[4]) or not isinstance(r[8],(int,float)) or not 0<=r[8]<=1 or not r[0] or not r[1] or not r[5]: raise ValueError('Invalid ledger measurement')
        # The scalar bridge deliberately excludes propagation. G1 retains the original content ancestry.
        eligible.append(Observation(r[0],r[1],effective,available,r[4],r[5],r[6],r[7],r[8],r[9],tuple(ancestry)))
    return eligible

def bridge(path,as_of,domain,units):
    rows=read_observations(path,as_of); latest={}
    for r in rows:
        if r.series not in units:continue
        key=(r.series,r.effective_at,r.available_at)
        if key in latest and r!=latest[key]:raise ValueError('Ambiguous same-vintage observations')
        latest[key]=r
    selected={}
    for r in latest.values():
        if r.series not in selected or (r.effective_at,r.available_at)>(selected[r.series].effective_at,selected[r.series].available_at):selected[r.series]=r
    diagnostics=[Diagnostic(r.series,r.value,units[r.series],r.effective_at,r.available_at,tuple(dict.fromkeys((*r.ancestry,r.observation_id))),'observed',r.source) for r in selected.values()]
    result=sidecar(diagnostics,as_of,domain)
    result['missing_series']=sorted(set(units)-set(selected));result['bridge']='Psychohistory 2.4 SQLite read-only';return result
