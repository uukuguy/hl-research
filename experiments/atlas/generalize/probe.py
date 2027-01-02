"""Second round. Reopen development only, leave the first round's frozen code intact."""

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hand"))
from physics import ASSETS, environment, target_grid
from repertoire import decode
from shield import risk


def init():
    global u, m, d, mj, base
    import mujoco as mj

    u = environment().unwrapped
    m, d = u.model, u.data
    u.reset(seed=38050)
    rot = np.empty(9)
    mj.mju_quat2Mat(rot, m.body_quat[u.obj_body_id])
    base = (
        u.init_qpos.copy(),
        m.body_mass[u.obj_body_id].item(),
        m.body_inertia[u.obj_body_id].copy(),
        rot.reshape(3, 3).T.copy(),
    )


def prepare(x, y, mult):
    q, mass, inertia, rotate = base
    i = u.obj_body_id
    if m.body_mass[i] != mult * mass:
        m.body_mass[i] = mult * mass
        m.body_inertia[i] = mult * inertia
        mj.mj_setConst(m, d)
    mj.mj_resetData(m, d)
    d.qpos[:] = q
    d.qpos[24:27] += rotate @ np.array([x, y, 0.0])
    mj.mj_forward(m, d)
    p = d.xpos[i] - d.site_xpos[u.eps_ball_site_id]
    assert np.linalg.norm(p - [x, y, 0]) < 1e-9


def rollout(controls, cond):
    x, y, weight, offset = cond
    prepare(x, y, weight)
    cmd = u.act_mean + u.act_rng * np.clip(controls + offset, -1, 1)
    for count, act in zip([9, 16, 125], cmd, strict=True):
        d.ctrl[:] = act
        mj.mj_step(m, d, nstep=count * 5)
    heading = np.empty((50, 3))
    gap = np.empty(50)
    top = d.site_xpos[u.obj_t_site_id]
    bot = d.site_xpos[u.obj_b_site_id]
    center = d.xpos[u.obj_body_id]
    for t in range(50):
        mj.mj_step(m, d, nstep=5)
        heading[t] = (top - bot) / u.pen_length
        gap[t] = np.linalg.norm(center - d.site_xpos[u.eps_ball_site_id])
    centroid = heading.mean(0)
    return [*centroid, np.linalg.norm(heading - centroid, axis=1).max(), gap.max()]


def design(start=525010, phase=0.0, angle_count=6, mixed=0):
    rng = np.random.default_rng(start)
    conditions = []
    if not mixed:
        conditions = [(0, 0, 0.9, 0.0), (0, 0, 1.1, 0.0)]
    for j in range(angle_count):
        phi = phase + 2 * np.pi * j / angle_count
        if mixed:
            offset = rng.uniform(-0.01, 0.01, 24)
            mult = rng.choice([0.9, 1.1])
        else:
            offset = 0.0
            mult = 1.0
        conditions.append((0.002 * np.cos(phi), 0.002 * np.sin(phi), mult, offset))
    return conditions


def sample(item):
    p, conditions = item
    return np.array([rollout(p, cond) for cond in conditions])


def candidate_set():
    rows = []
    for prefix in ("stability", "shield"):
        z = np.load(ASSETS / (prefix + "0.npz"))
        db, bias, fast = z["db"], z["y"], z["fast"]
        # Retain low-risk probes and representatives in sparse regions.
        c, r, _ = decode(db.tobytes())
        grid = target_grid(25)
        charge = risk(db, bias)
        score = (
            np.linalg.norm(c[:, None] - grid, axis=2)
            + r[:, None]
            + charge[:, None] * 1.55
            - 0.0005 * fast[:, None]
        )
        pick = np.unique(np.argsort(score, axis=0)[:3])
        selected = np.union1d(pick, np.where(charge < 0.065)[0])
        rows.append((db[selected], bias[selected], fast[selected]))
    db, y, fast = map(np.concatenate, zip(*rows, strict=True))
    by_row = {bytes(row): i for i, row in enumerate(db)}
    biased = np.full((len(db), 16, 50, 4), np.nan)
    biased[:, :4] = y
    for prefix in ("stability", "shield"):
        z = np.load(ASSETS / (prefix + ".npz"))
        for row, track in zip(z["db"], z["y"], strict=True):
            if bytes(row) in by_row:
                biased[by_row[bytes(row)]] = track
    return db, fast, biased


def probe(ex, actions, conds):
    begin = time.monotonic()
    rows = []
    for i, v in enumerate(ex.map(sample, ((p, conds) for p in actions)), 1):
        rows.append(v)
        if i % 60 == 0 or i == len(actions):
            print(i, len(actions), i * len(conds), round(time.monotonic() - begin, 1), flush=True)
    return np.stack(rows)


def first(workers=1):
    db, fast, bias = candidate_set()
    print("rows", len(db), flush=True)
    _c, _r, gestures = decode(db.tobytes())
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        outcome = probe(pool, gestures, design())
    np.savez(ASSETS / "robust-probe.npz", db=db, fast=fast, bias=bias, outcome=outcome)
    print("sampled", np.mean(outcome[:, :, 4] < 0.075, axis=0), flush=True)


if __name__ == "__main__":
    first(*map(int, sys.argv[1:]))
