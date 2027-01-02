"""Second generation. Expose the dev clips to single-site synthetic transients.

Fit a short edit to resemble the reference CNN. Never pass catalog times or
O3b/O4 inputs to the selector. A human saw the v1 failure on O3b first.
"""

import json
from pathlib import Path

import numpy as np

from inputs import FS, N, examples

LEVELS = (5, 6, 8, 12, 16, 32)
RADII = (-1, 0, 16, 64, 128, 256)
# -1 = pointwise clip. Nonnegative = mask each threshold crossing and its neighbors.


def clips():
    x = np.array([v for _, group, _ in examples("learn") for v in group])
    rng = np.random.default_rng(1949)
    y = x.copy()
    for pair in y:
        channel = int(rng.integers(2))
        dt = np.arange(N) / FS - rng.uniform(1, 7)
        amp = 32 * np.exp(rng.uniform(np.log(6), np.log(2500)))
        width = rng.uniform(0.003, 0.020)
        phase = 2 * np.pi * dt * rng.uniform(50, 250) + rng.uniform(-np.pi, np.pi)
        pair[channel] += amp * np.cos(phase) * np.exp(-0.5 * (dt / width) ** 2)
    return np.concatenate((x, y))


def edit(x, level, radius):
    if not level:
        return x
    limit = level * 32
    if radius < 0:
        return np.clip(x, -limit, limit)
    y = x.copy()
    for site in y:
        ids = np.nonzero(abs(site) > limit)[0]
        if not len(ids):
            continue
        deltas = np.zeros(N + 1, int)
        np.add.at(deltas, np.maximum(0, ids - radius), 1)
        np.add.at(deltas, np.minimum(N, ids + radius + 1), -1)
        site[np.cumsum(deltas[:-1]) > 0] = 0
    return y


def query():
    import torch

    from teacher import network, score

    torch.set_num_threads(3)
    model = network()
    samples = clips()
    answers = []
    for i, x in enumerate(samples):
        y = score(model, x[None])[0]
        answers.append((float(y.max()), 0.6 + int(y.argmax()) * 204 / FS))
        if i % 20 == 0:
            print(i, len(samples), flush=True)
    Path("feedback-teacher.json").write_text(json.dumps(answers, indent=2) + "\n")


def agreement(target, pred):
    # Cumulative pairwise ordering on the entire batch. Exact ties earn half.
    left, right = np.triu_indices(len(target), 1)
    order = np.sign(target[left, 0] - target[right, 0]) * np.sign(
        pred[left, 0] - pred[right, 0]
    )
    concordance = 0.5 + 0.5 * np.mean(order)
    timed = np.mean(abs(target[:, 1] - pred[:, 1]) <= 0.2)
    return {
        "concordance": float(concordance),
        "timed": float(timed),
        "utility": float((concordance + timed) / 2),
    }


def fit():
    from native import Detector

    target = np.array(json.loads(Path("feedback-teacher.json").read_text()))
    samples = clips()
    detector = Detector("chirp")
    baseline = np.array([detector.predict(x)[:2] for x in samples])
    candidates = []
    for level, radius in [(0, 0)] + [(v, r) for v in LEVELS for r in RADII]:
        pred = baseline.copy()
        dirty = np.nonzero(np.max(abs(samples), axis=(1, 2)) > level * 32)[0] if level else []
        for i in dirty:
            pred[i] = detector.predict(edit(samples[i], level, radius))[:2]
        record = dict(level=level, radius=radius, **agreement(target, pred))
        print(record, flush=True)
        candidates.append(record)
    winner = max(candidates, key=lambda r: r["utility"])
    Path("feedback-fit.json").write_text(
        json.dumps({"choice": winner, "trials": candidates}, indent=2) + "\n"
    )


if __name__ == "__main__":
    query()
    fit()
