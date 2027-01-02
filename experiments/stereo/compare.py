"""Exploratory matched-coverage check added after observing the primary errors."""

import argparse
import json
from pathlib import Path

import numpy as np

from evaluate import RANGE
from native import Native, camera, compile_lib, labels, pair


def measure(estimate, ref, offset):
    e = np.abs(estimate - ref)
    return [len(e), int(np.sum(e > 1)), int(np.sum(e > 0.1 * (estimate + offset)))]


def compare(program, scene):
    out = program.run(pair(scene), RANGE)
    t = labels(scene).ravel()
    m = np.isfinite(t) & (t >= 0)
    offset = camera(scene)["offset"]
    truth = t[m]
    dense = out["result"].ravel()[m] / 256.0
    keep = out["keep"].ravel()[m] & (dense + offset > 0)
    k = keep.sum()
    x = out["features"][m].astype(np.int32)
    wide = out["candidates"][m, 3] / 256.0
    rng = np.random.default_rng(730)
    tie = rng.random(len(x))
    scores = {"policy": measure(dense[keep], truth[keep], offset)}
    # All fixed alternatives use the strongest dense candidate. Tie breaks
    # use a stable pseudorandom order and never consult the values of truth.
    for name, keys in (
        ("wide_margin", [-x[:, 3]]),
        ("wide_left_right", [x[:, 7]]),
        ("wide_smooth", [x[:, 7], x[:, 15], -x[:, 3]]),
        ("wide_consensus", [x[:, 26]]),
        ("same_disparity_consensus", [x[:, 26]]),
        ("teacher_mask_wide", [(~keep).astype(np.uint8)]),
    ):
        pred = dense if name.startswith("same") else wide
        ids = np.lexsort([tie, *keys[::-1], pred + offset <= 0])[:k]
        if not np.all(pred[ids] + offset > 0):
            raise ValueError("cannot attain coverage")
        scores[name] = measure(pred[ids], truth[ids], offset)
    return scores


def run(root, work):
    compile_lib(work / "selective.so")
    lib = Native(work / "selective.so")
    rows = {
        p.parent.name: compare(lib, p.parent)
        for p in sorted((root / "eth3d").glob("*/im0.png"))
    }
    assert len(rows) == 27
    totals = {}
    for k in next(iter(rows.values())):
        v = np.array([r[k] for r in rows.values()])
        n, e, d = v.sum(axis=0)
        totals[k] = {
            "count": int(n),
            "bad1": round(float(e / n), 7),
            "bad_depth10": round(float(d / n), 7),
        }
        print(k, totals[k], flush=True)
    (work / "matched.json").write_text(
        json.dumps({"summary": totals, "counts": rows}, indent=2) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    run(**vars(p.parse_args()))
