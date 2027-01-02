"""Offline experiment design for feedback after a common, verticalizing grasp."""

import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from physics import ASSETS, environment

SETTLE = 60


def init():
    global env
    env = environment().unwrapped


def balance(u, p):
    import mujoco

    u.reset(seed=222)
    for i, frames in enumerate([9, 16, SETTLE - 25]):
        u.data.ctrl[:] = u.act_mean + u.act_rng * p[i]
        mujoco.mj_step(u.model, u.data, nstep=frames * u.frame_skip)


def probe(job):
    import mujoco

    index, p, n = job
    rng = np.random.default_rng([8783, index])
    u = env
    balance(u, p)
    d, m = u.data, u.model
    flag = mujoco.mjtState.mjSTATE_INTEGRATION
    state = np.empty(mujoco.mj_stateSize(m, flag))
    mujoco.mj_getState(m, d, state, flag)

    def measure(a):
        mujoco.mj_setState(m, d, state, flag)
        d.ctrl[:] = u.act_mean + u.act_rng * np.clip(p[2] + a, -1, 1)
        mujoco.mj_step(m, d, nstep=25 * 5)
        o = u._get_obs()
        return np.r_[o[33:36], o[39:42]]

    base = measure(0.0)
    delta = rng.normal(size=(n, 24)) * rng.uniform(0.07, 0.27, size=(n, 1))
    samples = np.array([measure(v) for v in delta])
    return base, delta, samples


def linear(base, delta, y):
    ok = (np.linalg.norm(y[:, 3:], axis=1) < 0.09) & (y[:, 2] > 0.43)
    x = delta[ok]
    b = y[ok] - base
    w = np.linalg.solve(x.T @ x + 0.2 * np.eye(24), x.T @ b)
    return w, float(ok.mean())


def inverse(w, damp=0.045, center=6.0):
    # First two columns control inclination, last three penalize moving the pen.
    h = w[:, [0, 1, 3, 4, 5]].copy()
    h[:, 2:] *= center
    return np.linalg.solve(h.T @ h + damp * np.eye(5), h.T)


def build(workers=2, n=80):
    tic = time.monotonic()
    z = np.load(ASSETS / "exploration.npz")
    p, y = z["policies"], z["trajectories"]
    ids = np.where((y[:, 75:, 2].min(1) > 0.95) & (y[:, 75:, 3].max(1) < 0.060))[0]
    jobs = [(int(i), p[i].astype(float) / 127, n) for i in ids]
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        out = list(pool.map(probe, jobs, chunksize=1))
    b, d, y = map(np.array, zip(*out))
    w, stable = map(np.array, zip(*(linear(*x) for x in out)))
    k = np.array([inverse(x) for x in w])
    ell = np.linalg.svd(k[:, :2] @ w[:, :, :2], compute_uv=False)[:, 1]
    rank = np.argsort(-ell * stable**2)
    np.savez(
        ASSETS / "grasp.npz",
        ids=ids,
        p=p[ids],
        base=b,
        delta=d,
        y=y,
        w=w,
        stable=stable,
        k=k,
        ell=ell,
        rank=rank,
    )
    print("grasps", len(ids), "perturbations", n, "seconds", round(time.monotonic() - tic, 1))
    for i in rank[:12]:
        print(
            ids[i],
            round(ell[i], 2),
            round(stable[i], 2),
            b[i].round(2),
            np.max(abs(k[i, :2]), 1).round(2),
        )


if __name__ == "__main__":
    build()
