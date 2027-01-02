"""Synthetic gate courses run on stock Flightmare/flightlib vehicle dynamics."""

import ctypes as ct
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

PACES = (3.2, 4.1, 5.0, 6.0, 7.0, 8.0, 9.2, 10.5, 12.0)
DT = 0.02


def make(seed):
    rng = np.random.default_rng(seed)
    n = 9
    dx = rng.uniform(6.8, 9.8, n)
    r = rng.uniform(0.76, 1.32, n)
    amplitude = rng.uniform(0.75, 3.7)
    y = rng.uniform(-amplitude, amplitude, n)
    z = 4 + rng.uniform(-1.5, 1.5, n)
    return np.stack([dx.cumsum(), y, z, r], axis=1)


def plan(gates, pace):
    points = np.vstack(([0, 0, 4], gates[:, :3]))
    t = points[:, 0] / pace
    t[1:] += 0.62
    spline = CubicSpline(
        t, points, axis=0, bc_type=((1, np.zeros(3)), (1, np.array([pace, 0, 0])))
    )
    times = np.arange(0, t[-1] + 1.0, DT)
    ref = np.minimum(times, t[-1])
    p = spline(ref)
    p[:, 0] += pace * np.maximum(0, times - t[-1])
    v = spline(ref, 1)
    a = spline(ref, 2)
    a[times > t[-1]] = 0.0
    return np.column_stack([p, v, a]).astype(np.float32)


def wind(seed, steps):
    rng = np.random.default_rng(seed)
    t = np.arange(steps)[:, None] * DT
    magnitude = rng.uniform(0.35, 1.9)
    gusts = np.sin(t * rng.uniform(0.7, 2.4, 3) + rng.uniform(0, 6.28, 3))
    gusts += rng.uniform(-0.6, 0.6, 3)
    return (gusts * magnitude * np.array([0.6, 1.0, 0.5])).astype(np.float32)


class Physics:
    def __init__(self, source, work):
        self.path = str(source / "configs/quadrotor_env.yaml").encode()
        self.lib = ct.CDLL(str((work / "flight.so").resolve()))
        self.lib.race.argtypes = [
            ct.c_char_p,
            ct.c_void_p,
            ct.c_int,
            ct.c_void_p,
            ct.c_int,
            ct.c_void_p,
            ct.c_void_p,
            ct.c_void_p,
        ]
        self.lib.race.restype = ct.c_int

    def run(self, gates, targets, breeze, record=False):
        if not (
            gates.shape[1:] == (4,)
            and targets.shape[1:] == (9,)
            and breeze.shape == (len(targets), 3)
        ):
            raise ValueError("invalid episode")
        result = np.zeros(6, np.float32)
        a, b, c = (
            np.ascontiguousarray(x, dtype=np.float32) for x in (gates, targets, breeze)
        )
        trace = np.zeros((len(targets), 10), np.float32) if record else None
        ok = self.lib.race(
            self.path,
            b.ctypes.data,
            len(b),
            a.ctypes.data,
            len(a),
            c.ctypes.data,
            result.ctypes.data,
            trace.ctypes.data if record else None,
        )
        if not ok or not np.isfinite(result).all():
            raise ValueError("simulation failed")
        if record:
            end = int(np.ceil(result[1] / DT))
            return result, trace[:end]
        return result


def pilot(source, work):
    physics = Physics(source, work)
    for seed in range(5):
        g = make(seed)
        print("preview", seed)
        for v in PACES:
            t = plan(g, v)
            row = physics.run(g, t, wind(seed + 200, len(t)))
            print(v, row.round(3))


if __name__ == "__main__":
    import sys

    pilot(Path(sys.argv[1]), Path(sys.argv[2]))
