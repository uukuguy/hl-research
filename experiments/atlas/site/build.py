"""Build a single offline HTML. Requires a local npm install of @mujoco/mujoco@4.2.0."""

import base64
import gzip
import hashlib
import html
import importlib.metadata
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hand"))
from physics import ASSETS, environment


def pack(data):
    return base64.b64encode(gzip.compress(data, compresslevel=8, mtime=0)).decode()


def license_info():
    base = "Adroit Pen model by Vikash Kumar, distributed in Gymnasium Robotics 1.4.3. Converted to MuJoCo binary format with the Gym environment's parameters; materials and presentation adapted. MuJoCo 4.2.0 by Google DeepMind. Standard ESM wrapper included inline, with its export declaration removed. The accompanying notices follow.\n\n"
    import gymnasium_robotics

    base += (Path(gymnasium_robotics.__file__).parent / "envs/assets/LICENSE.md").read_text()
    for lib in ["gymnasium-robotics", "mujoco"]:
        dist = importlib.metadata.distribution(lib)
        for fname in dist.files:
            if ".dist-info/licenses/" in str(fname):
                base += (
                    "\n"
                    + lib
                    + " / "
                    + fname.name
                    + "\n"
                    + dist.locate_file(fname).read_text()
                    + "\n"
                )
    return html.escape(base)


def model_file(folder):
    import mujoco

    path = folder / "pen.mjb"
    env = environment()
    env.reset(seed=222)
    u = env.unwrapped
    assert u.obj_body_id == 28 and u.target_obj_body_id == 29
    assert abs(u.pen_length - 0.13) < 1e-10 and u.eps_ball_site_id == 0
    assert u.obj_t_site_id == 28 and u.obj_b_site_id == 29
    assert u.frame_skip == 5 and abs(u.model.opt.timestep - 0.002) < 1.0e-12
    mujoco.mj_saveModel(u.model, str(path))
    # A binary model stores the build machine's absolute asset locations in
    # mjModel.paths even though its meshes and textures are already embedded.
    # Keep each path's slot and all offsets intact, with relative labels.
    paths = u.model.paths
    raw = path.read_bytes()
    if not paths or raw.count(paths) != 1:
        raise ValueError("Inspect this version of the MuJoCo path table")
    slots = []
    for name in paths.split(b"\0"):
        if name:
            suffix = name.replace(b"\\", b"/").rpartition(b"/assets/")[2]
            if not suffix.startswith(b"adroit_hand/"):
                raise ValueError("Unexpected asset outside the Adroit model")
            name = suffix.ljust(len(name), b"\0")
        slots.append(name)
    relative = b"\0".join(slots)
    path.write_bytes(raw.replace(paths, relative, 1))
    check = mujoco.MjModel.from_binary_path(str(path))
    if check.paths != relative or check.npaths != u.model.npaths:
        raise ValueError("Unexpected binary path layout")
    env.close()
    return path


def build(dest, include_graph=True, report=""):
    folder = ASSETS / "web"
    vendor = folder / "node_modules/@mujoco/mujoco"
    assert json.loads((vendor / "package.json").read_text())["version"] == "4.2.0"
    assert importlib.metadata.version("mujoco") == "4.2.0"
    assert importlib.metadata.version("gymnasium-robotics") == "1.4.3"
    pen = model_file(folder)
    mod = (vendor / "mujoco.js").read_text().replace("export default loadMujoco;", "")
    assert "</script" not in mod.lower()
    names = ["tiny", "shield", "hold", "feedback"] + (
        ["robust", "graph", "reflex"] if include_graph else []
    )
    files = {}
    for k in names:
        raw = (ASSETS / f"cpu/hl_{k}.wasm").read_bytes()
        files[k] = {
            "b64": base64.b64encode(raw).decode(),
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    payload = {
        "model": pack(pen.read_bytes()),
        "runtime": pack((vendor / "mujoco.wasm").read_bytes()),
        "files": files,
    }
    source = (HERE / "index.html").read_text()
    bits = {
        "WORKER": mod
        + "\n"
        + (HERE / "physics.mjs").read_text().replace("export function ", "function ")
        + "\n"
        + (HERE / "worker.mjs").read_text(),
        "APP": (HERE / "renderer.mjs").read_text() + "\n" + (HERE / "ui.mjs").read_text(),
        "PAYLOAD": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        "STYLES": (HERE / "style.css").read_text(),
        "LICENSE": license_info(),
        "REPORT": report,
    }
    for k, v in bits.items():
        assert source.count("@@" + k + "@@") == 1
        source = source.replace("@@" + k + "@@", v)
    Path(dest).write_text(source)
    print(Path(dest).name, len(source.encode()), hashlib.sha256(source.encode()).hexdigest())


if __name__ == "__main__":
    from outcomes import results

    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ASSETS / "HL-Adroit.html"
    build(path, "--dev" not in sys.argv, "" if "--dev" in sys.argv else results())
