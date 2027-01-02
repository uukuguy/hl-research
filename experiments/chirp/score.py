"""Scoring is independent of both teacher and student. Python standard library only."""

import math


def threshold(records):
    off = sorted(r["scores"][i] for r in records for i in (0, 2))
    return off[math.ceil(len(off) * 0.95) - 1]


def outcome(row, level):
    left, center, right = row["scores"]
    delta = abs(row["times"][1] - row["truth"])
    hit = delta <= 0.20
    return {
        "localized": hit,
        "wins": hit and center > max(left, right),
        "timed_trigger": hit and center > level,
        "wrong_time": not hit and center > level,
        "false": int(left > level) + int(right > level),
        "error": delta,
    }


def median(numbers):
    a = sorted(numbers)
    n = len(a)
    if not n:
        return None
    return (a[(n - 1) // 2] + a[n // 2]) / 2


def summarize(rows, level):
    outcomes = [outcome(row, level) for row in rows]
    counts = {
        k: sum(o[k] for o in outcomes)
        for k in ("localized", "wins", "timed_trigger", "wrong_time", "false")
    }
    return dict(
        n=len(rows),
        threshold=level,
        **counts,
        median_abs_error_ms=round(1000 * median(o["error"] for o in outcomes), 3),
    )


def paired(rows, ref, level, reflevel):
    a = {r["id"]: outcome(r, level) for r in rows}
    b = {r["id"]: outcome(r, reflevel) for r in ref}
    if set(a) != set(b):
        raise ValueError("not paired")
    counts = {}
    for metric in ("wins", "localized", "timed_trigger"):
        cells = [[], [], [], []]  # neither, reference only, code only, both
        for k in a:
            cells[2 * int(a[k][metric]) + int(b[k][metric])].append(k)
        n = len(cells[1]) + len(cells[2])
        m = min(len(cells[1]), len(cells[2]))
        p = min(1.0, 2 * sum(math.comb(n, k) for k in range(m + 1)) / 2**n)
        counts[metric] = {
            "neither": len(cells[0]),
            "reference_only": cells[1],
            "code_only": cells[2],
            "both": len(cells[3]),
            "exact_sign_p_two_sided": p,
        }
    return counts
