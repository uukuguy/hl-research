"""Explore reorientation after one grasp. This is development-time upper bound analysis."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from grasp import balance
from physics import ASSETS, environment, target_grid


def init():
    global env
    env = environment().unwrapped


def examine(job):
    import mujoco

    p, steps, acts = job
    u = env
    d, m = u.data, u.model
    balance(u, p)
    flag = mujoco.mjtState.mjSTATE_INTEGRATION
    state = np.empty(mujoco.mj_stateSize(m, flag))
    mujoco.mj_getState(m, d, state, flag)
    xyz = d.xpos[u.obj_body_id]
    top = d.site_xpos[u.obj_t_site_id]
    bot = d.site_xpos[u.obj_b_site_id]
    eps = d.site_xpos[u.eps_ball_site_id]
    y = np.empty((len(acts), 20, 4))
    for i, row in enumerate(acts):
        mujoco.mj_setState(m, d, state, flag)
        for a, n in zip(row, steps, strict=True):
            d.ctrl[:] = u.act_mean + a * u.act_rng
            mujoco.mj_step(m, d, nstep=n * 5)
        for s in y[i]:
            mujoco.mj_step(m, d, nstep=5)
            s[:3] = (top - bot) / u.pen_length
            s[3] = np.linalg.norm(xyz - eps)
    return y


def test(workers=2, n=384):
    from search import progress

    rng = np.random.default_rng(4651)
    z = np.load(ASSETS / "grasp.npz")
    ids = [1269, 1732, 2208, 2525, 4576, 4248, 1387, 3004]
    steps = [12, 58]
    grid = target_grid(21)
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as ex:
        for idx in ids:
            i = np.where(z["ids"] == idx)[0][0]
            p = z["p"][i] / 127
            scale = rng.uniform(0.12, 1.55, (n, 1, 1))
            a = p[2] + scale * rng.normal(size=(n, 2, 24))
            a[::2, 0] = a[::2, 1]
            a = np.clip(a, -1, 1)
            y = np.concatenate(
                list(ex.map(examine, [(p, steps, x) for x in np.array_split(a, 12)]))
            )
            np.savez(ASSETS / f"branch{idx}.npz", actions=a, y=y, p=p)
            print(idx, progress(y, grid), flush=True)


if __name__ == "__main__":
    test()
