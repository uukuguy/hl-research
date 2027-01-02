"""Improve undercovered directions with paired physical perturbations, development only."""

import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from probe import ASSETS, decode, design, init, rollout, target_grid


def evaluate(job):
    action, goal, order = job
    # Race challengers against a few hard conditions before paying for all nine.
    conditions = [(0.0, 0.0, 1.0, 0.0)] + design()
    out = np.zeros((len(conditions), 5))
    for j, k in enumerate(order):
        y = rollout(action / 127, conditions[k])
        out[k] = y
        err = np.linalg.norm(goal - y[:3]) + y[3]
        if j == 0 and (err > 0.65 or y[4] >= 0.07488 or y[3] > 0.09):
            return j + 1, None
        if j in (1, 2) and (err > 0.82 or y[4] >= 0.094):
            return j + 1, None
    return len(order), out


def score(y, grid):
    d = np.linalg.norm(y[:, :, None, :3] - grid[None, None], axis=3) + y[:, :, 3, None]
    violation = np.maximum(0, y[:, :, 4] - 0.063) * 4 + 0.22 * (y[:, :, 4] >= 0.0749)
    error = np.minimum(1.18, d + violation[:, :, None])
    # Penalize tail risk and centered poses that are stable but slow to converge.
    worst = np.partition(error, -2, axis=1)[:, -2:, :].mean(1)
    return 0.43 * error.mean(1) + 0.47 * worst + 0.10 * error[:, 0]


def propose(rng, ps, loss, grid, n):
    best = loss.min(0)
    weights = 0.012 + np.clip(best - 0.085, 0, 0.5) ** 1.8
    targets = rng.choice(len(grid), size=n, p=weights / weights.sum())
    out = []
    for j in targets:
        rank = min(14, int(rng.geometric(0.39)) - 1)
        top = np.argpartition(loss[:, j], 15)[:16]
        parents = top[np.argsort(loss[top, j])]
        p = ps[parents[rank]].astype(float)
        choice = rng.random()
        if choice < 0.16:
            q = ps[rng.choice(parents[:6])]
            k = rng.integers(3)
            p[k] = q[k]
        elif choice < 0.34:
            # Soften the launch or one of the later poses, to avoid tight impact timing.
            p[rng.integers(3)] *= rng.uniform(0.5, 0.97)
        elif choice < 0.49:
            q = ps[rng.choice(parents[:7])].astype(float)
            mask = rng.random((3, 24)) < rng.uniform(0.15, 0.67)
            p[mask] += rng.uniform(-0.45, 0.83) * (q[mask] - p[mask])
        elif choice < 0.58:
            p[1] = 0.5 * (p[0] + p[2])
        s = np.exp(rng.uniform(np.log(2), np.log(44)))
        noise = rng.normal(size=p.shape) * s * (rng.random(p.shape) < rng.uniform(0.08, 0.86))
        if rng.random() < 0.48:
            noise[rng.integers(3)] = 0.0
        child = (p + noise).round().clip(-127, 127).astype(np.int8)
        tests = np.r_[0, rng.permutation(np.arange(3, 9)), 1, 2]
        out.append((child, grid[j], tests))
    return out


def summary(y, grid):
    d = np.linalg.norm(y[:, :, None, :3] - grid[None, None], axis=3) + y[:, :, 3, None]
    good = (d < 0.308) & (y[:, :, 4, None] < 0.0749)
    return int(np.sum(good.all(1).any(0)))


def run(workers=1, rounds=34, size=72):
    baseline = np.load(ASSETS / "robust-probe.npz")
    c, r, p = decode(baseline["db"].tobytes())
    # A conservative nominal radius from the quantized archive. Gap penalties during
    # mutation refer to new trajectories; nominal eligibility is known for old ones.
    ref = np.c_[c, r, np.full(len(c), 0.063)]
    data = np.concatenate((ref[:, None], baseline["outcome"]), axis=1)
    ps = np.rint(p * 127).astype(np.int8)
    rng = np.random.default_rng(95113)
    grid = target_grid(19)
    loss = score(data, grid)
    initial = len(ps)
    start = time.monotonic()
    history = []
    calls = 0
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        for k in range(rounds + 1):
            log = [
                k,
                k * size,
                len(ps) - initial,
                calls,
                summary(data, grid),
                float(loss.min(0).mean()),
            ]
            print(round(time.monotonic() - start, 2), log, flush=True)
            history.append(log)
            np.savez(
                ASSETS / "improved-actions.npz",
                gestures=ps[initial:],
                probes=data[initial:],
                history=history,
            )
            if k == rounds:
                break
            tasks = propose(rng, ps, loss, grid, size)
            accepted = []
            outcomes = []
            for (candidate, _, _), (n, result) in zip(
                tasks, pool.map(evaluate, tasks), strict=True
            ):
                calls += n
                if result is not None:
                    accepted.append(candidate)
                    outcomes.append(result)
            if outcomes:
                ps = np.concatenate([ps, accepted])
                data = np.concatenate([data, outcomes])
                loss = np.vstack((loss, score(np.array(outcomes), grid)))


if __name__ == "__main__":
    import sys

    run(*map(int, sys.argv[1:]))
