"""Write sparse trajectory equations from path-only feedback. Never opens test.npz."""

import argparse
import hashlib
import json
import sys
from itertools import combinations_with_replacement
from pathlib import Path

import numpy as np

from mentor import network
from tracks import CLOCK, DAYS, ROOT

sys.path.insert(0, str(ROOT.parent / "exam_active"))
from inquiry import ask

LABELS = ["lat", "lon", "summer", "winter", "dx", "dy", "ax", "ay", "jx", "jy", "speed"]
PRODUCTS = list(combinations_with_replacement(range(len(LABELS)), 2))
TERMS = ["1", *LABELS, *(LABELS[i] + "*" + LABELS[j] for i, j in PRODUCTS)]
SEEDS = range(32)
SIZE = 19


def design(x):
    return np.column_stack(
        (np.ones(len(x)), x, *[x[:, i] * x[:, j] for i, j in PRODUCTS])
    )


def select(v):
    candidates = np.random.default_rng(711).choice(
        len(v), size=(2048, 8), replace=False
    )
    votes = np.rint(v[candidates] / 100).astype(int)
    selected = candidates[:, 0].copy()
    for group in range(1024, len(candidates)):
        k, _ = ask(
            (j, list(map(tuple, motion.tolist())))
            for j, motion in enumerate(votes[group])
        )
        selected[group] = candidates[group, k or 0]
    return selected, candidates


def system(x, u, truth):
    # Each candidate is a spatial expression with a three-term time response.
    # The Gram matrix uses only the available part of each feedback trajectory.
    z = design(x)
    valid = np.isfinite(truth).all(axis=-1)
    delta = np.nan_to_num(truth / DAYS[None, :, None] - u[:, None, :])
    mask = valid * np.minimum(DAYS, 1.0)[None, :]
    Y = np.einsum("it,ta,itb->iab", mask, CLOCK, delta, optimize=True)
    rhs = (z.T @ Y.reshape(len(x), -1)).reshape(-1, 2)
    weights = mask @ np.einsum("ta,tb->tab", CLOCK, CLOCK).reshape(20, 9)
    blocks = np.stack([z.T @ (z * w[:, None]) for w in weights.T], axis=-1)
    n = z.shape[1] * 3
    A = blocks.reshape(len(TERMS), len(TERMS), 3, 3).transpose(0, 2, 1, 3).reshape(n, n)
    ridge = max(1, mask.sum()) * 0.006
    A += ridge * np.eye(n)
    return A, rhs


def fit(x, u, truth, linear=False):
    A, b = system(x, u, truth)
    chosen = []
    residual = b.copy()
    # Coefficients are re-solved after adding each term. Already selected
    # expressions cannot re-enter the pool.
    scores = []
    self_blocks = np.linalg.inv(
        np.stack([A[i : i + 3, i : i + 3] for i in range(0, len(A), 3)])
    )
    for i in range(12 if linear else SIZE):
        r = residual.reshape(-1, 3, 2)
        gain = np.einsum("kij,kih,khj->k", r, self_blocks, r)
        gain[chosen] = -np.inf
        chosen.append(i if i == 0 or linear else int(gain.argmax()))
        active = (np.array(chosen)[:, None] * 3 + np.arange(3)).ravel()
        w = np.linalg.solve(A[np.ix_(active, active)], b[active])
        residual = b - A[:, active] @ w
        scores.append(round(float(np.sum(w * b[active])), 2))
    return {
        "terms": [TERMS[k] for k in chosen],
        "gain_cumulative": scores,
        "coef": np.round(w.reshape(-1, 3, 2), 8).tolist(),
    }


def forward(rule, x, u):
    z = design(x)[:, [TERMS.index(k) for k in rule["terms"]]]
    factors = (z @ np.array(rule["coef"]).reshape(z.shape[1], 6)).reshape(-1, 3, 2)
    return (u[:, None, :] + np.einsum("ta,iab->itb", CLOCK, factors)) * DAYS[
        None, :, None
    ]


def emit(rule):
    text = ["  // Generated corrections in km per day, using path information only."]
    for i, name in enumerate(rule["terms"]):
        text.append(f"  const z{i} = {name};")
    for j, k in enumerate(("ex", "ny")):
        for n in range(3):
            parts = [f"({v[n][j]})*z{i}" for i, v in enumerate(rule["coef"])]
            text.append(f"  const {k}{n} = " + " + ".join(parts) + ";")
    return (
        (ROOT / "policy.js")
        .read_text()
        .replace("  // INSERT CORRECTIONS", "\n".join(text))
    )


def learn(folder, write):
    with np.load(folder / "train.npz") as data:
        x, y, v = data["x"], data["y"], data["v"]
    u = v[:, 0]
    selected, batches = select(v)
    rng = np.random.default_rng(112)
    target = network(folder, x[selected], u[selected])
    rules = {}
    for name in (
        "teacher",
        "direct",
        "shuffled",
        "all_linear",
        "all_sparse",
        *("random" + str(i) for i in SEEDS),
    ):
        ids = selected
        if name == "teacher":
            label = target
        elif name == "direct":
            label = y[ids]
        elif name == "shuffled":
            label = rng.permutation(target)
        elif name.startswith("all"):
            label = y
            ids = np.arange(len(y))
        else:
            k = int(name.removeprefix("random"))
            ids = batches[
                np.arange(len(batches)),
                np.random.default_rng(k + 602).integers(0, 8, len(batches)),
            ]
            label = network(folder, x[ids], u[ids])
        rules[name] = fit(x[ids], u[ids], label, linear=name == "all_linear")
    report = {
        "queries": len(selected),
        "query_order_sha256": hashlib.sha256(
            selected.astype("<i8").tobytes()
        ).hexdigest(),
        "direct_fixes": int(np.isfinite(y[selected, :, 0]).sum()),
        "training": json.loads((folder / "training.json").read_text()),
        "study": {k: t for k, t in rules.items() if not k.startswith("random")},
    }
    (folder / "rules.json").write_text(json.dumps(rules))
    for f, contents in (
        ("trace.json", json.dumps(report, indent=2) + "\n"),
        ("path.mjs", emit(rules["teacher"])),
    ):
        if write:
            (ROOT / f).write_text(contents)
        elif (ROOT / f).read_text() != contents:
            raise ValueError(f + " changed")
    print(report["queries"], report["direct_fixes"], rules["teacher"]["terms"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--write", action="store_true")
    learn(**vars(p.parse_args()))
