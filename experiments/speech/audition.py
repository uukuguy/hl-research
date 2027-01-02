"""Score every revised branch on new speakers. Do not train here."""

import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

import enhance
import revised
from enhance import curve, render, stft
from evaluate import measure
from learn import HERE, apply, read
from revise import combine, guard


def rows(folder, choice):
    clips = json.loads((folder / "clips.json").read_bytes())
    assert len({r["speaker"] for r in clips}) == 33
    for i, meta in enumerate(clips):
        x, y, teacher = read(folder, meta)
        start = perf_counter()
        coded = revised.run(x)
        elapsed = perf_counter() - start
        X = stft(x)
        f, wiener = revised.observe(X, True)
        f = np.moveaxis(f, -1, 0)

        length = len(x)

        def pronounce(gain, X=X, n=length):
            return render(X, curve(gain), n)

        floor = choice["selected"]["floor"]
        waves = {
            "input": x,
            "network": teacher,
            "original": enhance.run(x),
            "axis": pronounce(apply(choice["axis"]["teacher"], f)),
            "wiener": pronounce(wiener),
        }
        for name, rule in choice["context"].items():
            waves[name] = pronounce(guard(combine(rule, f), floor))
        np.testing.assert_allclose(coded, waves["teacher"], atol=1e-12)
        if i % 9 == 0:
            print(i, meta["file"], flush=True)
        yield {
            "voice": meta["voice"],
            "speaker": meta["speaker"],
            "noise": meta["kind"],
            "snr": meta["snr"],
            "seconds": len(x) / 48000,
            "network_cold": meta["elapsed"],
            "code": elapsed,
            "stats": {k: measure(y, a) for k, a in waves.items()},
        }


def summary(records):
    ans = {}
    for noise in ("noisy", "fan", "gust", "clean"):
        group = [
            r
            for r in records
            if (r["noise"] != "clean" if noise == "noisy" else r["noise"] == noise)
        ]
        people = sorted({r["speaker"] for r in group})
        assert len(people) == 33
        assert all(
            sum(v["speaker"] == k for v in group) == 1 + (noise == "noisy")
            for k in people
        )
        methods = {}
        for method in group[0]["stats"]:
            v = [r["stats"][method] for r in group]
            pooled = sum(m["loss"] for m in v) / sum(m["low"] for m in v)
            score = {"low_projected_loss": round(pooled, 6)}
            for key in ("si", "stoi"):
                score[key] = round(float(np.mean([m[key] for m in v])), 6)
                for ref in ("input", "axis", "network", "clean", "original"):

                    def delta(r, ref=ref, method=method, key=key):
                        return r["stats"][method][key] - r["stats"][ref][key]

                    ds = np.array(
                        [
                            np.mean([delta(r) for r in group if r["speaker"] == s])
                            for s in people
                        ]
                    )
                    means = (
                        np.random.default_rng(3191)
                        .choice(ds, (5000, len(ds)))
                        .mean(axis=1)
                    )
                    score[f"{key}_vs_{ref}"] = {
                        "mean": float(ds.mean().round(6)),
                        "wins": int((ds > 0).sum()),
                        "ci": np.quantile(means, [0.025, 0.975]).round(6).tolist(),
                    }
            methods[method] = score
        ans[noise] = {"speakers": len(people), "clips": len(group), "methods": methods}
        print(
            noise,
            [(k, v["si_vs_input"]["mean"], v["stoi"]) for k, v in methods.items()],
            flush=True,
        )
    return ans


def evaluate(root):
    choice = json.loads((HERE / "edits.json").read_bytes())
    records = list(rows(root / "other", choice))
    duration = sum(r["seconds"] for r in records)
    aggregate = {
        "results": summary(records),
        "timing": {
            "seconds": duration,
            "code_rtf": sum(r["code"] for r in records) / duration,
            "network_cold_rtf": sum(r["network_cold"] for r in records) / duration,
        },
    }
    for r in records:
        for v in r["stats"].values():
            v.update(si=round(v["si"], 5), stoi=round(v["stoi"], 7))
        r.pop("seconds")
        r.pop("network_cold")
        r.pop("code")
    aggregate["by_clip"] = records
    (root / "audition.json").write_text(json.dumps(aggregate, indent=2) + "\n")


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]))
