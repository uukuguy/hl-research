"""Designing a small portfolio of movements by measuring physical response surfaces."""

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from probe import ASSETS, decode, design, init, probe, target_grid


def pool():
    a = np.load(ASSETS / "robust-probe.npz")
    b = np.load(ASSETS / "improved-actions.npz")
    assert b["history"][-1, 0] == 34
    c, r, p = decode(a["db"].tobytes())
    seeds = np.c_[c, r, np.full(len(c), 0.063)]
    data = np.concatenate([np.concatenate([seeds[:, None], a["outcome"]], axis=1), b["probes"]])
    actions = np.concatenate([np.rint(127 * p).astype(np.int8), b["gestures"]])
    _, idx = np.unique(actions.reshape(len(actions), 72), axis=0, return_index=True)
    idx = np.sort(idx[data[idx, 0, 4] < 0.0749])
    return actions[idx], data[idx], idx


def geometry(y):
    # A packed cap around every observed outcome, 3 signed bytes plus a radius.
    d = y[:, :, :3]
    q = np.rint(np.clip(127 * d, -127, 127)).astype(np.int8)
    r = np.ceil(640 * (np.linalg.norm(q / 127.0 - d, axis=2) + y[:, :, 3]) + 1e-4)
    r[y[:, :, 4] >= 0.0749] = 255
    return np.concatenate([q, r.clip(0, 255).astype(np.uint8).view(np.int8)[:, :, None]], 2)


def utility(y, g):
    caps = geometry(y)
    r = caps[:, :, 3].view(np.uint8) / 640.0
    q = caps[:, :, :3] / 127.0
    e = np.sqrt(np.maximum(0, 1 + np.sum(q * q, axis=2)[:, :, None] - 2 * q @ g.T)) + r[:, :, None]
    # Reward margin as well as count. Large violations cost at most one miss.
    return np.maximum(0, 1 - 0.95 * e - 1.9 * np.maximum(0, e - 0.19) - 0.24 * (e >= 0.306)), e


def add(portfolio, k):
    # Greedy submodular facility location on the development directions.
    best = np.zeros(portfolio.shape[1], np.float32)
    selected = []
    for _ in range(k):
        gain = (np.maximum(portfolio - best, 0)).sum(1)
        gain[selected] = -np.inf
        i = gain.argmax()
        if gain[i] <= 0:
            break
        best = np.maximum(best, portfolio[i])
        selected.append(i)
    return np.array(selected)


def shortlist(y, count=156):
    g = target_grid(31)
    scores = []
    for j in range(0, len(y), 80):
        u, e = utility(y[j : j + 80], g)
        a = 0.35 * u[:, 0] + 0.38 * u[:, 1:3].mean(1) + 0.27 * u[:, 1:3].min(1)
        b = (
            0.20 * u[:, 0]
            + 0.30 * u[:, 3:].mean(1)
            + 0.32 * u[:, 3:].min(1)
            + 0.18 * u[:, 1:3].mean(1)
        )
        c = 0.54 * u[:, 3:] + 0.23 * u[:, 3:].mean(1, keepdims=True) + 0.23 * a[:, None]
        eligible = e[:, 0] < 0.306
        score = (
            np.concatenate([0.28 * a[:, None], 0.50 * b[:, None], 0.037 * c], axis=1)
            * eligible[:, None]
        )
        scores.append(score.astype("f").reshape(len(score), -1))
    return add(np.concatenate(scores), count)


def additional():
    # The first block completes 12 angular samples. Two mixed blocks pair opposite
    # masses at each direction, with independent actuator errors. No test samples.
    rng = np.random.default_rng(665153)
    samples = [(0.0, 0.0, 1.0, 0.0)] + design(phase=np.pi / 6)[2:]
    samples.extend((0.0, 0.0, 1.0, rng.uniform(-0.01, 0.01, 24)) for _ in range(8))
    for mult in [0.9, 1.1]:
        for j in range(12):
            angle = 2 * np.pi * j / 12
            samples.append(
                (0.002 * np.cos(angle), 0.002 * np.sin(angle), mult, rng.uniform(-0.01, 0.01, 24))
            )
    return samples


def run(workers):
    p, y, indices = pool()
    ix = shortlist(y)
    print("shortlist", len(p), len(ix), indices[ix][:16], flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as ex:
        extra = probe(ex, p[ix] / 127.0, additional())
    outcomes = np.empty((len(ix), 47, 5))
    outcomes[:, 0] = extra[:, 0]
    outcomes[:, 1:3] = y[ix, 1:3]
    outcomes[:, 3:15:2] = y[ix, 3:9]
    outcomes[:, 4:15:2] = extra[:, 1:7]
    outcomes[:, 15:] = extra[:, 7:]
    assert np.isfinite(outcomes).all()
    np.savez(ASSETS / "responses.npz", gestures=p[ix], outcomes=outcomes, indices=indices[ix])
    print("profiles", outcomes.shape, "nominal displacement", outcomes[:, 0, 4].max(), flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
