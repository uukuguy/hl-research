"""Record one explicit target with the released Wasm, preserving all 201 poses."""

import argparse
import json
import sys
from pathlib import Path

import mujoco
import numpy as np
import wasmtime

ATLAS = Path(__file__).resolve().parents[1] / "atlas"
sys.path.insert(0, str(ATLAS / "hand"))
from physics import environment


def capture(a=0.0, b=0.0):
    eng = wasmtime.Engine()
    store = wasmtime.Store(eng)
    code = (ATLAS / "artifacts/cpu/hl_tiny.wasm").read_bytes()
    mod = wasmtime.Module(eng, code)
    step = wasmtime.Instance(store, mod, []).exports(store)["step"]
    env = environment()
    env.reset(seed=222)
    u = env.unwrapped
    m, d = u.model, u.data
    ca, sa, cb, sb = np.cos(a / 2), np.sin(a / 2), np.cos(b / 2), np.sin(b / 2)
    m.body_quat[u.target_obj_body_id] = [ca * cb, sa * cb, ca * sb, sa * sb]
    mujoco.mj_forward(m, d)
    goal = (d.site_xpos[u.tar_t_site_id] - d.site_xpos[u.tar_b_site_id]) / u.tar_length
    assets = {}
    for i in range(m.ngeom):
        g = m.geom(i)
        if g.type[0] != 7 and i not in (52, 53, 54, 55):
            continue
        k = int(g.dataid[0])
        item = {
            "mesh": k,
            "body": m.body(int(g.bodyid[0])).name,
            "size": g.size.tolist(),
        }
        if k >= 0:
            start = int(m.mesh_vertadr[k])
            end = start + int(m.mesh_vertnum[k])
            item["v"] = m.mesh_vert[start:end].tolist()
            start = int(m.mesh_faceadr[k])
            end = start + int(m.mesh_facenum[k])
            item["f"] = m.mesh_face[start:end].tolist()
        assets[str(i)] = item
    frames = []
    for tick in range(201):
        if tick:
            mask = step(store, *goal.tolist(), tick - 1)
            actions = [2 * ((mask >> i) & 1) - 1 for i in range(24)]
            _, _, _, _, info = env.step(np.array(actions, dtype=np.float64))
        axis = (
            d.site_xpos[u.obj_t_site_id] - d.site_xpos[u.obj_b_site_id]
        ) / u.pen_length
        angle = float(np.rad2deg(np.arccos(np.clip(goal @ axis, -1, 1))))
        offset = float(
            np.linalg.norm(d.xpos[u.obj_body_id] - d.site_xpos[u.eps_ball_site_id])
        )
        ok = bool(goal @ axis > 0.95 and offset < 0.075)
        if tick:
            assert ok == bool(info["success"])
        transforms = {
            k: [
                d.geom_xpos[int(k)].tolist(),
                d.geom_xmat[int(k)].reshape(3, 3).tolist(),
            ]
            for k in assets
        }
        frames.append(
            {
                "step": tick,
                "axis": axis.tolist(),
                "angle": angle,
                "gap": offset,
                "ok": ok,
                "transforms": transforms,
            }
        )
    env.close()
    if not all(f["ok"] for f in frames[-50:]):
        raise ValueError("Failed final check")
    return {
        "seed": 222,
        "goal": goal.tolist(),
        "command_row": mask >> 24,
        "assets": assets,
        "frames": frames,
    }


def cap_positions(data):
    """Project the cap centre onto the studio camera's 800 x 600 coordinates."""
    yaw, pitch = np.deg2rad([-144, 9])
    right = np.array([-np.sin(yaw), np.cos(yaw), 0])
    eye = np.array(
        [np.cos(yaw) * np.cos(pitch), np.sin(yaw) * np.cos(pitch), np.sin(pitch)]
    )
    up = np.cross(right, -eye)
    focus = np.array([-0.027, -0.207, 0.206])
    scale = 800 / 0.375
    half_height = data["assets"]["54"]["size"][1]
    points = []
    for frame in data["frames"]:
        centre = np.array(frame["transforms"]["54"][0])
        top = centre + np.array(frame["axis"]) * half_height
        x = 400 + (top - focus) @ right * scale
        y = 300 - (top - focus) @ up * scale
        points.append([round(float(x), 3), round(float(y), 3)])
    return points


def trace(data):
    """Angle in degrees, distance in millimetres and unrounded environment verdict."""
    return {
        "goal": data["goal"],
        "seed": data["seed"],
        "row": data["command_row"],
        "cap": cap_positions(data),
        "frames": [
            [round(f["angle"], 6), round(f["gap"] * 1000, 6), f["ok"]]
            for f in data["frames"]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "poses", type=Path, help="Output path for the Blender scene data"
    )
    parser.add_argument(
        "--trace", type=Path, help="Optional numeric trajectory for the site"
    )
    args = parser.parse_args()
    if args.trace and args.poses.resolve() == args.trace.resolve():
        parser.error("Use separate paths for poses and trace")
    data = capture()
    print("Target", data["goal"], "motion row (zero-based)", data["command_row"])
    for f in data["frames"]:
        if f["step"] in (0, 30, 41, 43, 44, 51, 60, 61, 150, 200):
            print(
                f["step"],
                round(f["angle"], 2),
                "degrees",
                round(f["gap"] * 1000, 1),
                "mm",
                f["ok"],
            )
    args.poses.write_text(json.dumps(data, separators=(",", ":")))
    if args.trace:
        args.trace.write_text(json.dumps(trace(data), separators=(",", ":")) + "\n")
