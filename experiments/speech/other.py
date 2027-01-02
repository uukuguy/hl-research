"""A third set of speakers, with fresh noise and the same signal path."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from prepare import HASH, HOP, RATE, check, noise, rms, voice

OTHER_DIGEST = "d09c181bba5cf717b3dee7d4d592af11a3ee3a09e08ae025c5506f6ebe961c29"


def prepare(root):
    teacher = root / "deep-filter"
    check(teacher, HASH)
    check(root / "test-other.tar.gz", OTHER_DIGEST)
    speakers = sorted(
        f for f in (root / "LibriSpeech/test-other").iterdir() if f.is_dir()
    )
    assert len(speakers) == 33
    excluded = {
        r["speaker"]
        for split in ("dev", "test")
        for r in json.loads((root / split / "clips.json").read_bytes())
    }
    assert not excluded.intersection(f.name for f in speakers)
    base = root / "other"
    for kind in ("ref", "mix", "teacher"):
        (base / kind).mkdir(parents=True, exist_ok=True)
    clips = []
    for i, folder in enumerate(speakers):
        ident, clean = voice(folder)
        n = len(clean)
        for j, kind in enumerate(("fan", "gust", "clean")):
            name = ident + "-" + kind
            snr = None
            mix = clean.copy()
            if kind != "clean":
                snr = 0 if (i + j) % 2 == 0 else -5
                v = noise(np.random.default_rng(123000 + 10 * i + j), n, kind)
                mix += v * (rms(clean) / rms(v)) * 10 ** (-snr / 20)
            gain = 0.83 / max(np.max(abs(mix)), np.max(abs(clean)))
            path = base / "mix" / (name + ".wav")
            out = base / "teacher" / path.name
            pad = 3 * HOP + (-n) % HOP
            sf.write(base / "ref" / path.name, clean * gain, RATE, subtype="FLOAT")
            sf.write(path, np.pad(mix * gain, (0, pad)), RATE, subtype="PCM_16")
            start = time.perf_counter()
            proc = subprocess.run(
                [teacher, "-v", "-D", "-o", out.parent, path],
                capture_output=True,
                text=True,
                check=True,
                env={**os.environ, "RAYON_NUM_THREADS": "1"},
            )
            elapsed = time.perf_counter() - start
            assert "deepfilternet3 lookahead 2" in proc.stderr + proc.stdout
            assert sf.info(out).frames == n + pad - 3 * HOP
            clips.append(
                {
                    "file": name,
                    "length": n,
                    "voice": ident,
                    "speaker": folder.name,
                    "kind": kind,
                    "snr": snr,
                    "elapsed": elapsed,
                }
            )
        print(i + 1, ident, flush=True)
    (base / "clips.json").write_text(json.dumps(clips, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    prepare(**vars(p.parse_args()))
