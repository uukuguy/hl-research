"""MIT-BIH heartbeat localization, with DS1/DS2 adjusted to keep 201 & 202 together."""

import hashlib
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ASSETS = Path(os.getenv("ATLAS_STORAGE") or HERE.parents[2] / "data/atlas")
DEV = ["101", "106", "108", "109", "112", "114", "115", "116", "118", "119", "122", "124", "203", "205", "207", "208", "209", "215", "220", "223", "230"]
TEST = ["100", "103", "105", "111", "113", "117", "121", "123", "200", "201", "202", "210", "212", "213", "214", "219", "221", "222", "228", "231", "232", "233", "234"]
PACED = ["102", "104", "107", "217"]
NOISY = [id + "e" + s for id in ["118", "119"] for s in ["24", "18", "12", "06", "00", "_6"]]
BEATS = set("NLRBAaJSVrFejnE/fQ")
DBS = [
    (
        "mitzip",
        "mit-bih-arrhythmia-database-1.0.0",
        "47b26926927c11bd9174154d367c811afc1b186f650f8a205931ca8c520f0a87",
        DEV + TEST + PACED,
    ),
    (
        "nstdb.checked.zip",
        "mit-bih-noise-stress-test-database-1.0.0",
        "14a38a740c0a5f80eeec7e4352d7e0569cb3ca9692f7d0360b19342e1fa25332",
        NOISY,
    ),
]


def prepare():
    files = ASSETS / "sets"
    folder = ASSETS / "wfdb"
    folder.mkdir(parents=True, exist_ok=True)
    for filename, root, digest, ids in DBS:
        path = files / filename
        with path.open("rb") as fp:
            assert hashlib.file_digest(fp, "sha256").hexdigest() == digest
        with ZipFile(path) as z:
            manifest = z.read(root + "/SHA256SUMS.txt").decode().splitlines()
            hashes = {x.split()[1]: x.split()[0] for x in manifest if x.strip()}
            for rec in ids:
                for ext in [".hea", ".dat", ".atr"]:
                    name = rec + ext
                    block = z.read(root + "/" + name)
                    assert hashlib.sha256(block).hexdigest() == hashes[name]
                    (folder / name).write_bytes(block)
            print(root, len(ids), "records, each file checked")


def load(id):
    import wfdb

    assert id in DEV + TEST + PACED + NOISY
    name = str(ASSETS / "wfdb" / id)
    rec = wfdb.rdrecord(name)
    assert rec.fs == 360 and rec.n_sig == 2 and rec.sig_len == 650000
    marks = wfdb.rdann(name, "atr")
    y = np.array([t for t, c in zip(marks.sample, marks.symbol, strict=True) if c in BEATS])
    x = rec.p_signal.T.copy()
    assert np.isfinite(x).all() and np.all(np.diff(y) > 0)
    return x, y


def match(truth, peaks, tol=54, return_pairs=False):
    assert tol >= 0 and np.all(np.diff(truth) > 0) and np.all(np.diff(peaks) > 0)
    i = j = 0
    pairs = []
    while i < len(truth) and j < len(peaks):
        delta = peaks[j] - truth[i]
        if delta > tol:
            i += 1
        elif delta < -tol:
            j += 1
        else:
            pairs.append((i, j))
            i += 1
            j += 1
    if return_pairs:
        return pairs
    return np.array((len(pairs), len(peaks) - len(pairs), len(truth) - len(pairs)))


def metrics(counts):
    tp, fp, fn = map(int, counts)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "recall": tp / max(1, tp + fn),
        "precision": tp / max(1, tp + fp),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


if __name__ == "__main__":
    prepare()
