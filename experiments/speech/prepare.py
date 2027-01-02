"""Generate reproducible mixtures and run each clip through a fresh teacher."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt

RATE = 48000
HOP = 480
HASH = "70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da"
ARCHIVES = {
    "dev": "76f87d090650617fca0cac8f88b9416e0ebf80350acb97b343a85fa903728ab3",
    "test": "39fde525e59672dc6d1551919b1478f724438a95aa55f874b576be21967e6c23",
}


def check(file, sha):
    with file.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError(file)


def voice(folder):
    for path in sorted(folder.glob("*/*.flac")):
        info = sf.info(path)
        if 4 <= info.duration <= 6 and info.samplerate == 16000 and info.channels == 1:
            raw, rate = sf.read(path)
            return path.stem, resample_poly(raw, RATE // rate, 1)
    raise ValueError("missing utterance for " + folder.name)


def rms(x):
    return np.sqrt(np.mean(x * x))


def noise(rng, n, kind):
    def band(top):
        x = rng.standard_normal(n)
        v = sosfilt(butter(3, top, fs=RATE, output="sos"), x)
        return v / rms(v)

    if kind == "hiss":
        return band(7100)
    env = np.interp(np.arange(n), np.linspace(0, n - 1, 11), rng.uniform(0.4, 1.1, 11))
    if kind == "fan":
        return (band(rng.uniform(260, 720)) + 0.45 * band(4400)) * env
    if kind != "gust":
        raise ValueError(kind)
    x = band(rng.uniform(100, 350)) * env**3 + 0.16 * band(5800)
    for start in rng.integers(0, n - 4800, size=8):
        burst = rng.normal(0, 1, 4800) * np.exp(
            -np.arange(4800) / rng.uniform(600, 1600)
        )
        x[start : start + 4800] += burst * rng.uniform(1, 4)
    return x


def clips(root, split):
    folder = root / "LibriSpeech" / (split + "-clean")
    speakers = sorted(p for p in folder.iterdir() if p.is_dir())
    if len(speakers) != 40:
        raise ValueError("incomplete set")
    for i, folder in enumerate(speakers):
        ident, clean = voice(folder)
        for j, kind in enumerate(
            ("fan", "hiss") if split == "dev" else ("fan", "gust", "clean")
        ):
            snr = 0 if (i + j) % 2 == 0 else -5
            if kind == "clean":
                mix = clean.copy()
                snr = None
            else:
                rng = np.random.default_rng(
                    41000 * (1 + int(split == "test")) + 10 * i + j
                )
                v = noise(rng, len(clean), kind)
                mix = clean + v * (rms(clean) / rms(v)) * 10 ** (-snr / 20)
            gain = 0.83 / max(np.max(abs(mix)), np.max(abs(clean)))
            yield (
                {
                    "file": ident + "-" + kind,
                    "voice": ident,
                    "speaker": folder.name,
                    "kind": kind,
                    "snr": snr,
                    "length": len(clean),
                },
                clean * gain,
                mix * gain,
            )


def run(root):
    teacher = root / "deep-filter"
    check(teacher, HASH)
    for split, sha in ARCHIVES.items():
        check(root / (split + "-clean.tar.gz"), sha)
    groups = []
    for split in ARCHIVES:
        base = root / split
        for part in ("mix", "teacher", "ref"):
            (base / part).mkdir(parents=True, exist_ok=True)
        info = []
        for i, (meta, clean, mix) in enumerate(clips(root, split)):
            file = meta["file"] + ".wav"
            ref = base / "ref" / file
            src = base / "mix" / file
            dest = base / "teacher" / file
            stamp = dest.with_suffix(".time")
            # Tail padding compensates for the exact length discarded by -D.
            length = len(mix)
            pad = 3 * HOP + (-length) % HOP
            sf.write(ref, clean, RATE, subtype="FLOAT")
            sf.write(src, np.pad(mix, (0, pad)), RATE, subtype="PCM_16")
            if not dest.exists() or not stamp.exists():
                start = time.perf_counter()
                proc = subprocess.run(
                    [teacher, "-v", "-D", "-o", dest.parent, src],
                    check=True,
                    capture_output=True,
                    text=True,
                    env={**os.environ, "RAYON_NUM_THREADS": "1"},
                )
                elapsed = time.perf_counter() - start
                if "deepfilternet3 lookahead 2" not in (proc.stderr + proc.stdout):
                    raise ValueError("wrong teacher")
                stamp.write_text(str(elapsed))
            meta["elapsed"] = float(stamp.read_text())
            if sf.info(dest).frames != length + pad - 3 * HOP:
                raise ValueError("bad alignment")
            info.append(meta)
            if i % 10 == 0:
                print(split, i, file, flush=True)
        groups.append({m["speaker"] for m in info})
        (base / "clips.json").write_text(json.dumps(info, indent=2) + "\n")
    assert not groups[0] & groups[1]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(**vars(p.parse_args()))
