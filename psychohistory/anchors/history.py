"""Historical trajectory comparisons, isolated from production forecasts."""
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise
from math import isfinite, log, sqrt
from statistics import median, pstdev, mean
from collections import Counter


@dataclass(frozen=True)
class Config:
    window: int = 6
    horizon: int = 3
    neighbours: int = 5
    min_matches: int = 3
    max_state_distance: float = 2.0
    max_trajectory_distance: float = 2.0
    flat_band: float = 0.02
    scale_floor: float = 1e-6

    def __post_init__(self):
        if not all(type(v) is int for v in (self.window, self.horizon, self.neighbours, self.min_matches)) or not (self.window >= 3 and self.horizon >= 1 and self.neighbours >= self.min_matches >= 2):
            raise ValueError("invalid window, horizon or match counts")
        if not all(isfinite(v) and v > 0 for v in (self.max_state_distance, self.max_trajectory_distance, self.flat_band, self.scale_floor)):
            raise ValueError("invalid distance or scale")


@dataclass(frozen=True)
class Anchor:
    origin: int
    values: tuple
    outcome: float | None = None
    source_ids: tuple = ()
    outcome_id: str | None = None
    cutoff: str | None = None
    outcome_available: str | None = None


def month_key(d):
    return d.year * 12 + d.month - 1


def month_end(key):
    return datetime((key + 1) // 12, (key + 1) % 12 + 1, 1, tzinfo=UTC)


def _valid(values):
    return all(isfinite(v) and v > 0 for v in values)


def _features(a):
    x = [log(v) for v in a.values]
    return x[-1], tuple(b-a for a,b in pairwise(x))


def _guide(query, candidates, c, mode):
    result = {"mode": mode, "predictive_input": False, "origin": query.origin,
              "origin_cutoff": query.cutoff, "query_source_ids": query.source_ids,
              "horizon_periods": c.horizon, "window_periods": c.window,
              "flat_band_log_change": c.flat_band, "status": "UNRESOLVED",
              "matches": [], "reason": "insufficient non-overlapping historical anchors"}
    state, trajectory = _features(query)
    base = {"persistence": 0.0, "local_drift": sum(trajectory)/(c.window-1)*c.horizon}
    pool = []
    boundary = query.origin-c.window+1
    for a in sorted(candidates, key=lambda a:a.origin, reverse=True):
        if a.outcome is not None and a.origin+c.horizon < boundary:
            pool.append(a)
            boundary = a.origin-c.window+1
    result["eligible_disjoint_anchors"] = len(pool)
    result["baselines"] = base
    if len(pool) < c.min_matches:
        return result
    fs = [_features(a) for a in pool]
    ss = max(pstdev([f[0] for f in fs]), c.scale_floor)
    ts = [max(pstdev([f[1][j] for f in fs]), c.scale_floor) for j in range(c.window-1)]
    ranked = []
    for a,(s,t) in zip(pool,fs):
        ds = abs(s-state)/ss
        dt = sqrt(mean(((x-y)/scale)**2 for x,y,scale in zip(t,trajectory,ts)))
        ranked.append((ds,dt,a))
    level = sorted(ranked,key=lambda r:(r[0],-r[2].origin))[:c.neighbours]
    base["base_rate_median"] = median(a.outcome for a in pool)
    base["level_knn"] = median(r[2].outcome for r in level)
    selected = sorted((r for r in ranked if r[0]<=c.max_state_distance and r[1]<=c.max_trajectory_distance), key=lambda r:(r[1],r[0],-r[2].origin))[:c.neighbours]
    result["within_distance_gates"] = sum(r[0]<=c.max_state_distance and r[1]<=c.max_trajectory_distance for r in ranked)
    result["nearest_state_distance"] = min(r[0] for r in ranked)
    result["nearest_trajectory_distance"] = min(r[1] for r in ranked)
    def branch(x):
        return "rise" if x>c.flat_band else "fall" if x < -c.flat_band else "roughly_flat"
    for ds,dt,a in selected:
        result["matches"].append({"origin":a.origin,"state_distance":ds,"trajectory_distance":dt,
            "outcome_log_change":a.outcome,"outcome_branch":branch(a.outcome),"source_ids":a.source_ids,
            "outcome_id":a.outcome_id,"origin_cutoff":a.cutoff,"outcome_available":a.outcome_available})
    if len(selected)<c.min_matches:
        result["reason"]="insufficient close analogues"
        return result
    ys=[r[2].outcome for r in selected]
    centre=median(ys)
    branches=Counter(branch(y) for y in ys)
    result.update(status="RESEARCH_GUIDANCE",reason=None,median_log_change=centre,
                  observed_range_log_change=[min(ys),max(ys)],branch_counts=dict(branches),
                  disagreement=len(branches)>1,
                  counter_examples=[m for m in result["matches"] if m["outcome_branch"]!=branch(centre)],
                  uncertainty="Historical sample only; range is not a prediction interval; no causal or independence claim.")
    return result


def guide_snapshot(data, origin, config=Config()):
    """Current-vintage period order only; no release dates are invented."""
    c=config
    def window(i):
        vals=tuple(data.get(j,float("nan")) for j in range(i-c.window+1,i+1))
        return vals if _valid(vals) else None
    values=window(origin)
    if values is None:
        return {"mode":"RETROSPECTIVE_SNAPSHOT","status":"UNRESOLVED","predictive_input":False,"reason":"missing or non-positive query data"}
    candidates=[]
    for i in sorted(data):
        if i+c.horizon>=origin-c.window+1:
            break
        vals=window(i)
        target=data.get(i+c.horizon,float("nan"))
        if vals is not None and _valid([target]):
            candidates.append(Anchor(i,vals,log(target)-log(vals[-1]),tuple(str(j) for j in range(i-c.window+1,i+1)),str(i+c.horizon)))
    return _guide(Anchor(origin,values,source_ids=tuple(str(j) for j in range(origin-c.window+1,origin+1))),candidates,c,"RETROSPECTIVE_SNAPSHOT")


def _utc(t):
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("explicit timestamp offset required")
    return t.astimezone(UTC)


def guide_store(store, as_of, series, source, config=Config()):
    """First-recorded releases of one source; asserted provenance only."""
    c=config
    cutoff=_utc(as_of)
    mode="RELEASE_AWARE_ASSERTED_PROVENANCE"
    def unresolved(reason):
        return {"mode":mode,"status":"UNRESOLVED","predictive_input":False,"reason":reason}
    rows=[o for o in store.observations_as_of(cutoff,series)
          if o.source==source and not o.is_propagation and _utc(o.effective_at)<=cutoff and _utc(o.available_at)<=cutoff]
    grouped={}
    for o in rows:
        k=month_key(_utc(o.effective_at))
        if k in grouped and grouped[k][0].effective_at!=o.effective_at:
            return unresolved("multiple effective dates in a monthly period")
        grouped.setdefault(k,[]).append(o)
    first={}
    for k,group in grouped.items():
        group.sort(key=lambda o:o.available_at)
        if len(group)>1 and group[0].available_at==group[1].available_at:
            return unresolved("ambiguous earliest vintage")
        first[k]=group[0]
    def eligible(o):
        return o is not None and _valid([o.value]) and o.quality==1 and o.vintage in {"first","first_release"} and o.revision_type=="none" and o.available_at>=o.effective_at
    def anchor(i):
        w=[first.get(j) for j in range(i-c.window+1,i+1)]
        if not all(eligible(o) for o in w):
            return None
        known=max(max(_utc(o.available_at),_utc(o.effective_at),month_end(month_key(_utc(o.effective_at)))) for o in w)
        return (w,known) if known<=cutoff else None
    if not first:
        return unresolved("no visible observations for selected source")
    origin=max(first)
    current=anchor(origin)
    if current is None:
        return unresolved("incomplete query window")
    if month_end(origin+c.horizon)<=cutoff:
        return unresolved("target period has already ended; stale query")
    w,_=current
    query=Anchor(origin,tuple(o.value for o in w),source_ids=tuple(o.observation_id for o in w),cutoff=cutoff.isoformat())
    candidates=[]
    for i in sorted(first):
        if i+c.horizon>=origin-c.window+1:
            break
        item=anchor(i)
        target=first.get(i+c.horizon)
        if item is None or not eligible(target):
            continue
        w,known=item
        if month_end(i+c.horizon)<=known or target.available_at<=known or month_end(i+c.horizon)>cutoff:
            continue
        candidates.append(Anchor(i,tuple(o.value for o in w),log(target.value)-log(w[-1].value),tuple(o.observation_id for o in w),target.observation_id,known.isoformat(),target.available_at.isoformat()))
    result=_guide(query,candidates,c,mode)
    result.update(series=series,source=source)
    return result


def replay_snapshot(data,start,end,config=Config()):
    rows=[]
    for origin in range(start,end+1):
        target=origin+config.horizon
        if not _valid([data.get(origin,float("nan")),data.get(target,float("nan"))]):
            continue
        g=guide_snapshot(data,origin,config)
        y=log(data[target])-log(data[origin])
        g.update(actual_log_change=y,evaluation_origin=origin)
        if g["status"]=="RESEARCH_GUIDANCE":
            g["errors"]={k:abs(v-y) for k,v in dict(g["baselines"],trajectory_knn=g["median_log_change"]).items()}
        rows.append(g)
    admitted=[r for r in rows if "errors" in r]
    methods=admitted[0]["errors"] if admitted else {}
    return {"mode":"RETROSPECTIVE_SNAPSHOT","predictive_input":False,"origins":len(rows),"admitted":len(admitted),
            "coverage":len(admitted)/len(rows) if rows else None,
            "same_target_mae_log_change":{k:mean(r["errors"][k] for r in admitted) for k in methods},
            "reasons":dict(Counter(r.get("reason") or "research guidance" for r in rows)),"rows":rows}
