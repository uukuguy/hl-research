"""Compact a portfolio without sacrificing the nominal margin."""

import sys

import make
import numpy as np
from response import ASSETS, add, geometry, target_grid, utility


def choose(data, k):
    g = target_grid(33)
    u, e = utility(data, g)
    # Look for coverage in two regimes: centered and displaced. Within displaced
    # regimes give extra utility to a maneuver that works for either mass.
    baseline = 0.14 * u[:, 0] + 0.28 * u[:, 1:3].mean(1) + 0.17 * u[:, 1:3].min(1)
    centered = baseline + 0.3 * u[:, 15:23].mean(1) + 0.11 * u[:, 15:23].min(1)
    moved = (
        0.41 * u[:, 3:15]
        + 0.19 * (u[:, 23:35] + u[:, 35:])
        + 0.21 * np.minimum(u[:, 23:35], u[:, 35:])
    )
    wide = 0.25 * (np.roll(moved, -1, axis=1) + 2 * moved + np.roll(moved, 1, axis=1))
    partial = 0.65 * wide + 0.35 * wide.mean(1, keepdims=True)
    factor = (e[:, 0] < 0.302)[:, None]
    gains = np.concatenate([0.4 * centered[:, None], 0.05 * partial], axis=1) * factor
    return add(gains.reshape(len(gains), -1).astype("f"), k)


def run(k=88):
    x = np.load(ASSETS / "responses.npz")
    data = x["outcomes"]
    indices = choose(data, k)
    # Check that nominal eligibility will have a feasible option, even between
    # development grid points, conditional on measured trajectories.
    packed = geometry(data)
    grid = target_grid(151)
    caps = packed[:, 0]
    c = caps[:, :3] / 127.0
    r = caps[:, 3].view(np.uint8) / 640.0
    near = np.sqrt(np.maximum(0, 1 + (c * c).sum(1)[:, None] - 2 * c @ grid.T)) + r[:, None]
    while np.max(np.min(near[indices], 0)) + 0.01 >= 0.315:
        worst = near[indices].min(0).argmax()
        repair = near[:, worst].argmin()
        if repair in indices:
            raise ValueError("nominal gap")
        indices = np.r_[indices, repair]
    print(
        "rows",
        len(indices),
        "max bound",
        np.max(np.min(near[indices], 0)),
        "mutated",
        np.sum(x["indices"][indices] >= 537),
    )
    table = np.column_stack(
        (
            packed[indices].reshape(len(indices), -1),
            x["gestures"][indices].reshape(len(indices), -1),
        )
    )
    assert table.shape == (len(indices), 260) and table.dtype == np.int8
    (ASSETS / "robust.bin").write_bytes(table.tobytes())
    np.save(ASSETS / "profile-index.npy", indices, allow_pickle=False)
    print(make.build())


if __name__ == "__main__":
    run(*map(int, sys.argv[1:]))
