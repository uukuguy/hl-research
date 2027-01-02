"""Prepare held-out questions and store teacher choices only for fixed positions."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np

from dataset import paths
from play import SEEDS
from score import summary


def code(m):
    return (
        361
        if m == "PASS"
        else (19 - int(m[1:])) * 19 + "ABCDEFGHJKLMNOPQRST".index(m[0])
    )


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0)


def prepare(work, pack):
    with np.load("test.npz") as d:
        stats = summary(d)
        assert stats == json.loads(Path("test.json").read_text())
        game = d["game"]
        teacher = d["first"][:, 0]
        plies = d["ply"]
        mass = d["mass"][:, 0]
    examples = []
    for i, file in enumerate(paths(work, "test")):
        with np.load(file) as raw:
            actions = raw["action"].tolist()
        choices = [
            [int(plies[j]), *teacher[j].tolist(), round(100000 * float(mass[j]))]
            for j in np.where(game == i)[0]
        ]
        examples.append([actions, choices])
    pack.write_bytes(encode(examples))
    print(len(examples), sum(len(c) for _, c in examples), pack.stat().st_size)


def records():
    games = []
    for name in ("kata1", "gnu", "hand"):
        for seed in SEEDS:
            for side in "bw":
                path = Path("games") / f"{name}-{seed}-{side}.json"
                data = json.loads(path.read_bytes())
                moves = [code(m) for m in data.pop("moves")]
                games.append({"moves": moves, "file": path.stem, **data})
    return games


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--pack", type=Path, default=Path("questions.json.gz"))
    a = p.parse_args()
    prepare(**vars(a))
    Path("games.json").write_text(json.dumps(records(), separators=(",", ":")) + "\n")
