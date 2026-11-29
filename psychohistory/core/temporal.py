"""Strict point-in-time selection for observed, rather than scheduled, values."""


def observed_vintages(observations, cutoff, *, first=False):
    selected = {}
    for o in observations:
        if o.available_at > cutoff or o.effective_at > cutoff:
            continue
        key = (o.series, o.effective_at)
        old = selected.get(key)
        if old is not None and o.available_at == old.available_at and o.observation_id != old.observation_id:
            raise ValueError("ambiguous vintage at identical availability time")
        if old is None or (o.available_at < old.available_at if first else o.available_at > old.available_at):
            selected[key] = o
    return sorted(selected.values(), key=lambda o: (o.series, o.effective_at))
