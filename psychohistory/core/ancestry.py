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
