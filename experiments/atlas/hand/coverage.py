"""A conditional, numerical certificate, not a claim about changed physics."""

import numpy as np
from physics import ASSETS, environment, target_grid
from repertoire import decode


def verify(table, n=151, mode="library"):
    import mujoco
    from arena import axis

    if mode == "tiny":
        from tiny import decode as unpack

        c, r, actions = unpack(table)
    elif mode == "pocket":
        from pocket import decode as unpack

        c, actions = unpack(table)
        r = np.full(len(c), 0.0095)
    elif mode == "bits":
        from binary import unpack

        c, r, actions = decode(unpack(table))
    elif mode == "robust":
        from resilience import table_only

        c, r, actions = decode(table_only(table))
    elif mode == "library":
        c, r, actions = decode(table)
    else:
        raise ValueError(mode)
    grid = target_grid(n)
    upper = np.concatenate(
        [
            (np.linalg.norm(c[:, None] - g[None], axis=2) + r[:, None]).min(0)
            for g in np.array_split(grid, 1 + len(grid) // 4096)
        ]
    )
    bound = upper.max() + np.sqrt(2) / (n - 1)
    env = environment()
    u = env.unwrapped
    obs, _ = env.reset(seed=222)
    assert np.allclose(obs[36:39], axis(np.random.default_rng(222).uniform(-1, 1, 2)))
    m = u.model
    d = u.data
    target = m.geom("target").id
    # The cylinder is a potentially collidable fixed geom. Bound it for *any* rotation.
    assert not np.any(m.geom_pos[target])
    physical = (m.geom_contype != 0) | (m.geom_conaffinity != 0)
    assert np.flatnonzero((m.geom_bodyid == u.target_obj_body_id) & physical).tolist() == [target]
    moving = np.where((m.body_weldid[m.geom_bodyid] != 0) & physical)[0]
    pen = m.geom("pen").id
    assert m.geom_type[pen] == mujoco.mjtGeom.mjGEOM_CYLINDER
    idx = np.flatnonzero(moving == pen).item()
    R, H = m.geom_size[pen, :2]
    radii = (
        m.geom_rbound[moving]
        + m.geom_rbound[target]
        + m.geom_margin[moving]
        + m.geom_margin[target]
    )
    assert (m.geom_rbound[moving] > 0).all()
    worst_axis = -np.inf
    worst_gap = 0
    min_clear = np.inf
    min_sphere = np.inf
    for i, p in enumerate(actions):
        env.reset(seed=222)
        for step in range(200):
            d.ctrl[:] = u.act_mean + p[0 if step < 9 else 1 if step < 25 else 2] * u.act_rng
            for _ in range(5):
                mujoco.mj_step(m, d)
                lower = np.linalg.norm(d.geom_xpos[moving] - d.geom_xpos[target], axis=1) - radii
                min_sphere = min(min_sphere, float(lower.min()))
                # A tighter lower bound for the long pen: exact distance of the fixed
                # target center to the moving finite cylinder, minus the target's ball.
                dx = d.geom_xmat[pen].reshape(3, 3).T @ (d.geom_xpos[target] - d.geom_xpos[pen])
                sep = np.hypot(max(0.0, np.hypot(*dx[:2]) - R), max(0.0, abs(dx[2]) - H))
                lower[idx] = sep - (
                    m.geom_rbound[target] + m.geom_margin[pen] + m.geom_margin[target]
                )
                min_clear = min(min_clear, float(lower.min()))
            if step >= 150:
                x = u._get_obs()
                worst_axis = max(worst_axis, float(np.linalg.norm(x[33:36] - c[i]) - r[i]))
                worst_gap = max(worst_gap, float(np.linalg.norm(x[39:42])))
    env.close()
    return dict(
        rows=len(c),
        bytes=len(table),
        grid=n,
        grid_max=float(upper.max()),
        angular_net_bound=float(bound),
        threshold=float(np.sqrt(0.1)),
        radius_excess=worst_axis,
        max_gap=worst_gap,
        sphere_clearance=min_sphere,
        target_clearance=min_clear,
        conditional=bool(
            bound < np.sqrt(0.1) and min_clear > 0 and worst_axis <= 0 and worst_gap < 0.075
        ),
    )


if __name__ == "__main__":
    import json

    print(json.dumps(verify((ASSETS / "exploration.bin").read_bytes()), indent=2))
