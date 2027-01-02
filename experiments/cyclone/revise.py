"""Second development revision. Fit on exactly the same queries as the pilot.

Allow bounded responses to turns. Score adding a term *after* refitting existing
terms by eliminating their blocks from the Gram matrix (Schur complement).
"""

import argparse
import json
from pathlib import Path

import numpy as np

from mentor import network
from tracks import CLOCK, DAYS, ROOT, local
from write_path import LABELS, SEEDS, TERMS, design, emit, select

SIZE = 34


def extend(x):
    z = design(x)
    columns = list(z.T)
    names = TERMS[:]
    for k, name in enumerate(LABELS):
        a = x[:, k]
        sat = a / (1 + np.abs(a))
        key = f"({name}/(1+Math.abs({name})))"
        names.extend([key, f"Math.abs({name})"])
        columns.extend([sat, np.abs(a)])
        for j in (0, 1, 4, 5, 10):
            names.extend([f"{key}*{LABELS[j]}", f"Math.abs({name})*{LABELS[j]}"])
            columns.extend([sat * x[:, j], np.abs(a) * x[:, j]])
    return np.column_stack(columns), names


def fit(x, u, truth):
    z, names = extend(x)
    valid = np.isfinite(truth).all(axis=-1)
    target = np.nan_to_num(truth / DAYS[None, :, None] - u[:, None, :])
    weight = valid * np.minimum(DAYS, 1.0)[None, :]
    rhs = np.einsum("it,ta,itb->iab", weight, CLOCK, target, optimize=True)
    b = (z.T @ rhs.reshape(len(z), -1)).reshape(-1, 2)
    h = weight @ np.einsum("ta,tb->tab", CLOCK, CLOCK).reshape(20, 9)
    n = z.shape[1]
    m = np.stack([z.T @ (z * c[:, None]) for c in h.T], axis=-1)
    A = m.reshape(n, n, 3, 3).transpose(0, 2, 1, 3).reshape(3 * n, 3 * n)
    A += max(1, weight.sum()) * 0.0007 * np.eye(n * 3)
    step = A.copy()
    r = b.copy()
    ids = np.arange(n)
    chosen = []
    scores = []
    for _ in range(SIZE):
        gram = step.reshape(n, 3, n, 3)[ids, :, ids, :]
        gram[chosen] = np.eye(3)
        vec = r.reshape(-1, 3, 2)
        gain = np.sum(vec * np.linalg.solve(gram, vec), axis=(1, 2))
        gain[chosen] = -np.inf
        pick = int(np.argmax(gain)) if chosen else 0
        chosen.append(pick)
        scores.append(round(float(gain[pick]), 4))
        idx = slice(pick * 3, pick * 3 + 3)
        project = step[:, idx] @ np.linalg.inv(step[idx, idx])
        step -= project @ step[idx, :]
        r -= project @ r[idx, :]
    idx = (np.array(chosen)[:, None] * 3 + np.arange(3)).ravel()
    coef = np.linalg.solve(A[np.ix_(idx, idx)], b[idx]).reshape(-1, 3, 2)
    return {
        "terms": [names[i] for i in chosen],
        "coef": coef.round(8).tolist(),
        "marginal_gain": scores,
    }


def project(rule, x, u):
    z, names = extend(x)
    active = z[:, [names.index(t) for t in rule["terms"]]]
    v = (active @ np.asarray(rule["coef"]).reshape(len(rule["terms"]), 6)).reshape(
        -1, 3, 2
    )
    return DAYS[None, :, None] * (u[:, None, :] + np.einsum("ta,iab->itb", CLOCK, v))


def run(folder, write):
    with np.load(folder / "train.npz") as a:
        x, v, y = a["x"], a["v"], a["y"]
    u = v[:, 0]
    active, groups = select(v)
    teacher = network(folder, x[active], u[active])
    study = {}
    for name in (
        "teacher",
        "direct",
        "all_sparse",
        "shuffled",
        *("random" + str(i) for i in SEEDS),
    ):
        ids = active
        if name == "teacher":
            target = teacher
        elif name == "shuffled":
            target = np.random.default_rng(112).permutation(teacher)
        elif name == "direct":
            target = y[active]
        elif name == "all_sparse":
            ids = np.arange(len(x))
            target = y
        else:
            seed = int(name[6:])
            ids = groups[
                np.arange(len(groups)),
                np.random.default_rng(seed + 602).integers(0, 8, len(groups)),
            ]
            target = network(folder, x[ids], u[ids])
        study[name] = fit(x[ids], u[ids], target)
    (folder / "revision.json").write_text(json.dumps(study))
    path = emit(study["teacher"])
    controls = {k: r for k, r in study.items() if not k.startswith("random")}
    for f, content in (
        ("second.mjs", path),
        ("second.json", json.dumps(controls, indent=2) + "\n"),
    ):
        if write:
            (ROOT / f).write_text(content)
        elif (ROOT / f).read_text() != content:
            raise ValueError("revision changed")
    from tracks import world
    from verify import per_storm

    with np.load(folder / "dev.npz") as dev:
        for name in controls:
            pred = world(
                dev["history"][:, 4:5], project(study[name], dev["x"], dev["v"][:, 0])
            )
            e = np.linalg.norm(local(dev["future"], pred), axis=-1)
            print(
                name,
                [
                    round(per_storm(dev["sid"], e[:, j])[1].mean(), 2)
                    for j in (3, 11, 19)
                ],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--write", action="store_true")
    run(**vars(p.parse_args()))
