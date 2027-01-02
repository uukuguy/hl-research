"""Candidate peaks and local morphology. Offline, both leads at 360 Hz."""


import numpy as np
from detector import trace
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks

NAMES = (
    "energy",
    "both",
    "highest",
    "high",
    "low",
    "relative_high",
    "support",
    "edge",
    "sharp",
    "pre",
    "post",
    "nearby",
    "confidence_gap",
    "rhythm",
    "left",
    "right",
    "left_level",
    "right_level",
    "repeat",
    "agreement",
    "rough",
    "prominence",
    "consensus",
    "side_peak",
)


def neighborhood(a, p, width):
    return maximum_filter1d(a, size=width, axis=-1)[:, p]


def features(x):
    slow = trace(x)
    fast = trace(x, 9, 31, 19)
    combined = 0.25 * (slow[0] + slow[1] + fast[0] + fast[1])
    pos, prop = find_peaks(combined, height=0.019, distance=58, prominence=0.012)
    if len(pos) == 0:
        return pos, np.empty((0, len(NAMES)))
    n = len(combined)
    strength = combined[pos]
    # Corroboration after a possible lead-to-lead delay.
    m = neighborhood(np.vstack([slow, fast]), pos, 27)
    support = m.min(0)
    high = m[2:].mean(0)
    low = m[:2].mean(0)
    channels = 0.5 * (m[:2] + m[2:])
    both = channels.min(0)
    highest = channels.max(0)

    def sample(k):
        return combined[(pos + k).clip(0, n - 1)]

    bottom = sample(-36)
    top = sample(36)
    pre = strength - bottom
    post = strength - top
    edge = np.minimum(pre, post)
    sharp = strength - 0.5 * (sample(-17) + sample(17))
    # Find adjacent unambiguous beats without consulting labels or reusing a patient ID.
    good = strength >= 0.245
    p = np.r_[-1400, pos[good], n + 1400]
    q = np.r_[0.0, strength[good], 0.0]
    left = np.searchsorted(p, pos - 54) - 1
    right = np.searchsorted(p, pos + 54)
    a = pos - p[left]
    b = p[right] - pos
    prev = np.maximum(1, left)
    nxt = np.minimum(len(p) - 2, right)
    rhythm = np.minimum(abs((p[prev] - p[prev - 1]) - a), abs(p[nxt + 1] - p[nxt] - b))
    # Normalized similarity to the nearest clear beat on either side. The two
    # channels are centered independently and polarity is allowed to flip.
    offsets = np.arange(-27, 28, 2)

    def wave(t):
        samples = x[:, (t[:, None] + offsets).clip(0, n - 1)]
        y = samples - samples.mean(2, keepdims=True)
        return y / np.maximum(np.linalg.norm(y, axis=2, keepdims=True), 1.0e-7)

    shape = wave(pos)
    before = np.abs(np.sum(shape * wave(p[left]), axis=2))
    after = np.abs(np.sum(shape * wave(p[right]), axis=2))
    before[:, left == 0] = 0
    after[:, right == len(q) - 1] = 0
    best = np.maximum(before, after)
    rough = np.mean(np.abs(np.diff(shape, n=2, axis=2)), axis=(0, 2))
    values = np.column_stack(
        [
            strength,
            both,
            highest,
            high,
            low,
            high / (low.clip(0.03)),
            support,
            edge,
            sharp,
            pre,
            post,
            np.minimum(a, b),
            strength / np.maximum(0.06, np.maximum(q[left], q[right])),
            rhythm,
            a,
            b,
            q[left],
            q[right],
            best.max(0),
            best.mean(0),
            rough,
            prop["prominences"],
            np.mean(m, axis=0),
            np.maximum(bottom, top),
        ]
    )
    assert values.shape == (len(pos), len(NAMES)) and np.isfinite(values).all()
    return pos, values


if __name__ == "__main__":
    from records import ASSETS, DEV, load, match, metrics

    dest = ASSETS / "ecg_dev"
    dest.mkdir(exist_ok=True)
    scores = []
    for name in DEV:
        signal, y = load(name)
        p, a = features(signal)
        np.savez(dest / (name + ".npz"), p=p, features=a, y=y)
        scores.append(
            [
                match(y, p[a[:, 0] > t])
                for t in [0.03, 0.06, 0.08, 0.10, 0.12, 0.135, 0.15, 0.18, 0.21]
            ]
        )
        print(name, len(p), len(y), scores[-1][4].tolist(), flush=True)
    for row in np.sum(scores, axis=0):
        print(metrics(row))
