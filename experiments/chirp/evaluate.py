"""Run one benchmark phase. Use an external directory for all inputs and outputs."""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from score import paired, summarize, threshold

from emit import HERE, SETTINGS, SHUFFLES, generate
from inputs import FS, STEP, examples
from native import Detector

METHODS = ["cnn", *SETTINGS, *SHUFFLES]


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def verify_sources():
    contents = json.loads((HERE / "evidence" / "freeze.json").read_text())
    for filename, value in contents["sha256"].items():
        if hashlib.sha256((HERE / filename).read_bytes()).hexdigest() != value:
            raise ValueError("changed frozen dependency " + filename)
    g = json.loads((HERE / "evidence" / "teacher.json").read_bytes())
    for name in SETTINGS + SHUFFLES:
        if Path(name + ".c").read_text() != generate(g, name):
            raise ValueError("stale " + name)


def batch(method, data):
    if method == "cnn":
        import torch

        from teacher import network, score

        torch.set_num_threads(3)
        model = network()

        def predict(x):
            scores = score(model, x[None])[0]
            j = int(np.argmax(scores))
            return float(scores[j]), 0.6 + j * STEP / FS, None
    else:
        predict = Detector(method).predict
    # Mix all episodes. A predictor receives only [2,16384] with no file, time, order or truth.
    ids = np.random.default_rng(2718).permutation(3 * len(data))
    results = {}
    for idx in ids:
        results[idx] = predict(data[idx // 3][1][idx % 3])
    out = []
    for idx, (name, _, t) in enumerate(data):
        v = [results[3 * idx + j] for j in range(3)]
        out.append(
            {
                "id": name,
                "truth": t,
                "scores": [u[0] for u in v],
                "times": [u[1] for u in v],
                "branch": [u[2] for u in v],
            }
        )
    return out


def run(split):
    verify_sources()
    if split == "test":
        seal = json.loads((HERE / "evidence" / "calibration.json").read_bytes())
        if seal["thresholds"] != json.loads(Path("thresholds.json").read_bytes()):
            raise ValueError("threshold mismatch")
    data = examples(split)
    print(split, len(data), "groups", flush=True)
    hashes = {key: hashlib.sha256(x.tobytes()).hexdigest() for key, x, _ in data}
    predictions = {}
    for method in METHODS:
        begin = time.monotonic()
        predictions[method] = batch(method, data)
        print(method, round(time.monotonic() - begin, 2), "s", flush=True)
    dump(split + "-scores.json", {"inputs": hashes, "predictions": predictions})
    if split == "cal":
        levels = {name: threshold(rows) for name, rows in predictions.items()}
        dump("thresholds.json", levels)
    else:
        levels = json.loads(Path("thresholds.json").read_bytes())
    summary = {k: summarize(v, levels[k]) for k, v in predictions.items()}
    comparisons = {
        k: paired(predictions["chirp"], predictions[k], levels["chirp"], levels[k])
        for k in ["cnn", "physics", "reverse", "gradient", "independent", "wide"]
    }
    dump(split + "-summary.json", {"methods": summary, "paired": comparisons})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["learn", "cal", "test"])
    run(parser.parse_args().split)
