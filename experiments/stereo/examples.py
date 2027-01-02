"""Build the three prelisted ETH3D lab pairs with fixed-point display arrays."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from evaluate import PUBLIC_CASES
from native import HERE, camera, labels, pair


def compress(a):
    v = np.isfinite(a) & (a >= 0)
    if not np.all(a[v] * 256 < 65534):
        raise ValueError("Q8 range")
    out = np.full(a.shape, 65535, dtype="<u2")
    out[v] = np.round(256 * a[v]).astype(np.uint16)
    return out


def pack(root, work):
    rows = {
        r["scene"]: r
        for r in json.loads((HERE / "summary.json").read_bytes())["scenes"]
    }
    examples = []
    all_bytes = []
    for name in PUBLIC_CASES:
        photos = root / "eth3d" / name
        images = pair(photos)
        c = camera(photos)
        m = next(
            s
            for s in (photos / "calib.txt").read_text().splitlines()
            if s.startswith("cam0=")
        )
        rows_cam = m.split("[")[1].split("]")[0].split(";")
        c["cx"], c["cy"] = (float(line.split()[-1]) for line in rows_cam[:2])
        estimated = np.load(work / "scored" / (name + ".npz"))
        truth = compress(labels(photos))
        raft = compress(np.load(root / "neural/test" / (name + ".npy")))
        h, w = truth.shape
        assert min(w, h) > 16 and w <= 2048 and h <= 2048 and w * h <= 1300000
        assert images.shape == (2, h, w) and raft.shape == truth.shape
        row = rows[name]
        result = estimated["result"].astype("<u2")
        keep = estimated["keep"].astype(np.uint8)
        assert keep.shape == result.shape == truth.shape
        block = b"".join(a.tobytes() for a in [images, truth, raft, result, keep])
        assert len(block) == 9 * w * h
        all_bytes.append(block)
        stats = row["methods"]["teacher"]
        known = row["counts"]["all"]
        info = {
            "name": name,
            "width": w,
            "height": h,
            **c,
            "evaluated": known,
            "shown": stats["reported"],
            "bad": stats["bad"],
            "badShown": stats["reported_bad"],
            "badTeacher": row["methods"]["raft"]["bad"],
            "workspace": row["workspace"],
            "sha256": hashlib.sha256(block).hexdigest(),
        }
        print(info)
        examples.append(info)
    (work / "cases.json").write_text(json.dumps(examples, indent=2) + "\n")
    (work / "cases.bin.gz").write_bytes(
        gzip.compress(b"".join(all_bytes), compresslevel=9, mtime=0)
    )


if __name__ == "__main__":
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
