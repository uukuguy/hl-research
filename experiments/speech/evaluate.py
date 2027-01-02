"""Compare aligned audio. No fitting, test-set thresholds or model calls."""

import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
from pystoi import stoi
from scipy.signal import resample_poly

from enhance import HOP, curve, observe, render, run, stft
from learn import HERE, apply, read


def measure(ref, audio):
    r = ref - ref.mean()
    a = audio - audio.mean()
    scale = (a @ r) / max(r @ r, 1.0e-15)
    signal = scale * r
    noise = a - signal
    score = 10 * np.log10(max(signal @ signal, 1.0e-16) / max(noise @ noise, 1.0e-16))
    s = stoi(resample_poly(r, 1, 3), resample_poly(a, 1, 3), 16000, extended=False)
    n = len(r) // HOP
    r = r[: n * HOP].reshape(n, HOP)
    a = a[: n * HOP].reshape(n, HOP)
    p = np.sum(r * r, axis=1)
    low = (p >= p.max() * 10 ** (-2.5)) & (p < p.max() * 0.0631)
    # Frame projection, not a phoneme or word-level transcription metric.
    gain = np.sum(r * a, axis=1) / np.maximum(p, 1.0e-15)
    muted = (gain < 10 ** (-12 / 20)) & low
    return {
        "si": float(score),
        "stoi": float(s),
        "low": int(low.sum()),
        "loss": int(muted.sum()),
    }


def summarize(rows):
    methods = tuple(rows[0]["stats"])
    summaries = {}
    for kind in ("noisy", "fan", "gust", "clean"):
        group = [
            r
            for r in rows
            if (r["kind"] != "clean" if kind == "noisy" else r["kind"] == kind)
        ]
        if not group:
            continue
        n = len(group)
        speakers = sorted({r["speaker"] for r in group})
        assert n in (40, 80)
        assert len(speakers) == 40 and n % len(speakers) == 0
        table = {}
        for method in methods:
            v = [r["stats"][method] for r in group]
            avg = lambda f, v=v: float(np.mean([m[f] for m in v]))
            ds = np.array(
                [r["stats"][method]["si"] - r["stats"]["input"]["si"] for r in group]
            )
            dt = np.array(
                [
                    r["stats"][method]["stoi"] - r["stats"]["input"]["stoi"]
                    for r in group
                ]
            )
            table[method] = {
                "si": round(avg("si"), 4),
                "delta_si": round(float(ds.mean()), 4),
                "stoi": round(avg("stoi"), 6),
                "delta_stoi": round(float(dt.mean()), 6),
                "low_projected_loss": round(
                    sum(m["loss"] for m in v) / sum(m["low"] for m in v), 6
                ),
                "si_wins": int((ds > 0).sum()),
                "stoi_wins": int((dt > 0).sum()),
            }
        summaries[kind] = {"speakers": len(speakers), "clips": n, "methods": table}
    return summaries


def test(root):
    trees = json.loads((HERE / "trees.json").read_bytes())
    rows = []
    clips = json.loads((root / "test/clips.json").read_bytes())
    assert len(clips) == 120
    assert not {m["speaker"] for m in clips} & {
        m["speaker"] for m in json.loads((root / "dev/clips.json").read_bytes())
    }
    for i, meta in enumerate(clips):
        x, y, teacher = read(root / "test", meta)
        start = perf_counter()
        audio = run(x)
        elapsed = perf_counter() - start
        spec = stft(x)
        features, wiener = observe(spec)
        waves = {
            "input": x,
            "network": teacher,
            "wiener": render(spec, curve(wiener), len(x)),
        }
        for name, t in trees.items():
            gain = apply(t, np.moveaxis(features, -1, 0))
            waves[name] = render(spec, curve(gain), len(x))
        np.testing.assert_allclose(waves["teacher"], audio, atol=1.0e-10)
        rows.append(
            {
                "voice": meta["voice"],
                "speaker": meta["speaker"],
                "kind": meta["kind"],
                "snr": meta["snr"],
                "stats": {k: measure(y, v) for k, v in waves.items()},
                "seconds": len(x) / 48000,
                "teacher_process": meta["elapsed"],
                "code": elapsed,
            }
        )
        if i % 10 == 0:
            print(i, flush=True)
    summary = summarize(rows)
    for name, t in summary.items():
        print(name, [(k, a["si"], a["stoi"]) for k, a in t["methods"].items()])
    (root / "measurements.json").write_text(json.dumps(rows))
    result = {
        "results": summary,
        "timing": {
            "seconds": sum(r["seconds"] for r in rows),
            "code_rtf": sum(r["code"] for r in rows) / sum(r["seconds"] for r in rows),
            "network_cold_rtf": sum(r["teacher_process"] for r in rows)
            / sum(r["seconds"] for r in rows),
        },
        "by_clip": [
            {
                "voice": r["voice"],
                "noise": r["kind"],
                "snr": r["snr"],
                "si_stoi": {
                    k: [round(m["si"], 4), round(m["stoi"], 6)]
                    for k, m in r["stats"].items()
                },
            }
            for r in rows
        ],
    }
    (root / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    test(Path(sys.argv[1]))
