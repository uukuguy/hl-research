"""Export inference-only Python sources. No trainer, network, neural modules or benchmark IDs."""

import ast
import gzip
import hashlib
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
STORE = Path(os.environ.get("ATLAS_STORAGE") or LAB.parents[1] / "data/atlas")


def extract(file, names):
    src = (LAB / file).read_text()
    parts = []
    selected = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef):
            name = node.name
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        else:
            continue
        if name in names:
            # Function definitions exclude optional compilation decorators.
            parts.append(ast.get_source_segment(src, node))
            selected.append(name)
    if set(selected) != set(names):
        raise ValueError((selected, names))
    return "\n\n\n".join(parts) + "\n\n\n"


def forecast():
    data = (LAB / "artifacts/m4-selection.bin").read_bytes()
    return (
        '"""Offline forecasts. Input one positive history, oldest first. E.g. python hl_forecast.py M 10 12 ..."""\n'
        "import math\nimport sys\n\nimport numpy as np\n\n\n"
        + extract("m4/files.py", ["GROUPS"])
        + extract(
            "m4/forecast.py",
            [
                "FAMILIES",
                "LEAVES",
                "NBASE",
                "METHODS",
                "N",
                "deseason",
                "slope",
                "smooth",
                "extrapolate",
                "analog",
                "recipes",
            ],
        )
        + extract("m4/learn.py", ["ROUNDS"])
        + 'PROGRAM = bytes.fromhex("'
        + data.hex()
        + '")\n\n\n'
        + extract("m4/submit.py", ["indices", "predict"]).replace(
            "def predict(x, letter, raw):", "def predict(x, letter, raw=PROGRAM):"
        )
        + """if __name__ == "__main__":
    if len(sys.argv) == 1:
        freq = "Q"
        history = [100, 112, 104, 95, 113, 121, 119, 99, 115, 130, 122, 107, 118, 132, 126, 109]
        print("Synthetic quarterly history", history)
    else:
        freq = sys.argv[1].upper()
        if freq not in GROUPS:
            raise SystemExit("Choose Y Q M W D H, followed by space-separated positive observations")
        tokens = sys.argv[2:] or sys.stdin.read().split()
        history = [float(t) for t in tokens]
    print(*predict(history, freq).tolist())
"""
    )


def heartbeat():
    return (
        '''"""Research only. Noncausal peak localization. No diagnostic or monitoring use."""
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt


'''
        + extract("ecg/detector.py", ["envelope", "normalizer", "trace"])
        + extract("ecg/program.py", ["detect"])
        + """if __name__ == "__main__":
    if len(sys.argv) == 1:
        t = np.arange(360 * 18)
        demo = np.zeros_like(t, dtype=float)
        centers = np.arange(360, len(t) - 180, 300)
        for p in centers:
            demo += np.exp(-((t - p) / 7.)**2)
        x = np.stack([demo, demo * 0.85])
        print("Synthetic centers at 360 Hz", centers.tolist())
    else:
        x = np.loadtxt(sys.argv[1], delimiter=",", ndmin=2).T
    print(*detect(x).tolist())
"""
    )


def export(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for key, contents in [("hl_forecast", forecast()), ("hl_heartbeat", heartbeat())]:
        dest = folder / (key + ".py")
        ast.parse(contents)
        dest.write_text(contents)
        b = dest.read_bytes()
        print(dest.name, len(b), len(gzip.compress(b, mtime=0)), hashlib.sha256(b).hexdigest())


if __name__ == "__main__":
    export(Path(sys.argv[1]) if len(sys.argv) > 1 else STORE / "standalone")
