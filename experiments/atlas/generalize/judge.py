"""Fresh paired holdout, with the official v1 Gym scorer and the released programs."""

import argparse
import gzip
import hashlib
import json
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hand"))
import arena
import evaluate
from physics import ASSETS, environment

import audit

BASE = 18100000
WIDE = 18200000
N = 384
MODES = ("original", "bias", "offset", "mass", "together", "wide")
METHODS = ("robust", "blind", "hold", "bc", "shield", "dapg")
ID = "adroit-v2"
REPORT = HERE.parent / "results/generalize"


def condition(seed, mode):
    phi = np.random.default_rng([seed, 1223]).uniform(0, 2 * np.pi)
    radius = 0.002 if mode in ("offset", "together") else 0.0
    mult = (0.9, 1.1)[int(seed) % 2] if mode in ("mass", "together") else 1.0
    if mode == "wide":
        radius = np.random.default_rng([seed, 329]).uniform(0, 0.003)
        mult = np.random.default_rng([seed, 1193]).uniform(0.85, 1.15)
    bias = arena.scenario(seed, "bias" if mode in ("bias", "together", "wide") else "original")[2]
    return radius * np.cos(phi), radius * np.sin(phi), mult, bias


class Shift:
    """Prepare before reset. The controller receives only the standard 45 sensors."""

    def __init__(self):
        import mujoco

        self.env = environment()
        u = self.unwrapped = self.env.unwrapped
        m = u.model
        obj = u.obj_body_id
        rot = np.empty(9)
        mujoco.mju_quat2Mat(rot, m.body_quat[obj])
        self.rotate = rot.reshape(3, 3).T
        self.pose = u.init_qpos.copy()
        self.mass = float(m.body_mass[obj])
        self.inertia = m.body_inertia[obj].copy()

    def reset(self, seed):
        import mujoco

        x, y, mult, self.bias = condition(seed, self.mode)
        u = self.unwrapped
        m, obj = u.model, u.obj_body_id
        u.init_qpos = self.pose.copy()
        u.init_qpos[24:27] += self.rotate @ np.array([x, y, 0])
        if m.body_mass[obj] != self.mass * mult:
            m.body_mass[obj] = self.mass * mult
            m.body_inertia[obj] = self.inertia * mult
            mujoco.mj_setConst(m, u.data)
        o, info = self.env.reset(seed=seed)
        assert np.linalg.norm(o[39:42] - [x, y, 0]) < 1e-10
        return o, info

    def step(self, action):
        return self.env.step(action + self.bias)

    def close(self):
        self.env.close()


def controller(name):
    if name in ("robust", "blind"):
        from wasm import policy

        f = policy("robust")
        if name == "robust":
            return f

        def masked(o, t):
            if t == 0:
                o = o.copy()
                o[39:41] = 0.0
            return f(o, t)

        return masked
    return evaluate.controller(name)


def initialize():
    global scene, players
    evaluate.init()
    scene = Shift()
    players = {}


def play(job):
    name, mode, b, n = job
    scene.mode = mode
    if name not in players:
        players[name] = controller(name)
    return [
        dict(method=name, mode=mode, **arena.episode(scene, players[name], s))
        for s in range(b, b + n)
    ]


def check():
    # Check the independent wrapper against unmodified v1, with no holdout access.
    initialize()
    for mode in ("original", "offset", "mass", "bias"):
        ref = environment()
        for s in range(38071, 38075):
            a = arena.episode(ref, controller("hold"), s, mode)
            b = play(("hold", mode, s, 1))[0]
            assert all(a[k] == b[k] for k in a), (mode, s, a, b)
        ref.close()
    for mode in MODES:
        for name in METHODS:
            rows = play((name, mode, 357161, 2))
            assert all(v["steps"] == 200 for v in rows)
    scene.close()
    print("v1-v2 equivalence and all controller smoke tests passed")


def freeze():
    audit.check(evaluate.ID)
    src = ["audit.py", "freeze/adroit-v1.json"] + [
        str(p.relative_to(HERE.parent))
        for p in sorted(HERE.iterdir())
        if p.suffix in {".py", ".md", ".h"}
    ]
    assets = [
        "robust.bin",
        "cpu/hl_robust.wasm",
        "cpu/hl_robust.c",
        "responses.npz",
        "profile-index.npy",
    ]
    return audit.lock(
        ID, src, assets, dict(methods=list(METHODS), modes=list(MODES), n=N, base=BASE, wide=WIDE)
    )


def summarize(rows, stamp):
    groups = {}
    for r in rows:
        groups.setdefault((r["method"], r["mode"]), []).append(r)
    stats = {}
    pairs = []
    rng = np.random.default_rng(29813)
    assert len(rows) == N * len(METHODS) * len(MODES)
    for m in MODES:
        seed = WIDE if m == "wide" else BASE
        for k in METHODS:
            runs = groups[k, m]
            assert [x["seed"] for x in runs] == list(range(seed, seed + N))
            s = arena.stats(runs)
            p = s["passed"] / N
            z = 1.959963984540054
            center = (p + z * z / (2 * N)) / (1 + z * z / N)
            radius = z * np.sqrt(p * (1 - p) / N + (z / (2 * N)) ** 2) / (1 + z * z / N)
            s["wilson95"] = np.round([max(0, center - radius), min(1, center + radius)], 6).tolist()
            s["first_miss"] = next((r["seed"] for r in runs if not r["held"]), None)
            stats.setdefault(k, {})[m] = s
            if k == "robust":
                continue
            d = np.array(
                [
                    int(x["held"]) - int(y["held"])
                    for x, y in zip(groups["robust", m], runs, strict=True)
                ]
            )
            counts = np.bincount(d + 1, minlength=3)
            boot = rng.multinomial(N, counts / N, size=20000)
            ci = np.quantile((boot[:, 2] - boot[:, 0]) / N, [0.025, 0.975])
            pairs.append(
                dict(
                    mode=m,
                    a="robust",
                    b=k,
                    wins=int(counts[2]),
                    ties=int(counts[1]),
                    losses=int(counts[0]),
                    difference=round(float(d.mean()), 6),
                    bootstrap95=np.round(ci, 6).tolist(),
                )
            )
    return dict(
        freeze_sha256=stamp,
        n=len(rows),
        steps=sum(x["steps"] for x in rows),
        metrics=stats,
        paired=pairs,
    )


def run(workers, dev):
    if not dev:
        audit.check(evaluate.ID)
        meta = audit.check(ID)
        assert meta["methods"] == list(METHODS)
        stamp = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
        cache = ASSETS / ("judge-" + stamp)
        cache.mkdir(exist_ok=True)

    def path(j):
        return cache / ("-".join(map(str, j)) + ".json")

    todo = []
    for mode in MODES:
        seed = (WIDE if mode == "wide" else BASE) if not dev else 635090
        for k in METHODS[:2] if dev else METHODS:
            for j in range(0, dev or N, 16):
                todo.append((k, mode, seed + j, min(16, (dev or N) - j)))
    work = [j for j in todo if dev or not path(j).is_file()]
    print(len(work), "new chunks", flush=True)
    t0 = time.monotonic()
    output = []
    with ProcessPoolExecutor(
        max_workers=workers, initializer=initialize, mp_context=mp.get_context("spawn")
    ) as ex:
        for i, (j, rows) in enumerate(zip(work, ex.map(play, work), strict=True), 1):
            if dev:
                output.extend(rows)
            else:
                tmp = path(j).with_suffix(".part")
                audit.save(tmp, rows)
                tmp.replace(path(j))
            if i % 24 == 0 or i == len(work):
                print(i, len(work), j[:2], round(time.monotonic() - t0, 1), flush=True)
    if dev:
        for k in METHODS[:2]:
            for mode in MODES:
                s = arena.stats([r for r in output if r["method"] == k and r["mode"] == mode])
                print(k, mode, s["passed"], s["n"], s["deg"], s["mm"])
        return
    audit.check(evaluate.ID)
    audit.check(ID)
    for j in todo:
        entries = json.loads(path(j).read_text())
        assert len(entries) == j[3]
        assert all(
            (r["method"], r["mode"], r["seed"]) == (j[0], j[1], j[2] + i)
            for i, r in enumerate(entries)
        )
        output += entries
    summary = summarize(output, stamp)
    raw = "".join(
        json.dumps(r, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n" for r in output
    ).encode()
    summary["uncompressed_sha256"] = hashlib.sha256(raw).hexdigest()
    dest = ASSETS / "evaluated-v2"
    dest.mkdir(exist_ok=True)
    (dest / "episodes.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    audit.save(dest / "scores.json", summary)
    print("done", len(output), summary["uncompressed_sha256"])


def verify():
    report = json.loads((REPORT / "scores.json").read_text())
    raw = gzip.decompress((REPORT / "episodes.jsonl.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == report.pop("uncompressed_sha256")
    rows = [json.loads(r) for r in raw.splitlines()]
    assert summarize(rows, audit.digest(HERE.parent / "freeze" / (ID + ".json"))) == report
    print("Verified all", len(rows), "second-round evaluations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=["check", "dev", "freeze", "run", "verify"])
    parser.add_argument("-j", type=int, default=3)
    args = parser.parse_args()
    if args.task == "check":
        check()
    elif args.task == "freeze":
        print(freeze())
    elif args.task == "verify":
        verify()
    else:
        run(args.j, 64 if args.task == "dev" else 0)
