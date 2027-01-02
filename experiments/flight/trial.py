"""Evaluate all reference paces in equal simulator conditions, with held-out seeds."""

import argparse
from pathlib import Path

import numpy as np

from courses import PACES, Physics, make, plan, wind

SPLITS = {"train": (1000, 512, 2), "test": (30000, 192, 3)}


def trials(source, work, part):
    start, n, wind_count = SPLITS[part]
    physics = Physics(source, work)
    results = np.empty((n, wind_count, len(PACES), 6))
    for i in range(n):
        seed = start + i
        course = make(seed)
        for j, pace in enumerate(PACES):
            targets = plan(course, pace)
            for k in range(wind_count):
                results[i, k, j] = physics.run(
                    course, targets, wind(700000 + seed * 4 + k, len(targets))
                )
        if i % 64 == 0:
            print(i, flush=True)
    np.save(work / (part + ".npy"), results)
    print(
        "Per-speed completion",
        np.round((results[:, :, :, 5] == 0).mean(axis=(0, 1)), 3),
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("part", choices=tuple(SPLITS))
    trials(**vars(p.parse_args()))
