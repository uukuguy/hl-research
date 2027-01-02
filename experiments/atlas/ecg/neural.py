"""A two-channel convnet control, trained only from development patients."""

import json
import time

import numpy as np
from records import ASSETS, DEV, load, match, metrics
from scipy.signal import butter, find_peaks, sosfiltfilt

STRIDE = 3
SETTINGS = ASSETS / "qrs-net.npz"


def clean(x):
    # Zero-phase filtering. All competitors may observe the complete record.
    y = sosfiltfilt(butter(3, (2.0, 42.0), btype="bandpass", fs=360, output="sos"), x)[:, ::STRIDE]
    scale = np.percentile(np.abs(y), 97, axis=1, keepdims=True).clip(0.003)
    return (y / scale).clip(-6, 6).astype(np.float32)


def labels(n, truth):
    y = np.zeros(n, np.float32)
    ticks = np.arange(-9, 10)
    grid = np.rint(truth[:, None] / STRIDE).astype(int) + ticks
    score = np.exp(-0.5 * ((grid - truth[:, None] / STRIDE) / 1.95) ** 2)
    valid = (grid >= 0) & (grid < n)
    np.maximum.at(y, grid[valid], score[valid])
    return y


def network():
    from torch import nn

    def conv(a, b, k, d):
        return [
            nn.Conv1d(a, b, k, padding=d * (k // 2), dilation=d, bias=False),
            nn.BatchNorm1d(b),
            nn.SiLU(),
        ]

    return nn.Sequential(
        *conv(2, 16, 9, 1),
        *conv(16, 16, 7, 1),
        *conv(16, 16, 5, 2),
        *conv(16, 24, 5, 4),
        *conv(24, 24, 5, 8),
        *conv(24, 16, 5, 2),
        nn.Conv1d(16, 1, 1),
    )


def predict(model, sig):
    import torch

    model.eval()
    with torch.no_grad():
        y = model(torch.from_numpy(sig).unsqueeze(0))
        return y[0, 0].sigmoid().numpy()


def peaks(prob, threshold):
    return STRIDE * find_peaks(prob, height=threshold, distance=23)[0]


def deploy(path=SETTINGS):
    import torch

    torch.set_num_threads(1)
    model = network()
    with np.load(path) as z:
        threshold = z["threshold"].item()
        model.load_state_dict({k: torch.from_numpy(z[k]) for k in model.state_dict()})
    return lambda x: peaks(predict(model, clean(x)), threshold)


def train(epochs=18):
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(1)
    torch.manual_seed(29470)
    rng = np.random.default_rng(4547)
    t0 = time.perf_counter()
    samples = [load(i) for i in DEV]
    x = np.stack([clean(sig) for sig, _ in samples])
    y = np.stack([labels(x.shape[-1], truth) for _, truth in samples])
    net = network()
    print(
        "observations", x.shape, "parameters", sum(p.numel() for p in net.parameters()), flush=True
    )
    opt = torch.optim.AdamW(net.parameters(), lr=0.0028, weight_decay=0.008)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=0.00023)
    data = torch.from_numpy(x)
    marks = torch.from_numpy(y)
    batch, span = 32, 768
    levels = np.array([0.20, 0.26, 0.32, 0.38, 0.44, 0.50, 0.56, 0.62, 0.68, 0.74])
    best = -1
    history = []
    for e in range(1, epochs + 1):
        net.train()
        loss = 0.0
        steps = 144
        for _ in range(steps):
            patients = rng.integers(0, len(x), size=batch)
            offsets = rng.integers(0, x.shape[-1] - span, size=batch)
            inputs = torch.stack(
                [data[i, :, j : j + span] for i, j in zip(patients, offsets, strict=True)]
            )
            targets = torch.stack(
                [marks[i, j : j + span] for i, j in zip(patients, offsets, strict=True)]
            )
            gain = torch.rand(batch, 2, 1) * 0.8 + 0.6
            gain[torch.rand(batch, 2, 1) < 0.12] *= -1
            gain[torch.rand(batch, 2, 1) < 0.035] = 0
            inputs.mul_(gain)
            swap = torch.rand(batch) < 0.25
            inputs[swap] = inputs[swap].flip(1)
            inputs += torch.randn_like(inputs) * torch.rand(batch, 2, 1).square_() * 0.125
            logits = net(inputs)[:, 0]
            value = F.binary_cross_entropy_with_logits(logits[:, 44:-44], targets[:, 44:-44])
            opt.zero_grad(set_to_none=True)
            value.backward()
            opt.step()
            loss += float(value.detach())
        schedule.step()
        if e not in (2, 5, 9, 13, epochs):
            continue
        scores = np.zeros((len(levels), 2, 3), int)
        for sig, (_, truth) in zip(x, samples, strict=True):
            prob = predict(net, sig)
            for j, lvl in enumerate(levels):
                predicted = peaks(prob, lvl)
                for k, tol in enumerate((54, 18)):
                    scores[j, k] += match(truth, predicted, tol)
        f = np.array([[metrics(row)["f1"] for row in block] for block in scores])
        utility = f @ np.array([0.8, 0.2])
        i = utility.argmax()
        item = dict(
            epoch=e,
            loss=round(loss / steps, 6),
            threshold=float(levels[i]),
            f1=f[i].tolist(),
            seconds=round(time.perf_counter() - t0, 2),
        )
        history.append(item)
        print(json.dumps(item), flush=True)
        if utility[i] > best:
            np.savez(
                SETTINGS,
                **{k: v.numpy() for k, v in net.state_dict().items()},
                threshold=levels[i],
                epoch=e,
            )
            best = utility[i]
    (ASSETS / "qrs-training.json").write_text(json.dumps(history, indent=2) + "\n")


if __name__ == "__main__":
    train()
