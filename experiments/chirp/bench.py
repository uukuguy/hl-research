"""Paired, warm timings on a single logical CPU, including a separate shared front end."""

import json
import os
import platform
import time
from pathlib import Path

import numpy as np
import torch

from inputs import FS, N, whiten
from native import Detector
from teacher import network, score


def timed(fn, x):
    start = time.perf_counter_ns()
    out = fn(x)
    return out, (time.perf_counter_ns() - start) / 1e6


def clips(raw):
    return whiten(raw)[:, 4 * FS : 28 * FS].reshape(2, 3, N).transpose(1, 0, 2).copy()


def stats(samples):
    return dict(
        zip(["p50_ms", "p95_ms"], np.percentile(samples, [50, 95]).tolist(), strict=True)
    )


def main():
    core = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {core})
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    teacher = network()
    models = {name: Detector(name) for name in ["stable", "pure", "relative", "relative_physics"]}

    def cnn(x):
        z = score(teacher, x[None])[0]
        j = int(z.argmax())
        return float(z[j]), 0.6 + j * 204 / FS

    methods = {"cnn": cnn, **{k: v.predict for k, v in models.items()}}
    data = [
        r
        for r in json.loads(Path("learn-inventory.json").read_bytes())
        if r["status"] == "eligible"
    ]
    samples = []
    rng = np.random.default_rng(773)
    for idx, row in enumerate([data[0]] + data):
        raw = np.stack(
            [np.load(f"data/{row['id']}_{site}.npz")["strain"] for site in ["H1", "L1"]]
        )
        batch, front = timed(clips, raw)
        costs = {k: [] for k in methods}
        for x in batch:
            for k in rng.permutation(list(methods)):
                answer, ms = timed(methods[k], x)
                if not np.isfinite(answer).all():
                    raise ValueError(k)
                costs[k].append(ms)
        if idx:
            samples.append({"id": row["id"], "front": front, "costs": costs})
        if idx % 10 == 0:
            print(idx, flush=True)
    details = {}
    for k in methods:
        elapsed = [ms for row in samples for ms in row["costs"][k]]
        total = [row["front"] + sum(row["costs"][k]) for row in samples]
        details[k] = {"clip": stats(elapsed), "three_with_front": stats(total)}
    cpu = next(
        s.split(":", 1)[1].strip()
        for s in Path("/proc/cpuinfo").read_text().splitlines()
        if s.startswith("model name")
    )
    result = {
        "cpu": cpu,
        "logical_core": core,
        "torch": torch.__version__,
        "numpy": np.__version__,
        "python": platform.python_version(),
        "batch_count": len(samples),
        "front": stats([s["front"] for s in samples]),
        "methods": details,
        "raw": samples,
    }
    Path("timings-all.json").write_text(json.dumps(result, indent=2) + "\n")
    print(details)


if __name__ == "__main__":
    main()
