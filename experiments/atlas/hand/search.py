"""Quality-diversity search. One rollout can improve many directions, no online simulation."""

import time

import numpy as np
from physics import ASSETS, LIMIT, batch, pool, target_grid


def quality(y, grid):
    tail = y[:, -50:]
    center = tail[:, :, :3].mean(1)
    dispersion = np.linalg.norm(tail[:, :, :3] - center[:, None], axis=2).max(1)
    too_far = tail[:, :, 3].max(1)
    # Explore angular sectors using the final 50 frames and a graded penalty for poor grips.
    penalty = dispersion * 0.185 + np.maximum(too_far - 0.063, 0) * 3.2
    fast = y[:, 25:150:8, :3].mean(1)
    return ((0.97 * center + 0.03 * fast) @ grid.T - penalty[:, None]).astype(np.float32)


def progress(y, grid):
    ok = np.max(y[:, -50:, 3], axis=1) < 0.075
    dots = np.zeros(len(grid)) - 1
    for points in np.array_split(y[ok, -50:, :3], max(1, int(ok.sum()) // 80)):
        if len(points):
            dots = np.maximum(dots, (points @ grid.T).min(axis=1).max(axis=0))
    return dict(
        n=len(y),
        hold=int(ok.sum()),
        reachable=int((dots > 0.95).sum()),
        total=len(grid),
        worst=round(float(dots.min()), 3),
        average=round(float(dots.mean()), 4),
    )


def mutate(rng, ps, scores, size):
    # Pick best programs in different goal cells, deliberately sample weak regions.
    worst = scores.max(0)
    w = 0.25 + np.maximum(0.992 - worst, 0) ** 0.5
    cols = rng.choice(len(w), size, p=w / w.sum())
    mothers = []
    for col in cols:
        rank = int(min(rng.geometric(0.36) - 1, 16))
        mothers.append(np.argpartition(-scores[:, col], rank)[rank])
    parent = ps[mothers].astype(float)
    nstages = parent.shape[1]
    for i, row in enumerate(parent):
        coin = rng.random()
        if coin < 0.09:
            row[:] = rng.uniform(-LIMIT, LIMIT, row.shape)
        elif coin < 0.23:
            other = ps[rng.choice(mothers)]
            keep = rng.random(row.shape) > 0.65
            row[keep] = other[keep]
        elif coin < 0.31:
            row[rng.integers(nstages)] = row[rng.integers(nstages)]
        elif coin < 0.45:
            delta = row - ps[rng.choice(mothers)]
            row += rng.uniform(-0.6, 0.5) * delta
        scale = np.exp(rng.uniform(np.log(3), np.log(83)))
        mask = rng.random(row.shape) < rng.uniform(0.12, 0.98)
        if rng.random() < 0.23:
            mask[rng.integers(nstages)] = False
        row += rng.normal(size=row.shape) * scale * mask
    return np.round(parent).clip(-LIMIT, LIMIT).astype(np.int8)


def run(path, rounds=45, size=120, seed=1518):
    rng = np.random.default_rng(seed)
    initial = np.load(ASSETS / "initial.npz")
    stages = (0, 9, 25)
    ps = np.repeat(initial["policies"][:, None], len(stages), axis=1)
    y = initial["trajectories"]
    grid = target_grid(21)
    scores = quality(y, grid)
    t = time.perf_counter()
    with pool() as engine:
        for r in range(rounds + 1):
            if r % 3 == 0 or r == rounds:
                print(r, int(time.perf_counter() - t), progress(y, grid), flush=True)
                tmp = path.with_suffix(".tmp.npz")
                np.savez(tmp, policies=ps, trajectories=y, stages=stages)
                tmp.replace(path)
            if r == rounds:
                break
            proposed = mutate(rng, ps, scores, size)
            newy = batch(engine, proposed, stages)
            ps = np.concatenate((ps, proposed))
            y = np.concatenate((y, newy))
            scores = np.concatenate((scores, quality(newy, grid)))


if __name__ == "__main__":
    run(ASSETS / "exploration.npz")
