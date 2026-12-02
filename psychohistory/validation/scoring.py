"""Binary scoring over one matured release per immutable forecast."""


def brier(rows):
    rows = list(rows)
    if not rows:
        return {"status": "UNMEASURED", "n": 0}
    seen = set()
    for fid, p, baseline, outcome in rows:
        if fid in seen:
            raise ValueError("duplicate forecast in scoring cohort")
        seen.add(fid)
        if not 0 <= p <= 1 or outcome not in (0, 1):
            raise ValueError("invalid probability or binary outcome")
        if baseline is not None and not 0 <= baseline <= 1:
            raise ValueError("invalid baseline probability")
    bs = sum((p-y)**2 for _, p, _, y in rows)/len(rows)
    out = {"status": "MEASURED", "n": len(rows), "brier": bs}
    if all(r[2] is not None for r in rows):
        bb = sum((b-y)**2 for _, _, b, y in rows)/len(rows)
        out.update(baseline_brier=bb, brier_skill=None if bb == 0 else 1-bs/bb)
    return out
