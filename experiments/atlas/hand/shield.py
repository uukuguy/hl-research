"""Stress-test one-bit movements. Re-select a small, geometrically covering robust library."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from physics import ASSETS, target_grid
from repertoire import candidates, decode
from resilience import evaluate, init


def risk(db, y):
    c, _, _ = decode(db.tobytes())
    spread = np.linalg.norm(y[:, :, :, :3] - c[:, None, None, :], axis=-1).max(2)
    gap = y[:, :, :, 3].max(2)
    disp = np.minimum(0.56, spread) + np.maximum(0, np.minimum(gap, 0.11) - 0.063) * 3
    disp[gap >= 0.075] = 0.8
    return 0.66 * disp.mean(1) + 0.18 * np.quantile(disp, 0.85, axis=1) + 0.16 * disp.max(1)


def select(db, y, n=17, k=3):
    c, r, _ = decode(db.tobytes())
    grid = target_grid(n)
    d = np.linalg.norm(grid[:, None] - c[None], axis=-1)
    score = d + r[None] + 1.28 * risk(db, y)[None]
    return np.unique(score.argsort(1)[:, :k])


def measure(workers=1):
    z = np.load(ASSETS / "bits.npz")
    db, fast = candidates(z["policies"], z["trajectories"])
    c, r, _ = decode(db.tobytes())
    keep = (r <= 4 / 640) & (c[:, 2] > 0.19) & (fast >= 118)
    db, fast = db[keep], fast[keep]
    # One representative per quantized angular cell. First test four shifts,
    # use an independent, larger set only on the survivors.
    q = np.rint(c[keep, :2] * 18).astype(int)
    indices = np.unique(q[np.argsort(-fast)], axis=0, return_index=True)[1]
    pick = np.argsort(-fast)[indices]
    db, fast = db[pick], fast[pick]
    print("candidates", len(db), flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        y = evaluate(pool, db, 466000, 4)
        np.savez(ASSETS / "shield0.npz", db=db, fast=fast, y=y)
        pick = select(db, y, 15, 3)
        db, fast, y = db[pick], fast[pick], y[pick]
        print("survivors", len(db), flush=True)
        other = evaluate(pool, db, 466004, 12)
        np.savez(ASSETS / "shield.npz", db=db, fast=fast, y=np.concatenate((y, other), axis=1))


if __name__ == "__main__":
    import sys

    measure(*map(int, sys.argv[1:]))
