"""Use *paired development perturbations* to retain stable grasps in a compact library."""

import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from arena import scenario
from physics import ASSETS, environment, target_grid
from repertoire import candidates, decode


def init():
    global env
    env = environment().unwrapped


def run(job):
    import mujoco

    pose, delta = job
    u = env
    u.reset(seed=222)
    m, d = u.model, u.data
    ctrl = u.act_mean + np.clip(pose + delta, -1, 1) * u.act_rng
    for i, steps in enumerate([9, 16, 125]):
        d.ctrl[:] = ctrl[i]
        mujoco.mj_step(m, d, nstep=u.frame_skip * steps)
    top = d.site_xpos[u.obj_t_site_id]
    end = d.site_xpos[u.obj_b_site_id]
    pos = d.xpos[u.obj_body_id]
    anchor = d.site_xpos[u.eps_ball_site_id]
    tail = np.empty((50, 4))
    for row in tail:
        mujoco.mj_step(m, d, nstep=u.frame_skip)
        row[:3] = (top - end) / u.pen_length
        row[3] = np.linalg.norm(pos - anchor)
    return tail


def evaluate(pool, db, start, count):
    _, _, poses = decode(db.tobytes())
    delta = [scenario(i, "bias")[2] for i in range(start, start + count)]
    t = time.perf_counter()
    results = list(pool.map(run, ((p, b) for p in poses for b in delta), chunksize=4))
    print("perturbations", start, len(poses), count, round(time.perf_counter() - t, 2), flush=True)
    return np.array(results).reshape(len(db), count, 50, 4)


def priority(db, traces, fast, n=15, k=2):
    g = target_grid(n)
    c, r, _ = decode(db.tobytes())
    margin = np.linalg.norm(g[:, None] - c[None], axis=2) + r - (fast - 130) * 0.00052
    if traces is not None:
        radii = np.linalg.norm(traces[:, :, :, :3] - c[:, None, None, :], axis=-1).max(2)
        radii[traces[:, :, :, 3].max(2) >= 0.07495] = 2
        margin += np.mean(np.minimum(0.52, radii), axis=1) + 0.5 * np.minimum(0.32, radii.max(1))
    return np.unique(np.argsort(margin, axis=1)[:, :k])


def build(workers=3):
    z = np.load(ASSETS / "exploration.npz")
    db, fast = candidates(z["policies"], z["trajectories"])
    pick = priority(db, None, fast, 17, 3)
    db, fast = db[pick], fast[pick]
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        y = evaluate(pool, db, 444000, 4)
        np.savez(ASSETS / "stability0.npz", db=db, fast=fast, y=y)
        keep = priority(db, y, fast, 13, 2)
        db, fast, y = db[keep], fast[keep], y[keep]
        x = evaluate(pool, db, 444004, 12)
        np.savez(ASSETS / "stability.npz", db=db, fast=fast, y=np.concatenate((y, x), axis=1))


def compile_db(path, max_rows=40, cover=True, separate=True):
    z = np.load(path)
    db, fast, y = z["db"], z["fast"], z["y"]
    c, r, _ = decode(db.tobytes())
    radii = np.linalg.norm(y[:, :, :, :3] - c[:, None, None, :], axis=-1).max(2)
    radii[y[:, :, :, 3].max(2) >= 0.07495] = 2
    # Penalize unstable candidates in the same units as a displacement on the unit sphere.
    extra = np.minimum(0.40, radii).mean(1) + 0.5 * np.minimum(0.29, radii.max(1))
    db[:, 3] = (
        np.maximum(1, np.ceil(640 * (r + extra * 0.65))).clip(1, 255).astype(np.uint8).view(np.int8)
    )
    _, charge, _ = decode(db.tobytes())
    grid = target_grid(61)
    reach = np.linalg.norm(c[:, None] - grid[None], axis=2)
    nominal = reach + r[:, None] < 0.298
    covers = (reach + charge[:, None] < 0.285) & nominal
    best = np.full(len(grid), 10.0)
    chosen = []
    for _ in range(max_rows):
        improvement = np.minimum(best, 0.37) - (reach + charge[:, None])
        improve = np.maximum(0, improvement)
        new = np.sum(covers & (best[None] >= 0.285), axis=1)
        rank = (1.7 * improve.sum(1) + 0.10 * new) * (1 + fast / 500)
        i = int(np.argmax(rank))
        if rank[i] <= 0:
            break
        chosen.append(i)
        best = np.minimum(best, reach[i] + charge[i])
    output = db[chosen].copy()
    charges = output[:, 3].view(np.uint8).copy()
    if separate:
        # Eligibility is determined by nominal dispersion alone.
        output[:, 3] = np.rint(r[chosen] * 640).astype(np.uint8).view(np.int8)
    table = output.tobytes()
    if cover:
        # Patch holes using the original trajectories. Keep their radius conservative,
        # so their unmeasured robustness never overrides a good, tested alternative.
        g = target_grid(151)
        lim = np.sqrt(0.1) - np.sqrt(2) / 150 - 1e-5
        fallback = (ASSETS / "exploration.bin").read_bytes()
        by_axis = lambda a: np.linalg.norm(a[:, None] - g[None], axis=2)
        x, r, _ = decode(fallback)
        gap = by_axis(x)
        nominal_radius = decode(table)[1]
        missing = np.min(by_axis(c[chosen]) + nominal_radius[:, None], 0) >= lim
        while missing.any():
            counts = (gap[:, missing] + r[:, None] < lim).sum(1)
            i = int(counts.argmax())
            assert counts[i] > 0
            hit = missing & (gap[i] + r[i] < lim)
            row = bytearray(fallback[i * 76 : (i + 1) * 76])
            if separate:
                charges = np.append(charges, np.uint8(255))
            else:
                row[3] = max(row[3], int(np.floor((lim - gap[i, hit].max()) * 640)))
            table += row
            missing[hit] = False
    print(
        "compiled",
        len(table) // 76,
        "margins before repair",
        np.percentile(best, [10, 50, 90, 100]),
    )
    return table + charges.tobytes() if separate else table


def table_only(raw):
    if not raw or len(raw) % 77:
        raise ValueError("bad table size")
    return raw[: len(raw) // 77 * 76]


def select(raw, follow=False):
    table = table_only(raw)
    c, r, poses = decode(table)
    charges = np.frombuffer(raw[len(table) :], np.uint8) / 640
    prev = None
    index = 0

    def policy(o, t):
        nonlocal prev, index
        g = o[36:39]
        if not t or (follow and np.linalg.norm(g - prev) > 0.001):
            d = np.linalg.norm(c - g, axis=1)
            admissible = d + r < np.sqrt(0.1)
            rank = np.where(admissible, d + charges, 3 + d + r)
            index = int(np.argmin(rank))
            prev = g.copy()
        return poses[index, 0 if t < 9 else 1 if t < 25 else 2]

    return policy


if __name__ == "__main__":
    import sys

    from coverage import verify

    if "compile" not in sys.argv:
        build()
    table = compile_db(ASSETS / "stability.npz")
    (ASSETS / "stable.bin").write_bytes(table)
    print(json.dumps(verify(table_only(table))))
