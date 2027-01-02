"""One independent Gym judge. Controllers get a copy of the current 45D observation only."""

import numpy as np
from physics import environment

SUITES = {
    "original": (17110000, 1024),
    "bias": (17120000, 256),
    "switch": (17130000, 256),
    "push": (17130000, 256),
}
SHIFTS = {"offset": (17140000, 256), "mass": (17140000, 256)}


def adjust(env, seed, mode):
    """Start a supplementary single-target run. Restore constants on each reset."""
    if mode not in SHIFTS:
        return
    import mujoco

    u = env.unwrapped
    m = u.model
    obj = u.obj_body_id
    if not hasattr(u, "_atlas_nominal"):
        u._atlas_nominal = (u.init_qpos.copy(), float(m.body_mass[obj]), m.body_inertia[obj].copy())
    pose, mass, inertia = u._atlas_nominal
    u.init_qpos = pose.copy()
    mult = 1.0
    if mode == "offset":
        phi = np.random.default_rng([seed, 1223]).uniform(0, np.pi * 2)
        R = m.body_quat[obj]
        rot = np.empty(9)
        mujoco.mju_quat2Mat(rot, R)
        displacement = rot.reshape(3, 3).T @ np.array([np.cos(phi), np.sin(phi), 0.0])
        u.init_qpos[24:27] += 0.002 * displacement
    elif mode == "mass":
        mult = (0.9, 1.1)[seed % 2]
    if m.body_mass[obj] != mass * mult:
        m.body_mass[obj] = mass * mult
        m.body_inertia[obj] = inertia * mult
        mujoco.mj_setConst(m, u.data)


def axis(angles):
    a, b = angles[:2]
    return np.array([np.sin(b), -np.sin(a) * np.cos(b), np.cos(a) * np.cos(b)])


def scenario(seed, mode):
    assert mode in SUITES
    angles = [np.random.default_rng(seed).uniform(-1, 1, 2)]
    rng = np.random.default_rng([seed, 417])
    bias = rng.uniform(-0.01, 0.01, 24) if mode == "bias" else np.zeros(24)
    multi = mode in ("switch", "push")
    forces = np.zeros((450 if multi else 200, 3))
    if multi:
        for start in (150, 300):
            while True:
                a = rng.uniform(-1, 1, 2)
                if np.cos(np.deg2rad(65)) < axis(a) @ axis(angles[-1]) < np.cos(np.deg2rad(35)):
                    break
            angles.append(a)
            t = start + int(rng.integers(30, 100))
            phi = rng.random() * 2 * np.pi
            if mode == "push":
                forces[t : t + 4, :2] = [1.5 * np.cos(phi), 1.5 * np.sin(phi)]
    return np.array(angles), forces, bias


def retarget(u, angles):
    import mujoco
    from gymnasium_robotics.envs.adroit_hand.adroit_pen import euler2quat

    u.model.body_quat[u.target_obj_body_id] = euler2quat(np.array([*angles, 0.0]))
    mujoco.mj_forward(u.model, u.data)
    o = u._get_obs()
    assert np.allclose(o[36:39], axis(angles))
    return o


def episode(env, controller, seed, mode="original", record=None):
    angles, forces, bias = scenario(seed, "original" if mode in SHIFTS else mode)
    u = env.unwrapped
    if mode in SHIFTS:
        adjust(env, seed, mode)
    elif hasattr(u, "_atlas_nominal"):
        raise RuntimeError("Use a separate environment for supplementary stress tests")
    o, _ = env.reset(seed=int(seed))
    assert np.allclose(o[36:39], axis(angles[0]))
    if mode == "offset":
        assert abs(np.linalg.norm(o[39:41]) - 0.002) < 1.0e-9 and abs(o[41]) < 1.0e-9
    elif mode == "mass":
        assert np.allclose(o[39:42], 0, atol=1.0e-10)
    success = np.empty(len(forces), bool)
    errors = np.empty(len(forces))
    dists = np.empty(len(forces))
    dropped = False
    multi = len(angles) > 1
    score = 0.0
    for t, force in enumerate(forces):
        if multi and t in (150, 300):
            o = retarget(u, angles[t // 150])
        if multi:
            u.data.xfrc_applied[u.obj_body_id, :3] = force
        act = controller(o.copy(), t)
        raw = np.asarray(act)
        if raw.shape != (24,) or not np.isfinite(raw).all():
            raise ValueError("invalid action")
        command = np.clip(raw, -1, 1) + bias
        if multi:
            o, r, _, _, i = u.step(command)
        else:
            o, r, done, timeout, i = env.step(command)
            assert not done and timeout == (t == 199)
        score += r
        dropped |= bool(o[26] < 0.075)
        success[t] = i["success"]
        dists[t] = np.linalg.norm(o[39:42])
        errors[t] = np.arccos(np.clip(o[33:36] @ o[36:39], -1, 1)) * 180 / np.pi
        if record is not None:
            record(u, t, o, success[t], force, act)
    chunks = success.reshape(len(angles), -1)
    width = 20 if multi else 50
    parts = chunks[:, -width:].all(1)
    final = errors.reshape(chunks.shape)[:, -width:]

    def first_hold(s):
        ok = np.convolve(s.astype(int), np.ones(width, dtype=int), "valid") == width
        return int(np.argmax(ok) + width) if ok.any() else -1

    return dict(
        seed=int(seed),
        held=bool(parts.all()),
        parts=parts.astype(int).tolist(),
        frames=int(success.sum()),
        steps=len(success),
        ever=bool(success.any()),
        dropped=dropped,
        last=bool(success[-1]),
        score=round(float(score), 4),
        deg=round(float(final.mean()), 3),
        mm=round(float(dists.reshape(chunks.shape)[:, -width:].mean() * 1000), 3),
        acquired=[first_hold(s) for s in chunks],
    )


def stats(rows):
    def mean(key):
        return round(float(np.mean([r[key] for r in rows])), 6)

    return dict(
        n=len(rows),
        passed=sum(r["held"] for r in rows),
        parts=np.sum([r["parts"] for r in rows], 0).tolist(),
        frame_rate=round(mean("frames") / mean("steps"), 6),
        **{k: mean(k) for k in ["held", "ever", "last", "score", "deg", "mm", "dropped"]},
    )


def test_controller(ctrl, seeds, mode="original", env=None):
    close = env is None
    if close:
        env = environment()
    rows = [episode(env, ctrl, seed, mode) for seed in seeds]
    if close:
        env.close()
    return stats(rows)
