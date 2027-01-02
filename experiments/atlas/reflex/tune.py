"""A second generation of wrist logic constants, seeded by previously observed failures."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from study import ASSETS, compile_helper, init, measure


def run(workers):
    compile_helper()
    first = np.load(ASSETS / "wrist-first.npz")
    winners = first["parameters"][np.argsort(-first["scores"])[:3]]
    # The pilot suggested ample position margin, and most remaining misses were
    # angular. Increase travel and vary drift, correction timing and dead zones.
    rng = np.random.default_rng(195137)
    steps = [0.132, 0.117, 0.022, 0.003, 9.0, 0.087, 0.007, 0.013]
    candidates = [*winners]
    for _ in range(10):
        row = winners[rng.integers(len(winners))].copy()
        row[:8] += rng.normal(size=8) * steps
        row[5] += 0.07
        row[0:2] = row[0:2].clip(0.09, 0.7)
        row[2] = row[2].clip(0.15, 0.255)
        row[3] = row[3].clip(0.052, 0.069)
        row[4] = row[4].clip(10, 58)
        row[5] = row[5].clip(0.26, 0.56)
        row[6] = row[6].clip(0, 0.028)
        row[7] = row[7].clip(0.026, 0.080)
        row[-1] = 5 * rng.integers(9, 19)
        candidates.append(row.round(5))
    candidates = np.stack(candidates)
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        responses, score = measure(pool, candidates, 164, 722834)
    np.savez(ASSETS / "wrist-fit.npz", parameters=candidates, outcomes=responses, scores=score)
    i = int(score.argmax())
    data = dict(
        pilot_rows=len(first["outcomes"]),
        pilot_programs=len(first["parameters"]),
        selection_rows=len(responses),
        selection_programs=len(candidates),
        index=i,
        gains=candidates[i].tolist(),
    )
    (ASSETS / "wrist.json").write_text(json.dumps(data, indent=2) + "\n")
    print("selected", data)


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
