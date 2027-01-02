"""Score an already frozen policy. No part of this module is imported during learning."""

import argparse
import json
import re
import statistics
from pathlib import Path

import numpy as np
from PIL import Image

from learn import RANDOM_SEEDS, apply
from native import HERE, Native, camera, compile_lib, digest, labels, pair

RANGE = 96
PUBLIC_CASES = ("delivery_area_2l", "playground_3l", "facade_1s")
FIXED = ("census", "local", "symmetric", "wide", "middle")


def boundaries(t, mask):
    edges = np.zeros_like(mask)
    for axis in (0, 1):
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[axis] = slice(1, None)
        b[axis] = slice(None, -1)
        a, b = tuple(a), tuple(b)
        pairmask = mask[a] & mask[b]
        diff = np.zeros_like(pairmask)
        diff[pairmask] = np.abs(t[a][pairmask] - t[b][pairmask]) > 1
        edges[a] |= diff
        edges[b] |= diff
    return edges


def report(pred, keep, truth, offset, subsets):
    wrong = ~np.isfinite(pred) | (pred < 0)
    err = np.where(wrong, float(RANGE), np.abs(truth - pred))
    bad = err > 1
    show = keep & ~wrong & (pred + offset > 0)
    good_depth = truth + offset > 0
    depth_hits = show & good_depth & (np.abs(truth - pred) <= 0.1 * (pred + offset))
    row = {
        "bad": int(bad.sum()),
        "invalid": int(wrong.sum()),
        "epe": round(float(err.mean(dtype=np.float64)), 7),
        "reported": int(show.sum()),
        "reported_bad": int((bad & show).sum()),
        "depth_hits": int(depth_hits.sum()),
    }
    row.update({name + "_bad": int((bad & m).sum()) for name, m in subsets.items()})
    return row


def evaluate(scene, root, lib, policies, folder):
    name = scene.name
    views = pair(scene)
    cal = camera(scene)
    out = lib.run(views, RANGE)
    comp = lib.run(views, RANGE, 0)
    before = out["candidates"]
    assert np.array_equal(before[:, 0], comp["result"].ravel())
    x = out["features"]
    action = apply(policies["teacher"], x)
    # Compare every pixel, even where there is no usable ground truth.
    assert np.array_equal(before[np.arange(len(x)), action & 7], out["result"].ravel())
    assert np.array_equal(action < 8, out["keep"].ravel())
    with Image.open(scene / "mask0nocc.png") as im:
        occlusion = np.array(im.convert("L"))
    full = labels(scene)
    m = np.isfinite(full) & (full >= 0)
    assert views[0].shape == full.shape == occlusion.shape and m.any()
    subsets = {
        "edge": boundaries(full, m)[m],
        "occluded": occlusion[m] == 128,
        "visible": occlusion[m] == 255,
    }
    truth = full[m].astype(np.float64)
    x = x[m.ravel()]
    candidates = before[m.ravel()]
    offset = cal["offset"]
    counts = {k: int(v.sum()) for k, v in subsets.items()}
    counts.update(all=len(truth), depth=int((truth + offset > 0).sum()))
    one = np.ones(len(truth), dtype=bool)
    rows = {}
    for k, label in enumerate(FIXED):
        rows[label] = report(candidates[:, k] / 256, one, truth, offset, subsets)
    for variant in ("teacher", "gt", "shuffle"):
        a = apply(policies[variant], x)
        rows[variant] = report(
            candidates[np.arange(len(x)), a & 7] / 256, a < 8, truth, offset, subsets
        )
    randomized = []
    errors = np.abs(candidates / 256 - truth[:, None])
    for seed in RANDOM_SEEDS:
        a = apply(policies["uniform" + str(seed)], x)
        e = errors[np.arange(len(x)), a & 7]
        randomized.append(int((e > 1).sum()))
    if name in PUBLIC_CASES:
        np.savez(folder / (name + ".npz"), result=out["result"], keep=out["keep"])
    return {
        "scene": name,
        "site": re.sub(r"_\d+[ls]$", "", name),
        "shape": list(full.shape),
        "counts": counts,
        "methods": rows,
        "random_bad": randomized,
        "workspace": out["bytes"],
        "seconds": round(out["seconds"], 5),
        "census_seconds": round(comp["seconds"], 5),
    }


def attach(row, root):
    name = row["scene"]
    file = root / "neural/test" / (name + ".npy")
    rec = json.loads(file.with_suffix(".json").read_text())
    assert digest(file) == rec["sha256"]
    pred = np.load(file)
    scene = root / "eth3d" / name
    full = labels(scene)
    m = np.isfinite(full) & (full >= 0)
    assert full.shape == pred.shape
    with Image.open(scene / "mask0nocc.png") as im:
        occ = np.array(im.convert("L"))
    masks = {
        "edge": boundaries(full, m)[m],
        "occluded": occ[m] == 128,
        "visible": occ[m] == 255,
    }
    row["methods"]["raft"] = report(
        pred[m],
        np.ones(m.sum(), dtype=bool),
        full[m].astype(np.float64),
        camera(scene)["offset"],
        masks,
    )
    row["raft_seconds"] = round(rec["seconds"], 5)


def summarize(rows):
    avg = statistics.mean
    N = sum(r["counts"]["all"] for r in rows)
    groups = sorted({r["site"] for r in rows})
    counts = {k: sum(r["counts"][k] for r in rows) for k in rows[0]["counts"]}
    scores = {}
    for name in rows[0]["methods"]:
        v = [r["methods"][name] for r in rows]

        def total(k, items=v):
            return sum(x[k] for x in items)

        def rate(r, key=name):
            return r["methods"][key]["bad"] / r["counts"]["all"]

        by_site = {
            k: round(avg(rate(r) for r in rows if r["site"] == k), 7) for k in groups
        }
        scores[name] = {
            "bad1": round(avg(map(rate, rows)), 7),
            "pooled_bad1": round(total("bad") / N, 7),
            "by_site": by_site,
            "equal_sites": round(avg(by_site.values()), 7),
            "epe": round(avg(x["epe"] for x in v), 6),
            "coverage": round(total("reported") / N, 7),
            "risk": round(total("reported_bad") / total("reported"), 7)
            if total("reported")
            else None,
            "depth10": round(total("depth_hits") / counts["depth"], 7),
            **{
                k: round(total(k + "_bad") / counts[k], 7) if counts[k] else None
                for k in ("edge", "occluded", "visible")
            },
        }
    random_rates = [
        avg(r["random_bad"][s] / r["counts"]["all"] for r in rows) for s in RANDOM_SEEDS
    ]
    return {
        "pairs": len(rows),
        "sites": len(groups),
        "counts": counts,
        "scores": scores,
        "random": {
            "mean": round(avg(random_rates), 7),
            "min": round(min(random_rates), 7),
            "max": round(max(random_rates), 7),
            "teacher_better_than": sum(
                scores["teacher"]["bad1"] < v for v in random_rates
            ),
            "all": [round(v, 7) for v in random_rates],
        },
        "median_seconds": {
            k: round(statistics.median(r[k] for r in rows), 5)
            for k in ("seconds", "census_seconds", "raft_seconds")
            if k in rows[0]
        },
        "peak_workspace": max(r["workspace"] for r in rows),
    }


def score(root, work, stage):
    folder = work / "scored"
    folder.mkdir(parents=True, exist_ok=True)
    if stage in ("code", "both"):
        compile_lib(work / "deployed.so")
        lib = Native(work / "deployed.so")
        all_policies = json.loads((work / "all.json").read_text())
        for k, v in json.loads((HERE / "policy.json").read_text()).items():
            if all_policies[k] != v:
                raise ValueError("frozen policy mismatch")
        paths = sorted((root / "eth3d").glob("*/im0.png"))
        if len(paths) != 27:
            raise ValueError("missing scenes")
        rows = []
        for im in paths:
            row = evaluate(im.parent, root, lib, all_policies, folder)
            rows.append(row)
            print(row["scene"], row["counts"]["all"], row["seconds"], flush=True)
        (work / "code.json").write_text(json.dumps(rows))
    else:
        rows = json.loads((work / "code.json").read_text())
    if stage in ("teacher", "both"):
        for row in rows:
            attach(row, root)
    summary = summarize(rows)
    result = {"summary": summary, "scenes": rows}
    (work / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(summary["pairs"], summary["sites"], summary["counts"])
    for k, v in summary["scores"].items():
        print(k, v["bad1"], v["epe"], v["coverage"], v["risk"], v["depth10"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--stage", choices=("code", "teacher", "both"), default="both")
    score(**vars(p.parse_args()))
