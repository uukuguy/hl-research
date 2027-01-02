"""48 kHz frame code. Only NumPy and SciPy are needed by the deployed path."""

import numpy as np
from scipy import fft, ndimage, signal

HOP = 480
WIN = 2 * HOP
WINDOW = np.sqrt(np.hanning(WIN + 1)[:-1])
BINS = np.array(
    [
        0,
        2,
        4,
        6,
        8,
        10,
        12,
        14,
        16,
        19,
        22,
        25,
        29,
        33,
        38,
        44,
        50,
        57,
        65,
        75,
        87,
        101,
        117,
        136,
        158,
        181,
        211,
        251,
        301,
        381,
        481,
    ]
)
MAP = np.repeat(np.arange(len(BINS) - 1), np.diff(BINS))
NAMES = (
    "post",
    "slow",
    "future",
    "past",
    "pulse",
    "tonal",
    "near",
    "wide",
    "floor",
    "flux",
    "slope",
    "band",
    "absolute",
    "stability",
)


def stft(audio):
    waveform = np.pad(audio, (HOP, HOP + (-len(audio)) % HOP))
    frames = np.lib.stride_tricks.sliding_window_view(waveform, WIN)[::HOP]
    return fft.rfft(frames * WINDOW, axis=1)


def render(spectra, gains, length):
    # Two neighbours share the transition at a band boundary.
    centers = (BINS[1:] + BINS[:-1] - 1) * 0.5
    k = np.arange(WIN // 2 + 1)
    i = np.clip(np.searchsorted(centers, k), 1, len(centers) - 1)
    mix = np.clip((k - centers[i - 1]) / (centers[i] - centers[i - 1]), 0, 1)
    g = gains[:, i - 1] * (1 - mix) + gains[:, i] * mix
    z = fft.irfft(spectra * g, n=WIN, axis=1) * WINDOW
    return (z[:-1, HOP:] + z[1:, :HOP]).ravel()[:length]


def pool(x):
    return np.add.reduceat(x, BINS[:-1], axis=1)


def ratio(a, b):
    return 10 * np.log10(np.maximum(a, 1.0e-12) / np.maximum(b, 1.0e-12))


def smooth(values, a):
    return signal.lfilter([1 - a], [1, -a], values, axis=0, zi=a * values[:1])[0]


def shifted(rows, lag):
    return rows[np.clip(np.arange(len(rows)) + lag, 0, len(rows) - 1)]


def observe(X):
    power = X.real**2 + X.imag**2
    e = pool(power) / np.diff(BINS)
    s = smooth(e, 0.76)
    current = smooth(e, 0.34)
    # Neither of the following windows is centred. The second one ends
    # exactly two hops after the current frame, including at the boundaries.
    look = (e + shifted(e, 1) + shifted(e, 2)) / 3
    low = ndimage.minimum_filter1d(s, size=73, origin=36, mode="nearest")
    # Suppress the cold-start trough caused by the padded first half-frame.
    low = np.maximum(low, 0.065 * smooth(e, 0.96))
    noise = low * (1.35 + 1.55 / np.sqrt(np.diff(BINS)))
    prev = shifted(s, -2)
    band = np.broadcast_to(np.arange(e.shape[1]), e.shape)
    near = ndimage.uniform_filter1d(e, size=5, axis=1, mode="nearest")
    wide = ratio(
        e[:, :23].sum(axis=1, keepdims=True), noise[:, :23].sum(axis=1, keepdims=True)
    )
    peak = np.maximum.reduceat(power, BINS[:-1], axis=1)
    spread = np.broadcast_to(wide, e.shape)
    stats = [
        ratio(e, noise),
        ratio(s, noise),
        ratio(look, noise),
        ratio(prev, noise),
        ratio(e, s),
        ratio(peak, e),
        ratio(e, near),
        spread,
        ratio(noise, 1.0),
        ratio(current, prev),
        ratio(look, prev),
        band,
        ratio(e, 1.0),
        ratio(smooth(e, 0.97), s),
    ]
    features = np.stack(
        [np.rint(v * 2).clip(-180, 180).astype(np.int16) for v in stats], axis=-1
    )
    wiener = np.clip(
        1 - noise / np.maximum(0.6 * current + 0.4 * look, 1.0e-12), 0.07, 1.0
    )
    return features, wiener


def curve(gain):
    # Causal attack/release smoothing applied equally to all coded filters.
    return 0.76 * gain + 0.24 * shifted(gain, -1)


def run(audio):
    from gains import decide

    X = stft(audio)
    features, _ = observe(X)
    gain = decide(np.moveaxis(features, -1, 0))
    return render(X, curve(gain), len(audio))
