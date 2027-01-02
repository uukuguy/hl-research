"""Batched simulation for code search only. Independent CPU replays decide acceptance."""

import time

import mujoco_warp as mw
import numpy as np
import warp as wp
from arena import axis, scenario
from physics import environment


@wp.kernel
def read_hand(
    tick: wp.array(dtype=int),
    goals: wp.array2d(dtype=wp.vec3),
    gusts: wp.array2d(dtype=wp.vec3),
    q: wp.array2d(dtype=float),
    dq: wp.array2d(dtype=float),
    bodies: wp.array2d(dtype=wp.vec3),
    sites: wp.array2d(dtype=wp.vec3),
    wrench: wp.array2d(dtype=wp.spatial_vector),
    z: wp.array2d(dtype=float),
    obj: int,
    top: int,
    bot: int,
    span: float,
):
    w = wp.tid()
    t = tick[w]
    g = goals[w, t // 150]
    a = gusts[w, t]
    wrench[w, obj] = wp.spatial_vector(a[0], a[1], a[2], 0.0, 0.0, 0.0)
    pos = bodies[w, obj]
    pole = (sites[w, top] - sites[w, bot]) / span
    for j in range(24):
        z[w, j] = q[w, j]
    for j in range(6):
        z[w, 27 + j] = dq[w, 24 + j]
    for j in range(3):
        z[w, 24 + j] = pos[j]
        z[w, 33 + j] = pole[j]
        z[w, 36 + j] = g[j]


@wp.kernel
def grade(
    tick: wp.array(dtype=int),
    z: wp.array2d(dtype=float),
    bodies: wp.array2d(dtype=wp.vec3),
    sites: wp.array2d(dtype=wp.vec3),
    overflow: wp.array(dtype=int),
    report: wp.array3d(dtype=float),
    obj: int,
    top: int,
    bot: int,
    span: float,
):
    w = wp.tid()
    t = tick[w]
    g = wp.vec3(z[w, 36], z[w, 37], z[w, 38])
    pole = (sites[w, top] - sites[w, bot]) / span
    x = bodies[w, obj]
    gap = wp.length(x - wp.vec3(0.0, -0.2, 0.25))
    report[w, t, 0] = wp.dot(g, pole)
    report[w, t, 1] = gap
    report[w, t, 2] = x[2]
    report[w, t, 3] = float(overflow[w])
    tick[w] = t + 1


def tasks(seeds):
    goals = []
    forces = []
    for seed in seeds:
        a, f, _ = scenario(int(seed), "push")
        goals.append([axis(i) for i in a])
        forces.append(f)
    return np.array(goals, dtype="f"), np.array(forces, dtype="f")


class World:
    """Capture one control step, including the five physics substeps."""

    def __init__(self, n, controller, device="cuda:0", light=False):
        wp.init()
        wp.set_device(device)
        self.device = wp.get_device()
        self.n = n
        self.ctrl = controller
        self.env = environment()
        u = self.env.unwrapped
        u.reset(seed=222)
        if light:
            u.model.opt.iterations = 9
            u.model.opt.ls_iterations = 12
            u.model.opt.noslip_iterations = 6
        self.model = m = mw.put_model(u.model)
        # MuJoCo Warp 4.2 puts finite-iteration flags and true overflows in one field.
        self.limits = int(mw.OverflowType.ITERATIONS | mw.OverflowType.LS_ITERATIONS)
        m.opt.warn_overflow &= ~self.limits
        self.data = mw.put_data(u.model, u.data, nworld=n, nconmax=72, njmax=240)
        self.geo = [u.obj_body_id, u.obj_t_site_id, u.obj_b_site_id, float(u.pen_length)]
        self.tick = wp.zeros(n, dtype=int)
        self.goals = wp.zeros((n, 3), dtype=wp.vec3)
        self.gusts = wp.zeros((n, 450), dtype=wp.vec3)
        self.z = wp.zeros((n, 39), dtype=float)
        self.result = wp.zeros((n, 450, 4), dtype=float)
        self.motor = wp.array(np.array([u.act_mean, u.act_rng], dtype="f"), dtype=float)
        controller.init(n)
        self.graph = None
        self.start = time.perf_counter()
        if self.device.is_cuda:
            with wp.ScopedCapture() as scope:
                self.step()
            self.graph = scope.graph
        self.light = light
        assert u.frame_skip == 5 and u.model.opt.timestep == 0.002
        assert np.allclose(u.data.site_xpos[u.eps_ball_site_id], [0, -0.2, 0.25])

    def step(self):
        d = self.data
        wp.launch(
            read_hand,
            self.n,
            inputs=[
                self.tick,
                self.goals,
                self.gusts,
                d.qpos,
                d.qvel,
                d.xpos,
                d.site_xpos,
                d.xfrc_applied,
                self.z,
                *self.geo,
            ],
        )
        self.ctrl.step(self)
        for _ in range(5):
            mw.step(self.model, d)
        wp.launch(
            grade,
            self.n,
            inputs=[self.tick, self.z, d.xpos, d.site_xpos, d.overflow, self.result, *self.geo],
        )

    def run(self, pop, seeds, steps=450):
        assert 1 <= steps <= 450 and len(seeds) * len(pop) == self.n
        g, f = tasks(seeds)
        self.goals.assign(np.tile(g, (len(pop), 1, 1)))
        self.gusts.assign(np.tile(f, (len(pop), 1, 1)))
        self.tick.zero_()
        mw.reset_data(self.model, self.data)
        mw.kinematics(self.model, self.data)
        self.ctrl.load(pop, len(seeds))
        for _ in range(steps):
            if self.graph is not None:
                wp.capture_launch(self.graph)
            else:
                self.step()
        wp.synchronize()
        x = self.result.numpy()[:, :steps].copy()
        if not np.isfinite(x).all():
            raise ArithmeticError("nonfinite dynamics")
        flags = x[:, :, 3].astype(int)
        if np.any(flags & ~self.limits):
            raise ArithmeticError("physics buffers overflowed: " + str(np.unique(x[:, :, 3])))
        self.limit_fraction = float(np.mean(flags != 0))
        return x.reshape(len(pop), len(seeds), steps, 4)

    def close(self):
        self.env.close()
