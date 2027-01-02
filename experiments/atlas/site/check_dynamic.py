"""Cross-check the offline viewer on extra development-only stress episodes."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "hand"), str(HERE.parent / "generalize")]
from arena import episode, scenario
from judge import condition
from physics import ASSETS, environment
from wasm import policy


def check(k):
    rows = []
    ctl = policy(k)
    env = environment()
    for seed in range(121455, 121479):
        mode = ("bias", "offset")[seed % 2] if k == "robust" else ("push", "switch")[seed % 2]
        angles, force, bias = scenario(seed, mode if mode != "offset" else "original")
        starts = np.flatnonzero((force != 0).any(1))[::4]
        ticks = []

        def log(_u, _t, o, ok, _f, _act, ticks=ticks):
            ticks.append(
                [int(ok), float(o[36:39] @ o[33:36]), float(np.linalg.norm(o[39:42])), *o[24:27]]
            )

        # A v1 Shift-mutated environment cannot be used for an unmodified trial.
        src = environment() if mode == "offset" else env
        stats = episode(src, ctl, seed, mode, log)
        offset = list(condition(seed, mode)[:2]) if mode == "offset" else [0.0, 0.0]
        if src is not env:
            src.close()
        rows.append(
            dict(
                row=-1,
                targets=angles.tolist(),
                forces=[[int(j), *force[j, :2]] for j in starts],
                bias=bias.tolist(),
                offset=offset,
                seed=seed,
                mode=mode,
                ticks=ticks,
                score=stats["score"],
            )
        )
    env.close()
    folder = ASSETS / "web"
    (folder / ("check-" + k + ".json")).write_text(json.dumps(rows, allow_nan=False))
    subprocess.run(["node", str(HERE / "compare.mjs"), str(folder), k], check=True)


if __name__ == "__main__":
    for k in ["robust", "graph", "reflex", "feedback"]:
        check(k)
