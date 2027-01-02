"""Pack an angle to motion index. Exactly 4 header bytes and 24 bytes per pose."""

import numpy as np
from physics import ASSETS, target_grid


def decode(table):
    table = np.frombuffer(table, np.int8).reshape(-1, 76)
    centers = table[:, :3].astype(float) / 127
    radii = table[:, 3].view(np.uint8).astype(float) / 640
    poses = table[:, 4:].reshape(-1, 3, 24).astype(float) / 127
    return centers, radii, poses


def selector(table, follow=False):
    centers, radii, poses = decode(table)
    index = 0
    prev = None

    def policy(o, t):
        nonlocal index, prev
        g = o[36:39]
        if t == 0 or (follow and np.linalg.norm(g - prev) > 0.001):
            margin = np.linalg.norm(centers - g, axis=1) + radii
            index = int(margin.argmin())
            prev = g.copy()
        return poses[index, 0 if t < 9 else 1 if t < 25 else 2]

    return policy


def candidates(ps, y):
    # Radius is measured around the *stored*, quantized center.
    tail = y[:, -50:, :]
    heading = tail[:, :, :3].mean(1)
    heading = heading / np.maximum(1e-7, np.linalg.norm(heading, axis=1, keepdims=True))
    q = np.round(heading * 127).astype(np.int8)
    r = np.ceil(640 * np.linalg.norm(tail[:, :, :3] - q[:, None, :] / 127, axis=2).max(1) + 1.0e-4)
    ok = (r < 195) & (tail[:, :, 3].max(1) < 0.0749)
    if ps.ndim == 2:
        ps = ps[:, None]
    if ps.shape[1] == 1:
        ps = np.repeat(ps, 3, axis=1)
    combined = np.concatenate(
        [q[ok], r[ok, None].astype(np.uint8).view(np.int8), ps[ok].reshape(ok.sum(), 72)], 1
    )
    # Prefer motions which acquire their own heading quickly.
    good = ((y[ok, :, :3] * (q[ok, None, :] / 127)).sum(-1) > 0.96) & (y[ok, :, 3] < 0.075)
    return combined, good.sum(1)


def pack(ps, y, n=61, slack=0.017, max_size=128):
    pool, nfast = candidates(ps, y)
    c, r, _ = decode(pool.tobytes())
    grid = target_grid(n)
    reach = np.sqrt(0.1) - slack - r
    covers = (2 * c @ grid.T > (np.sum(c * c, 1) + 1 - reach * reach)[:, None]) & (
        reach[:, None] > 0
    )
    chosen = []
    gain = covers.sum(1)
    left = np.ones(len(grid), bool)
    while gain.max() > 0 and len(chosen) < max_size:
        i = int((gain * (0.4 + nfast / 200)).argmax())
        chosen.append(i)
        newly = left & covers[i]
        gain -= covers[:, newly].sum(1)
        left[newly] = False
    return pool[chosen].tobytes(), int(left.sum()), len(grid)


def assess(table, n=151):
    c, r, _ = decode(table)
    g = target_grid(n)
    near = np.sqrt(np.maximum(0, 1 + np.sum(c * c, 1)[:, None] - 2 * c @ g.T)) + r[:, None]
    boundary = np.max(np.min(near, axis=0))
    return dict(
        rows=len(c),
        bytes=len(table),
        worst=round(float(boundary), 6),
        grid_covered=int((near.min(0) < np.sqrt(0.1)).sum()),
        n=len(g),
    )


def compile_one(name):
    z = np.load(ASSETS / (name + ".npz"))
    table, left, n = pack(z["policies"], z["trajectories"])
    (ASSETS / (name + ".bin")).write_bytes(table)
    return dict(name=name, uncovered=left, dev_points=n, **assess(table))


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:] or ["initial", "constant", "random", "exploration"]:
        print(compile_one(name))
