"""Compile a bank of signed power laws from CNN derivatives and interventions.

All inputs to the teacher are seeded synthetic arrays. No trigger time, catalog,
strain, waveform simulator or physical constant enters this script.
"""

import json
from pathlib import Path

import numpy as np
import torch
from scipy import fft, ndimage

from teacher import SHA, margins, network

RATES = np.geomspace(2.625, 127.5, 24)
POWERS = np.r_[-np.arange(2, 17), np.arange(2, 17)]
FREQ = np.arange(1025)


def derivatives(model):
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 32, (1024, 2, 2048)).astype("f")
    model.requires_grad_(False)
    grads = []
    for batch in np.split(noise, 16):
        x = torch.tensor(batch, requires_grad=True)
        y = model(x)
        g = torch.autograd.grad((y[:, 0] - y[:, 1]).sum(), x)[0].numpy()
        grads.append(g)
    return np.concatenate(grads).reshape(-1, 2048)


def field(g):
    g = g / np.linalg.norm(g, axis=-1, keepdims=True)
    transform = fft.rfft(g) / 32
    rms = np.sqrt(np.mean(abs(transform) ** 2, axis=0))
    weights = ndimage.gaussian_filter1d(rms, 6.0)[:321:10]
    return transform, np.rint(weights / weights.max() * 64).astype(int)


def family(weights):
    """One signed power-law phase per choice of sign, curvature and dilation."""
    f = np.maximum(FREQ, 1)
    env = np.interp(f, 10 * np.arange(len(weights)), weights, right=0)
    env *= (f >= 25) * np.clip((320 - f) * 6 / 320, 0, 1)
    q = POWERS[None, :, None] / 4
    r = RATES[:, None, None]
    delay = r * (80 / f) ** abs(q) / (2 * np.pi * f)
    phi = -r * (80 / f) ** abs(q) / q
    return env * np.exp(1j * phi) * np.clip((0.60 - delay) * 10, 0, 1)


def alignment(transform, atoms):
    """Estimate phase- and shift-invariant agreement with local derivatives."""
    a = atoms.reshape(-1, 1025)[:, :320]
    a = (a / np.linalg.norm(a, axis=1, keepdims=True)).conj().astype("complex64")
    total = np.zeros(len(a))
    for x in np.split(transform, 32):
        product = a[:, None, :] * x[None, :, :320]
        corr = fft.ifft(product, n=512, workers=3, norm="forward")
        total += np.sum(np.max(abs(corr), axis=-1) ** 2, axis=-1)
    return (total / len(transform)).reshape(len(RATES), len(POWERS))


def intervene(model, atoms):
    """Add artificial probes of equal norm, varying only spectral phase.

    Use the same 24 backgrounds, amplitudes and offsets for each candidate.
    Limit group delays to avoid wrapping one side of the window.
    """
    rng = np.random.default_rng(2027)
    n = 24
    noise = rng.normal(0, 32, (n, 2, 2048)).astype("f")
    lag = rng.uniform(-0.005, 0.005, (n, 1, 1))
    when = rng.uniform(0.56, 0.64, (n, 1, 1)) + lag * np.array([1, -1])[:, None]
    phase = rng.uniform(-np.pi, np.pi, (n, 1, 1))
    phase = phase + np.array([0, np.pi])[:, None] + rng.normal(0, 0.6, (n, 2, 1))
    rotation = np.exp(1j * (phase - when * 2 * np.pi * FREQ))
    scale = rng.uniform(4.5, 8, (n, 2, 1))
    base = margins(model, noise)
    response = []
    for r, bank in zip(RATES, atoms):
        q = abs(POWERS[:, None]) / 4
        f = np.maximum(FREQ, 1)
        delay = r * (80 / f) ** q / (2 * np.pi * f)
        band = bank * np.clip((0.34 - delay) * 15, 0, 1)
        probe = fft.irfft(band[:, None, None, :] * rotation[None, :, :, :])
        probe *= 32 * scale / np.linalg.norm(probe, axis=-1, keepdims=True)
        y = margins(model, (noise + probe).reshape(-1, 2, 2048))
        response.append(y.reshape(-1, n) - base)
        print(
            "rate",
            round(r, 3),
            int(POWERS[np.argmax(np.median(response[-1], axis=1))]),
            flush=True,
        )
    return np.array(response)


def main():
    torch.set_num_threads(3)
    torch.use_deterministic_algorithms(True)
    model = network()
    g = derivatives(model)
    x, env = field(g)
    bank = family(env)
    grad = alignment(x, bank)
    assert np.isfinite(grad).all()
    resp = intervene(model, bank)
    np.savez("diagnostics.npz", scores=resp, gradients=grad, env=env, g=g)
    report(grad, resp, env)


def report(grad, resp, env):
    delta = np.median(resp, axis=-1)
    measures = {"alignment": grad, "intervention": delta}
    data = {
        "weights_sha256": SHA,
        "rates": RATES.tolist(),
        "powers": POWERS.tolist(),
        "envelope": env.tolist(),
        "probes": 1024,
        "interventions": int(resp.size),
    }
    for key, measure in measures.items():
        picks = POWERS[measure.argmax(axis=1)].tolist()
        print(key, picks)
        data[key] = {"scores": measure.round(6).tolist(), "picks": picks}
    Path("teacher.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
