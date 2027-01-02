"""Paired post-intervention replay. Whole trajectories in Gym; no cached hand states."""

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
import wasm
from physics import ASSETS, environment

import audit

SPLITS = {
    "switch": (18300000, 512, 1.0),
    "push": (18300000, 512, 1.0),
    "strong": (18400000, 256, 1.5),
}
PROGRAMS = ("graph", "reflex")
ID = "adroit-v3"
REPORT = HERE.parent / "results/reflex"


class ForceScale:
    """Only the physics step sees the external push. Retain v1 timing exactly."""

    def __init__(self, env):
        self.env = env
        self.unwrapped = self
        self.factor = 1.0

    def __getattr__(self, name):
        return getattr(self.env.unwrapped, name)

    def reset(self, seed):
        return self.env.reset(seed=seed)

    def step(self, action):
        self.data.xfrc_applied[self.obj_body_id, :3] *= self.factor
        return self.env.unwrapped.step(action)


def init():
    global scene, players
    evaluate.init()
    scene = ForceScale(environment())
    players = {k: wasm.policy(k) for k in PROGRAMS}


def episode(k, mode, seed, callback=None):
    scene.factor = SPLITS[mode][2]
    return arena.episode(
        scene, players[k], seed, "switch" if mode == "switch" else "push", record=callback
    )


def play(job):
    mode, start = job
    out = []
    for s in range(start, start + 8):
        pair = [dict(method=k, mode=mode, **episode(k, mode, s)) for k in PROGRAMS]
        assert pair[0]["parts"][:2] == pair[1]["parts"][:2]
        out += pair
    return out


def freeze():
    audit.check("adroit-v1")
    src = ["audit.py", "freeze/adroit-v1.json", "generalize/make.py"] + [
        str(p.relative_to(HERE.parent))
        for p in sorted(HERE.iterdir())
        if p.suffix in {".py", ".md", ".h"}
    ]
    assets = [
        "plan.bin",
        "wrist.json",
        "cpu/hl_reflex.c",
        "cpu/hl_reflex.wasm",
        "wrist-first.npz",
        "wrist-fit.npz",
    ]
    return audit.lock(
        ID,
        src,
        assets,
        dict(programs=list(PROGRAMS), splits={k: list(v) for k, v in SPLITS.items()}),
    )


def test():
    init()
    pilot = np.load(ASSETS / "wrist-first.npz")
    fits = np.load(ASSETS / "wrist-fit.npz")
    choice = json.loads((ASSETS / "wrist.json").read_text())
    assert choice["index"] == int(fits["scores"].argmax())
    j = choice["index"]
    assert np.array_equal(fits["parameters"][j], choice["gains"])
    m = 0.0
    for i in range(16):
        mode = "push" if i % 2 == 0 else "switch"
        for k, start, saved in [
            ("graph", 619083, pilot["outcomes"][i, 0]),
            ("reflex", 722834, fits["outcomes"][i, j]),
        ]:
            values = []

            def record(_u, t, o, _ok, _f, _act, values=values):
                if t >= 430:
                    values.append([np.linalg.norm(o[42:45]), np.linalg.norm(o[39:42])])

            row = episode(k, mode, start + i, record)
            a = np.max(values, 0)
            m = max(m, float(np.max(abs(a - saved))))
            assert row["parts"][-1] == int(a[0] < np.sqrt(0.1) and a[1] < 0.075)
            assert np.allclose(a, saved, atol=5e-5, rtol=5e-5), (i, k, a, saved)
    print("32 Gym replays agree with development measurements; maximum absolute error", m)
    for mode in SPLITS:
        play((mode, 623116))
    scene.env.close()


def summary(rows, stamp):
    by = {}
    for row in rows:
        by.setdefault((row["method"], row["mode"]), []).append(row)
    stats = {k: {} for k in PROGRAMS}
    paired = []
    rng = np.random.default_rng(88277)
    for mode, (start, n, _) in SPLITS.items():
        for k in PROGRAMS:
            runs = by[k, mode]
            assert [r["seed"] for r in runs] == list(range(start, start + n))
            stat = arena.stats(runs)
            z = 1.959963984540054
            p = stat["passed"] / n
            h = (p + z * z / (2 * n)) / (1 + z * z / n)
            w = z * np.sqrt(p * (1 - p) / n + (z / (2 * n)) ** 2) / (1 + z * z / n)
            stat["wilson95"] = np.round([h - w, h + w], 6).tolist()
            stats[k][mode] = stat
        a, b = by["reflex", mode], by["graph", mode]
        assert all(x["parts"][:2] == y["parts"][:2] for x, y in zip(a, b, strict=True))
        diff = np.array([int(x["held"]) - int(y["held"]) for x, y in zip(a, b, strict=True)])
        counts = np.bincount(diff + 1, minlength=3)
        boot = rng.multinomial(n, counts / n, size=20000)
        ci = np.quantile((boot[:, 2] - boot[:, 0]) / n, [0.025, 0.975])
        paired.append(
            dict(
                mode=mode,
                a="reflex",
                b="graph",
                wins=int(counts[2]),
                ties=int(counts[1]),
                losses=int(counts[0]),
                difference=round(float(diff.mean()), 6),
                bootstrap95=np.round(ci, 6).tolist(),
            )
        )
    assert len(rows) == 2 * sum(x[1] for x in SPLITS.values())
    return dict(
        n=len(rows),
        steps=sum(r["steps"] for r in rows),
        metrics=stats,
        paired=paired,
        freeze_sha256=stamp,
    )


def run(workers):
    audit.check("adroit-v1")
    audit.check(ID)
    stamp = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
    cache = ASSETS / ("judge-" + stamp)
    cache.mkdir(exist_ok=True)
    todo = [(mode, s) for mode, (start, n, _) in SPLITS.items() for s in range(start, start + n, 8)]

    def path(j):
        return cache / f"{j[0]}-{j[1]}.json"

    work = [j for j in todo if not path(j).is_file()]
    t = time.monotonic()
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init, mp_context=mp.get_context("spawn")
    ) as pool:
        for i, (j, rows) in enumerate(zip(work, pool.map(play, work), strict=True), 1):
            tmp = path(j).with_suffix(".part")
            audit.save(tmp, rows)
            tmp.replace(path(j))
            if i % 10 == 0 or i == len(work):
                print(i, len(work), j, round(time.monotonic() - t, 1), flush=True)
    audit.check("adroit-v1")
    audit.check(ID)
    out = []
    for j in todo:
        part = json.loads(path(j).read_text())
        assert len(part) == 16 and all(
            (r["method"], r["mode"], r["seed"]) == (PROGRAMS[i % 2], j[0], j[1] + i // 2)
            for i, r in enumerate(part)
        )
        out += part
    report = summary(out, stamp)
    raw = "".join(
        json.dumps(r, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n" for r in out
    ).encode()
    report["uncompressed_sha256"] = hashlib.sha256(raw).hexdigest()
    dest = ASSETS / "evaluated-v3"
    dest.mkdir(exist_ok=True)
    (dest / "episodes.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    audit.save(dest / "scores.json", report)
    print("done", report["paired"])


def verify():
    report = json.loads((REPORT / "scores.json").read_text())
    raw = gzip.decompress((REPORT / "episodes.jsonl.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == report.pop("uncompressed_sha256")
    rows = [json.loads(r) for r in raw.splitlines()]
    assert summary(rows, audit.digest(HERE.parent / "freeze" / (ID + ".json"))) == report
    print("Verified all", len(rows), "wrist-correction episodes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=["check", "freeze", "run", "verify"])
    parser.add_argument("-j", type=int, default=3)
    args = parser.parse_args()
    if args.task == "check":
        test()
    elif args.task == "freeze":
        print(freeze())
    elif args.task == "verify":
        verify()
    else:
        run(args.j)
