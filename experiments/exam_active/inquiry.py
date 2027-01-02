"""Select a probe from unlabeled committee responses. Shared unmodified across tasks."""

from collections import Counter


def discord(votes):
    """Count ordered pairs who disagree. No target, task ID or reward comes in."""
    groups = Counter(votes)
    return len(votes) ** 2 - sum(n * n for n in groups.values())


def ask(ballots):
    """Same number of voters per question. Stable ordering is the only tie-break."""
    best, high = None, 0
    size = None
    for identity, votes in ballots:
        if size is None:
            size = len(votes)
        if len(votes) != size:
            raise ValueError("unequal committees")
        score = discord(votes)
        if score > high:
            best, high = identity, score
    return best, high
