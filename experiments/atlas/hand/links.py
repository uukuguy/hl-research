"""Development-only rollouts from a prior action. The deployed graph has no simulator."""

import time

import numpy as np
from physics import ASSETS, environment, target_grid


def init():
    global world, mj
    import mujoco as mj

    world = environment().unwrapped
    world.reset(seed=222)


def save():
    u = world
    size = mj.mj_stateSize(u.model, mj.mjtState.mjSTATE_INTEGRATION)
    s = np.empty(size)
    mj.mj_getState(u.model, u.data, s, mj.mjtState.mjSTATE_INTEGRATION)
    return s


def restore(s):
    u = world
    mj.mj_setState(u.model, u.data, s, mj.mjtState.mjSTATE_INTEGRATION)


def ready(p):
    u = world
    u.reset(seed=222)
    for act, length in zip(p, [9, 16, 125], strict=True):
        u.data.ctrl[:] = u.act_mean + u.act_rng * (act / 127)
        mj.mj_step(u.model, u.data, nstep=5 * length)
    mj.mj_forward(u.model, u.data)
    return save()


def gust(rng):
    t = int(rng.integers(30, 100))
    phi = rng.random() * 2 * np.pi
    return (t, 1.5 * np.cos(phi), 1.5 * np.sin(phi))


def measure(state, cmd, force=None, keep=False, length=150):
    # The short pilot ignores gusts. Otherwise they arrive after the last pose change.
    u = world
    m, d = u.model, u.data
    restore(state)
    moves = u.act_mean + u.act_rng * (cmd / 127)
    if len(moves) > 1:
        d.ctrl[:] = moves[0]
        mj.mj_step(m, d, nstep=5 * 12)
        t = 12
    else:
        t = 0
    d.ctrl[:] = moves[-1]
    if force is not None:
        start, x, y = force
        mj.mj_step(m, d, nstep=5 * (start - t))
        d.xfrc_applied[u.obj_body_id, :2] = [x, y]
        mj.mj_step(m, d, nstep=20)
        d.xfrc_applied[u.obj_body_id, :2] = 0
        t = start + 4
    mj.mj_step(m, d, nstep=5 * (length - 20 - t))
    xyz = d.xpos[u.obj_body_id]
    top = d.site_xpos[u.obj_t_site_id]
    bot = d.site_xpos[u.obj_b_site_id]
    eps = d.site_xpos[u.eps_ball_site_id]
    buf = np.empty((20, 6))
    for i in range(20):
        mj.mj_step(m, d, nstep=5)
        buf[i, :3] = (top - bot) / u.pen_length
        buf[i, 3:] = xyz - eps
    mean = buf.mean(0)
    e = np.empty(8)
    e[:6] = mean
    e[6] = np.linalg.norm(buf[:, :3] - mean[:3], axis=1).max()
    e[7] = np.linalg.norm(buf[:, 3:], axis=1).max()
    if not keep:
        return e
    mj.mj_forward(m, d)
    return e, save()


def shake(rng, base, n):
    scale = rng.uniform(0.18, 1.65, (n, 1, 1))
    cmds = base[None, None, :] + 127 * scale * rng.normal(size=(n, 2, 24))
    cmds[::2, 0] = cmds[::2, 1]
    cmds[1::5, 1] = base
    return cmds.round().clip(-127, 127).astype(np.int8)


def probe(job):
    p, g, index, n = job
    rng = np.random.default_rng([38242, index])
    s = ready(p)
    ps = shake(rng, p[-1], n)
    y = np.array([measure(s, q, length=90) for q in ps])
    ok = (y[:, 7] < 0.074) & (y[:, 6] < 0.115)
    grid = target_grid(13)
    angle = np.arccos(np.clip(grid @ g, -1, 1))
    grid = grid[(angle > 0.5) & (angle < 1.25)]
    if not ok.any():
        return [0, 0, 0, 0]
    dist = np.linalg.norm(y[ok, None, :3] - grid, axis=2) + y[ok, 6, None]
    best = dist.min(0)
    return [np.mean(best < 0.30), np.mean(best < 0.5), np.mean(ok), np.exp(-best * 2.1).mean()]


def choose(n=180):
    # Use pre-existing development trajectories only to seed independent maneuverability tests.
    z = np.load(ASSETS / "exploration.npz")
    ps, y = z["policies"], z["trajectories"]
    y = y[:, 130:150]
    a = y[:, :, :3].mean(1)
    rad = np.linalg.norm(y[:, :, :3] - a[:, None], axis=2).max(1)
    gap = y[:, :, 3].max(1)
    good = (gap < 0.074) & (rad < 0.055) & (a[:, 2] > 0.1)
    eligible = np.where(good)[0]
    g = target_grid(21)
    distance = np.linalg.norm(g[:, None] - a[eligible][None], axis=2) + rad[eligible]
    quality = distance + 0.85 * gap[eligible]
    rng = np.random.default_rng(8768)
    leading = np.unique(
        np.c_[quality.argmin(1), (quality + rng.uniform(0, 0.25, quality.shape)).argmin(1)]
    )
    ids = eligible[leading]
    remaining = distance[:, leading]
    chosen = []
    best = np.full(len(g), 10.0)
    for _ in range(n):
        score = np.maximum(0, np.minimum(best, 0.48)[:, None] - remaining).sum(0)
        if score.max() < 1e-7:
            break
        i = np.argmax(score / (0.08 + gap[ids]))
        chosen.append(ids[i])
        best = np.minimum(best, remaining[:, i])
    return np.array(chosen), ps[chosen], a[chosen], rad[chosen], gap[chosen]


def explore(workers=2, n=180, probes=42):
    from concurrent.futures import ProcessPoolExecutor

    start = time.perf_counter()
    ids, p, a, r, g = choose(n)
    print("root count", len(p), "probes per root", probes, flush=True)
    rows = []
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as ex:
        for row in ex.map(probe, [(p[i], a[i], int(ids[i]), probes) for i in range(len(p))]):
            rows.append(row)
            if not len(rows) % 20 or len(rows) == len(p):
                print(
                    len(rows),
                    round(time.perf_counter() - start, 1),
                    np.mean(rows, 0).round(3),
                    np.max(rows, 0).round(3),
                    flush=True,
                )
    np.savez(ASSETS / "mobility.npz", ids=ids, poses=p, centers=a, r=r, gap=g, summary=rows)


if __name__ == "__main__":
    explore()
