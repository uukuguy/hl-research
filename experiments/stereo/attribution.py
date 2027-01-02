"""Exploratory: where did the advantage of the fixed mask come from?

Rank the same fixed estimator's pixels by the leaf risk already stored in
each locked treatment. Tie-break with the predeclared image-independent seed.
No new leaf is fitted. Only the number of available slots is matched.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from confirm import SOURCES
from evaluate import RANGE
from learn import RANDOM_SEEDS
from native import Native, compile_lib, digest, gray


def risk(tree, x):
    v = np.empty(len(x), dtype=float)

    def descend(node, indices):
        if "feature" not in node:
            v[indices] = node["risk"]
            return
        mask = x[indices, node["feature"]] <= node["cut"]
        descend(node["left"], indices[mask])
        descend(node["right"], indices[~mask])

    descend(tree, np.arange(len(x)))
    return v


def measure(p, lib, trees):
    a = lib.run(np.stack([gray(p / f"view{i}.png") for i in (1, 5)]), RANGE)
    with Image.open(p / "disp1.png") as im:
        gt = np.asarray(im).ravel() / 3.0
    d = a["candidates"][:, 3] / 256.0
    eligible = (gt > 0) & (d > 0)
    take = a["keep"].ravel()[eligible]
    n = int(take.sum())
    e = np.abs(d[eligible] - gt[eligible]) > 1
    x = a["features"][eligible]
    tie = np.random.default_rng(730).random(len(x))
    by_tie = np.argsort(tie)

    def count(s):
        idx = by_tie[np.argsort(s[by_tie], kind="stable")[:n]]
        return int(e[idx].sum())

    record = {name: count(risk(tree, x)) for name, tree in trees.items()}
    record["consensus"] = count(x[:, 26])
    record["mask"] = int(e[take].sum())
    return {"scene": p.name, "n": n, "bad": record}


def run(root, work):
    lib = work / "attrib.so"
    compile_lib(lib)
    program = Native(lib)
    trees = json.loads((work / "all.json").read_text())
    rows = []
    for name, sha in SOURCES.items():
        assert digest(root / (name + ".zip")) == sha
        for image in sorted((root / name).glob("*/disp1.png")):
            p = image.parent
            if p.name != "Art":
                rows.append(measure(p, program, trees))
    raw = json.loads((work / "confirm.json").read_text())["rows"]
    for r, old in zip(rows, raw, strict=True):
        assert (r["scene"], r["n"], r["bad"]["mask"]) == (
            old["name"],
            old["reported"],
            old["learned_bad"],
        )
    scores = {
        name: float(np.mean([r["bad"][name] / r["n"] for r in rows]))
        for name in rows[0]["bad"]
    }
    uniform = [scores[f"uniform{s}"] for s in RANDOM_SEEDS]
    scores.update(
        random_min=min(uniform),
        random_mean=float(np.mean(uniform)),
        random_max=max(uniform),
        beats=sum(scores["teacher"] < u for u in uniform),
    )
    print({k: v for k, v in scores.items() if not k.startswith("uniform")})
    (work / "attribution.json").write_text(
        json.dumps({"summary": scores, "details": rows}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
