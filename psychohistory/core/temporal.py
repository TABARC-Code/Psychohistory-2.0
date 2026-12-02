"""Strict point-in-time selection for observed, rather than scheduled, values."""


def observed_vintages(observations, cutoff, *, first=False):
    if cutoff.utcoffset() is None:
        raise ValueError("explicit timestamp offset required")
    groups = {}
    for o in observations:
        if o.available_at.utcoffset() is None or o.effective_at.utcoffset() is None:
            raise ValueError("explicit observation timestamps required")
        if o.available_at > cutoff or o.effective_at > cutoff:
            continue
        groups.setdefault((o.series, o.source, o.effective_at), []).append(o)
    selected = []
    for candidates in groups.values():
        target = (min if first else max)(o.available_at for o in candidates)
        matches = [o for o in candidates if o.available_at == target]
        if any(o != matches[0] for o in matches[1:]):
            raise ValueError("ambiguous vintage at identical availability time")
        selected.append(matches[0])
    return sorted(selected, key=lambda o: (o.series, o.effective_at))
