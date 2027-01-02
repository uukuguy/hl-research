"""Independent spherical error and turn checks. Trajectory runtime is tested in Node."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from mentor import network
from tracks import DAYS, ROOT, local, world
from write_path import SEEDS, forward


def score(pred, obs):
    valid = np.isfinite(obs).all(axis=-1)
    miss = ~np.isfinite(pred).all(axis=-1)
    e = np.linalg.norm(local(obs, pred), axis=-1)
    if np.any(valid & miss):
        raise ValueError("A forecast is missing. Report this outcome separately.")
    assert np.array_equal(np.isfinite(e), valid)
    return e


def turns(start, track):
    history = np.concatenate([start[:, None], track], axis=1)
    dx = local(history[:, :-1], history[:, 1:])[:, :, 0]
    flag = (dx[:, :-1] > 0) & (dx[:, 1:] > 0) & ((dx[:, :-1] + dx[:, 1:]) >= 50)
    return np.where(flag.any(axis=1), flag.argmax(axis=1) * 6, -1)


def turning(history, future, pred):
    valid = np.isfinite(future).all(axis=(1, 2))
    west = local(history[:, 0], history[:, -1])[:, 0] <= -50
    ok = west & valid
    expected = turns(history[ok, -1], future[ok])
    got = turns(history[ok, -1], pred[ok])
    both = (expected >= 0) & (got >= 0)
    shifts = got[both] - expected[both]
    return {
        "windows": int(ok.sum()),
        "unscored": int((west & ~valid).sum()),
        "hits": int(both.sum()),
        "misses": int(((expected >= 0) & (got < 0)).sum()),
        "false_alarms": int(((expected < 0) & (got >= 0)).sum()),
        "true_negatives": int(((expected < 0) & (got < 0)).sum()),
        "mae_hours": round(float(abs(shifts).mean()), 3) if len(shifts) else None,
    }


def per_storm(ids, errors):
    valid = np.isfinite(errors)
    sid, ix = np.unique(ids[valid], return_inverse=True)
    return sid, np.bincount(ix, weights=errors[valid]) / np.bincount(ix)


def actual_program(history, when, revision=False):
    day = (
        when.astype("datetime64[D]")
        - when.astype("datetime64[Y]").astype("datetime64[D]")
    ).astype(int)
    script = """
    import {pathOf} from "./path.mjs";
    import {readFileSync} from "node:fs";
    const [rows,days]=JSON.parse(readFileSync(0,"utf8"));
    const start=performance.now();
    const forecasts=rows.map((row,i)=>pathOf(row,days[i]));
    console.log(JSON.stringify([performance.now()-start,forecasts]));
    """
    if revision:
        script = script.replace("./path.mjs", "./second.mjs")
    ms, paths = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", script],
            cwd=ROOT,
            input=json.dumps([history.tolist(), day.tolist()]).encode(),
        )
    )
    print("Node execution including first call (ms)", round(ms, 2), flush=True)
    return np.array(paths)


def test(folder, part, revision=False):
    with np.load(folder / (part + ".npz")) as a:
        sid, history, when, x, v, future = (
            a[s] for s in ("sid", "history", "when", "x", "v", "future")
        )
    assert not set(sid) & set(np.load(folder / "train.npz")["sid"])
    deploy = actual_program(history, when, revision)
    u = v[:, 0]
    start = history[:, -1:]
    rules = json.loads((folder / "rules.json").read_text())
    for name, rule in json.loads((ROOT / "trace.json").read_text())["study"].items():
        if rules[name] != rule:
            raise ValueError("frozen equation changed")
    estimate = forward
    linear = rules["all_linear"]
    if revision:
        from revise import project

        rules = json.loads((folder / "revision.json").read_text())
        for name, rule in json.loads((ROOT / "second.json").read_text()).items():
            if rules[name] != rule:
                raise ValueError("revision mismatch")
        estimate = project
    main = world(start, estimate(rules["teacher"], x, u))
    diff = np.linalg.norm(local(deploy, main), axis=-1).max()
    if diff >= 1.0e-6:
        raise ValueError("runtime disagreement")
    model = world(start, network(folder, x, u))
    predictions = {
        "straight": world(start, DAYS[None, :, None] * u[:, None, :]),
        "network": model,
        "program": deploy,
    }
    predictions["all_linear"] = world(start, forward(linear, x, u))
    for k in ("all_sparse", "direct", "shuffled"):
        predictions[k] = world(start, estimate(rules[k], x, u))
    result = {
        "storms": len(set(sid)),
        "windows": len(sid),
        "steps": 20,
        "missing_predictions": 0,
        "node_vs_python_max_mm": round(float(diff * 1.0e6), 6),
        "horizons": {},
        "methods": {},
        "random72": [],
    }
    complete = {}
    for method, paths in predictions.items():
        errors = score(paths, future)
        measures = {"turn": turning(history, future, paths)}
        for horizon in (24, 72, 120):
            e = errors[:, horizon // 6 - 1]
            ids, avg = per_storm(sid, e)
            result["horizons"][str(horizon)] = {
                "storms": len(ids),
                "windows": int(np.isfinite(e).sum()),
                "no_reference": int(np.isnan(e).sum()),
            }
            measures[str(horizon)] = {
                "km_per_storm": round(float(avg.mean()), 3),
                "km_per_window": round(float(np.nanmean(e)), 3),
            }
            if horizon == 72:
                complete[method] = avg
        result["methods"][method] = measures
        print(
            method,
            " ".join(str(measures[str(k)]["km_per_storm"]) for k in [24, 72, 120]),
            measures["turn"],
        )
    for seed in SEEDS:
        pred = world(start, estimate(rules["random" + str(seed)], x, u))
        _, e = per_storm(sid, score(pred, future)[:, 11])
        result["random72"].append(round(float(e.mean()), 3))
    # Descriptive paired interval, clustered by storm. Does not adjust for
    # seasonal correlations, model selection, or multiple comparisons.
    diffs = {}
    count = len(complete["program"])
    ix = np.random.default_rng(641).integers(0, count, size=(3000, count))
    for name, avg in complete.items():
        if name == "program":
            continue
        delta = complete["program"] - avg
        diffs[name] = {
            "paired_km": round(float(delta.mean()), 3),
            "won": int((delta < 0).sum()),
            "lost": int((delta > 0).sum()),
            "interval": np.round(
                np.quantile(delta[ix].mean(axis=1), [0.025, 0.975]), 3
            ).tolist(),
        }
    result["program_minus_baseline_72"] = diffs
    print(result["horizons"], float(np.mean(result["random72"])), diffs["all_sparse"])
    if revision:
        part += "-second"
    (folder / ("results-" + part + ".json")).write_text(
        json.dumps(result, indent=2) + "\n"
    )
    np.savez(folder / ("paths-" + part + ".npz"), **predictions)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--part", choices=("dev", "test"), default="dev")
    p.add_argument("--revision", action="store_true")
    test(**vars(p.parse_args()))
