"""Compress all 4,021 frozen test starts, never inputs from later times.

Reference positions and network results are bundled for display. The
forecast function receives only the first five positions and day number.
"""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def package(folder):
    with np.load(folder / "test.npz") as data:
        times = data["when"].astype("datetime64[h]").astype(int)
        observed = data["future"]
        rows = []
        history = data["history"]
        with np.load(folder / "paths-test-second.npz") as result:
            teacher = result["network"]
        assert len(times) == 4021 and np.isfinite(teacher).all()
        for i, hour in enumerate(times):
            rows.append(
                {
                    "at": int(hour),
                    "id": str(data["sid"][i]),
                    "name": str(data["name"][i]),
                    "past": history[i].tolist(),
                    "answer": [
                        p.tolist() if np.isfinite(p).all() else None
                        for p in observed[i]
                    ],
                    "teacher": teacher[i].round(6).tolist(),
                }
            )
    raw = json.dumps(rows, allow_nan=False, separators=(",", ":")).encode()
    content = gzip.compress(raw, compresslevel=9, mtime=0)
    (folder / "starts.json.gz").write_bytes(content)
    print(len(rows), len(content), hashlib.sha256(content).hexdigest())


if __name__ == "__main__":
    package(Path(sys.argv[1]))
