"""M4 point-forecast data, pinned Git blobs. Training is possible without any test file."""

import csv
import hashlib
import json
import os
import subprocess
import urllib.parse
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ASSETS = Path(os.getenv("ATLAS_STORAGE") or HERE.parents[2] / "data/atlas")
FOLDER = ASSETS / "sets/m4files"
MANIFEST = json.loads((HERE / "files.json").read_text())
# Label, season length per M4-info, horizon, number of series.
GROUPS = {
    "Y": ("Yearly", 1, 6, 23000),
    "Q": ("Quarterly", 4, 8, 24000),
    "M": ("Monthly", 12, 18, 48000),
    "W": ("Weekly", 1, 13, 359),
    "D": ("Daily", 1, 14, 4227),
    "H": ("Hourly", 24, 48, 414),
}
SUBMISSIONS = ("Naive2", "MLP", "RNN", "Theta", "Com", "118", "245", "248")


def file(p):
    return ASSETS / "sets/m4comp" if p == "Dataset/M4-info.csv" else FOLDER / Path(p).name


def validate(path, expected):
    n = path.stat().st_size
    s = hashlib.sha1(f"blob {n}\0".encode(), usedforsecurity=False)
    with path.open("rb") as f:
        while chunk := f.read(1024 * 256):
            s.update(chunk)
    if s.hexdigest() != expected:
        raise ValueError(f"unexpected Git blob {path.name}")


def get(p):
    out = file(p)
    expected = MANIFEST["files"][p]
    if not out.is_file():
        out.parent.mkdir(exist_ok=True, parents=True)
        tmp = out.with_suffix(".part")
        for ref in (MANIFEST["sha"], "master"):
            url = (
                "https://raw.githubusercontent.com/Mcompetitions/M4-methods/"
                + ref
                + "/"
                + urllib.parse.quote(p)
            )
            r = subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--max-time",
                    "240",
                    url,
                    "-o",
                    str(tmp),
                ],
                check=False,
            )
            if r.returncode:
                continue
            validate(tmp, expected)
            tmp.replace(out)
            break
    validate(out, expected)
    return out


def metadata():
    path = get("Dataset/M4-info.csv")
    with path.open() as f:
        specs = {
            r["M4id"]: (r["SP"], int(r["Frequency"]), int(r["Horizon"])) for r in csv.DictReader(f)
        }
    assert len(specs) == 100000
    for letter, (name, f, h, n) in GROUPS.items():
        assert all(specs[letter + str(i + 1)] == (name, f, h) for i in range(n))


def arrays(letter, test=False):
    name, _, h, n = GROUPS[letter]
    folder = "Test" if test else "Train"
    path = get(f"Dataset/{folder}/{name}-{folder.lower()}.csv")
    with path.open() as stream:
        next(stream)
        data = [None] * n
        for line in stream:
            code, tokens = line.replace('"', "").rstrip(", \r\n").split(",", 1)
            i = int(code[1:]) - 1
            assert code[0] == letter and 0 <= i < n and data[i] is None
            row = np.fromstring(tokens, sep=",")
            assert len(row) == tokens.count(",") + 1 and np.isfinite(row).all()
            if test:
                assert len(row) == h
            data[i] = row
    assert all(row is not None for row in data)
    if test:
        return np.array(data)
    offsets = np.cumsum([0] + [len(x) for x in data])
    return np.concatenate(data), offsets


def submission(label):
    import libarchive

    path = get("Point Forecasts/submission-" + label + ".rar")
    out = {letter: np.full((n, h), np.nan) for letter, (_, _, h, n) in GROUPS.items()}
    with libarchive.file_reader(str(path)) as a:
        ent = next(iter(a))
        lines = b"".join(ent.get_blocks()).decode("utf-8-sig").splitlines()
    assert len(lines) == 100001
    for line in lines[1:]:
        code, v = line.replace('"', "").split(",", 1)
        block = out[code[0]]
        i = int(code[1:]) - 1
        assert 0 <= i < len(block) and np.isnan(block[i, 0])
        values = np.fromstring(",".join(v.split(",")[: block.shape[1]]), sep=",")
        assert len(values) == block.shape[1] and np.isfinite(values).all()
        block[i] = values
    assert all(np.isfinite(a).all() for a in out.values())
    return out


if __name__ == "__main__":
    metadata()
    for key in GROUPS:
        v, idx = arrays(key)
        print(
            key,
            len(idx) - 1,
            len(v),
            np.diff(idx).min(),
            np.diff(idx).max(),
            np.min(v),
            np.max(v),
            flush=True,
        )
