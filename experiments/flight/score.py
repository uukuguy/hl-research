"""Pair every course and gust. Use the generated function to make every decision."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from choose import choose
from courses import PACES, make
from pace import COST, HERE, observe, pick, predict
from trial import SPLITS


def summary(m):
    completed = m[:, :, 5] == 0
    v = m[:, :, 1][completed]
    cost = np.where(completed, m[:, :, 1], COST)
    kinds = Counter(m[:, :, 5].astype(int).ravel().tolist())
    return {
        "complete": kinds[0],
        "gate": kinds[1],
        "ground": kinds[2],
        "timeout": kinds[3],
        "mean_passed": round(float(m[:, :, 0].mean()), 5),
        "penalty_time": round(float(cost.mean()), 5),
        "time_if_finished": round(float(v.mean()), 5) if len(v) else None,
        "command_change": round(float(m[:, :, 3].mean()), 6),
        "peak_speed": round(float(m[:, :, 4].max()), 4),
    }, cost.mean(axis=1)


def score(work):
    results = np.load(work / "test.npy")
    start, n, k = SPLITS["test"]
    assert results.shape == (n, k, len(PACES), 6)
    study = json.loads((HERE / "policies.json").read_text())["policies"]
    model = json.loads((work / "model.json").read_text())
    x = observe(start, n)
    selections = {
        name: np.array([pick(policy, row) for row in x])
        for name, policy in study.items()
    }
    actual = np.array([PACES.index(choose(make(start + i))) for i in range(n)])
    assert np.array_equal(actual, selections["teacher"])
    selections["teacher"] = actual
    selections["network"] = predict(model, x).argmin(axis=1)
    prices = np.where(results[:, :, :, 5] == 0, results[:, :, :, 1], COST)
    selections["hindsight"] = prices.mean(axis=1).argmin(axis=1)
    record = {
        "tracks": n,
        "winds_per_track": k,
        "flights": int(prices.size),
        "methods": {},
    }
    costs = {}
    for label, idx in selections.items():
        chosen = results[np.arange(n), :, idx, :]
        v, costs[label] = summary(chosen)
        v["selected_paces"] = np.bincount(idx, minlength=len(PACES)).tolist()
        record["methods"][label] = v
        print(
            label,
            v["penalty_time"],
            v["complete"],
            v["time_if_finished"],
            v["selected_paces"],
        )
    contrasts = {}
    bootstrap = np.random.default_rng(885).integers(0, n, (3000, n))
    for label, avg in costs.items():
        diff = costs["teacher"] - avg
        contrasts[label] = {
            "won": int((diff < 0).sum()),
            "lost": int((diff > 0).sum()),
            "interval": np.quantile(diff[bootstrap].mean(axis=1), [0.025, 0.975])
            .round(4)
            .tolist(),
        }
    record["program_minus_baseline"] = contrasts
    record["picks"] = {k: v.tolist() for k, v in selections.items()}
    (work / "report.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    score(Path(sys.argv[1]))
