"""Claim-relative connected ancestry clusters, not independent sample sizes."""
from collections import Counter


def ancestry_clusters(rows):
    """Return cluster count and shared identifiers without double subtraction.

    Rows are collections of ancestry identifiers for ONE claim type. A missing
    ancestry label does not establish independence. Transitive connectivity is
    a conservative grouping heuristic, not a statistical independence test.
    """
    rows = [set(row) for row in rows]
    parent = list(range(len(rows)))
    owner, counts = {}, Counter()

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, labels in enumerate(rows):
        for label in labels:
            counts[label] += 1
            if label in owner:
                parent[root(i)] = root(owner[label])
            else:
                owner[label] = i
    return len({root(i) for i in range(len(rows))}), {k: v for k, v in sorted(counts.items()) if v > 1}


def ancestry_breadth(ancestry_groups):
    """Disjoint common-ancestor groups give an upper bound on independent records.

    A record may appear in several lineage sets but can be collapsed only once.
    The bound is not an estimate of statistical effective sample size.
    """
    groups = {}
    for idx, parents in enumerate(ancestry_groups):
        for parent in set(parents):
            groups.setdefault(parent, set()).add(idx)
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
