"""Real CPU rollouts for an illustrative film. Only development seeds, never test cases."""

import gc
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hand"))
from arena import adjust, episode, scenario
from evaluate import controller
from physics import ASSETS, environment
from wasm import policy

frames_dir = ASSETS / "movie"


def visual(d, o):
    return dict(
        xyz=d.geom_xpos.ravel().round(7).tolist(),
        rot=d.geom_xmat.ravel().round(7).tolist(),
        goal=o[36:39].tolist(),
        tip=d.site_xpos[28].tolist(),
        pos=o[24:27].tolist(),
        angle=round(float(np.degrees(np.arccos(np.clip(o[33:36] @ o[36:39], -1, 1)))), 4),
        gap=round(float(np.linalg.norm(o[39:42])), 8),
    )


def trial(env, k, seed, mode):
    assert seed < 1000000
    if mode == "offset":
        adjust(env, seed, mode)
    o, _ = env.reset(seed=seed)
    frames = [dict(**visual(env.unwrapped.data, o), act=[], ok=False, push=None)]

    def record(u, t, o, ok, force, act):
        frames.append(
            dict(
                **visual(u.data, o),
                act=np.asarray(act).round(5).tolist(),
                ok=bool(ok),
                push=[t, *force[:2]] if np.any(force) else None,
            )
        )

    program = policy(k) if k in ("robust", "reflex") else controller(k)
    stats = episode(env, program, seed, mode, record)
    counts = [int(f["ok"]) for f in frames[1:]]
    length = 200 if len(counts) == 200 else 150
    width = 50 if length == 200 else 20
    parts = [sum(counts[j - width : j]) for j in range(length, len(counts) + 1, length)]
    assert stats["held"] == all(p == width for p in parts)
    return dict(
        name=k,
        seed=seed,
        mode=mode,
        targets=scenario(seed, "original" if mode == "offset" else mode)[0].tolist(),
        stats=stats,
        frames=frames,
        counts=counts,
        parts=parts,
    )


def save(tag, row):
    print(tag, row["seed"], row["targets"], row["stats"], flush=True)
    (frames_dir / (tag + ".json")).write_text(
        json.dumps(row, allow_nan=False, separators=(",", ":"))
    )


def nominal(env):
    # A large, easily visible turn. The film is illustrative; the entire test distribution
    # is evaluated and reported separately.
    for seed in range(81500, 81600):
        a = scenario(seed, "original")[0][0]
        if not (abs(a[0]) < 0.3 and -0.38 < a[1] < 0.03):
            continue
        row = trial(env, "tiny", seed, "original")
        if row["stats"]["held"] and row["stats"]["deg"] < 8:
            save("start", row)
            break
    else:
        raise ValueError("no nominal example")
    for seed in range(82700, 82828):
        row = trial(env, "tiny", seed, "bias")
        if not row["stats"]["dropped"]:
            continue
        y = trial(env, "shield", seed, "bias")
        if y["stats"]["held"]:
            save("biased", row)
            save("adapted", y)
            break
    else:
        raise ValueError("no paired example")


def dynamic(env):
    for seed in range(20700, 20800):
        row = trial(env, "graph", seed, "push")
        if row["stats"]["held"]:
            y = trial(env, "feedback", seed, "push")
            save("chain", row)
            save("servo", y)
            break
    else:
        raise ValueError("no sequence")


def followups(env):
    # A qualitative paired example of improvement. Always show the full
    # independently scored denominators separately from the selected trials.
    for seed in range(63300, 63450):
        row = trial(env, "graph", seed, "push")
        if (
            row["stats"]["parts"] != [1, 1, 0]
            or row["parts"][-1]
            or row["frames"][-1]["angle"] < 23
        ):
            continue
        revised = trial(env, "reflex", seed, "push")
        if revised["stats"]["held"] and revised["frames"][-1]["angle"] < 16:
            assert all(
                a["act"] == b["act"]
                for a, b in zip(row["frames"][:386], revised["frames"][:386], strict=True)
            )
            save("open", row)
            save("corrected", revised)
            break
    else:
        raise ValueError("no dynamic pair")
    shifted = environment()
    for seed in range(68200, 68300):
        row = trial(shifted, "hold", seed, "offset")
        if row["parts"][-1] or row["frames"][-1]["angle"] < 30:
            continue
        revised = trial(shifted, "robust", seed, "offset")
        if revised["stats"]["held"] and revised["frames"][-1]["angle"] < 10:
            save("shifted", row)
            save("aware", revised)
            break
    else:
        raise ValueError("no offset pair")
    shifted.close()


if __name__ == "__main__":
    frames_dir.mkdir(exist_ok=True)
    e = environment()
    if len(sys.argv) == 1 or "nominal" in sys.argv:
        nominal(e)
    if len(sys.argv) == 1 or "dynamic" in sys.argv:
        dynamic(e)
    if len(sys.argv) == 1 or "followups" in sys.argv:
        followups(e)
    e.close()
    gc.collect()
