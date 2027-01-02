"""Search for feedback code. Rank by paired simulation, holding future IDs out."""

import json
import os
import time
from pathlib import Path

import numpy as np
from physics import ASSETS
from servo import DEFAULT

BLOBS = ["basis", "sat1", "sat7", "sat31"]
NAMES = [
    "smoothing",
    "memory",
    "integral",
    "proportional",
    "limit",
    "rescale",
    "keep_on_change",
    "start",
    "tangential",
    "velocity",
    "joints",
    "drive",
    "brake",
    "x_gain",
    "y_gain",
    "z_gain",
    "x_trim",
    "y_trim",
    "z_trim",
    "map",
]
REFERENCE = np.r_[DEFAULT, 0.0, 1, 1, 1, 0, 0, 0, 0]
LO = np.array(
    [
        0.018,
        0.90,
        -0.02,
        -0.45,
        0.05,
        0,
        0,
        8,
        0,
        0.6,
        0.72,
        0.74,
        -2,
        0.45,
        0.45,
        0.4,
        -0.35,
        -0.35,
        -0.4,
        0,
    ]
)
HI = np.array(
    [
        1,
        1,
        0.08,
        0.65,
        1.0,
        0.96,
        1,
        105,
        1,
        1.65,
        1.35,
        1.23,
        3,
        1.8,
        1.8,
        1.65,
        0.35,
        0.35,
        0.45,
        3,
    ]
)
SIGMA = np.array(
    [
        0.15,
        0.017,
        0.014,
        0.19,
        0.16,
        0.22,
        0.33,
        17,
        0.3,
        0.16,
        0.1,
        0.065,
        0.93,
        0.22,
        0.22,
        0.17,
        0.105,
        0.105,
        0.14,
        0.9,
    ]
)


def propose(rng, parents, n, temp=1.0):
    out = [p.copy() for p in parents]
    if len(out) == 1:
        out.extend([np.r_[REFERENCE[:-1], j] for j in range(1, 4)])
    while len(out) < n:
        base = parents[rng.integers(len(parents))].copy()
        if rng.random() < 0.16:
            base = REFERENCE.copy()
            base[19] = rng.integers(4)
        if rng.random() < 0.34 and len(parents) > 1:
            r = parents[rng.integers(len(parents))]
            mask = rng.random(len(base)) < 0.4
            base[mask] = r[mask]
        if rng.random() < 0.35:
            base[0] = np.exp(rng.uniform(-3.8, 0))
            base[7] = rng.integers(16, 86)
        mask = rng.random(len(base)) < rng.uniform(0.12, 0.92)
        base += rng.normal(size=len(base)) * SIGMA * mask * rng.uniform(0.23, 1.25) * temp
        # Structural edits: omit I, D, or P. Toggle reset and the startup window.
        for j in (2, 3, 12):
            if rng.random() < 0.25:
                base[j] = 0
        if rng.random() < 0.12:
            base[2] = 0
            base[3] = 0
            base[12] = 0
        if rng.random() < 0.25:
            base[6] = int(rng.random() > 0.5)
        if rng.random() < 0.13:
            base[19] = rng.integers(4)
        base[[7, 19]] = np.rint(base[[7, 19]])
        out.append(np.clip(base, LO, HI))
    return np.array(out, dtype=np.float32)


def judge(x):
    g = x.reshape(*x.shape[:2], 3, 150, 4)
    dot, dist, z = [g[..., i] for i in range(3)]
    success = (dot > 0.95) & (dist < 0.075)
    hit = success[..., -20:].all(-1)
    passed = hit.all(-1)
    drop = (z < 0.075).any(axis=(-1, -2))
    margin = np.minimum((dot - 0.95) / 0.10, (0.075 - dist) / 0.035)
    dense = 1 / (1 + np.exp(-np.clip(margin * 3, -10, 10)))
    credit = (
        0.28 * passed
        + 0.27 * hit.mean(2)
        + 0.2 * success.mean((2, 3))
        + 0.25 * dense[:, :, :, 75:].mean((2, 3))
        - 0.12 * drop
    )
    per = credit.mean(1)
    return np.c_[per, passed.mean(1), hit.mean((1, 2)), success.mean((1, 2, 3)), drop.mean(1)]


def read_blobs(folder=ASSETS):
    return [(Path(folder) / (name + ".bin")).read_bytes() for name in BLOBS]


def knockout(world, rng, shortlist, per, rounds=2):
    per = world.n // len(shortlist)
    history = []
    for k in range(rounds):
        seeds = np.arange(320000 + per * k, 320000 + per * (k + 1))
        history.append(judge(world.run(shortlist, seeds)))
    stats = np.mean(history, axis=0)
    return stats[np.argsort(-stats[:, 0])], shortlist[np.argsort(-stats[:, 0])]


def search(n=64, per=24, rounds=32, max_seconds=540, light=False, seed=5118, device="cuda:0"):
    from importlib.metadata import version

    import warp as wp
    from gpu_servo import Servo
    from gpu_world import World

    wp.config.log_level = wp.LOG_WARNING
    start = time.perf_counter()
    wp.init()
    if not wp.is_cuda_available():
        raise RuntimeError("Select a GPU runtime before launching.")
    print("Compiling", wp.get_device(device).name, "worlds", n * per, flush=True)
    world = World(n * per, Servo(read_blobs()), device, light)
    rng = np.random.default_rng(seed)
    parents = [REFERENCE.copy()]
    out = {
        "gpu": wp.get_device(device).name,
        "versions": {
            k: version(k)
            for k in ["warp-lang", "mujoco", "mujoco-warp", "gymnasium-robotics", "numpy"]
        },
        "n": n,
        "per": per,
        "seed": seed,
        "light": light,
        "columns": NAMES,
        "stats": ["selection", "passed", "stages", "frames", "dropped"],
        "rounds": [],
    }
    path = ASSETS / "gpu-results.json"

    def save():
        out["seconds"] = round(time.perf_counter() - start, 3)
        tmp = path.with_suffix(".new")
        tmp.write_text(json.dumps(out, allow_nan=False))
        tmp.replace(path)

    warm = world.run(np.tile(REFERENCE, (n, 1)), np.arange(per), 12)
    assert np.allclose(warm[:, :, 0, 1], 0.00039004, atol=0.00003)
    print("Preflight OK", round(time.perf_counter() - start, 1), "seconds", flush=True)
    step_times = []
    for r in range(rounds):
        tic = time.perf_counter()
        pop = propose(rng, parents, n, max(0.35, 1 - r / rounds))
        seeds = np.arange(42000 + per * r, 42000 + per * (r + 1))
        values = judge(world.run(pop, seeds))
        dt = time.perf_counter() - tic
        step_times.append(dt)
        order = np.argsort(-values[:, 0])
        parents = pop[order[: n // 8]].astype(float)
        out["rounds"].append(
            dict(
                round=r,
                first=int(seeds[0]),
                seconds=round(dt, 3),
                iteration_flag_fraction=world.limit_fraction,
                pop=pop.tolist(),
                values=values.round(6).tolist(),
            )
        )
        save()
        print(
            f"{r + 1:02d} | {dt:.2f}s | {int(n * per * 2250 / dt):,} physics steps/s | top",
            values[order[0]].round(3),
            "median",
            round(float(np.median(values[:, 0])), 3),
            flush=True,
        )
        if time.perf_counter() - start + 1.3 * np.mean(step_times) > max_seconds:
            break
    top = [np.asarray(parents[0]), REFERENCE]
    for row in reversed(out["rounds"]):
        for j in np.argsort(-np.array(row["values"])[:, 0])[:3]:
            p = np.array(row["pop"][j])
            if len(top) < 16 and not any(np.allclose(p, q) for q in top):
                top.append(p)
    while len(top) < 16:
        top.append(pop[len(top)])
    if time.perf_counter() - start + 1.4 * np.mean(step_times) < max_seconds + 60:
        summary, best = knockout(world, rng, np.array(top), per, rounds=1)
        out["qualifier"] = {
            "pop": best.tolist(),
            "values": summary.tolist(),
            "first": 320000,
            "n": n * per // 16,
        }
        print("Qualifier", summary[:3].round(4), flush=True)
    world.close()
    save()
    print("COMPLETE", len(out["rounds"]), "rounds", out["seconds"], "s", flush=True)
    return out


if __name__ == "__main__":
    search(
        n=int(os.getenv("POP", "64")),
        per=int(os.getenv("TRIALS", "24")),
        rounds=int(os.getenv("ROUNDS", "32")),
        max_seconds=int(os.getenv("LIMIT", "540")),
        light=(os.getenv("LIGHT", "0") == "1"),
    )
