"""Learn to pivot the pen after an invariant pick-up. Only observed axes and offsets in the loop."""

import numpy as np

START = 60


def controller(pose, weight, base, gains):
    # The matrix maps orientation and position errors to coordinated increments.
    # A local motor integrator allows the same program to reorient from different grips.
    kp, ki, kd, leak, ff, center, bound, alpha, tau = gains
    last = np.zeros(2)
    aim = np.zeros(2)
    acc = np.zeros(24)
    act = pose[2].copy()
    neutral = pose[2]

    def policy(o, t):
        if t < START:
            return pose[0 if t < 9 else 1 if t < 25 else 2]
        pole = o[33:35]
        if t == START:
            last[:] = pole
            aim[:] = pole
            acc.fill(0)
            act[:] = neutral
        goal = o[36:38]
        aim[:] += alpha * (goal - aim)
        err = aim - pole
        delta = err @ weight[:2]
        home = (base[3:] - o[39:42]) @ weight[2:]
        rate = (pole - last) @ weight[:2]
        acc[:] = np.clip(leak * acc + ki * 0.01 * (delta + center * 0.3 * home), -bound, bound)
        raw = (
            neutral
            + acc
            + kp * delta
            - kd * rate
            + ff * ((aim - base[:2]) @ weight[:2])
            + center * home
        )
        # Move smoothly around the neutral grip and respect limits, even with saturated fingers.
        act[:] += tau * (np.clip(raw, -1.0, 1.0) - act)
        last[:] = pole
        return act

    return policy


def simulate(u, ctrl, goals, forces):
    import mujoco

    # State is the same for all goals up to START; save and reuse it between variants.
    d, m = u.data, u.model
    length = 90
    state = u._get_obs()
    xyz = d.xpos[u.obj_body_id]
    top = d.site_xpos[u.obj_t_site_id]
    bot = d.site_xpos[u.obj_b_site_id]
    eps = d.site_xpos[u.eps_ball_site_id]
    trace = np.zeros((3, length, 3))
    push = d.xfrc_applied[u.obj_body_id, :3]
    for i, g in enumerate(goals):
        state[36:39] = g
        for j in range(length):
            k = j + (20 if i > 0 else START)
            push[:] = forces[150 * i + k]
            a = ctrl(state, START + i * length + j)
            d.ctrl[:] = u.act_mean + a * u.act_rng
            mujoco.mj_step(m, d, nstep=5)
            state[33:36] = (top - bot) / u.pen_length
            state[39:42] = xyz - eps
            trace[i, j, 0] = state[33:36] @ g
            trace[i, j, 1] = np.linalg.norm(state[39:42])
            trace[i, j, 2] = xyz[2]
        if trace[i, -1, 2] < 0.075:
            break
    dists = trace[:, :, 1]
    dots = trace[:, :, 0]
    ok = (dots > 0.95) & (dists < 0.075)
    hit = ok[:, -20:].all(1)
    cost = np.log1p(np.maximum(0, 1 - dots) * 14) + np.log1p(np.maximum(0, dists - 0.042) * 28)
    return np.array(
        [
            0.39 * hit.mean() + 0.25 * hit.all() + 0.2 * ok.mean() - 0.25 * cost[:, -42:].mean(),
            hit.mean(),
            hit.all(),
            ok.mean(),
            (trace[:, :, 2] < 0.075).any(),
            dots[:, -25:].mean(),
        ]
    )


def init():
    from physics import environment

    global env
    env = environment().unwrapped


def eval_group(job):
    import mujoco
    from arena import axis, scenario
    from grasp import balance

    pose, weight, base, gains, seeds = job
    balance(env, pose)
    m, d = env.model, env.data
    flag = mujoco.mjtState.mjSTATE_INTEGRATION
    state = np.empty(mujoco.mj_stateSize(m, flag))
    mujoco.mj_getState(m, d, state, flag)
    rows = []
    for seed in seeds:
        mujoco.mj_setState(m, d, state, flag)
        mujoco.mj_forward(m, d)
        a, f, _ = scenario(int(seed), "push")
        ctrl = controller(pose, weight, base, gains)
        rows.append(simulate(env, ctrl, [axis(x) for x in a], f))
    return np.mean(rows, 0)


def screen(workers=2):
    import time
    from concurrent.futures import ProcessPoolExecutor

    from physics import ASSETS

    tic = time.monotonic()
    z = np.load(ASSETS / "grasp.npz")
    params = [
        [0.3, 3.0, 0.8, 0.998, 0.15, 2.0, 1.0, 0.09, 0.42],
        [0.26, 5.0, 0.0, 0.997, 0.2, 0.0, 1.0, 0.05, 0.75],
        [0.15, 1.6, 0.43, 1.0, 0.4, 1.0, 1.2, 0.11, 1.0],
        [0.6, 2.0, 1.8, 0.999, 0.05, 3.0, 1.0, 0.3, 0.5],
    ]
    top = z["rank"][:65]
    rows = []
    for i in top:
        rows.extend(
            [(z["p"][i] / 127, z["k"][i], z["base"][i], g, range(780000, 780004)) for g in params]
        )
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        metrics = np.array(list(pool.map(eval_group, rows)))
    print("screen", len(top), len(rows), time.monotonic() - tic, flush=True)
    order = np.argsort(-metrics[:, 0])
    for idx in order[:12]:
        print(idx, z["ids"][top[idx // len(params)]], idx % len(params), metrics[idx].round(3))
    np.savez(ASSETS / "balance.npz", top=top, params=params, metrics=metrics, rank=order)


if __name__ == "__main__":
    screen()
