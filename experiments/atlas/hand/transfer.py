"""Audit GPU results and measure ranking agreement under two physics engines."""

import hashlib
import json

import numpy as np
from physics import ASSETS
from tournament import NAMES, REFERENCE, propose


def compare(gpu, cpu, k=8):
    from scipy.stats import spearmanr

    assert gpu["first"] == cpu["first"] and gpu.get("n", cpu["n"]) == cpu["n"]
    assert np.array_equal(cpu["pop"], gpu["pop"])
    x, y = np.array(gpu["values"]), np.array(cpu["values"])
    gx, cy = np.argsort(-x[:, 0]), np.argsort(-y[:, 0])
    return dict(
        n=len(x),
        trials=cpu["n"],
        first=cpu["first"],
        rho=float(spearmanr(x[:, 0], y[:, 0]).statistic),
        top_k=k,
        in_both=int(np.isin(gx[:k], cy[:k]).sum()),
        cpu_best=int(cy[0]),
        gpu_best=int(gx[0]),
        cpu_rank_of_gpu_best=int(np.argmax(cy == gx[0]) + 1),
        gpu_mean=x.mean(0).tolist(),
        cpu_mean=y.mean(0).tolist(),
        abs_difference=np.abs(x - y).mean(0).tolist(),
    )


def analyze(folder=ASSETS):
    path = folder / "gpu-results.json"
    raw = path.read_bytes()
    g = json.loads(raw)
    n, per = g["n"], g["per"]
    r = g["rounds"]
    assert (g["seed"], n, per, g["light"], g["columns"]) == (5118, 64, 24, False, NAMES)
    assert 0 < len(r) <= 32
    rng = np.random.default_rng(g["seed"])
    parents = [REFERENCE.copy()]
    for i, row in enumerate(r):
        assert i == row["round"] and row["first"] == 42000 + i * per
        p, v = np.array(row["pop"]), np.array(row["values"])
        assert p.shape == (n, len(NAMES)) and v.shape == (n, 5)
        assert np.isfinite(p).all() and np.isfinite(v).all()
        assert (0 <= v[:, 1:]).all() and (v[:, 1:] <= 1).all()
        assert 0 <= row["iteration_flag_fraction"] <= 1 and row["seconds"] > 0
        # Results were rounded at export. Verify generation where order can be recovered.
        ref = propose(rng, parents, n, max(0.35, 1 - i / 32))
        if i == 0:
            np.testing.assert_array_equal(ref, p)
        parents = p[np.argsort(-v[:, 0])[: n // 8]]
    secs = np.array([x["seconds"] for x in r])
    frac = np.array([x["iteration_flag_fraction"] for x in r])
    substeps = len(r) * n * per * 2250
    out = dict(
        sha256=hashlib.sha256(raw).hexdigest(),
        device=g["gpu"],
        versions=g["versions"],
        rounds=len(r),
        rollouts=len(r) * n * per,
        substeps=substeps,
        parameter_sets=n * len(r),
        distinct=len(np.unique(np.vstack([x["pop"] for x in r]), axis=0)),
        seconds=g["seconds"],
        search_seconds=float(secs.sum()),
        substeps_per_second=substeps / float(secs.sum()),
        iteration_flags=dict(
            low=float(frac.min()), mean=float(frac.mean()), high=float(frac.max())
        ),
        score_names=g["stats"],
        generation=[
            dict(
                round=x["round"],
                median=np.median(np.array(x["values"]), axis=0).tolist(),
                best=max(x["values"], key=lambda z: z[0]),
            )
            for x in r
        ],
    )
    a = json.loads((folder / "cpu-round0.json").read_text())
    assert a["n"] == per
    out["paired_round0"] = compare(r[0], a)
    q = g.get("qualifier")
    if q:
        out["qualifier_rollouts"] = len(q["pop"]) * q["n"]
        assert q["n"] == 96 and len(q["pop"]) == 16 and q["first"] == 320000
        assert np.isfinite(q["values"]).all() and np.isfinite(q["pop"]).all()
        if (folder / "cpu-qualifier.json").exists():
            out["paired_qualifier"] = compare(
                q, json.loads((folder / "cpu-qualifier.json").read_text()), 4
            )
    return out


if __name__ == "__main__":
    import sys

    if "qualifier" in sys.argv:
        from referee import record

        q = json.loads((ASSETS / "gpu-results.json").read_text())["qualifier"]
        record(ASSETS / "cpu-qualifier.json", q["pop"], range(q["first"], q["first"] + q["n"]))
    out = analyze()
    (ASSETS / "transfer.json").write_text(json.dumps(out, indent=2, allow_nan=False))
    print({k: v for k, v in out.items() if k != "generation"})
    print(out["generation"][0], out["generation"][-1])
