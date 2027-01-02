"""Verify all stored placements by a separate net-by-net HPWL scan."""

import json
import sys
from pathlib import Path

import numpy as np

from ariane import DESIGNS, legal
from grid import HERE, Board
from optimize import BUDGET, METHODS, SEEDS


def independent(xy, nets):
    owner, offset, wts, starts = nets
    pts = offset.copy()
    active = owner >= 0
    pts[active] += xy[owner[active]]
    # Only live nets differ across placements. Precompute segment indices
    # in a rectangular buffer to avoid sharing the incremental reducer.
    sizes = np.diff(np.append(starts, len(pts)))
    slots = np.arange(max(sizes))[None, :]
    idx = starts[:, None] + np.minimum(slots, sizes[:, None] - 1)
    points = pts[idx]
    return float((np.ptp(points, axis=1).sum(axis=1) * wts).sum())


def check(root):
    for design in DESIGNS:
        board = Board(root, design)
        d = json.loads((HERE / (design + ".json")).read_bytes())
        assert d["budget"] == BUDGET
        assert sorted(d["methods"]) == sorted(METHODS)
        for key in METHODS:
            rows = d["methods"][key]["trials"]
            assert [a["seed"] for a in rows] == SEEDS
            for r in rows:
                ids = r["placement"]
                assert len(set(ids)) == len(ids) == board.n
                assert min(ids) >= 0 and max(ids) < board.k
                xy = board.slots[ids]
                state = legal(xy, board.dims, board.size)
                assert state["pairs"] == 0 and state["max_overflow_um"] < 1.0e-6
                assert abs(independent(xy, board.nets) - r["hpwl"]) < 0.0001
                assert all(s <= 0 for s in np.diff(r["curve"]))
                assert abs(r["curve"][-1] - r["hpwl"]) < 0.0001
                assert len(r["curve"]) == BUDGET // 128 + 1
            for metric in ("hpwl", "seconds", "peak_bin_load"):
                assert (
                    abs(np.mean([r[metric] for r in rows]) - d["methods"][key][metric])
                    < 0.0001
                )
        print(design, len(SEEDS) * len(METHODS), "verified", flush=True)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
