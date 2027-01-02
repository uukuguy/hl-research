"""A deterministic tie convention for the browser port, after model freeze.

Only a harmonic measurement (feature 21) can change. The primary test is
scored by the unmodified revised.py. Keep the audit separate from it.
"""

import json
import sys
from pathlib import Path

import numpy as np
import revised
from enhance import BINS, curve, pool, ratio, render, smooth, stft
from scipy import ndimage
from voice_rule import gain


def observe(X):
    f, _ = revised.observe(X, True)
    power = X.real**2 + X.imag**2
    width = np.diff(BINS)
    energy = pool(power) / width
    floor = ndimage.minimum_filter1d(
        smooth(energy, 0.76), size=73, origin=36, axis=0, mode="nearest"
    )
    noise = np.maximum(floor, 0.065 * smooth(energy, 0.96)) * (
        1.35 + 1.55 / np.sqrt(width)
    )
    values = np.log1p(
        np.maximum(
            0, power[:, :158] / (1e-10 + np.repeat(noise, width, axis=1)[:, :158]) - 1
        )
    )
    values[:, :2] = 0
    r = np.fft.irfft(values, n=960, axis=1)
    c = r[:, 119:501]
    # Select the smallest lag among maxima within one trillionth of zero lag.
    tol = 1.0e-12 * np.maximum(1.0e-12, r[:, :1])
    delay = 119 + np.argmax(c >= c.max(axis=1, keepdims=True) - tol, axis=1)
    factor = 0.5 + 0.5 * np.cos(
        (2 * np.pi / 960) * delay[:, None] * np.arange(power.shape[1])
    )
    harmonic = ratio(pool(power * factor), pool(power))
    f[:, :, 21] = np.rint(2 * harmonic).clip(-180, 180).astype(np.int16)
    return f


def run(x):
    X = stft(x)
    return render(X, curve(gain(np.moveaxis(observe(X), -1, 0))), len(x))


def audit(root):
    from evaluate import measure
    from learn import read

    records = []
    for meta in json.loads((root / "other/clips.json").read_bytes()):
        x, ref, _ = read(root / "other", meta)
        a, b = revised.run(x), run(x)
        stats = measure(ref, b)
        records.append(
            {
                "file": meta["file"],
                "kind": meta["kind"],
                "different_samples": int(
                    (np.rint(a * 32768) != np.rint(b * 32768)).sum()
                ),
                "count": len(x),
                "max_delta": float(np.max(abs(a - b))),
                "si": round(stats["si"], 6),
                "stoi": round(stats["stoi"], 7),
            }
        )
    (root / "ties.json").write_text(json.dumps(records, indent=2) + "\n")
    for kind in ("fan", "gust", "clean"):
        g = [r for r in records if r["kind"] == kind]
        print(
            kind,
            sum(r["different_samples"] for r in g),
            sum(r["count"] for r in g),
            max(r["max_delta"] for r in g),
            np.mean([r["si"] for r in g]),
            np.mean([r["stoi"] for r in g]),
        )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
