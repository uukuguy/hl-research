"""Develop a speech-preserving rule using only dev-clean and a held-back slice of it."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.tree import DecisionTreeRegressor

from enhance import curve, pool, render, stft
from learn import apply, compile_tree, projection, read
from revised import LABELS, observe

HERE = Path(__file__).resolve().parent
CANDIDATES = {
    "axis": (14, 7, 190, 1),
    "context": (len(LABELS), 7, 190, 1),
    "detail": (len(LABELS), 10, 110, 1),
    "residual": (len(LABELS), 5, 125, 12),
}
FLOORS = (0.025, 0.10, 0.22)
METHODS = ("teacher", "clean", "shuffle")


def development(root):
    folder = root / "dev"
    clips = json.loads((folder / "clips.json").read_bytes())
    assert len(clips) == 80 and len({i["speaker"] for i in clips}) == 40
    rng = np.random.default_rng(4815)
    data = []
    for meta in clips:
        x, y, t = read(folder, meta)
        X = stft(x)
        f, _ = observe(X, True)
        frame, band = np.divmod(rng.choice(len(X) * 23, 2048, replace=False), 23)
        w = pool(abs(X) ** 2)[frame, band] ** 0.55
        teacher = projection(X, stft(t))[frame, band]
        direct = projection(X, stft(y))[frame, band]
        data.append(
            (f[frame, band], w / w.mean(), teacher, direct, rng.permutation(teacher))
        )
    return [np.concatenate(v) for v in zip(*data, strict=True)]


def fit(data, name, target=0):
    n, depth, leaf, nrounds = CANDIDATES[name]
    x = data[0][:, :n]
    w = data[1]
    residual = data[2 + target].copy()
    rules = []
    for i in range(nrounds):
        reg = DecisionTreeRegressor(
            max_depth=depth, min_samples_leaf=leaf, random_state=220 + i
        )
        reg.fit(x, residual, sample_weight=w)
        t = compile_tree(0, reg.tree_)
        rules.append(t)
        residual -= (1.0 if i == 0 else 0.4) * apply(t, x.T)
    return rules


def combine(rules, f):
    return apply(rules[0], f) + sum(0.4 * apply(t, f) for t in rules[1:])


def guard(g, floor):
    return np.clip(g, floor, 1.12)


def select(root, data):
    from evaluate import measure

    # Last ten speaker IDs in lexical order are development-only validation.
    trial = [v[: -20 * 2048] for v in data]
    rules = {k: fit(trial, k) for k in CANDIDATES}
    folder = root / "dev"
    cases = json.loads((folder / "clips.json").read_bytes())[-20:]
    assert len({c["speaker"] for c in cases}) == 10
    summary = {k: {v: [] for v in FLOORS} for k in rules}
    for meta in cases:
        x, y, _ = read(folder, meta)
        X = stft(x)
        f = observe(X, True)[0]
        base = measure(y, x)
        for name, trees in rules.items():
            gains = combine(trees, np.moveaxis(f, -1, 0))
            for floor in FLOORS:
                audio = render(X, curve(guard(gains, floor)), len(x))
                m = measure(y, audio)
                summary[name][floor].append(
                    [
                        m["si"] - base["si"],
                        m["stoi"] - base["stoi"],
                        m["loss"] / m["low"],
                    ]
                )
    options = []
    for name, values in summary.items():
        for floor, table in values.items():
            si, stoi, loss = np.mean(table, axis=0)
            weight = stoi + si / 100 - loss / 20
            options.append(
                {
                    "name": name,
                    "floor": floor,
                    "dev_si": round(si, 5),
                    "dev_stoi": round(stoi, 6),
                    "low_fraction": round(loss, 6),
                    "objective": round(weight, 6),
                }
            )
    print(*options, sep="\n", flush=True)
    return {
        "development": options,
        "selected": max(options, key=lambda r: r["objective"]),
    }


def emit(terms, floor):
    lines = [
        "# Generated from the teacher's development responses. Inputs are quantized.",
        "import numpy as np",
        "",
        "",
        "def gain(f):",
    ]

    def expression(node):
        if not isinstance(node, list):
            return str(node)
        j, cut, yes, no = node
        a, b = expression(yes), expression(no)
        var = f"g{len(lines) - 5}"
        lines.append(f"    {var} = np.where(f[{j}] <= {cut}, {a}, {b})  # {LABELS[j]}")
        return var

    first = expression(terms[0])
    lines.append(f"    total = {first}")
    for t in terms[1:]:
        lines.append(f"    total = total + 0.4 * {expression(t)}")
    lines.append(f"    return np.clip(total, {floor}, 1.12)")
    return "\n".join(lines) + "\n"


def build(root, out):
    data = development(root)
    choice = select(root, data)
    name = choice["selected"]["name"]
    floor = choice["selected"]["floor"]
    choice["axis"] = {
        method: fit(data, "axis", i)[0] for i, method in enumerate(METHODS)
    }
    choice["context"] = {method: fit(data, name, i) for i, method in enumerate(METHODS)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "edits.json").write_text(json.dumps(choice, separators=(",", ":")) + "\n")
    (out / "voice_rule.py").write_text(emit(choice["context"]["teacher"], floor))
    print(name, floor, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    build(**vars(p.parse_args()))
