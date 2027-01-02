"""Offline at 360 Hz. All time constants are explicit. No patient-specific branches."""

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt


def envelope(x, lo=6.0, hi=21.0, width=24):
    f = butter(2, (lo, hi), btype="bandpass", fs=360, output="sos")
    band = sosfiltfilt(f, x)
    power = uniform_filter1d(band**2, width, axis=-1)
    return np.sqrt(np.maximum(power, 0))


def normalizer(a, seconds=12):
    # Estimate a local typical beat amplitude from independent block maxima.
    width = seconds * 360
    n = len(a)
    block = 90
    anchors = np.arange(0, n, width // 2)
    levels = []
    for mid in anchors:
        s = a[max(0, mid - width // 2) : min(mid + width // 2, n)]
        peaks = s[: len(s) // block * block].reshape(-1, block).max(-1)
        levels.append(np.quantile(peaks, [0.35, 0.85]))
    return [np.interp(np.arange(n), anchors, z) for z in np.array(levels).T]


def trace(x, lo=6.0, hi=21.0, width=24):
    a = envelope(x, lo, hi, width)
    out = []
    for lead in a:
        floor, top = normalizer(lead)
        level = np.maximum(0.002, top)
        out.append((lead - floor) / level)
    return np.array(out)


def localize(score, threshold=0.28, refractory=78):
    return find_peaks(score, height=threshold, distance=refractory)[0]


def initial(x):
    return localize(trace(x[:1])[0])


def revised(x):
    a, b = trace(x)
    return localize(0.72 * a + 0.28 * b)
