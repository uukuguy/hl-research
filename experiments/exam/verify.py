"""Exhaustive feasibility of the small arithmetic-progression partitions only."""

from functools import lru_cache
from itertools import combinations


def valid(k, m, i, j, groups):
    if not groups or len(groups) != m:
        return False
    seen = set()
    for group in groups:
        if len(group) != k or any(type(x) is not int for x in group):
            return False
        seq = sorted(group)
        step = seq[1] - seq[0]
        if step <= 0 or seq != [seq[0] + t * step for t in range(k)]:
            return False
        seen.update(group)
    return seen == set(range(1, k * m + 3)) - {i, j}


def possible(k, m):
    """Branch on the smallest remaining index. In a sorted AP it must be first."""
    n = k * m + 2
    terms = [[] for _ in range(n)]
    for start in range(n):
        for step in range(1, (n - 1 - start) // (k - 1) + 1):
            terms[start].append(sum(1 << (start + t * step) for t in range(k)))

    @lru_cache(maxsize=100_000)
    def split(mask):
        if mask == 0:
            return True
        start = (mask & -mask).bit_length() - 1
        return any(mask & ap == ap and split(mask ^ ap) for ap in terms[start])

    try:
        return {
            (i + 1, j + 1)
            for i, j in combinations(range(n), 2)
            if split(((1 << n) - 1) ^ (1 << i) ^ (1 << j))
        }
    finally:
        split.cache_clear()
