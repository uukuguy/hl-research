"""Remove identical branches and project the surviving predicates onto signal operations."""

from pathlib import Path

from features import NAMES
from guard import NODE
from records import ASSETS


def prune(program, i=0):
    axis, right, cut = NODE.unpack_from(program, i * 4)
    if axis >= 254:
        return bool(axis == 255)
    a = prune(program, i + 1)
    b = prune(program, right)
    if a == b:
        return a
    return (NAMES[axis], cut, a, b)


def predicate(tree):
    if isinstance(tree, bool):
        return str(tree)
    name, cut, left, right = tree
    a, b = predicate(left), predicate(right)
    if left is False and right is True:
        return f"({name} > {cut!r})"
    if left is True and right is False:
        return f"({name} <= {cut!r})"
    if left is False:
        return f"(({name} > {cut!r}) & {b})"
    if right is True:
        return f"(({name} > {cut!r}) | {a})"
    return f"np.where({name} <= {cut!r}, {a}, {b})"


def build():
    tree = prune((ASSETS / "guard.bin").read_bytes())
    rule = predicate(tree)
    # Emit an explicit, dependency-minimized terminal detector. This lowering is only
    # valid for the learned subset and is checked against the full extractor on DEV.
    other = [
        name
        for name in NAMES
        if name not in ("prominence", "support", "nearby") and name in rule.split(" ")
    ]
    if other:
        raise ValueError("new features need a lowering: " + str(other))
    text = '''"""Offline two-lead heartbeat localization at 360 Hz. Research only."""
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
    keep = @GUARD@
    p = p[keep]
    # Recenter on the primary lead. Maximum shift of 20 samples is smaller
    # than half the candidate separation, so event ordering cannot reverse.
    lead = sosfiltfilt(butter(2, (2,38), fs=360, btype="bandpass", output="sos"), x[0])
    delta = np.arange(-20,21)
    k = (p[:,None]+delta).clip(0,len(lead)-1)
    power = np.abs(lead[k])*(1-0.35*(delta/21)**2)
    return k[np.arange(len(p)),np.argmax(power,axis=1)]
'''
    return text.replace("@GUARD@", rule)


if __name__ == "__main__":
    print(prune((ASSETS / "guard.bin").read_bytes()))
    Path(__file__).with_name("program.py").write_text(build())
