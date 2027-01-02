"""Development-only ABI, transition, replay and numerical checks. No holdout seeds."""

import gc
import json
import struct

import numpy as np
from arena import axis, episode, scenario
from coverage import verify
from export_c import TYPES
from graph import decode as graph
from physics import ASSETS, environment, target_grid
from planner import fit
from tiny import decode, instantiate, policy, source


def programs():
    import wasmtime

    engine = wasmtime.Engine()
    for name in ("tiny", "shield"):
        blob = (ASSETS / TYPES[name]).read_bytes()
        wasm = (ASSETS / f"cpu/hl_{name}.wasm").read_bytes()
        assert bytes(wasmtime.wat2wasm(source(blob))) == wasm
        assert len(wasm) == 192 + len(blob)
        step = instantiate(wasm)
        c, r, p = decode(blob)
        g = target_grid(43)
        d = np.sum((g[:, None] * 127.0 - np.round(c * 127)) ** 2, axis=2)
        labels = np.argmin(d, axis=1)
        assert len(np.unique(labels)) == len(c)
        for t in (0, 8, 9, 24, 25, 199):
            codes = np.array([step(row, t) for row in g])
            assert np.array_equal(codes >> 24, labels)
            assert np.array_equal(
                2 * ((codes[:, None] >> np.arange(24)) & 1) - 1,
                p[labels, 0 if t < 9 else 1 if t < 25 else 2],
            )
        print(name, "all cells and switch boundaries OK", len(g) * 6, flush=True)
    for name in ("tiny", "shield", "hold", "feedback", "graph"):
        raw = (ASSETS / f"cpu/hl_{name}.wasm").read_bytes()
        module = wasmtime.Module(engine, raw)
        assert not module.imports
        print(name, len(raw), "bytes, no imports")
    for name in ("graph2", "graph3", "plan", "myopic", "trim", "small"):
        raw = (ASSETS / f"{name}.bin").read_bytes()
        c, _penalty, kids, poses, r = graph(raw)
        nr, nm, n = struct.unpack_from("<HHH", raw)
        edges = [j for i, (start, count) in enumerate(kids) for j in range(start, start + count)]
        assert edges == list(range(nr, n))
        assert all(not num for _, num in kids[nr + nm :])
        assert all(num for _, num in kids[:nr])
        assert len(r) == nr and len(c) == len(poses) == n
        try:
            graph(raw[:-1])
        except ValueError:
            pass
        else:
            raise AssertionError("truncation not rejected")
    for seed in range(300, 380):
        (a, f, b), (a2, f2, b2) = [scenario(seed, t) for t in ("push", "switch")]
        assert np.array_equal(a, a2) and np.array_equal(b, b2) and not np.any(f2)
        g = np.array([axis(v) for v in a])
        assert np.allclose(np.linalg.norm(g, axis=1), 1.0)
        angles = np.rad2deg(np.arccos(np.sum(g[1:] * g[:-1], axis=1)))
        assert ((angles > 35) & (angles < 65)).all()
        assert np.sum(np.any(f != 0, axis=1)) == 8
        assert np.isclose(np.linalg.norm(f, axis=1).sum(), 12)
    u = environment()
    for mode in ("original", "bias", "push", "switch", "offset", "mass", "offset"):
        step = policy()
        trial = episode(u, step, 7642, mode)
        assert episode(u, step, 7642, mode) == trial
    u.close()


def pricing():
    # A converged coordinate solution cannot be improved by a single 8-bit fee change.
    rng = np.random.default_rng(4781)
    k, n = 5, 120
    for _ in range(4):
        d = rng.integers(0, 500, size=(k, n)) / 256
        u = rng.uniform(size=(k, n))
        prior = rng.integers(0, 256, size=k)
        w = rng.random(n)
        fee, _y = fit(d, u, prior, w, rounds=60)

        def score(v, d=d, u=u, prior=prior, w=w):
            label = (d + v[:, None] / 256).argmin(0)
            return u[label, np.arange(n)] @ w - 0.00028 * abs(v - prior).sum()

        e = score(fee)
        assert e >= score(prior) - 1.0e-8
        for i in range(k):
            v = fee.copy()
            for j in range(256):
                v[i] = j
                assert e >= score(v) - 1.0e-7


def coverage():
    bounds = {}
    for name, kind, n in [
        ("tiny", "tiny", 301),
        ("shield", "tiny", 301),
        ("bits", "bits", 301),
        ("stable", "robust", 151),
        ("exploration", "library", 151),
    ]:
        info = verify((ASSETS / f"{name}.bin").read_bytes(), n, kind)
        assert info["conditional"], info
        bounds[name] = info
    (ASSETS / "bounds.json").write_text(json.dumps(bounds, indent=2) + "\n")


if __name__ == "__main__":
    import sys

    pricing()
    programs()
    if "--coverage" in sys.argv:
        coverage()
    gc.collect()
    print("PASS")
