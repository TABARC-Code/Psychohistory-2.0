"""Strict point-in-time selection for observed, rather than scheduled, values."""


def observed_vintages(observations, cutoff, *, first=False):
    """Select per series, source and effective instant, never across sources.

    Ties at the chosen release are ambiguous regardless of input order.
    """
    if cutoff.utcoffset() is None:
        raise ValueError("explicit cutoff offset required")
    selected = {}
    ties = {}
    for o in observations:
        if o.available_at.utcoffset() is None or o.effective_at.utcoffset() is None:
            raise ValueError("explicit observation offsets required")
        if o.available_at > cutoff or o.effective_at > cutoff:
            continue
        key = (o.series, o.source, o.effective_at)
        old = selected.get(key)
        if old is None or (o.available_at < old.available_at if first else o.available_at > old.available_at):
            selected[key] = o
            ties[key] = {o.observation_id}
        elif o.available_at == old.available_at:
            ties[key].add(o.observation_id)
    if any(len(ids) > 1 for ids in ties.values()):
        raise ValueError("ambiguous vintage at identical availability time")
    return sorted(selected.values(), key=lambda o: (o.series, o.source, o.effective_at))
