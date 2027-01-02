"""An active exact polynomial learner. It never reads an exam or a held-out label."""

import json
from fractions import Fraction as Q
from itertools import combinations_with_replacement, product
from math import prod
from pathlib import Path
from random import Random
from statistics import mean

from inquiry import ask

HERE = Path(__file__).resolve().parent


def simulate(name, x):
    # These oracles can be replaced by other functions in the hypothesis space.
    if name == "join":
        a, b = (set(range(i)) for i in x)
        return (len(a.intersection(b)), len(a.union(b)), len(a.difference(b)))
    if name == "pair":
        z = complex(*x[:2]) * complex(*x[2:])
        return (int(z.real), int(z.imag))
    if name == "step":
        a, d, n = x
        seq = [a]
        for _ in range(1, n):
            seq.append(seq[-1] + d)
        return (seq[-1], sum(seq))
    raise ValueError(name)


# signature, total degree, domains, number of outputs.
SPECS = {
    "join": ("ab", 2, [range(2)] * 2, 3),
    "pair": ("abcd", 2, [range(-1, 2)] * 4, 2),
    "step": ("adn", 3, [range(-1, 3)] * 2 + [range(1, 6)], 2),
}


def space(name):
    letters, degree, axes, dims = SPECS[name]
    pool = sorted(product(*axes), key=lambda x: (sum(map(abs, x)), x))
    terms = [
        t
        for d in range(degree + 1)
        for t in combinations_with_replacement(range(len(axes)), d)
        if all(t.count(j) < len(axes[j]) for j in t)
    ]
    return letters, pool, terms, dims


def expr(letters, terms, coeff):
    pieces = []
    for term, c in zip(terms, coeff, strict=True):
        if not c:
            continue
        prefix = (" - " if c < 0 else " + ") if pieces else ("-" if c < 0 else "")
        body = "*".join(letters[t] for t in term)
        num = abs(c.numerator)
        if not body or num != 1:
            body = (str(num) + "*" + body) if body else str(num)
        if c.denominator != 1:
            body = "Q(" + str(1) + ", " + str(c.denominator) + ")*" + body
        pieces.append(prefix + body)
    return "".join(pieces) or "0"


def emit(name, terms, rows):
    letters = SPECS[name][0]
    body = ", ".join(expr(letters, terms, row) for row in rows)
    return "def " + name + "(" + ", ".join(letters) + "):\n    return (" + body + ")"


def fit(name, mode="active", seed=0, oracle=simulate):
    _letters, pool, terms, dims = space(name)
    features = [[prod(x[t] for t in term) for term in terms] for x in pool]
    size = len(terms)
    cap = size
    order = list(range(len(pool)))
    if mode == "random":
        Random(seed).shuffle(order)
    # A direction stores its coefficient vector followed by its values on the pool.
    # Values for new probes depend only on the previously revealed responses.
    dirs = [
        [Q(i == j) for j in range(size)] + [Q(row[i]) for row in features]
        for i in range(size)
    ]
    rows = [[Q(0)] * (size + len(pool)) for _ in range(dims)]
    log, prior = [], {}
    source = emit(name, terms, [row[:size] for row in rows])

    def shift(old, delta, scale):
        return (
            [v + c * scale for v, c in zip(old, delta, strict=True)] if scale else old
        )

    for tick in range(cap):
        if mode == "active":
            idx, score = ask((i, [0] + [d[i + size] for d in dirs]) for i in order)
            if idx is None:
                break
        else:
            idx, score = order[tick], None
        before = tuple(row[size + idx] for row in rows)
        feedback = oracle(name, pool[idx])
        prior[idx] = feedback
        miss = before != feedback
        pivot = next((p for p, d in enumerate(dirs) if d[size + idx]), None)
        if pivot is None and miss:
            raise ValueError("Oracle outside declared class")
        if pivot is not None:
            delta = dirs.pop(pivot)
            norm = delta[idx + size]
            delta = [c / norm for c in delta]
            rows = [
                shift(row, delta, y - row[idx + size])
                for row, y in zip(rows, feedback, strict=True)
            ]
            dirs = [shift(d, delta, -d[size + idx]) for d in dirs]
        for k, truth in prior.items():
            if tuple(row[size + k] for row in rows) != truth:
                raise AssertionError("Regression")
        if miss:
            source = emit(name, terms, [row[:size] for row in rows])
        log.append(
            {
                "point": pool[idx],
                "before": list(map(str, before)),
                "feedback": feedback,
                "changed": miss,
                "score": score,
                "free": len(dirs),
                "code": source if miss else None,
            }
        )
    return source, log


def source(parts):
    return "from fractions import Fraction as Q\n\n\n" + "\n\n\n".join(parts) + "\n"


def generate():
    active, logs, baselines = [], {}, {}
    for name in SPECS:
        chosen, steps = fit(name)
        assert steps[-1]["free"] == 0
        active.append(chosen)
        logs[name] = steps
        trials = [fit(name, "random", i) for i in range(64)]
        fixed, ordered = fit(name, "ordered")
        baselines[name] = {
            "budget": len(steps),
            "rewrites": sum(r["changed"] for r in steps),
            "ordered_recovers": fixed == chosen,
            "ordered_unresolved": ordered[-1]["free"],
            "random_recovers": sum(s == chosen for s, _ in trials),
            "random_full_rank": sum(t[-1]["free"] == 0 for _, t in trials),
            "random_mean_rewrites": mean(
                sum(r["changed"] for r in t) for _, t in trials
            ),
        }
    return source(active), {"summary": baselines, "traces": logs}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    program, record = generate()
    for name, contents in {
        "learned.py": program,
        "history.json": json.dumps(record, indent=2) + "\n",
    }.items():
        if args.write:
            (HERE / name).write_text(contents)
        elif (HERE / name).read_text() != contents:
            raise ValueError(name + " differs")
    print(program)
    print(json.dumps(record["summary"], indent=2))
