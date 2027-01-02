"""Check individual nominal grasps, physical contact and longer holds on development resets."""

import json

import numpy as np
from physics import ASSETS, environment, target_grid
from repertoire import decode
from resilience import table_only
from tiny import decode as unpack


def inspect(name, steps=1000):
    import mujoco
    from tiny import instantiate

    blob = (ASSETS / f"{name}.bin").read_bytes()
    u = environment().unwrapped
    u.reset(seed=222)
    m, d = u.model, u.data
    tiny = name in ("shield", "tiny")
    c, r, p = unpack(blob) if tiny else decode(table_only(blob))
    grid = target_grid(101)
    distances = np.linalg.norm(c[:, None] - grid[None], axis=2)
    if tiny:
        step = instantiate((ASSETS / f"cpu/hl_{name}.wasm").read_bytes())
        which = np.array([(step(g, 0) >> 24) & 255 for g in grid])
    else:
        fees = np.frombuffer(blob[len(c) * 76 :], np.uint8) / 640
        which = np.where(
            distances + r[:, None] < np.sqrt(0.1),
            distances + fees[:, None],
            3 + distances + r[:, None],
        ).argmin(0)
    pen = m.geom("pen").id
    target = m.geom("target").id
    ground = m.geom("ground").id
    rows = []
    for idx, q in enumerate(p):
        u.reset(seed=222)
        ctrl = u.act_mean + u.act_rng * q
        tail = []
        in_contact = []
        surfaces = set()
        worst_all = 0.0
        worst_tail = 0.0
        max_force = 0.0
        max_speed = 0.0
        for t in range(steps):
            d.ctrl[:] = ctrl[0 if t < 9 else 1 if t < 25 else 2]
            mujoco.mj_step(m, d, nstep=u.frame_skip)
            top = d.site_xpos[u.obj_t_site_id]
            end = d.site_xpos[u.obj_b_site_id]
            gap = np.linalg.norm(d.xpos[u.obj_body_id] - d.site_xpos[u.eps_ball_site_id])
            tail.append([*(top - end) / u.pen_length, gap])
            if t < 200:
                max_force = max(max_force, float(np.abs(d.actuator_force).max()))
                max_speed = max(max_speed, float(np.abs(d.qvel[:24]).max()))
                neighbors = set()
                for contact in d.contact:
                    if pen not in contact.geom:
                        continue
                    j = int(contact.geom.sum() - pen)
                    if j in (target, ground):
                        raise RuntimeError("non-hand contact")
                    neighbors.add(j)
                    worst_all = max(worst_all, -float(contact.dist))
                    if t >= 150:
                        worst_tail = max(worst_tail, -float(contact.dist))
                if t >= 150:
                    surfaces.update(neighbors)
                    in_contact.append(len(neighbors))
        traces = np.array(tail)
        assigned = grid[which == idx]
        passes = []
        for n in (200, 500, steps):
            values = traces[150:n]
            if np.max(values[:, 3]) >= 0.075:
                passes.append(0)
            else:
                passes.append(int(((assigned @ values[:, :3].T).min(1) > 0.95).sum()))
        rows.append(
            dict(
                row=idx,
                points=len(assigned),
                held=passes,
                frames_in_contact=int(np.count_nonzero(in_contact)),
                min_contact=min(in_contact),
                geoms=sorted(m.geom(j).name for j in surfaces),
                max_penetration_mm=round(worst_all * 1e3, 4),
                last50_max_mm=round(worst_tail * 1e3, 4),
                peak_actuator_force=round(max_force, 4),
                peak_joint_speed=round(max_speed, 4),
            )
        )
    u.close()
    return dict(
        rows=rows,
        n=len(rows),
        grid=len(grid),
        held=np.sum([r["held"] for r in rows], 0).tolist(),
        min_contacts=min(r["min_contact"] for r in rows),
        min_frames=min(r["frames_in_contact"] for r in rows),
        max_penetration_mm=max(r["max_penetration_mm"] for r in rows),
        last50_max_mm=max(r["last50_max_mm"] for r in rows),
        peak_joint_speed=max(r["peak_joint_speed"] for r in rows),
    )


if __name__ == "__main__":
    result = {}
    for name in ("tiny", "shield", "stable"):
        result[name] = inspect(name)
        print(name, {k: v for k, v in result[name].items() if k != "rows"}, flush=True)
    (ASSETS / "contacts.json").write_text(json.dumps(result, indent=2) + "\n")
    import gc

    gc.collect()
