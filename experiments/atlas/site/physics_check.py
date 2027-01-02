"""Compare all selected gestures on actual Gym observations with the offline WASM build."""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hand"))
from arena import episode, scenario
from physics import ASSETS, environment
from tiny import instantiate


def run(name="tiny"):
    from subprocess import run

    folder = ASSETS / "web"
    code = (ASSETS / f"cpu/hl_{name}.wasm").read_bytes()
    count = len((ASSETS / f"{name}.bin").read_bytes()) // 12
    fn = instantiate(code)
    env = environment()
    cases = []
    maximum = 0
    for mode in ("original", "bias"):
        seen = set()
        for seed in range(813000, 823000):
            (angles,), _, bias = scenario(seed, mode)
            obs = env.reset(seed=seed)[0]
            row = fn(obs[36:39], 0) >> 24
            if row in seen:
                continue
            seen.add(row)
            maximum = max(maximum, seed)

            def control(o, t):
                mask = fn(o[36:39], t)
                return 2.0 * ((mask >> np.arange(24)) & 1) - 1.0

            ticks = []

            def log(u, t, o, ok, force, act, ticks=ticks):
                ticks.append(
                    [int(ok), o[36:39] @ o[33:36], float(np.linalg.norm(o[39:42])), *o[24:27]]
                )

            stats = episode(env, control, seed, mode, record=log)
            cases.append(
                dict(
                    seed=seed,
                    mode=mode,
                    row=row,
                    ticks=ticks,
                    a=angles[0],
                    b=angles[1],
                    bias=bias.tolist(),
                    score=stats["score"],
                )
            )
            if len(seen) == count:
                break
        assert len(seen) == count, (len(seen), count)
    env.close()
    path = folder / f"check-{name}.json"
    path.write_text(json.dumps(cases))
    run(["node", str(HERE / "compare.mjs"), str(folder), name], cwd=folder, check=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
