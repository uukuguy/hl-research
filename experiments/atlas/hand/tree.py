"""Search for a graph of short maneuvers, conditional on the previous grasp.

The simulator exists only at synthesis time. Every edge is a candidate action sequence.
"""

import time
from concurrent.futures import ProcessPoolExecutor

import links
import numpy as np
from physics import ASSETS, target_grid


def roots():
    z = np.load(ASSETS / "mobility.npz")
    grid = target_grid(45)
    c, r = z["centers"], z["r"]
    d = np.linalg.norm(c[:, None] - grid[None], axis=2) + r[:, None]
    w = z["summary"] @ np.array([0.63, 0.21, 0.07, 0.09])
    cover = d < 0.293
    chosen = []
    left = np.ones(len(grid), bool)
    while True:
        n = cover[:, left].sum(1)
        if not n.max():
            break
        i = int(np.argmax(n * (w + 0.14) ** 1.7))
        chosen.append(i)
        left &= ~cover[i]
    if left.any():
        for i in np.unique(d[:, left].argmin(0)):
            if i not in chosen:
                chosen.append(int(i))
    # Prefer grasps with several possible next actions wherever the target caps overlap.
    chosen = np.array(chosen)
    penalty = (1.0 - w[chosen]) * 0.31
    return {k: z[k][chosen] for k in ["ids", "centers", "poses", "r", "summary", "gap"]} | {
        "penalty": penalty
    }


def region(g, n=19):
    grid = target_grid(n)
    angle = np.arccos(np.clip(grid @ g, -1, 1))
    ok = (angle > 0.33) & (angle < 1.43)
    a = angle[ok]
    weights = np.maximum(0.1, 1 - np.maximum(abs(a - 0.87) - 0.21, 0) / 0.31)
    return grid[ok], weights


def loss(out, grid):
    d = np.linalg.norm(out[:, None, :3] - grid[None], axis=2)
    return (
        d
        + out[:, 6, None]
        + np.maximum(out[:, 7, None] - 0.056, 0) * 2.6
        + np.maximum(out[:, 7, None] - 0.073, 0) * 9
    )


def extend(rng, scores, actions, weights, count):
    weak = np.clip(scores.min(0) - 0.16, 0.015, 0.8) * weights
    targets = rng.choice(len(weights), count, p=weak / weak.sum())
    a = np.empty((count, 2, 24), dtype=np.int8)
    for i, j in enumerate(targets):
        k = min(rng.geometric(0.46) - 1, 6)
        parent = actions[np.argpartition(scores[:, j], k)[k]].astype(float)
        mask = rng.random((2, 24)) < rng.uniform(0.09, 0.81)
        if rng.random() < 0.27:
            alt = actions[rng.integers(len(actions))]
            parent[mask] = alt[mask]
        else:
            parent += rng.normal(size=(2, 24)) * mask * np.exp(rng.uniform(np.log(5), np.log(95)))
        if rng.random() < 0.23:
            parent[0] = parent[1]
        a[i] = np.clip(np.round(parent), -127, 127)
    return a


def plan(s, base, g, rng, pop=96, rounds=6, size=36):
    grid, w = region(g)
    p = links.shake(rng, base, pop)
    y = np.array([links.measure(s, q) for q in p])
    scores = loss(y, grid)
    for _ in range(rounds):
        a = extend(rng, scores, p, w, size)
        v = np.array([links.measure(s, q) for q in a])
        p = np.concatenate((p, a))
        y = np.concatenate((y, v))
        scores = np.vstack((scores, loss(v, grid)))
    return grid, w, p, y, scores


def shortlist(grid, w, y, scores, n):
    ok = (y[:, 7] < 0.07495) & (y[:, 6] < 0.14)
    if not ok.any():
        return np.array([np.argmin(scores.mean(1))])
    idx = np.where(ok)[0]
    d = scores[idx]
    best = np.full(len(grid), 1.0)
    selected = []
    for _ in range(n):
        gain = (
            np.maximum(0, np.minimum(best, 0.54) - d) + 0.18 * ((d < 0.246) & (best >= 0.246))
        ) @ w
        if gain.max() <= 1.0e-5:
            break
        at = gain.argmax()
        selected.append(idx[at])
        best = np.minimum(best, d[at])
    if not selected:
        selected.append(idx[np.argmin(d.mean(1))])
    return np.array(selected)


def robust_scores(grid, samples):
    gap = samples[:, :, 7]
    ok = gap < 0.07495
    d = np.linalg.norm(samples[:, :, None, :3] - grid, axis=3) + samples[:, :, 6, None]
    margin = d + np.maximum(gap[:, :, None] - 0.062, 0) * 3
    quality = np.clip(1.35 - 1.9 * margin, 0.0, 1.0) * np.clip(
        1.0 - (gap[:, :, None] - 0.073) * 28, 0, 1
    )
    good = (d < 0.307) & ok[:, :, None]
    return np.mean(0.63 * good + 0.37 * quality, axis=1)


def compress(grid, w, quality, limit):
    chosen = []
    best = np.zeros(len(grid))
    for j in range(limit):
        imp = (np.maximum(quality - best, 0.0) @ w) / w.sum()
        k = np.argmax(imp)
        if imp[k] < 0.004 and j >= 3:
            break
        chosen.append(k)
        best = np.maximum(best, quality[k])
    return np.array(chosen), np.average(best, weights=w)


def edge_set(i, pick, states, base, g, depth, seed):
    rng = np.random.default_rng([seed, depth, i, pick])
    if depth == 2:
        grid, w, a, y, scores = plan(states[0], base, g, rng, pop=104, rounds=6, size=40)
        probes, keep, limit = 44, 5, 14
    else:
        grid, w, a, y, scores = plan(states[0], base, g, rng, pop=60, rounds=3, size=20)
        probes, keep, limit = 23, 3, 14
    top = shortlist(grid, w, y, scores, probes)
    gsts = [links.gust(rng) for _ in range(keep)]
    samples = np.zeros((len(top), keep + 1, 8))
    samples[:, 0] = y[top]
    for k, idx in enumerate(top):
        for j, force in enumerate(gsts):
            start = states[(j + 1) % len(states)]
            samples[k, j + 1] = links.measure(start, a[idx], force)
    quality = robust_scores(grid, samples)
    choice, score = compress(grid, w, quality, limit)
    codes = a[top[choice]]
    outcomes = samples[choice]
    call_count = len(a) + len(top) * keep
    stable = samples[:, :, 7] < 0.075
    center = samples[:, 0, :3]
    drift = np.linalg.norm(samples[:, :, :3] - center[:, None], axis=2) + samples[:, :, 6]
    penalty = np.mean(np.minimum(0.65, drift), axis=1) * 0.75 + 0.36 * (1.0 - stable.mean(1))
    q_nom = np.linalg.norm(grid - center[:, None], axis=2) + samples[:, 0, 6, None]
    cov = np.mean(q_nom.min(0) < 0.316)
    return dict(
        i=i,
        pick=pick,
        poses=codes,
        outcomes=outcomes,
        centers=center[choice],
        penalty=penalty[choice],
        score=score,
        cov=cov,
        calls=call_count,
        allposes=a,
        yt=y,
        short=top,
        samples=samples,
        chosen=choice,
    )


def train_one(job):
    i, pick, depth, seed, folder = job
    path = folder / f"{depth}-{i}-{pick}.npz"
    if not path.exists():
        z = np.load(folder / "roots.npz")
        p = z["poses"][i]
        s = links.ready(p)
        if depth == 2:
            states, base, g = [s], p[-1], z["centers"][i]
        else:
            branch = np.load(folder / f"2-{i}-0.npz")
            q = branch["poses"][pick]
            rng = np.random.default_rng([7981, i, pick, seed])
            states = [
                links.measure(s, q, f, keep=True)[1]
                for f in [None] + [links.gust(rng) for _ in range(3)]
            ]
            base, g = q[-1], branch["centers"][pick]
        reply = edge_set(i, pick, states, base, g, depth, seed)
        tmp = path.with_suffix(".partial.npz")
        np.savez(tmp, **reply)
        tmp.replace(path)
    with np.load(path) as t:
        return [int(t["calls"]), len(t["poses"]), float(t["cov"]), float(t["score"])]


def run(depth=2, workers=3, seed=30070):
    folder = ASSETS / f"graph{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    tic = time.perf_counter()
    if depth == 2:
        z = roots()
        np.savez(folder / "roots.npz", **z)
    else:
        z = np.load(folder / "roots.npz")
    tasks = []
    for i in range(len(z["ids"])):
        m = 1 if depth == 2 else len(np.load(folder / f"2-{i}-0.npz")["poses"])
        tasks.extend((i, j, depth, seed, folder) for j in range(m))
    print(depth, len(tasks), "parents", flush=True)
    if depth == 2:
        print("root mobility", z["summary"].mean(0).round(2), flush=True)
    out = []
    with ProcessPoolExecutor(max_workers=workers, initializer=links.init) as ex:
        for k, v in enumerate(ex.map(train_one, tasks)):
            out.append(v)
            if k < 4 or (k + 1) % (4 if depth == 2 else 12) == 0 or k + 1 == len(tasks):
                print(
                    k + 1,
                    round(time.perf_counter() - tic, 2),
                    "total",
                    np.sum(out, 0)[:2],
                    "avg",
                    np.mean(out, 0).round(3),
                    flush=True,
                )


if __name__ == "__main__":
    import sys

    run(*map(int, sys.argv[1:]))
