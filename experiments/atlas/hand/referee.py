"""Replay selected GPU proposals in full CPU physics using only development seeds."""

import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from arena import environment, episode, stats
from physics import ASSETS
from servo import program
from tournament import REFERENCE, judge, propose, read_blobs


def init():
    global env, blobs
    env = environment()
    blobs = read_blobs()


def rollout(job):
    p, seed = job
    ctl = program(blobs[int(p[19])], p)
    y = np.zeros((450, 4))

    def record(u, t, o, ok, f, act):
        y[t, :3] = [o[33:36] @ o[36:39], np.linalg.norm(o[39:42]), o[26]]

    row = episode(env, ctl, seed, "push", record)
    return row, y


def replay(pool, pop, seeds):
    items = list(pool.map(rollout, ((p, seed) for p in pop for seed in seeds), chunksize=2))
    data = np.array([x[1] for x in items]).reshape(len(pop), len(seeds), 450, 4)
    metrics = judge(data)
    by_policy = [
        stats([x[0] for x in items[i : i + len(seeds)]]) for i in range(0, len(items), len(seeds))
    ]
    for row, val in zip(by_policy, metrics, strict=True):
        assert abs(row["held"] - val[1]) < 1e-6
    return metrics, by_policy


def record(path, pop, seeds, workers=3):
    tic = time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as pool:
        scores, summary = replay(pool, pop, seeds)
    obj = dict(
        first=int(seeds[0]),
        n=len(seeds),
        values=scores.tolist(),
        pop=np.asarray(pop).tolist(),
        details=summary,
    )
    path.write_text(json.dumps(obj, allow_nan=False))
    rank = np.argsort(-scores[:, 0])
    print(path.name, len(pop), "seconds", round(time.monotonic() - tic, 2))
    print(
        "winner", rank[0], scores[rank[0]], "first", scores[0], "mean", scores.mean(0), flush=True
    )
    return obj


def select(folder=ASSETS):
    out = json.loads((folder / "gpu-results.json").read_text())
    inputs = out.get("qualifier", {})
    pop = inputs.get("pop", [])
    if not pop:
        for r in out["rounds"][::-1]:
            order = np.argsort(-np.array(r["values"])[:, 0])
            for i in order[:4]:
                if r["pop"][i] not in pop:
                    pop.append(r["pop"][i])
            if len(pop) >= 16:
                break
    final = record(folder / "cpu-candidates.json", np.array(pop[:16]), range(701000, 701064))
    idx = int(np.argmax(np.array(final["values"])[:, 0]))
    p = np.array(final["pop"][idx])
    blob = read_blobs(folder)[int(p[-1])]
    (folder / "gpu-program.bin").write_bytes(blob + p[:19].astype("<f4").tobytes())
    print(idx, p)


if __name__ == "__main__":
    import sys

    if "first" in sys.argv:
        p = propose(np.random.default_rng(5118), [REFERENCE.copy()], 64)
        record(ASSETS / "cpu-round0.json", p.astype(float), range(42000, 42024))
    else:
        select()
