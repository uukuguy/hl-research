"""Compact a set of three-pose, two-level scripts. Equidistant merit rule at runtime."""

import time

import numpy as np
from physics import ASSETS, target_grid


def centers(q):
    a, b = np.asarray(q, dtype=float).T / 112
    return np.column_stack((np.sin(b), -np.sin(a) * np.cos(b), np.cos(a) * np.cos(b)))


def decode(blob):
    if not len(blob) or len(blob) % 11:
        raise ValueError("expected 11 bytes per script")
    table = np.frombuffer(blob, np.uint8).reshape(-1, 11)
    goals = centers(table[:, :2].view(np.int8))
    actions = (2.0 * np.unpackbits(table[:, 2:], axis=1, bitorder="little") - 1.0).reshape(
        -1, 3, 24
    )
    return goals, actions


def control(blob):
    c, p = decode(blob)
    index, prev = 0, None

    def act(o, t):
        nonlocal index, prev
        g = o[36:39]
        if t == 0 or np.linalg.norm(g - prev) > 0.001:
            index = int(np.argmax(c @ g))
            prev = g.copy()
        return p[index, 0 if t < 9 else 1 if t < 25 else 2]

    return act


def prepare(z, threshold=0.0095):
    x = z["trajectories"]
    y = x[:, -50:]
    s = y[:, :, :3].mean(1)
    angles = np.c_[np.arctan2(-s[:, 1], s[:, 2]), np.arcsin(s[:, 0].clip(-1, 1))]
    q = np.rint(angles * 112).clip(-127, 127).astype(np.int8)
    c = centers(q)
    radius = np.linalg.norm(y[:, :, :3] - c[:, None], axis=2).max(1)
    speed = ((np.sum(x[:, :, :3] * c[:, None], axis=2) > 0.959) & (x[:, :, 3] < 0.075)).mean(1)
    ok = (radius <= threshold) & (y[:, :, 3].max(1) < 0.07495)
    # Deduplicate quantized centers, preferring fast, compact grasps.
    order = np.argsort(-speed + 5 * radius)
    choices = order[ok[order]]
    _, ii = np.unique(q[choices], axis=0, return_index=True)
    ids = choices[ii]
    return q[ids], c[ids], radius[ids], speed[ids], ids


def encode(q, p):
    assert np.all(abs(p) == 127)
    return np.column_stack(
        (q.view(np.uint8), np.packbits(p.reshape(len(q), 72) > 0, axis=1, bitorder="little"))
    ).tobytes()


def greedy(mask, rng):
    left = np.ones(len(mask), bool)
    ids = []
    while left.any():
        count = mask[left].sum(0)
        if count.max() == 0:
            raise ValueError("no solution")
        idx = np.argmax(count * rng.uniform(0.9, 1.08, len(count)))
        ids.append(idx)
        left &= ~mask[:, idx]
    return np.array(ids)


def search(z, rounds=22, limit=14, threshold=0.0095):
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csc_matrix
    from scipy.spatial import cKDTree

    q, c, r, fast, idx = prepare(z, threshold)
    g = target_grid(301)
    x = target_grid(23)
    rng = np.random.default_rng(6091)
    cutoff = np.sqrt(0.1) - threshold - np.sqrt(2) / 300 - 0.0004
    tic = time.perf_counter()
    best = 1e5
    history = []
    for i in range(rounds):
        mask = (x @ c.T) > (1 - cutoff**2 / 2)
        # Use a succession of short mixed-integer set covers. A dense angular net
        # identifies uncovered witnesses and yields the next constraints.
        cost = 1 + 0.012 * (1 - fast) + 0.003 * r / threshold
        fit = milp(
            cost,
            integrality=1,
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(csc_matrix(mask, dtype=float), 1, np.inf),
            options={"time_limit": limit, "mip_rel_gap": 0.025, "presolve": True},
        )
        if fit.x is None:
            ids = min([greedy(mask, rng) for _ in range(16)], key=lambda a: len(a))
        else:
            ids = np.where(fit.x > 0.5)[0]
        d, _near = cKDTree(c[ids]).query(g)
        bad = d > cutoff
        margin = d.max() + np.sqrt(2) / 300 + r[ids].max()
        score = len(ids) + margin + 0.1 * (1 - np.mean(fast[ids]))
        print(
            i,
            round(time.perf_counter() - tic, 1),
            len(x),
            len(ids),
            int(bad.sum()),
            round(margin, 5),
            round(fast[ids].mean(), 3),
            flush=True,
        )
        history.append(idx[ids])
        if margin < np.sqrt(0.1) and score < best:
            payload = encode(q[ids], z["policies"][idx[ids]])
            (ASSETS / "pocket.bin").write_bytes(payload)
            np.savez(ASSETS / "pocket-ref.npz", index=idx[ids], margin=margin)
            best = score
            if len(ids) <= 20:
                break
        if not bad.any():
            cutoff -= 0.001
        else:
            # Select well-separated cutting points, not an entire raster iteration.
            subset = []
            for j in np.argsort(-d):
                if d[j] <= cutoff or len(subset) >= 160:
                    break
                if not subset or np.max(g[subset] @ g[j]) < 0.9996:
                    subset.append(j)
            x = np.concatenate([x, g[subset]])
        np.savez(ASSETS / "pocket-history.npz", *history)


if __name__ == "__main__":
    search(np.load(ASSETS / "bits.npz"))
