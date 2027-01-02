"""Deterministic, pre-flight observations of the announced course only."""

import itertools
from math import hypot


def features(gates):
    path = [(0.0, 0.0, 4.0, 1.0), *gates]
    legs = []
    for a, b in itertools.pairwise(path):
        dx = b[0] - a[0]
        if dx <= 0 or b[3] <= 0.17:
            raise ValueError("invalid course")
        legs.append((dx, (b[1] - a[1]) / dx, (b[2] - a[2]) / dx))
    clearance = [g[3] - 0.17 for g in gates]
    bend = []
    vertical = []
    for a, b in zip([(10, 0, 0), *legs], [*legs, (10, 0, 0)]):
        dt = (a[0] + b[0]) * 0.5
        bend.append(hypot(a[1] - b[1], a[2] - b[2]) / dt)
        vertical.append((b[2] - a[2]) / dt)
    risk = [k / c for k, c in zip(bend[1:], clearance, strict=True)]
    return [
        path[-1][0],
        min(clearance),
        sum(clearance) / len(clearance),
        max(abs(p[1]) for p in legs),
        max(abs(p[2]) for p in legs),
        max(bend),
        sum(bend) / len(bend),
        max(risk),
        sorted(risk)[-2],
        max(vertical),
        min(vertical),
        max(a + b for a, b in itertools.pairwise(bend)),
        max((a + b) / c for a, b, c in zip(bend, bend[1:], clearance)),
        max((a + b) / c for a, b, c in zip(risk, risk[1:], clearance)),
        min(p[0] for p in legs),
        bend[0],
        risk[0],
        risk[-1],
    ]
