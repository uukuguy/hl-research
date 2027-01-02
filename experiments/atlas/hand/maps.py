"""Fit four quantized actuator maps from expert actions, accounting for clipping."""

from pathlib import Path

import numpy as np
from imitate import examples
from physics import ASSETS
from servo import encode, reference_map


def fit(x, y, iterations=(0, 1, 7, 31)):
    # The action stored at a saturated motor is a bound, not a target magnitude.
    # Alternate a closed-form least-squares solve and an update only at these bounds.
    y = y.astype(np.float64)
    params = reference_map(x, y)
    features = x[:, np.r_[0:36, 42:45]]
    phi = np.column_stack((np.ones(len(x)), (features - params["mean"]) / params["scale"]))
    left = np.linalg.solve(phi.T @ phi + 25 * np.eye(phi.shape[1]), phi.T)
    for i in range(max(iterations) + 1):
        pred = phi @ params["coef"]
        if i in iterations:
            name = f"sat{i}" if i else "basis"
            loss = float(np.mean((np.clip(pred, -1, 1) - y) ** 2))
            yield name, encode(params), loss
        mask = (np.sign(pred) == np.sign(y)) & (abs(pred) > 1.0) & (abs(y) > 0.9999)
        params["coef"] = left @ np.where(mask, pred, y)


def build(folder=ASSETS):
    import hashlib

    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    for name, blob, loss in fit(*examples()):
        path = folder / (name + ".bin")
        path.write_bytes(blob)
        print(name, len(blob), hashlib.sha256(blob).hexdigest(), loss, flush=True)


if __name__ == "__main__":
    import sys

    build(*sys.argv[1:])
