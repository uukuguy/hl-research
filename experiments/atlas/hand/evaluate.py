"""Freeze the submitted programs before evaluation. Replays use the exact frozen bytes."""

import argparse
import gc
import gzip
import hashlib
import json
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from arena import SHIFTS, SUITES, episode, stats
from physics import ASSETS, environment

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import audit

SPLIT = {**SUITES, **SHIFTS}
MAIN = ("original", "bias", "switch", "push", "offset", "mass")
PAIR = ("switch", "push")
RAW = ("initial", "constant", "random", "random-bits", "exploration")
MATRIX = {
    "tiny": MAIN,
    "shield": MAIN,
    "hold": MAIN,
    "feedback": MAIN,
    "bc": MAIN,
    "dapg": MAIN,
    "graph": PAIR,
    "graph3": PAIR,
    "graph2": PAIR,
    "myopic": PAIR,
    "trim": PAIR,
    "small": PAIR,
    "basis": MAIN[:4],
    "saturated": MAIN[:4],
    "bits": MAIN[:2],
    "exploration": MAIN[:4],
    **{k: ("original",) for k in RAW[:-1]},
}
ID = "adroit-v1"
REPORT = HERE.parent / "results" / "hand"
WASM = ("tiny", "shield", "hold", "feedback", "graph")


def freeze():
    src = ["PROTOCOL.md", "audit.py"]
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and p.suffix in {".py", ".h", ".wat"}:
            src.append(p.relative_to(HERE.parent).as_posix())
    params = [
        "bc.npz",
        "sets/pen-v0.pickle",
        "gpu-results.json",
        "gpu-program.bin",
        "sat31.bin",
        "stable.bin",
        "tiny.bin",
        "shield.bin",
        "plan.bin",
        "bits.bin",
        "basis.bin",
        "graph2.bin",
        "graph3.bin",
        "myopic.bin",
        "trim.bin",
        "small.bin",
    ]
    params.extend(k + ".bin" for k in RAW)
    params.extend("cpu/hl_" + k + "." + ext for k in WASM for ext in ("wasm", "c"))
    settings = dict(
        schema=1,
        suites={m: list(v) for m, v in SPLIT.items()},
        matrix={k: list(modes) for k, modes in MATRIX.items()},
        primary_dynamic="graph",
        scorer="Gymnasium Robotics 1.4.3 / MuJoCo 4.2.0",
        parameters="Compared in the same official CPU task, using released WASM modules directly.",
    )
    return audit.lock(ID, src, sorted(params), settings)


def controller(k):
    if k in WASM:
        if k in ("tiny", "shield"):
            from tiny import policy
        else:
            from wasm import policy
        return policy(name=k)
    if k in ("graph3", "graph2", "myopic", "trim", "small"):
        from graph import policy

        return policy((ASSETS / (k + ".bin")).read_bytes())
    if k in ("basis", "saturated"):
        from servo import DEFAULT, program

        raw = (ASSETS / ("basis.bin" if k == "basis" else "gpu-program.bin")).read_bytes()
        return program(raw[:1276], DEFAULT)
    if k == "bc":
        from imitate import policy

        with np.load(ASSETS / "bc.npz") as z:
            return policy(z)
    if k == "dapg":
        from dapg import policy

        return policy()
    from binary import unpack
    from repertoire import selector

    blob = (ASSETS / (k + ".bin")).read_bytes()
    if k == "bits":
        blob = unpack(blob)
    if k not in (*RAW, "bits"):
        raise ValueError(k)
    return selector(blob, True)


def init():
    global actors, worlds
    actors, worlds = {}, {}
    import importlib.metadata as version

    import mujoco

    if mujoco.__version__ != "4.2.0" or version.version("gymnasium-robotics") != "1.4.3":
        raise ValueError("pinned environments required")


def play(job):
    k, mode, start, count = job
    group = mode if mode in SHIFTS else "base"
    if group not in worlds:
        worlds[group] = environment()
    if k not in actors:
        actors[k] = controller(k)
    return [
        dict(method=k, mode=mode, **episode(worlds[group], actors[k], s, mode))
        for s in range(start, start + count)
    ]


def combine(groups):
    results = {}
    for (k, mode), items in groups.items():
        b, n = SPLIT[mode]
        assert [r["seed"] for r in items] == list(range(b, b + n))
        s = stats(items)
        win = s["passed"]
        z = 1.959963984540054
        p = win / n
        shift = (p + z * z / (2 * n)) / (1 + z * z / n)
        half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        s["wilson95"] = [
            round(float(max(0, shift - half)), 6),
            round(float(min(1, shift + half)), 6),
        ]
        s["first_miss"] = next((r["seed"] for r in items if not r["held"]), None)
        results.setdefault(k, {})[mode] = s
    return results


def comparisons(groups):
    pairs = [
        ("tiny", "dapg"),
        ("tiny", "bc"),
        ("shield", "tiny"),
        ("shield", "bits"),
        ("hold", "bc"),
        ("hold", "dapg"),
        ("hold", "exploration"),
        ("hold", "shield"),
        ("feedback", "basis"),
        ("feedback", "saturated"),
        ("graph", "hold"),
        ("graph", "tiny"),
        ("graph", "dapg"),
        ("graph", "bc"),
        ("graph", "graph3"),
        ("graph", "myopic"),
        ("graph", "trim"),
        ("graph", "small"),
        ("graph", "feedback"),
        ("exploration", "random"),
        ("exploration", "constant"),
        ("bits", "random-bits"),
    ]
    data = []
    rng = np.random.default_rng(318962)
    for a, b in pairs:
        for mode in SPLIT:
            if (a, mode) not in groups or (b, mode) not in groups:
                continue
            ra, rb = groups[a, mode], groups[b, mode]
            assert [r["seed"] for r in ra] == [r["seed"] for r in rb]
            delta = np.array([int(x["held"]) - int(y["held"]) for x, y in zip(ra, rb, strict=True)])
            n = len(delta)
            counts = np.bincount(delta + 1, minlength=3)
            # Exact count representation of iid paired resampling of ternary differences.
            sample = rng.multinomial(n, counts / n, size=20000)
            boot = (sample[:, 2] - sample[:, 0]) / n
            data.append(
                dict(
                    a=a,
                    b=b,
                    mode=mode,
                    n=n,
                    wins=int(counts[2]),
                    ties=int(counts[1]),
                    losses=int(counts[0]),
                    difference=round(float(delta.mean()), 6),
                    bootstrap95=np.round(np.quantile(boot, [0.025, 0.975]), 6).tolist(),
                )
            )
    return data


def aggregate(rows, stamp):
    groups = {}
    for row in rows:
        groups.setdefault((row["method"], row["mode"]), []).append(row)
    assert set(groups) == {(k, m) for k in MATRIX for m in MATRIX[k]}
    return dict(
        freeze_sha256=stamp,
        n=len(rows),
        steps=sum(r["steps"] for r in rows),
        metrics=combine(groups),
        paired=comparisons(groups),
    )


def jobs(dev=False):
    for method, modes in MATRIX.items():
        for mode in modes:
            if dev:
                yield (method, mode, 36515, 2)
            else:
                start, n = SPLIT[mode]
                for b in range(0, n, 16):
                    yield (method, mode, start + b, min(16, n - b))


def run(workers=3, dev=False):
    if dev:
        path = ASSETS / "preflight"
        stamp = None
    else:
        settings = audit.check(ID)
        stamp = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
        assert settings["matrix"] == {k: list(m) for k, m in MATRIX.items()}
        assert settings["suites"] == {k: list(v) for k, v in SPLIT.items()}
        path = ASSETS / ("judge-" + stamp)
    path.mkdir(exist_ok=True)
    todo = list(jobs(dev))

    def outfile(j):
        k, m, s, n = j
        return path / f"{k}-{m}-{s}-{n}.json"

    work = [j for j in todo if dev or not outfile(j).exists()]
    print(
        "new chunks", len(work), "of", len(todo), "episodes", sum(j[-1] for j in todo), flush=True
    )
    start = time.monotonic()
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init, mp_context=mp.get_context("spawn")
    ) as pool:
        for i, (j, rows) in enumerate(zip(work, pool.map(play, work), strict=True), 1):
            dest = outfile(j)
            temp = dest.with_suffix(".part")
            audit.save(temp, rows)
            temp.replace(dest)
            if i % 40 == 0 or i == len(work):
                print(i, len(work), j[:2], round(time.monotonic() - start, 1), flush=True)
    if dev:
        return
    audit.check(ID)
    rows = []
    for j in todo:
        part = json.loads(outfile(j).read_text())
        assert all(
            (r["method"], r["mode"], r["seed"]) == (j[0], j[1], j[2] + i)
            for i, r in enumerate(part)
        )
        assert len(part) == j[3]
        rows.extend(part)
    result = aggregate(rows, stamp)
    raw = "".join(
        json.dumps(r, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n" for r in rows
    ).encode()
    result["uncompressed_sha256"] = hashlib.sha256(raw).hexdigest()
    dest = ASSETS / "evaluated"
    dest.mkdir(exist_ok=True)
    (dest / "episodes.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    audit.save(dest / "scores.json", result)
    print("elapsed", round(time.monotonic() - start, 1), result["uncompressed_sha256"], flush=True)


def verify():
    summary = json.loads((REPORT / "scores.json").read_text())
    raw = gzip.decompress((REPORT / "episodes.jsonl.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == summary.pop("uncompressed_sha256")
    rows = [json.loads(x) for x in raw.splitlines()]
    stamp = audit.digest(HERE.parent / "freeze" / (ID + ".json"))
    assert aggregate(rows, stamp) == summary
    print("Verified", len(rows), "episodes", stamp)


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("task", choices=["preflight", "freeze", "run", "verify"])
    arg.add_argument("-j", "--workers", type=int, default=3)
    options = arg.parse_args()
    if options.task == "freeze":
        print(freeze())
    elif options.task == "verify":
        verify()
    else:
        run(options.workers, options.task == "preflight")
    gc.collect()
