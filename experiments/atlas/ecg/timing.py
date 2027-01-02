"""Development comparison of local fiducial estimators. The annotations are never inputs."""

import numpy as np
from scipy.signal import butter, sosfiltfilt


def fiducials(x, p):
    baseline = sosfiltfilt(butter(2, (2, 38), fs=360, btype="bandpass", output="sos"), x)
    samples = np.arange(-20, 21)
    span = baseline[:, (p[:, None] + samples).clip(0, x.shape[1] - 1)]
    scale = np.percentile(np.abs(baseline), 98, axis=1)[:, None, None].clip(0.002)
    normalized = span / scale
    primary = np.abs(normalized[0])
    alt = np.abs(normalized[1])
    methods = [p]
    for a in [primary, alt, primary + 0.4 * alt, primary + alt, np.max(abs(normalized), axis=0)]:
        for penalty in (0.0, 0.35, 1.0):
            move = samples[np.argmax(a * (1 - penalty * (samples / 21) ** 2), axis=1)]
            methods.append((p + move).clip(0, x.shape[1] - 1))
    return methods


def compare():
    from guard import decide
    from records import ASSETS, DEV, load, match, metrics

    blob = (ASSETS / "guard.bin").read_bytes()
    refs = []
    for i in DEV:
        signal, y = load(i)
        d = np.load(ASSETS / "ecg_dev" / (i + ".npz"))
        p = d["p"][decide(blob, d["features"])]
        trials = fiducials(signal, p)
        rows = [[match(y, q, tol) for tol in (54, 18, 9)] for q in trials]
        refs.append(rows)
    for k, counts in enumerate(np.sum(refs, 0)):
        print(k, np.round([metrics(v)["f1"] for v in counts], 7), flush=True)


if __name__ == "__main__":
    compare()
