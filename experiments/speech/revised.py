"""A time-axis repair, followed by a distinct hypothesis about consonants.

Each row can use the current frame, any earlier frame and at most two later
frames. The simple fix and the extra observations have separate controls.
"""

import numpy as np
from scipy import ndimage

from enhance import BINS, NAMES, curve, pool, ratio, render, shifted, smooth, stft

EXTRA = (
    "neighbor_floor",
    "upper_band",
    "lower_band",
    "local_peak",
    "persistence",
    "background",
    "pitch",
    "harmonic",
    "speech_range",
    "bass",
    "change",
    "swing",
    "coherence",
    "broadband_jump",
    "frame_floor",
    "transient",
    "contrast",
    "envelope",
    "tonal_frame",
    "sibilance",
    "wide_onset",
)
LABELS = (*NAMES, *EXTRA)


def ticks(stats, shape):
    return np.stack(
        [
            np.rint(np.broadcast_to(v, shape) * 2).clip(-180, 180).astype(np.int16)
            for v in stats
        ],
        axis=-1,
    )


def observe(X, extended=False):
    """Return quantized features and a Wiener estimate using the same floor."""
    power = X.real**2 + X.imag**2
    e = pool(power) / np.diff(BINS)
    s = smooth(e, 0.76)
    current = smooth(e, 0.34)
    look = (e + shifted(e, 1) + shifted(e, 2)) / 3
    low = ndimage.minimum_filter1d(s, size=73, origin=36, axis=0, mode="nearest")
    long = smooth(e, 0.96)
    low = np.maximum(low, 0.065 * long)
    noise = low * (1.35 + 1.55 / np.sqrt(np.diff(BINS)))
    prev = shifted(s, -2)
    band = np.arange(e.shape[1])
    near = ndimage.uniform_filter1d(e, size=5, axis=1, mode="nearest")
    wide = ratio(
        e[:, :23].sum(axis=1, keepdims=True), noise[:, :23].sum(axis=1, keepdims=True)
    )
    peak = np.maximum.reduceat(power, BINS[:-1], axis=1)
    stats = [
        ratio(e, noise),
        ratio(s, noise),
        ratio(look, noise),
        ratio(prev, noise),
        ratio(e, s),
        ratio(peak, e),
        ratio(e, near),
        wide,
        ratio(noise, 1.0),
        ratio(current, prev),
        ratio(look, prev),
        band,
        ratio(e, 1.0),
        ratio(smooth(e, 0.97), s),
    ]
    wiener = np.clip(
        1 - noise / np.maximum(0.6 * current + 0.4 * look, 1e-12), 0.07, 1.0
    )
    if not extended:
        return ticks(stats, e.shape), wiener

    # Suppress persistent background before asking which harmonics line up.
    # A periodicity peak provides context, never a hard voiced/unvoiced gate.
    width = np.diff(BINS)
    strength = np.maximum(
        0, power[:, :158] / (1e-10 + np.repeat(noise, width, axis=1)[:, :158]) - 1
    )
    tempered = np.log1p(strength)
    tempered[:, :2] = 0
    autocorr = np.fft.irfft(tempered, n=960, axis=1)
    pitch = np.argmax(autocorr[:, 119:501], axis=1) + 119
    certainty = autocorr[np.arange(len(X)), pitch, None] / np.maximum(
        autocorr[:, :1], 1e-12
    )
    k = np.arange(power.shape[-1])
    resonance = pool(
        power * (0.5 + 0.5 * np.cos((2 * np.pi / 960) * pitch[:, None] * k))
    )
    # Phase increments that agree across adjacent frames indicate stable tones.
    a, b, c = shifted(X, -1), X, shifted(X, 1)
    unit = (a * c * np.conj(b * b)).real
    coh = pool(unit) / np.maximum(pool(abs(a) * abs(c) * abs(b) ** 2), 1e-10)

    def avg(z):
        return z[:, :23].mean(axis=1, keepdims=True)

    def neighborhood(z):
        return ndimage.uniform_filter1d(z, size=3, axis=1, mode="nearest")

    post = ratio(current, noise)
    background = neighborhood(noise)
    level = np.maximum.reduce([s, look, shifted(s, -3)])
    voice = ndimage.maximum_filter1d(s, size=13, axis=0, origin=6, mode="nearest")
    burst = ratio(e, prev)
    stats += [
        ratio(neighborhood(current), background),
        np.roll(post, -1, axis=1),
        np.roll(post, 1, axis=1),
        ratio(e, np.maximum(1e-10, voice)),
        ratio(np.minimum(look, prev), noise),
        ratio(noise, background),
        certainty * 30,
        ratio(resonance, pool(power)),
        post[:, 3:15].mean(axis=1, keepdims=True),
        ratio(noise[:, :6].mean(axis=1, keepdims=True), avg(noise)),
        ratio(current, shifted(current, -1)),
        ratio(level, long),
        coh * 12,
        np.median(burst[:, :23], axis=1, keepdims=True),
        np.median(post[:, :23], axis=1, keepdims=True),
        ratio(look, current),
        ratio(neighborhood(long), neighborhood(current)),
        ratio(voice, noise),
        avg(ratio(peak, e)),
        post[:, 16:23].mean(axis=1, keepdims=True),
        ratio(avg(look), avg(prev)),
    ]
    assert len(stats) == len(LABELS)
    return ticks(stats, e.shape), wiener


def run(audio):
    from voice_rule import gain

    X = stft(audio)
    observed, _ = observe(X, True)
    y = gain(np.moveaxis(observed, -1, 0))
    return render(X, curve(y), len(audio))
