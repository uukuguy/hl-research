"""Train a small path-only trajectory network. Never use the test archive."""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn

from tracks import DAYS

SEED = 197903
SCALE = DAYS[None, :, None] * 175.0


def inputs(folder, part):
    if part not in ("train", "dev"):
        raise ValueError("development only")
    with np.load(folder / (part + ".npz")) as a:
        residual = a["y"] - a["v"][:, 0:1, :] * DAYS[None, :, None]
        x = torch.tensor(a["x"], dtype=torch.float32)
        mask = torch.isfinite(torch.tensor(residual[:, :, 0]))
        y = torch.tensor(np.nan_to_num(residual / SCALE), dtype=torch.float32)
    return x, y, mask


def fit(folder):
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, m = inputs(folder, "train")
    xv, yv, mv = inputs(folder, "dev")
    model = nn.Sequential(
        nn.Linear(11, 64), nn.SiLU(), nn.Linear(64, 64), nn.SiLU(), nn.Linear(64, 40)
    )
    opt = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.025)
    best = float("inf")
    trace = []
    for epoch in range(72):
        model.train()
        for idx in torch.randperm(len(x)).split(512):
            out = model(x[idx]).view(-1, 20, 2)
            delta = (out - y[idx]).square().sum(-1)
            loss = (delta + 0.03).sqrt()[m[idx]].mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            distance = (model(xv).view(-1, 20, 2) - yv).square().sum(-1).sqrt()
            metric = float(distance[mv].mean())
            trace.append(metric)
            if metric < best:
                best = metric
                np.savez(
                    folder / "network.npz",
                    **{k: v.numpy() for k, v in model.state_dict().items()},
                )
        if epoch - trace.index(min(trace)) >= 10:
            break
    meta = {
        "seed": SEED,
        "parameters": sum(p.numel() for p in model.parameters()),
        "dev_loss": trace,
        "best_epoch": trace.index(best) + 1,
        "torch": torch.__version__,
    }
    (folder / "training.json").write_text(json.dumps(meta, indent=2) + "\n")
    model.load_state_dict(
        {k: torch.from_numpy(v) for k, v in np.load(folder / "network.npz").items()}
    )
    pred = network(folder, xv.numpy(), np.zeros((len(xv), 2))) / SCALE
    reference = model(xv).detach().view(-1, 20, 2).numpy()
    assert np.max(abs(pred - reference)) < 1.0e-4
    print(meta["best_epoch"], len(trace), best)


def network(folder, x, u):
    with np.load(folder / "network.npz") as state:
        v = x.astype(np.float64)
        for k in ("0", "2", "4"):
            v = v @ state[k + ".weight"].T + state[k + ".bias"]
            if k != "4":
                v = v / (1 + np.exp(-v))
    return v.reshape(-1, 20, 2) * SCALE + DAYS[None, :, None] * u[:, None, :]


if __name__ == "__main__":
    fit(Path(sys.argv[1]))
