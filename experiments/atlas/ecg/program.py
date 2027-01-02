"""Offline two-lead heartbeat localization at 360 Hz. Research only."""
import numpy as np
from detector import trace
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt


def detect(x):
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < 4320 or not np.isfinite(x).all():
        raise ValueError("Require two aligned finite 360 Hz leads and at least 12 seconds")
    a, b = trace(x)
    c, d = trace(x, 9, 31, 19)
    energy = 0.25 * (a + b + c + d)
    p, stats = find_peaks(energy, height=0.019, distance=58, prominence=0.012)
    prominence = stats["prominences"]
    support = maximum_filter1d(np.stack([a,b,c,d]),size=27,axis=1)[:,p].min(0)
    strong = np.r_[-1400, p[energy[p] >= 0.245], len(energy)+1400]
    before = strong[np.searchsorted(strong, p-54)-1]
    after = strong[np.searchsorted(strong, p+54)]
    nearby = np.minimum(p-before, after-p)
    keep = ((prominence > 0.453369140625) & ((support > 0.17724609375) | (nearby > 113.0)))
    p = p[keep]
    # Recenter on the primary lead. Maximum shift of 20 samples is smaller
    # than half the candidate separation, so event ordering cannot reverse.
    lead = sosfiltfilt(butter(2, (2,38), fs=360, btype="bandpass", output="sos"), x[0])
    delta = np.arange(-20,21)
    k = (p[:,None]+delta).clip(0,len(lead)-1)
    power = np.abs(lead[k])*(1-0.35*(delta/21)**2)
    return k[np.arange(len(p)),np.argmax(power,axis=1)]
