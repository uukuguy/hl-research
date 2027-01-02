"""Can the repertoire be reduced to three binary poses per orientation?"""

import time

import numpy as np
from physics import ASSETS, batch, pool, target_grid
from repertoire import assess, pack
from search import progress, quality


def encode(table):
    q = np.frombuffer(table, np.int8).reshape(-1, 76)
    assert np.all(abs(q[:, 4:]) == 127)
    return np.column_stack(
        [q[:, :4].view(np.uint8), np.packbits(q[:, 4:] > 0, axis=1, bitorder="little")]
    ).tobytes()


def unpack(blob):
    q = np.frombuffer(blob, np.uint8).reshape(-1, 13)
    a = np.unpackbits(q[:, 4:], axis=1, bitorder="little").astype(int) * 254 - 127
    return np.column_stack([q[:, :4].view(np.int8), a.astype(np.int8)]).tobytes()


def breed(rng, p, scores, n):
    w = 0.08 + np.sqrt(np.maximum(0.995 - scores.max(0), 0))
    cols = rng.choice(len(w), n, p=w / w.sum())
    indices = []
    for j in cols:
        rank = min(rng.geometric(0.42) - 1, 12)
        indices.append(np.argpartition(-scores[:, j], rank)[rank])
    out = p[indices].copy()
    for i in range(n):
        a = out[i]
        if rng.random() < 0.3:
            other = p[rng.choice(indices)]
            mask = rng.random(a.shape) < rng.uniform(0.1, 0.65)
            a[mask] = other[mask]
        if rng.random() < 0.19:
            t = rng.integers(3)
            a[t] = a[rng.integers(3)]
        nflip = round(np.exp(rng.uniform(0, 3.4)))
        if rng.random() < 0.14:
            nflip = 36
        a.flat[rng.choice(72, nflip, replace=False)] *= -1
    return out


def search(rounds=55, size=120, seed=7151, workers=3, tag="bits"):
    rng = np.random.default_rng(seed)
    start = time.perf_counter()
    grid = target_grid(21)
    stages = (0, 9, 25)
    p = rng.choice(np.array([-127, 127], np.int8), size=(480, 3, 24))
    with pool(workers) as ex:
        y = batch(ex, p, stages)
        scores = quality(y, grid)
        history = []
        for step in range(rounds + 1):
            if step % 5 == 0 or step == rounds:
                status = progress(y, grid)
                history.append([step, status["n"], status["hold"], status["reachable"]])
                print(step, int(time.perf_counter() - start), status, flush=True)
                np.savez(
                    ASSETS / (tag + ".npz"),
                    policies=p,
                    trajectories=y,
                    history=history,
                    stages=stages,
                )
            if step == rounds:
                break
            add = breed(rng, p, scores, size)
            v = batch(ex, add, stages)
            p = np.concatenate([p, add])
            y = np.concatenate([y, v])
            scores = np.concatenate([scores, quality(v, grid)])
    table, missing, n = pack(p, y)
    blob = encode(table)
    assert unpack(blob) == table
    print("missing", missing, n, "packed", len(blob), assess(table))
    (ASSETS / (tag + ".bin")).write_bytes(blob)
    return table


if __name__ == "__main__":
    import sys

    from coverage import verify

    table = search(workers=int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    print(verify(table))
