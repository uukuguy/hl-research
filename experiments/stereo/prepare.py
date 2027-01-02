"""Compute unlabeled candidate pixels on Middlebury only. No network or GT."""

import argparse
from pathlib import Path

import numpy as np

from native import Native, camera, compile_lib, pair

SEED = 271828


def prepare(root, work):
    work.mkdir(parents=True, exist_ok=True)
    lib = work / "candidates.so"
    compile_lib(lib, train=True)
    program = Native(lib)
    scenes = sorted((root / "MiddEval3/trainingQ").glob("*/im0.png"))
    if len(scenes) != 15:
        raise ValueError("incomplete development set")
    for j, image in enumerate(scenes):
        scene = image.parent
        inp = pair(scene)
        n = camera(scene)["ndisp"]
        out = program.run(inp, n)
        size = inp[0].size
        ids = np.random.default_rng(SEED + j).choice(size, 8192, replace=False)
        assert np.all(out["result"].ravel() == out["candidates"][:, 4])
        np.savez(
            work / (scene.name + ".npz"),
            ids=ids,
            features=out["features"][ids],
            candidates=out["candidates"][ids],
        )
        print(scene.name, round(out["seconds"], 3), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("work", type=Path)
    prepare(**vars(parser.parse_args()))
