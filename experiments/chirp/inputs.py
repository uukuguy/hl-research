"""Shared, unlabeled transform and a label-aware evaluator's slicing protocol."""

import hashlib
import json
from pathlib import Path

import numpy as np
import scipy.signal as sig

FS = 2048
SECONDS = 8
N = FS * SECONDS
STEP = 204


def whiten(strain):
    """Two 32 s series at 4096 Hz -> two at 2048 Hz. Drop edges later on."""
    x = sig.resample_poly(strain, 1, 2, axis=-1)
    f, psd = sig.welch(
        x, fs=FS, window=np.hanning(1024), noverlap=512, detrend=False, average="median"
    )
    freq = np.fft.rfftfreq(x.shape[-1], d=1 / FS)
    spec = np.array([np.interp(freq, f, p) for p in psd])
    inv = np.zeros_like(spec)
    band = (freq >= 20) & (freq < FS // 2)
    inv[:, band] = spec[:, band] ** -0.5
    impulse = np.fft.irfft(inv)
    taper = np.hanning(512)
    impulse[:, 256:-256] = 0
    impulse[:, :256] *= taper[256:]
    impulse[:, -256:] *= taper[:256]
    z = np.fft.irfft(np.fft.rfft(x) * abs(np.fft.rfft(impulse)))
    if not np.isfinite(z).all():
        raise ValueError("bad whitening")
    return z.astype("<f4")


def example(rec):
    raw = np.stack(
        [np.load(Path("data") / f"{rec['id']}_{site}.npz")["strain"] for site in ["H1", "L1"]]
    )
    x = whiten(raw)
    # Build an event and two disjoint controls. Do not pass timings to predictors.
    center = (rec["gps"] - rec["start"]) * FS
    u = (
        int.from_bytes(hashlib.sha256(("chirp-1/" + rec["id"]).encode()).digest()[:8], "big")
        / 2**64
    )
    left = max(FS // 2, min(int(7.5 * FS), round(center - (9.6 + 4.8 * u) * FS)))
    clips = x[:, left : left + 3 * N].reshape(2, 3, N).transpose(1, 0, 2).copy()
    truth = (center - left - N) / FS
    if not 0.8 <= truth <= 7.2:
        raise ValueError((rec["id"], truth))
    return clips, truth


def examples(split):
    records = json.loads(Path(split + "-inventory.json").read_bytes())
    return [(r["id"], *example(r)) for r in records if r["status"] == "eligible"]
