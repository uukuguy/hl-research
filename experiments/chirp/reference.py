"""Direct NumPy evaluation of the learned transfer function on every clip."""

import json
from pathlib import Path

import numpy as np
from feedback import edit

from emit import HERE, select
from inputs import examples
from native import Detector


def filters():
    g = json.loads((HERE / "evidence/teacher.json").read_bytes())
    freq = np.arange(4096) / 8
    u = np.maximum(freq, 1)
    amp = (
        np.interp(u, np.arange(33) * 10, g["envelope"])
        * (freq >= 25)
        * np.clip((320 - freq) * 6 / 320, 0, 1)
    )
    q = np.array(select(g, "chirp"))[:, None] / 4
    v = (80 / u) ** q * np.array(g["rates"])[:, None]
    w = amp * np.clip(6 - 10 * v / (2 * np.pi * u), 0, 1) * np.exp(1j * v / q)
    return w / np.linalg.norm(w, axis=1, keepdims=True) / np.sqrt(8192) / 32


def reference(x, w):
    y = edit(x, 6, 64)
    spectrum = np.fft.rfft(y)[:, :4096]
    z = abs(np.fft.ifft(spectrum[None] * w[:, None], norm="forward"))
    m = np.maximum.reduce([np.roll(z, j, axis=-1) for j in [2, 1, 0, -1, -2, -3]])
    hi = m.max(axis=1)
    lo = m.min(axis=1)
    s = np.hypot(hi, lo) * (0.5 + 0.5 * (lo + 1) / (hi + 1))
    out = s.max(axis=0)
    out[:308] = out[3891:] = 0
    return out


def main():
    w = filters()
    detector = Detector("stable")
    checks = {}
    for split in ["learn", "cal", "test"]:
        diffs = []
        for name, group, _ in examples(split):
            for x in group:
                out = reference(x, w)
                _, t, _ = detector.predict(x)
                diff = float(abs(out - detector.result).max())
                if (t * 512 - 0.5) != out.argmax() or diff > 1e-4:
                    raise ValueError((name, diff, t, out.argmax()))
                diffs.append(diff)
        checks[split] = {
            "clips": len(diffs),
            "bins": len(diffs) * 4096,
            "max_absolute_error": max(diffs),
        }
    print(checks)
    Path("reference-check.json").write_text(json.dumps(checks, indent=2) + "\n")


if __name__ == "__main__":
    main()
