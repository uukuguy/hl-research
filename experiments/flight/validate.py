"""Recompute all new gate layouts, match the WASM results against native physics."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from courses import PACES
from pace import HERE


def compare(work):
    subprocess.run(
        ["node", "check_browser.mjs", HERE / "race.wasm", work / "browser.json"],
        check=True,
        cwd=HERE,
    )
    return compare_file(work, work / "browser.json")


def compare_file(work, file):
    web = np.array(json.loads(file.read_bytes()))
    rows = json.loads((work / "fresh.json").read_bytes())
    idx = np.array(list(map(int, rows["picks"]["teacher"])))
    native = np.load(work / "fresh.npy")[np.arange(len(idx)), 0, idx]
    d = abs(web[:, 1:] - native)
    assert np.array_equal(web[:, 0], np.take(PACES, idx))
    report = {
        "races": len(idx),
        "different_terminal_event": int(np.sum(d[:, 5] > 0)),
        "different_gate_count": int(np.sum(d[:, 0] > 0)),
        "max_time_delta_s": float(d[:, 1].max()),
        "max_clearance_delta_m": float(d[:, 2].max()),
        "max_peak_speed_delta": float(d[:, 4].max()),
        "mean_time_delta_s": float(d[:, 1].mean()),
    }
    if (
        report["races"] != 1024
        or report["different_terminal_event"]
        or report["different_gate_count"]
        or report["max_time_delta_s"] >= 0.0001
        or report["max_clearance_delta_m"] >= 0.001
        or not np.isfinite(d).all()
    ):
        raise ValueError(report)
    print(report)
    return report


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
