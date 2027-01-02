"""Package the first test speaker in fixed order. No sorting by outcome."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import portable
from enhance import BINS, run
from evaluate import measure
from learn import read


def samples(a):
    return np.clip(np.rint(a * 32768), -32768, 32767).astype("<i2").tobytes()


def package(root, out):
    f = root / "test"
    clips = json.loads((f / "clips.json").read_bytes())[:3]
    assert [clip["kind"] for clip in clips] == ["fan", "gust", "clean"]
    assert len({c["voice"] for c in clips}) == 1
    records = json.loads((root / "results.json").read_bytes())["by_clip"][:3]
    blob = []
    examples = []
    for clip, record in zip(clips, records, strict=True):
        assert clip["voice"] == record["voice"] and clip["kind"] == record["noise"]
        mix, ref, teacher = read(f, clip)
        estimate = run(mix)
        current = portable.run(mix)
        quality = measure(ref, current)
        for a in [mix, teacher, ref]:
            blob.append(samples(a))
        examples.append(
            {
                "length": len(mix),
                "source": record["voice"],
                "noise": clip["kind"],
                "snr": record["snr"],
                "original": hashlib.sha256(samples(estimate)).hexdigest(),
                "revised": hashlib.sha256(samples(current)).hexdigest(),
                "scores": {
                    "input": record["si_stoi"]["input"],
                    "network": record["si_stoi"]["network"],
                    "original": record["si_stoi"]["teacher"],
                    "revised": [round(quality["si"], 4), round(quality["stoi"], 6)],
                },
            }
        )
    out.mkdir(exist_ok=True, parents=True)
    (out / "listening.json").write_text(
        json.dumps(
            {"rate": 48000, "edges": BINS.tolist(), "examples": examples}, indent=2
        )
        + "\n"
    )
    (out / "listening.pcm.gz").write_bytes(gzip.compress(b"".join(blob), mtime=0))


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]))
