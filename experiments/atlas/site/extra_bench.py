"""Check packaged C/Wasm on new development episodes, with isolated C stream replays."""

import io
import subprocess
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / "hand"), str(LAB / "generalize"), str(LAB)]
import arena
import bench
import wasm
from export_c import native
from judge import Shift
from physics import ASSETS, environment

import audit


def verify(k):
    root = ASSETS / "cpu"
    exe = root / ("hl_" + k)
    src = exe.with_suffix(".c")
    data = exe.with_suffix(".wasm")
    c = native(k)
    f = wasm.policy(k)
    x, y, stats = [], [], []
    env = Shift() if k == "robust" else environment()

    def run(o, t):
        expected = c(o, t)
        got = f(o, t)
        np.testing.assert_array_equal(expected, got)
        x.append(np.r_[t, o])
        y.append(got)
        return got

    for i in range(8):
        mode = "push"
        if k == "robust":
            env.mode = ("offset", "together", "wide", "original")[i % 4]
            mode = "original"
        stats.append(arena.episode(env, run, 723051 + i, mode))
    env.close()
    x = np.array(x)
    y = np.array(y)
    n = stats[0]["steps"]
    lines = io.StringIO()
    np.savetxt(lines, x[:n, 1:], fmt="%.17g")
    raw = lines.getvalue().encode()
    exe.with_suffix(".txt").write_bytes(raw)
    live = bench.run_clean(exe, ["--stream"], raw)
    np.testing.assert_array_equal(y[:n], np.loadtxt(io.BytesIO(live)))
    other = subprocess.run(
        ["node", str(LAB / "hand/cpu/run.mjs"), str(data), "--stream"],
        input=raw,
        capture_output=True,
        check=True,
    )
    np.testing.assert_array_equal(y[:n], np.loadtxt(io.BytesIO(other.stdout)))
    for invalid in (b"0 0\n", b"nan " * 45, b"0 " * 45):
        bench.run_clean(exe, ["--stream"], invalid, ok=False)
    encoded = bench.run_clean(exe, ["--bench"], x.tobytes())
    times = np.fromstring(encoded.decode(), sep="\n")
    assert len(times) == 31 and np.min(times) > 0
    libs = [
        l.split()[0]
        for l in subprocess.check_output(["ldd", str(exe)], text=True).splitlines()
        if "=>" in l
    ]
    assert all(k.startswith(("libc.", "libm.")) for k in libs)
    return dict(
        parameters=c.nbytes,
        live_state=c.state_bytes,
        wasm=data.stat().st_size,
        wasm_sha256=audit.digest(data),
        source=src.stat().st_size,
        executable=exe.stat().st_size,
        libs=libs,
        timing_batches=len(times),
        cpu_us_median=float(np.median(times)),
        cpu_us_p95_batch=float(np.quantile(times, 0.95)),
        cpu_us_samples=times.tolist(),
        wasm_c_identical=len(x),
        node_c_identical=n,
        exact_replay_rows=n,
        development_runs=stats,
    )


if __name__ == "__main__":
    for name in sys.argv[1:] or ("robust", "reflex"):
        result = verify(name)
        print(
            name,
            result["wasm"],
            result["cpu_us_median"],
            result["wasm_c_identical"],
            result["libs"],
            flush=True,
        )
        audit.save(ASSETS / (name + "-bench.json"), result)
