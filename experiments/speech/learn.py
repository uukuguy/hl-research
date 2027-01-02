"""Induce a band-gain function. Test audio is never opened here."""

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from sklearn.tree import DecisionTreeRegressor

from enhance import NAMES, observe, pool, stft

HERE = Path(__file__).resolve().parent


def projection(X, Y):
    energy = pool(np.abs(X) ** 2)
    a = pool((X * np.conj(Y)).real) / np.maximum(energy, 1.0e-10)
    return np.clip(a, 0.025, 1.12)


def read(folder, clip):
    out = []
    for kind in ["mix", "ref", "teacher"]:
        raw, sr = sf.read(folder / kind / (clip["file"] + ".wav"))
        n = clip["length"]
        if sr != 48000 or len(raw) < n:
            raise ValueError("misaligned audio")
        out.append(raw[:n])
    return out


def collect(root):
    rng = np.random.default_rng(4815)
    data = []
    folder = root / "dev"
    for clip in json.loads((folder / "clips.json").read_bytes()):
        mix, clean, teacher = read(folder, clip)
        X = stft(mix)
        x, _ = observe(X)
        noise = pool(abs(X) ** 2)
        points = rng.choice(x.shape[0] * 23, 2048, replace=False)
        t, b = np.divmod(points, 23)
        weights = noise[t, b] ** 0.55
        weights /= weights.mean()
        answer = projection(X, stft(teacher))[t, b]
        oracle = projection(X, stft(clean))[t, b]
        data.append((x[t, b], weights, answer, oracle, rng.permutation(answer)))
    return [np.concatenate(v) for v in zip(*data, strict=True)]


def compile_tree(node, tree):
    if tree.feature[node] < 0:
        return round(float(tree.value[node, 0, 0]), 5)
    return [
        int(tree.feature[node]),
        int(np.floor(tree.threshold[node])),
        compile_tree(tree.children_left[node], tree),
        compile_tree(tree.children_right[node], tree),
    ]


def emit(tree):
    lines = [
        "# Generated from development mixtures. Features use half-dB ticks.",
        "import numpy as np",
        "",
        "",
        "def decide(f):",
    ]

    def write(node):
        if not isinstance(node, list):
            return str(node)
        j, c, yes, no = node
        low, high = write(yes), write(no)
        name = f"g{len(lines) - 5}"
        lines.append(
            f"    {name} = np.where(f[{j}] <= {c}, {low}, {high})  # {NAMES[j]}"
        )
        return name

    root = write(tree)
    lines.append("    return " + root)
    return "\n".join(lines) + "\n"


def apply(node, f):
    if not isinstance(node, list):
        return node
    j, c, left, right = node
    return np.where(f[j] <= c, apply(left, f), apply(right, f))


def fit(root, write):
    x, weights, *targets = collect(root)
    study = {}
    for name, target in zip(("teacher", "clean", "shuffle"), targets, strict=True):
        reg = DecisionTreeRegressor(max_depth=7, min_samples_leaf=190, random_state=220)
        reg.fit(x, target, sample_weight=weights)
        out = compile_tree(0, reg.tree_)
        assert np.max(abs(apply(out, x.T) - reg.predict(x))) < 0.000006
        study[name] = out
        print(name, len(x), reg.get_n_leaves(), len(emit(out)))
    for name, data in (
        ("trees.json", json.dumps(study, separators=(",", ":")) + "\n"),
        ("gains.py", emit(study["teacher"])),
    ):
        file = HERE / name
        if write:
            file.write_text(data)
        elif data != file.read_text():
            raise ValueError(name)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--write", action="store_true")
    fit(**vars(p.parse_args()))
