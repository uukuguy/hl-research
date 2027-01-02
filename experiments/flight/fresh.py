"""A fresh course and wind per race. Save seeds before simulating, replay on demand."""

import argparse
import hashlib
import json
import secrets
from pathlib import Path

import numpy as np

from choose import choose
from courses import DT, PACES, Physics, plan
from geometry import features
from pace import COST, HERE, pick, predict
from score import summary

N = 1024


def uniform(seed):
    if not 0 < seed < 2**32:
        raise ValueError("nonzero uint32 seed required")
    while True:
        seed ^= (seed << 13) & 0xFFFFFFFF
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xFFFFFFFF
        yield seed / 4294967296.0


def course(seed):
    rand = uniform(seed)
    spread = 0.75 + 2.95 * next(rand)
    gates = []
    x = 0.0
    for _ in range(9):
        x += 6.8 + 3 * next(rand)
        gates.append(
            [
                x,
                spread * (2 * next(rand) - 1),
                2.5 + 3 * next(rand),
                0.76 + 0.56 * next(rand),
            ]
        )
    return np.array(gates)


def breeze(seed, steps):
    rand = uniform(seed)
    amp = 0.35 + 1.55 * next(rand)
    t = np.arange(steps)[:, None] * DT
    freq, phase, bias = ([next(rand) for _ in range(3)] for _ in range(3))
    g = (
        np.sin(t * (0.7 + 1.7 * np.array(freq)) + np.array(phase) * 6.28)
        + np.array(bias) * 1.2
        - 0.6
    )
    return (g * amp * np.array([0.6, 1.0, 0.5])).astype(np.float32)


def draw(n):
    used = set()

    def take():
        while True:
            s = secrets.randbits(32)
            if s and s not in used:
                used.add(s)
                return s

    return [[take(), take()] for _ in range(n)]


def play(source, work, seeds):
    engine = Physics(source, work)
    if len(seeds) != N or len(set(np.ravel(seeds))) != 2 * N:
        raise ValueError("incomplete or duplicate seed")
    rules = json.loads((HERE / "policies.json").read_text())["policies"]
    classifier = json.loads((work / "model.json").read_text())
    data = np.empty((N, 1, len(PACES), 6))
    courses = [course(p) for p, _ in seeds]
    all_gates = np.concatenate(courses)
    assert len(np.unique(all_gates, axis=0)) == 9 * N
    x = np.array([features(g) for g in courses])
    actions = {name: np.array([pick(r, z) for z in x]) for name, r in rules.items()}
    actions["network"] = predict(classifier, x).argmin(axis=1)
    from_code = np.array([PACES.index(choose(gates)) for gates in courses])
    assert np.array_equal(from_code, actions["teacher"])
    actions["teacher"] = from_code
    # Every choice has been made before exposing any simulation outcomes.
    for i, ((_, s), gates) in enumerate(zip(seeds, courses, strict=True)):
        for j, pace in enumerate(PACES):
            ref = plan(gates, pace)
            data[i, 0, j] = engine.run(gates, ref, breeze(s, len(ref)))
        if i % 128 == 0:
            print("completed", i, flush=True)
    np.save(work / "fresh.npy", data)
    cost = np.where(data[:, :, :, 5] == 0, data[:, :, :, 1], COST)
    actions["hindsight"] = cost[:, 0].argmin(axis=1)
    prices = {}
    result = {
        "races": N,
        "gates": len(all_gates),
        "simulations": N * len(PACES),
        "methods": {},
    }
    for name, a in actions.items():
        value, prices[name] = summary(data[np.arange(N), :, a, :])
        value["pace_counts"] = np.bincount(a, minlength=len(PACES)).tolist()
        result["methods"][name] = value
        print(name, value["complete"], value["penalty_time"], value["time_if_finished"])
    difference = {}
    boot = np.random.default_rng(9201).integers(0, N, (3000, N))
    for k, p in prices.items():
        d = prices["teacher"] - p
        difference[k] = {
            "mean": round(float(np.mean(d)), 5),
            "won": int(sum(d < 0)),
            "lost": int(sum(d > 0)),
            "interval": np.quantile(d[boot].mean(axis=1), [0.025, 0.975])
            .round(4)
            .tolist(),
        }
    result["program_minus_baseline"] = difference
    result["picks"] = {k: "".join(map(str, v)) for k, v in actions.items()}
    (work / "fresh.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--draw", type=Path, help="Write a NEW panel of 1024 random seed pairs"
    )
    p.add_argument("--seeds", type=Path, default=HERE / "seeds.json")
    p.add_argument("--source", type=Path)
    p.add_argument("--work", type=Path)
    args = p.parse_args()
    if args.draw:
        with args.draw.open("x") as f:
            f.write(json.dumps(draw(N)) + "\n")
        print(hashlib.sha256(args.draw.read_bytes()).hexdigest())
    else:
        play(args.source, args.work, json.loads(args.seeds.read_bytes()))
