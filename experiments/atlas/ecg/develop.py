"""Diagnostics on development records only."""

import numpy as np
from detector import localize, trace
from records import DEV, load, match, metrics


def grid():
    cases = []
    for record in DEV:
        x, y = load(record)
        a, b = trace(x)
        c, d = trace(x, 9, 31, 19)
        opts = [
            a,
            b,
            0.72 * a + 0.28 * b,
            0.5 * (a + b),
            c,
            0.72 * c + 0.28 * d,
            0.5 * (c + d),
            0.25 * (a + b + c + d),
            np.maximum(a, b),
            np.minimum(a, b),
            0.5 * (a + c),
        ]
        rows = []
        for score in opts:
            z = [
                match(y, localize(score, t)) for t in [0.15, 0.2, 0.25, 0.28, 0.32, 0.38, 0.42, 0.5]
            ]
            rows.append(z)
        cases.append(rows)
        print(record, "fp,fn", np.array(rows)[[0, 2, 5, 7], 3, 1:].ravel(), flush=True)
    table = np.sum(cases, 0)
    for i, s in enumerate(table):
        print(i, [round(100 * metrics(v)["f1"], 3) for v in s])


if __name__ == "__main__":
    grid()
