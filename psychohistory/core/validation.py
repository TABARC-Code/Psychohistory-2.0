from collections import defaultdict
from math import isfinite
from numbers import Real


def ancestry_breadth(ancestry_groups):
    """Disjoint common-ancestor groups give an upper bound on independent records.

    A record may appear in several lineage sets but can be collapsed only once.
    The bound is not an estimate of statistical effective sample size.
    """
    groups = defaultdict(set)
    for idx, parents in enumerate(ancestry_groups):
        for parent in set(parents):
            groups[parent].add(idx)
    remaining = set(range(len(ancestry_groups)))
    shared = {k: len(v) for k, v in sorted(groups.items()) if len(v) > 1}
    count = 0
    # A disjoint clique cover bounds the size of any pairwise-unrelated subset.
    while remaining:
        candidates = [(len(members & remaining), key) for key, members in groups.items()]
        size, key = max(candidates, default=(0, ''))
        if size < 2:
            count += len(remaining)
            break
        remaining.difference_update(groups[key])
        count += 1
    return count, shared


def validate_observations(obs, as_of):
    errors = []
    warnings = []
    seen = set()
    measurement_ancestry = []
    content_ancestry = []
    propagation = []

    for o in obs:
        if o.available_at > as_of:
            errors.append(f"future leakage: {o.observation_id}")
        if o.observation_id in seen:
            errors.append(f"duplicate id: {o.observation_id}")
        seen.add(o.observation_id)
        if not isinstance(o.value, Real) or isinstance(o.value, bool) or not isfinite(o.value):
            errors.append(f"invalid measurement value: {o.observation_id}")
        if not isinstance(o.quality, Real) or not isfinite(o.quality) or not 0 <= o.quality <= 1:
            errors.append(f"invalid quality: {o.observation_id}")
        if o.revision_type not in {
            "none", "scheduled_revision", "maturation",
            "methodological_revision", "correction"
        }:
            warnings.append(f"unknown revision type: {o.observation_id}")

        if o.is_propagation:
            propagation.append(o)
            content_ancestry.append(o.content_ancestry or o.ancestry)
        else:
            measurement_ancestry.append(o.ancestry)

    measurement_breadth, shared_measurement = ancestry_breadth(measurement_ancestry)
    content_breadth, shared_content = ancestry_breadth(content_ancestry)

    carriers = {o.carrier for o in propagation if o.carrier}
    actors = {o.actor_id for o in propagation if o.actor_id}
    communities = {o.community_id for o in propagation if o.community_id}
    variants = {o.semantic_variant for o in propagation if o.semantic_variant}

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "shared_measurement_ancestry": shared_measurement,
        "measurement_informational_breadth_upper_bound": measurement_breadth,
        "shared_content_ancestry": shared_content,
        "content_origin_breadth_upper_bound": content_breadth,
        "propagation_event_count": len(propagation),
        "carrier_breadth": len(carriers),
        "actor_breadth": len(actors),
        "community_breadth": len(communities),
        "semantic_variant_breadth": len(variants),
        "claim_relative_rule": (
            "shared content ancestry reduces independence for content/origin/"
            "attribution claims but does not erase distinct propagation events"
        ),
        # Compatibility: this remains the conservative breadth for ordinary
        # measurement evidence and must not be used to deduplicate G1 propagation.
        "informational_breadth_upper_bound": measurement_breadth,
    }
