"""Use development errors to induce a small predicate tree, with record-level validation."""

import heapq
import json

import numpy as np
from guard import NODE, decide, explain
from records import ASSETS, DEV, match, metrics


def read():
    return [(i, dict(np.load(ASSETS / "ecg_dev" / (i + ".npz")))) for i in DEV]


def label(z):
    p, u, truth = z["p"], z["features"], z["y"]
    y = np.zeros(len(p), int)
    lo, hi = [np.searchsorted(p, truth + t) for t in (-54, 55)]
    # If a beat is close to two possible peaks, prefer the prominent one
    # and discount proposals far from the annotated landmark.
    for t, a, b in zip(truth, lo, hi, strict=True):
        if b > a:
            y[a + np.argmax(u[a:b, 0] - 0.006 * abs(p[a:b] - t))] = 1
    return y


def size_cost(pos, neg):
    def nlog(x):
        return x * np.log2(np.maximum(1, x))

    return nlog(pos + neg) - nlog(pos) - nlog(neg)


def paths(data, counts, min_leaf=16):
    x = np.vstack([z["features"] for _, z in data])
    y = np.concatenate([z["labels"] for _, z in data])
    # Binary16 thresholds are learned inside each fitting fold.
    points = np.r_[
        np.arange(0.005, 1.0, 0.005), 0.001, 0.002, 0.003, 0.004, 0.996, 0.997, 0.998, 0.999
    ]
    cuts = [
        np.unique(np.quantile(v, points).clip(-65000, 65000).astype("f2")).astype(float)
        for v in x.T
    ]
    bins = np.array(
        [np.searchsorted(th, v, side="left") for th, v in zip(cuts, x.T, strict=True)], np.int32
    )
    live = {}
    queue = []

    def propose(k, idx):
        labels = y[idx]
        n = len(idx)
        positives = int(labels.sum())
        negatives = n - positives
        live[k] = bool(positives >= negatives)
        if min(positives, negatives) < 2 or n < min_leaf * 2:
            return
        base = size_cost(positives, negatives)
        quality = -1
        best = None
        for j, th in enumerate(cuts):
            b = bins[j, idx]
            totals = np.bincount(b, minlength=len(th) + 1).cumsum()[:-1]
            left = np.bincount(b, weights=labels, minlength=len(th) + 1).cumsum()[:-1]
            missed = totals - left
            gain = base - size_cost(left, missed) - size_cost(positives - left, negatives - missed)
            gain[(totals < min_leaf) | (totals > n - min_leaf)] = -2
            which = gain.argmax()
            if gain[which] > quality:
                quality = gain[which]
                best = (j, float(th[which]))
        if best and quality > 1.5:
            heapq.heappush(queue, (-quality, k, best, idx))

    def serialize(i=0, offset=0):
        node = live[i]
        if isinstance(node, bool):
            return NODE.pack(254 + int(node), 0, 0.0)
        j, value = node
        left = serialize(i * 2 + 1, offset + 1)
        right_index = offset + len(left) // 4 + 1
        return NODE.pack(j, right_index, value) + left + serialize(i * 2 + 2, right_index)

    propose(0, np.arange(len(y)))
    for n in range(1, max(counts) + 1):
        if n in counts:
            yield n, serialize()
        if queue:
            _, key, tst, idx = heapq.heappop(queue)
            j, value = tst
            l = x[idx, j] <= value
            live[key] = tst
            propose(2 * key + 1, idx[l])
            propose(2 * key + 2, idx[~l])


def evolve():
    samples = read()
    for _, z in samples:
        z["labels"] = label(z)
    sizes = [2, 4, 6, 9, 12, 16, 24, 32, 48, 64]
    counts = np.zeros((len(sizes), 2, 3), int)
    results = []
    for fold in range(7):
        learn = [obj for i, obj in enumerate(samples) if i % 7 != fold]
        blind = samples[fold::7]
        print("validation fold", fold, [k for k, _ in blind], flush=True)
        for idx, (_, program) in enumerate(paths(learn, sizes)):
            for _, z in blind:
                p = z["p"][decide(program, z["features"])]
                for j, tol in enumerate([54, 18]):
                    counts[idx, j] += match(z["y"], p, tol)
    for n, row in zip(sizes, counts, strict=True):
        f1 = [metrics(v)["f1"] for v in row]
        results.append(dict(leaves=n, f1=f1, counts=row.tolist()))
        print(n, np.round(f1, 6), flush=True)
    score = np.array([r["f1"] for r in results]) @ np.array([0.7, 0.3])
    # Smallest program within 0.02 percentage points of best cross-fit performance.
    chosen = sizes[np.where(score >= score.max() - 0.0002)[0][0]]
    program = next(paths(samples, [chosen]))[1]
    print(chosen, "leaves", len(program), "bytes")
    (ASSETS / "guard.bin").write_bytes(program)
    (ASSETS / "guard.txt").write_text(explain(program))
    (ASSETS / "guard-dev.json").write_text(
        json.dumps(dict(choices=results, selected=chosen), indent=2) + "\n"
    )


if __name__ == "__main__":
    evolve()
