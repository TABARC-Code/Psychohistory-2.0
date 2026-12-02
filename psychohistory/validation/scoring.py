from math import isfinite
from numbers import Real


def valid_probability(value):
    return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value) and 0 <= value <= 1


def valid_outcome(value):
    return isinstance(value, Real) and isfinite(value) and value in (0, 1)


def brier(rows):
    rows = list(rows)
    if not rows:
        return {'status':'UNMEASURED','n':0}
    seen = set()
    for fid, p, baseline, y in rows:
        if fid in seen:
            raise ValueError('duplicate forecast score')
        seen.add(fid)
        if not valid_probability(p) or (baseline is not None and not valid_probability(baseline)) or not valid_outcome(y):
            raise ValueError('invalid probability or binary outcome')
    bs = sum((p-y)**2 for _, p, _, y in rows)/len(rows)
    out = {'status':'MEASURED','n':len(rows),'brier':bs}
    if all(r[2] is not None for r in rows):
        bb = sum((b-y)**2 for _, _, b, y in rows)/len(rows)
        out |= {'baseline_brier':bb,'brier_skill':None if bb==0 else 1-bs/bb}
    return out
