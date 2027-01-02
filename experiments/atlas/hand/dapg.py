"""Read constants only, without unpickling. Deterministic mean of the public DAPG pen-v0 policy."""

import hashlib
import pickletools

import numpy as np
from physics import ASSETS

URL = "https://raw.githubusercontent.com/aravindr93/hand_dapg/9a1de23df6574e1b94e1da742e3326eb1f61c013/dapg/policies/pen-v0.pickle"
SHA = "061dba4907a76b83139ae5a8d0809faa9774dd028d12ce869036b620bd728740"
SHAPES = [(64, 45), (64,), (64, 64), (64,), (24, 64), (24,), (45,), (45,), (24,), (24,)]


def constants(path=ASSETS / "sets/pen-v0.pickle"):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("unknown source checkpoint")
    # Only inspect embedded storage literals of the exact archived layout.
    # Skip the sampling variance and old network in this training snapshot.
    storage = [x for op, x, _ in pickletools.genops(raw) if op.name == "BINBYTES"]
    out = []
    for datum, shape in zip(storage[:10], SHAPES, strict=True):
        n = int(np.prod(shape))
        assert int.from_bytes(datum[-4 * n - 8 : -4 * n], "little") == n
        array = np.frombuffer(datum[-4 * n :], "<f4").copy().reshape(shape)
        assert np.isfinite(array).all()
        out.append(array)
    assert all(np.array_equal(v, np.full_like(v, i % 2)) for i, v in enumerate(out[6:]))
    return out


def policy(path=ASSETS / "sets/pen-v0.pickle"):
    a, b, c, d, e, f, mu, sd, shift, scale = constants(path)

    def act(obs, t):
        x = (obs.astype("f") - mu) / (sd + 1e-8)
        x = np.tanh(a @ x + b)
        x = np.tanh(c @ x + d)
        return (e @ x + f) * scale + shift

    return act


if __name__ == "__main__":
    import torch
    import torch.nn.functional as F
    from arena import test_controller

    a, b, c, d, e, f, *_ = map(torch.from_numpy, constants())
    ctl = policy()
    rng = np.random.default_rng(272)
    x = rng.normal(size=(128, 45)).astype("f")
    y = F.linear(
        torch.tanh(F.linear(torch.tanh(F.linear(torch.tensor(x), a, b)), c, d)), e, f
    ).numpy()
    diff = np.abs(y - np.array([ctl(o, 0) for o in x])).max()
    assert diff < 1.0e-5
    print("PyTorch max discrepancy", diff, "bytes", sum(v.nbytes for v in constants()))
    for mode in ["original", "bias", "switch", "push"]:
        print(mode, test_controller(ctl, range(5400, 5448), mode), flush=True)
