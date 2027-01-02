"""A neural behavior-cloning control, trained from public D4RL data, no pickles."""

import hashlib
import time

import numpy as np
from arena import test_controller
from physics import ASSETS, environment


def examples():
    import h5py

    path = ASSETS / "sets/expert.hdf5"
    with path.open("rb") as f:
        assert (
            hashlib.file_digest(f, "sha256").hexdigest()
            == "5f529c204ca187cf7f1bd1335a366247f006fb6d09114f8ac1a58d997970667d"
        )
    with h5py.File(path, "r") as f:
        x = np.empty((499206, 45), np.float32)
        y = np.empty((len(x), 24), np.float32)
        offset = 0
        for k in range(4958):
            ep = f[f"episode_{k}"]
            n = len(ep["actions"])
            x[offset : offset + n] = ep["observations"][:-1]
            y[offset : offset + n] = ep["actions"][:]
            offset += n
    assert offset == len(x) and np.isfinite(x).all() and np.max(np.abs(y)) <= 1
    return x, y


def policy(parameters):
    p = {k: parameters[k] for k in parameters}

    def run(o, t):
        x = np.clip((o.astype("f") - p["mu"]) / p["sd"], -8, 8)
        for i in range(3):
            x = p[f"W{i}"] @ x + p[f"b{i}"]
            if i < 2:
                x = np.tanh(x)
        return x

    return run


def fit(device="cpu", epochs=48):
    import torch
    from torch import nn

    torch.manual_seed(9506)
    torch.set_num_threads(1)
    tic = time.perf_counter()
    x, y = examples()
    mu = x.mean(0, dtype=np.float64).astype("f")
    sd = x.std(0, dtype=np.float64).clip(0.001).astype("f")
    x = torch.as_tensor(np.clip((x - mu) / sd, -8, 8), device=device)
    y = torch.as_tensor(y, device=device)
    model = nn.Sequential(
        nn.Linear(45, 256), nn.Tanh(), nn.Linear(256, 256), nn.Tanh(), nn.Linear(256, 24)
    ).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.0001)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=0.0001)
    best = (-1, -1)
    env = environment()
    for e in range(1, epochs + 1):
        total = 0
        for idx in torch.randperm(len(x), device=device).split(1024):
            out = model(x[idx])
            loss = (out - y[idx]).square().mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            total += loss.detach() * len(idx)
        schedule.step()
        if e in [2, 6, 12, 20, 32, 40, epochs]:
            pars = {"mu": mu, "sd": sd}
            for i, layer in enumerate(model[::2]):
                pars[f"W{i}"] = layer.weight.detach().cpu().numpy()
                pars[f"b{i}"] = layer.bias.detach().cpu().numpy()
            s = test_controller(policy(pars), range(1000, 1048), env=env)
            print(e, int(time.perf_counter() - tic), round(float(total / len(x)), 6), s, flush=True)
            key = (s["passed"], s["score"])
            if key > best:
                best = key
                np.savez(ASSETS / "bc.npz", **pars, epoch=e)
    env.close()


if __name__ == "__main__":
    fit()
