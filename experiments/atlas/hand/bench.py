"""Check native code and replay real sensor streams in an isolated CPU process."""

import io
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from arena import episode
from export_c import TYPES, build, native
from physics import ASSETS, environment

HERE = Path(__file__).resolve().parent


def run_clean(exe, args=(), raw=b"", ok=True):
    result = subprocess.run(
        [sys.executable, "-IB", str(HERE / "isolate.py"), str(exe), *args],
        check=False,
        input=raw,
        capture_output=True,
        env={},
        timeout=30,
    )
    assert b"EPERM x3" in result.stderr, result.stderr
    if ok and result.returncode:
        raise RuntimeError(result.stderr)
    if not ok:
        assert result.returncode != 0
    return result.stdout


def py_ref(kind):
    data = (ASSETS / TYPES[kind]).read_bytes()
    if kind in ("tiny", "shield"):
        from tiny import policy

        return policy(name=kind)
    if kind == "graph":
        from graph import policy

        return policy(data)
    if kind == "hold":
        from resilience import select

        return select(data, follow=True)
    if kind == "feedback":
        from servo import program

        return program(data[:1276], np.frombuffer(data[1276:], "<f4").astype(float))
    if kind == "bits":
        from binary import unpack
        from repertoire import selector

        return selector(unpack(data), follow=True)
    raise ValueError(kind)


def check(kind, n=8):
    source = build(kind)
    exe = source.with_suffix("")
    interface = native(kind)
    oracle = py_ref(kind)
    released = None
    if kind in ("hold", "graph", "feedback"):
        from wasm import policy

        released = policy(kind)
    env = environment()
    inputs = []
    outputs = []
    times = []
    errors = []
    mode = "push" if kind in ("feedback", "graph") else "original"
    t_start = time.process_time_ns()

    def collect(o, t):
        start = time.process_time_ns()
        a = interface(o, t)
        times.append(time.process_time_ns() - start)
        errors.append(abs(a - np.clip(oracle(o, t), -1, 1)).max())
        if released is not None:
            np.testing.assert_array_equal(a, released(o, t))
        inputs.append(np.r_[t, o])
        outputs.append(a.copy())
        return a

    trials = []
    for i in range(n):
        trials.append(episode(env, collect, 90200 + i, mode))
    instrumentation = (time.process_time_ns() - t_start) * 1e-6 / n
    env.close()
    upper = float(max(errors))
    assert upper < 1e-10, upper
    x, y = np.array(inputs), np.array(outputs)
    fixture = x[: trials[0]["steps"], 1:]
    text = io.StringIO()
    np.savetxt(text, fixture, fmt="%.17g")
    fixture_path = source.with_suffix(".txt")
    fixture_path.write_text(text.getvalue())
    actual = np.loadtxt(io.BytesIO(run_clean(exe, ["--stream"], fixture_path.read_bytes())))
    assert np.array_equal(actual, y[: len(fixture)])
    if kind != "bits":
        via_node = subprocess.run(
            ["node", str(HERE / "cpu/run.mjs"), str(exe.with_suffix(".wasm")), "--stream"],
            input=fixture_path.read_bytes(),
            capture_output=True,
            check=True,
        )
        assert np.array_equal(np.loadtxt(io.BytesIO(via_node.stdout)), actual)
    sample = run_clean(exe)
    assert len(sample.split()) == 24
    for invalid in [b"0 0\n", b"nan " * 45, b"0 " * 45]:
        run_clean(exe, ["--stream"], invalid, ok=False)
    raw = run_clean(exe, ["--bench"], x.tobytes())
    bench = np.fromstring(raw.decode(), sep="\n")
    assert bench.shape == (31,) and (bench > 0).all()
    # Measure the environment separately using the same actions without a controller running.
    env = environment()
    timer = []
    for i, row in enumerate(trials):
        offset = i * row["steps"]
        tic = time.process_time_ns()
        replay = episode(env, lambda o, t, offset=offset: y[offset + t], row["seed"], mode)
        timer.append((time.process_time_ns() - tic) * 1e-6)
        assert row == replay
    env.close()
    linked = subprocess.check_output(["ldd", str(exe)], text=True)
    libs = [line.strip().split()[0] for line in linked.splitlines() if "=>" in line]
    assert all(k.startswith(("libc.", "libm.")) for k in libs)
    return dict(
        parameters=interface.nbytes,
        live_state=interface.state_bytes,
        source=source.stat().st_size,
        executable=exe.stat().st_size,
        libs=libs,
        measured_streams=n,
        observations=len(x),
        mode=mode,
        max_abs_difference=upper,
        exact_replay_rows=len(fixture),
        wasm_c_identical=len(x) if kind != "bits" else None,
        node_c_identical=len(fixture) if kind != "bits" else None,
        timing_batches=len(bench),
        cpu_us_median=float(np.median(bench)),
        cpu_us_p95_batch=float(np.percentile(bench, 95)),
        cpu_us_samples=bench.tolist(),
        gym_replay_ms_median=float(np.median(timer)),
        gym_replay_us_per_step=float(np.mean(timer) * 1000 / len(fixture)),
        callback_including_ctypes_us_median=float(np.median(times) / 1000),
        instrumented_episode_ms=instrumentation,
    )


if __name__ == "__main__":
    cpu = next(
        line.split(":", 1)[1].strip()
        for line in Path("/proc/cpuinfo").read_text().splitlines()
        if line.startswith("model name")
    )
    info = dict(
        cpu=cpu,
        cc=subprocess.check_output(["cc", "--version"], text=True).splitlines()[0],
        flags="C99 -O3 -ffp-contract=off",
        cuda_devices=len(list(Path("/dev").glob("nvidia[0-9]*"))),
        isolation="execve with empty environment and no inherited network sockets, Linux seccomp denies network syscalls, verified EPERM for IPv4, IPv6 and UNIX sockets",
        policies={},
    )
    for kind in sys.argv[1:] or TYPES:
        item = check(kind)
        print(kind, {k: v for k, v in item.items() if k != "cpu_us_samples"}, flush=True)
        info["policies"][kind] = item
    (ASSETS / "bench.json").write_text(json.dumps(info, indent=2))
