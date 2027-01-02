"""AdroitHandPen-v2 offline measurements for policy synthesis. Always evaluate via Gym."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ASSETS = Path(
    os.environ.get("ATLAS_STORAGE") or Path(__file__).resolve().parents[3] / "data" / "atlas"
)
LENGTH = 200
LIMIT = 127


def environment(**kwargs):
    import gymnasium as gym
    import gymnasium_robotics as robotics

    gym.register_envs(robotics)
    return gym.make("AdroitHandPen-v2", **kwargs)


def target_grid(n):
    a, b = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    return np.stack((np.sin(b), -np.sin(a) * np.cos(b), np.cos(a) * np.cos(b)), axis=-1).reshape(
        -1, 3
    )


def quantized(a):
    return np.clip(np.round(a * LIMIT), -LIMIT, LIMIT).astype(np.int8)


def init():
    global world
    world = environment().unwrapped
    world.reset(seed=222)


def actions(policy):
    q = np.asarray(policy, dtype=float).reshape(-1, 24) / LIMIT
    return q


def rollout(job):
    import mujoco

    policy, segments, stages = job
    u = world
    u.reset(seed=222)
    points = actions(policy)
    data, model = u.data, u.model
    pos = data.xpos[u.obj_body_id]
    top = data.site_xpos[u.obj_t_site_id]
    bottom = data.site_xpos[u.obj_b_site_id]
    eps = data.site_xpos[u.eps_ball_site_id]
    out = np.empty((stages, 4), np.float32)
    j = 0
    for i in range(stages):
        if i == segments[j]:
            data.ctrl[:] = u.act_mean + points[j] * u.act_rng
            if j + 1 < len(segments):
                j += 1
        mujoco.mj_step(model, data, nstep=u.frame_skip)
        out[i, :3] = (top - bottom) / u.pen_length
        out[i, 3] = np.linalg.norm(pos - eps)
    return out


def batch(executor, policies, segments=(0,), stages=LENGTH):
    return np.array(
        list(executor.map(rollout, ((p, segments, stages) for p in policies), chunksize=3))
    )


def pool(workers=3):
    return ProcessPoolExecutor(max_workers=workers, initializer=init)


def initial(count, seed):
    rng = np.random.default_rng(seed)
    return quantized(rng.uniform(-1, 1, (count, 24)))


def describe(y):
    dirs = y[:, -50:, :3].mean(1)
    good = y[:, -50:, 3].max(1) < 0.075
    base = dirs[good]
    print(len(y), "stable center", good.sum(), "range", base.min(0), base.max(0))
    grid = target_grid(31)
    dots = base @ grid.T
    print(
        "nearest mean dot > .95",
        (dots.max(0) > 0.95).mean(),
        "mean",
        dots.max(0).mean(),
        "worst",
        dots.max(0).min(),
    )


if __name__ == "__main__":
    import time

    t = time.perf_counter()
    ps = initial(480, 151)
    with pool() as ex:
        ys = batch(ex, ps)
    print("seconds", time.perf_counter() - t)
    describe(ys)
    np.savez_compressed(ASSETS / "initial.npz", policies=ps, trajectories=ys)
