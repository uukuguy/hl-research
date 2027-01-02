"""Choose a few extrapolators with replacement, using only rolling training prefixes."""

import json
import time

import numpy as np
from files import ASSETS, GROUPS, arrays, metadata
from forecast import METHODS, batch, njit

ROUNDS = 16


def error(y, f, scale):
    # One contribution per series. Match the competition's original units.
    d = np.abs(y - f)
    return np.column_stack([np.mean(200 * d / (np.abs(y) + np.abs(f)), axis=1), d.mean(1) / scale])


@njit(cache=True)
def greedy(a, y, scale, steps):
    m, h, k = a.shape
    ma = 0.0
    sm = 0.0
    # Normalize only on the development prefixes with naive persistence.
    for i in range(m):
        for j in range(h):
            d = abs(y[i, j] - a[i, j, 0])
            ma += d / scale[i]
            sm += d / (y[i, j] + a[i, j, 0])
    forecast = np.zeros_like(y)
    picks = np.zeros(steps, np.int64)
    scores = np.zeros((steps, k))
    for r in range(steps):
        obj = scores[r]
        for i in range(m):
            factor = 1.0 / (ma * (r + 1) * scale[i])
            for j in range(h):
                truth = y[i, j] * (r + 1)
                v = forecast[i, j]
                for col in range(k):
                    f = v + a[i, j, col]
                    delta = abs(truth - f)
                    obj[col] += delta * (factor + 1.0 / (sm * (truth + f)))
        best = obj.argmin()
        picks[r] = best
        for i in range(m):
            for j in range(h):
                forecast[i, j] += a[i, j, best]
    return picks, scores / 2


def output(a, picks):
    return sum((a[:, :, i].astype(float) for i in picks), start=np.zeros(a.shape[:2])) / len(picks)


def learn(letter):
    _name, s, h, n = GROUPS[letter]
    index = list(GROUPS).index(letter)
    x, offsets = arrays(letter)
    examples = []
    for back in (1, 2):
        a, y, scale = batch(x, offsets, s, h, index, back)
        keep = np.where(scale > 0)[0]
        assert np.isfinite(a).all() and np.all(a[keep] > 0)
        examples.append((a[keep], y[keep], scale[keep]))
    old = examples[1]
    current, truth, w = examples[0]
    first, _err = greedy(*old, ROUNDS)
    results = {}
    for k, f in [
        ("persistence", current[:, :, 0]),
        ("seasonal_persistence", current[:, :, 1]),
        ("best_single", current[:, :, first[0]]),
        ("ensemble", output(current, first)),
    ]:
        results[k] = error(truth, f, w).mean(0).tolist()
    merged = [np.concatenate(z) for z in zip(*examples, strict=True)]
    picks, history = greedy(*merged, ROUNDS)
    info = dict(
        n=n,
        origins=[len(w), len(old[1])],
        early_choices=first.tolist(),
        validation=results,
        choices=[METHODS[i] for i in picks],
        objective=history.min(1).tolist(),
        naive=history[0, 0],
    )
    return info, picks


if __name__ == "__main__":
    metadata()
    tic = time.monotonic()
    report = {}
    b = bytearray()
    for letter in GROUPS:
        r, p = learn(letter)
        print(
            letter,
            round(time.monotonic() - tic, 1),
            r["origins"],
            r["validation"],
            np.round([r["objective"][0], r["objective"][-1]], 5),
            np.unique(p, return_counts=True),
            flush=True,
        )
        b += p.astype(np.uint8).tobytes()
        report[letter] = r
    (ASSETS / "m4-selection.bin").write_bytes(b)
    (ASSETS / "m4-dev.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
