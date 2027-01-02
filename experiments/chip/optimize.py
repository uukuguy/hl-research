"""Fit only on Ariane. After freezing, run paired auctions on whole new circuits."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor

from grid import FANOUT, HERE, Board

METHODS = ("anneal", "greedy", "centroid", "program", "network", "direct", "shuffled")
SEEDS = [8129 + i * 37 for i in range(8)]
BUDGET = 2048


def training(b):
    x = []
    y = []
    for j in range(8):
        b.reset()
        for i, dst, limit in b.proposals(np.random.default_rng(900 + j), 1536):
            x.append(b.features(i[:1], dst[:1])[0])
            y.append(b.step(i[0], dst[0], limit))
        b.check()
    return np.stack(x), np.array(y)


def basis(x):
    return np.column_stack(
        [
            x,
            x[:, :2] * x[:, 7:8],
            np.maximum(0, x[:, :2]),
            x[:, 0] * x[:, 1],
            x[:, 4] * x[:, 6],
        ]
    )


def fit(b, work):
    x, y = training(b)
    mdl = MLPRegressor(
        hidden_layer_sizes=(32, 16),
        max_iter=512,
        random_state=128,
        early_stopping=True,
        validation_fraction=0.12,
        tol=1e-5,
    )
    mdl.fit(x, y)
    q = []
    # Probes at the initial and previously visited configurations only.
    b.reset()
    rng = np.random.default_rng(743)
    for i, d, z in b.proposals(rng, 1024):
        q.append(b.features(i, d))
        j = int(rng.integers(FANOUT))
        b.step(i[j], d[j], z)
    b.check()
    q = np.vstack(q)
    pred = mdl.predict(q)
    params = {}
    for label, inputs, reply in (
        ("program", q, pred),
        ("direct", x, y),
        ("shuffled", q, rng.permutation(pred)),
    ):
        reg = Ridge(alpha=1.0).fit(basis(inputs), reply)
        params[label] = reg.coef_.round(7).tolist()
    meta = {
        "teacher_training": len(y),
        "queries": len(pred),
        "network_epochs": mdl.n_iter_,
        "coefficients": params,
    }
    (work / "learned.json").write_text(json.dumps(meta, indent=2) + "\n")
    pack = {f"w{i}": w for i, w in enumerate(mdl.coefs_)}
    pack.update({f"b{i}": x for i, x in enumerate(mdl.intercepts_)})
    np.savez(work / "network.npz", **pack)
    # No intercept is needed when sorting scores.
    terms = [f"x[:, {k}]" for k in range(8)] + [
        "x[:, 0] * x[:, 7]",
        "x[:, 1] * x[:, 7]",
        "x[:, 0].clip(min=0)",
        "x[:, 1].clip(min=0)",
        "x[:, 0] * x[:, 1]",
        "x[:, 4] * x[:, 6]",
    ]
    lines = [
        "# Generated on Ariane. Rank the 12 legal proposals before exact evaluation.",
        "def rank(x):",
        "    return (",
    ]
    for coefficient, term in zip(params["program"], terms, strict=True):
        lines.append(f"        {coefficient:+.7f} * {term}")
    (work / "rank.py").write_text("\n".join([*lines, "    )", ""]))
    print(meta["teacher_training"], meta["queries"], meta["network_epochs"])


def play(board, seed, method, rank, model, coeffs, budget):
    start = time.perf_counter()
    board.reset()
    best = board.total
    where = board.home
    track = [round(float(best), 5)]
    for t, (who, dst, limit) in enumerate(
        board.proposals(np.random.default_rng(seed), budget), start=1
    ):
        choice = 0
        if method not in ("anneal", "greedy"):
            x = board.features(who, dst)
            if method == "network":
                z = x
                for i in range(3):
                    z = z @ model[f"w{i}"] + model[f"b{i}"]
                    if i < 2:
                        z = np.maximum(z, 0)
                scores = z[:, 0]
            elif method == "centroid":
                scores = x[:, 0] + x[:, 1]
            elif method == "program":
                scores = rank(x)
            else:
                scores = basis(x) @ coeffs[method]
            choice = int(scores.argmin())
        board.step(who[choice], dst[choice], 0.0 if method == "greedy" else limit)
        if board.total < best:
            best = board.total
            where = board.where.copy()
        if t % 128 == 0:
            track.append(round(float(best), 5))
    seconds = time.perf_counter() - start
    board.check()
    out = board.record(board.slots[where])
    assert (
        abs(out["hpwl"] - best) < 1.0e-4
        and not out["pairs"]
        and out["max_overflow_um"] < 1.0e-6
    )
    return {
        "seed": seed,
        "seconds": round(seconds, 5),
        "placement": where.tolist(),
        "curve": track,
        **out,
    }


def benchmark(b, work, part):
    import importlib.util

    src = HERE if part == "test" else work
    for file in ("rank.py", "learned.json"):
        assert (src / file).read_bytes() == (work / file).read_bytes()
    spec = importlib.util.spec_from_file_location("rank", src / "rank.py")
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    params = json.loads((src / "learned.json").read_bytes())["coefficients"]
    model = dict(np.load(work / "network.npz"))
    probe = np.random.default_rng(1).normal(size=(1200, 8))
    assert np.allclose(policy.rank(probe), basis(probe) @ params["program"])
    start = b.record(b.slots[b.home])
    assert not start["pairs"] and start["max_overflow_um"] < 1e-6
    report = {
        "design": b.name,
        "budget": BUDGET,
        "dimensions": b.size.tolist(),
        "macro_count": b.n,
        "slots": b.k,
        "constant": float(b.constant),
        "original": b.record(b.original),
        "initial": start,
        "methods": {},
    }
    print(b.name, "macro count", b.n, "initial", start["hpwl"], flush=True)
    for k in METHODS:
        trials = [play(b, s, k, policy.rank, model, params, BUDGET) for s in SEEDS]
        result = {
            "trials": trials,
            **{
                metric: float(np.mean([r[metric] for r in trials]))
                for metric in ["hpwl", "peak_bin_load", "seconds"]
            },
        }
        report["methods"][k] = result
        print(
            k,
            round(result["hpwl"]),
            round(result["peak_bin_load"]),
            round(result["seconds"], 3),
            flush=True,
        )
    (work / (b.name + ".json")).write_text(
        json.dumps(report, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("mode", choices=("fit", "dev", "test"))
    args = p.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    if args.mode == "fit":
        fit(Board(args.data, "ariane"), args.work)
    else:
        for design in ["ariane"] if args.mode == "dev" else ["mempool_tile", "nvdla"]:
            benchmark(Board(args.data, design), args.work, args.mode)
