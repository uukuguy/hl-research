"""Test the post-hoc abstention hypothesis on two new archives. See CONFIRM.md."""

import json
import re
import statistics
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from evaluate import RANGE
from native import Native, compile_lib, digest, gray

SOURCES = {
    "archive2005": "25451bdfe9118fbdc6edffb288663ccfbc0d0b8619f6db156fa935de4efa11ad",
    "archive2006": "d09a8f6a63cd85a0baf7df48353087f447d3b1a4b40824d95cbd043ac555e665",
}


def assess(scene, lib):
    out = lib.run(np.stack([gray(scene / f"view{i}.png") for i in (1, 5)]), RANGE)
    with Image.open(scene / "disp1.png") as im:
        truth = np.asarray(im).ravel() / 3.0
    mask = truth > 0
    disp = out["candidates"][:, 3] / 256.0
    chosen = out["keep"].ravel() & (disp > 0)
    eligible = np.nonzero(mask & (disp > 0))[0]
    a = np.flatnonzero(chosen & mask)
    x = out["features"][eligible].astype(int)
    tie = np.random.default_rng(730).random(len(x))
    b = eligible[np.lexsort((tie, -x[:, 3], x[:, 15], x[:, 7]))[: len(a)]]
    bad = np.abs(disp - truth) > 1
    return {
        "name": scene.name,
        "group": re.sub(r"\d+$", "", scene.name),
        "valid": int(mask.sum()),
        "reported": len(a),
        "learned_bad": int(bad[a].sum()),
        "manual_bad": int(bad[b].sum()),
    }


def review(rows):
    if len(rows) != 26 or any(r["reported"] == 0 for r in rows):
        raise ValueError("incomplete or empty coverage")
    stats = {"pairs": len(rows), "groups": len({r["group"] for r in rows})}
    n = sum(r["reported"] for r in rows)
    stats["coverage"] = n / sum(r["valid"] for r in rows)
    stats["wins"] = sum(r["learned_bad"] < r["manual_bad"] for r in rows)
    stats["ties"] = sum(r["learned_bad"] == r["manual_bad"] for r in rows)
    stats["losses"] = len(rows) - stats["wins"] - stats["ties"]
    for method in ["learned_bad", "manual_bad"]:
        rate = [r[method] / r["reported"] for r in rows]
        groups = sorted({r["group"] for r in rows})
        group_rates = [
            statistics.mean(
                v for v, r in zip(rate, rows, strict=True) if r["group"] == g
            )
            for g in groups
        ]
        stats[method] = {
            "pair": statistics.mean(rate),
            "group": statistics.mean(group_rates),
            "pooled": sum(r[method] for r in rows) / n,
        }
    return stats


def run(root, work):
    compile_lib(work / "frozen.so")
    lib = Native(work / "frozen.so")
    rows = []
    for folder, sha in SOURCES.items():
        if digest(root / (folder + ".zip")) != sha:
            raise ValueError("unknown data")
        for file in sorted((root / folder).glob("*/disp1.png")):
            if file.parent.name != "Art":
                rows.append(assess(file.parent, lib))
    stats = review(rows)
    (work / "confirm.json").write_text(
        json.dumps({"summary": stats, "rows": rows}, indent=2) + "\n"
    )
    print(stats)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
