"""Search for a local corrector. Cache the early trajectory only in the development lab."""

import ctypes as ct
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hand"))
import arena
import graph
import links
from physics import ASSETS

BEGIN = 44
STRIDE = 5
# Each row is (gain 1, gain 2, orientation dead-zone, center dead-zone,
# center gain, max movement, leakage, step limit, first consultation).
START = [
    [0, 0, 0.20, 0.060, 0, 0, 0, 0.02, 70],
    [0.20, 0.18, 0.185, 0.060, 17, 0.27, 0.024, 0.034, 70],
    [0.42, 0.33, 0.22, 0.064, 35, 0.34, 0.016, 0.043, 70],
    [0.55, 0.43, 0.23, 0.065, 30, 0.40, 0.012, 0.062, 90],
    [0.34, 0.35, 0.165, 0.056, 25, 0.45, 0.008, 0.045, 50],
    [0.52, 0.51, 0.14, 0.051, 38, 0.47, 0.012, 0.078, 55],
    [0.4, 0.34, 0.24, 0.060, 41, 0.33, 0.018, 0.051, 55],
    [0.20, 0.25, 0.21, 0.065, 24, 0.40, 0, 0.033, 50],
]


def compile_helper():
    entry = HERE.parent / "hand/cpu/entry.h"
    temp = ASSETS / "wrist.c"
    temp.write_text(entry.read_text() + "\n" + (HERE / "formula.h").read_text())
    subprocess.run(
        [
            "cc",
            "-O3",
            "-ffp-contract=off",
            "-shared",
            "-fPIC",
            str(temp),
            "-o",
            str(temp.with_suffix(".so")),
            "-lm",
        ],
        check=True,
    )


def init():
    global ctl, adjust, u, model, data, targets, history
    links.init()
    ctl = graph.policy((ASSETS / "plan.bin").read_bytes())
    u = links.world
    model, data = u.model, u.data
    adjust = ct.CDLL(str(ASSETS / "wrist.so")).correct
    adjust.argtypes = [np.ctypeslib.ndpointer(np.float64, flags="C_CONTIGUOUS")] * 4
    adjust.restype = None
    history = {}
    targets = {}


def start_scene(seed, mode):
    # Only the already executed part is cached. A new rollout always integrates
    # again after any intervention. A fresh reset seed never appears in training.
    if (seed, mode) in history:
        return history[seed, mode]
    o, _ = u.reset(seed=seed)
    angles, forces, _ = arena.scenario(seed, mode)
    cmd = np.rint(127 * np.stack([ctl(o, j) for j in (0, 9, 25)])).astype(np.int8)
    s = links.ready(cmd)
    o = arena.retarget(u, angles[1])
    cmd = np.rint(127 * np.stack([ctl(o, j) for j in (150, 162)])).astype(np.int8)
    nz = np.flatnonzero((forces[150:300] != 0).any(1))
    gust = (nz[0], *forces[150 + nz[0], :2]) if nz.size else None
    second, s = links.measure(s, cmd, gust, keep=True)
    o = arena.retarget(u, angles[2])
    a, b = ctl(o, 300), ctl(o, 312)
    data.ctrl[:] = u.act_mean + u.act_rng * a
    links.mj.mj_step(model, data, nstep=5 * 12)
    data.ctrl[:] = u.act_mean + u.act_rng * b
    forces = forces[300:].copy()
    advance(12, BEGIN, forces)
    history[seed, mode] = (links.save(), angles[2], forces, b, second)
    return history[seed, mode]


def advance(a, b, forces):
    f = forces[a:b]
    if len(f) == 0:
        return
    if not f.any():
        data.xfrc_applied[u.obj_body_id, :3] = 0.0
        links.mj.mj_step(model, data, nstep=(b - a) * 5)
    else:
        for force in f:
            data.xfrc_applied[u.obj_body_id, :3] = force
            links.mj.mj_step(model, data, nstep=5)


def test_one(scene, g):
    s, angles, forces, b, _ = scene
    links.restore(s)
    o = arena.retarget(u, angles)
    delta = np.zeros(2)
    t = int(g[-1])
    assert BEGIN < t < 125 and t % STRIDE == 0
    advance(BEGIN, t, forces)
    worst = 0.0
    gap = 0.0
    top = data.site_xpos[u.obj_t_site_id]
    bottom = data.site_xpos[u.obj_b_site_id]
    xyz = data.xpos[u.obj_body_id]
    eps = data.site_xpos[u.eps_ball_site_id]
    goal = o[36:39]
    while t < 150:
        act = b.copy()
        adjust(delta, u._get_obs(), act, g)
        data.ctrl[:] = u.act_mean + u.act_rng * act
        if t < 130:
            advance(t, t + STRIDE, forces)
        else:
            for _ in range(STRIDE):
                links.mj.mj_step(model, data, nstep=5)
                worst = max(worst, float(np.linalg.norm((top - bottom) / u.pen_length - goal)))
                gap = max(gap, float(np.linalg.norm(xyz - eps)))
        t += STRIDE
    return worst, gap


def evaluate(job):
    seed, mode, params = job
    scene = start_scene(seed, mode)
    return np.array([test_one(scene, g) for g in params])


def scores(v):
    err, gap = v[:, :, 0], v[:, :, 1]
    ok = (err < np.sqrt(0.1)) & (gap < 0.075)
    quality = 1.0 - np.clip(np.maximum(err / np.sqrt(0.1), gap / 0.075) - 0.65, 0, 1)
    return 0.78 * ok.mean(0) + 0.22 * quality.mean(0), ok.sum(0)


def measure(pool, params, n, start):
    g = np.asarray(params, float)
    t = time.monotonic()
    y = np.stack(
        list(pool.map(evaluate, ((start + i, ("push", "switch")[i % 2], g) for i in range(n))))
    )
    score, passed = scores(y)
    print(
        "n",
        n,
        "time",
        round(time.monotonic() - t, 1),
        "passed",
        passed,
        "quality",
        score.round(4),
        flush=True,
    )
    for label, sub in [("push", y[::2]), ("switch", y[1::2])]:
        print(label, scores(sub)[1], flush=True)
    return y, score


def main(workers):
    compile_helper()
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        z, s = measure(pool, START, 180, 619083)
        np.savez(ASSETS / "wrist-first.npz", parameters=START, outcomes=z, scores=s)
        print("best", START[s.argmax()], flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
