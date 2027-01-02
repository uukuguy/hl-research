"""An additional generation, decided on O3b failure, before any O4 scoring."""

import argparse
import hashlib
import json
from pathlib import Path

from evaluate import batch, dump, verify_sources
from score import paired, summarize, threshold

from emit import HERE, SHUFFLES, build, generate
from inputs import examples

ARCHIVE = HERE / "evidence"
BASIC = [
    "guard",
    "guard_physics",
    "manual",
    "guard_reverse",
    "stable",
    "stable_physics",
    "pure",
    "stable_reverse",
]
METHODS = BASIC + [stage + "_" + k for stage in ("guard", "stable") for k in SHUFFLES]


def revised(name):
    data = json.loads((ARCHIVE / "teacher.json").read_bytes())
    fitname = "feedback-fit"
    if name.startswith("stable"):
        fitname = "chirp-invariance"
    elif name == "pure":
        fitname = "physics-invariance"
    fit = json.loads((ARCHIVE / (fitname + ".json")).read_bytes())["choice"]
    if name in ("guard", "stable"):
        mode = "chirp"
    elif name in ("manual", "pure"):
        mode = "physics"
    else:
        mode = name.split("_", 1)[1]
    src = generate(data, mode)
    level, radius = (8, 205) if name == "manual" else (fit["level"], fit["radius"])
    old = """    for (int j=0;j<N;++j)
        spectrum[j]=(Pair){signals[0][j],signals[1][j]};"""
    if not level:
        return src
    limit = 32 * level
    if radius < 0:
        gate = f"""    /* Limit a transient at either site independently. */
    for (int j=0;j<N;++j) {{
        float a=signals[0][j], b=signals[1][j];
        spectrum[j]=(Pair){{bigger(-{limit},-bigger(-{limit},-a)),bigger(-{limit},-bigger(-{limit},-b))}};
    }}"""
    else:
        gate = f"""    /* Mask neighborhoods of transients, separately at each site. */
    for (int d=0;d<2;++d) {{
        int until=-1;
        for (int j=-{radius};j<N;++j) {{
            int k=j+{radius};
            if (k<N && __builtin_fabsf(signals[d][k])>{limit}) until=k+{radius};
            if (j<0) continue;
            float v=j<=until?0:signals[d][j];
            if (d) spectrum[j].i=v; else spectrum[j].r=v;
        }}
    }}"""
    if src.count(old) != 1:
        raise ValueError("wrong v1 source")
    return src.replace(old, gate)


def compile_all():
    for name in METHODS:
        Path(name + ".c").write_text(revised(name))
        build(name, name in BASIC)


def check():
    verify_sources()
    for name in METHODS:
        if revised(name) != Path(name + ".c").read_text():
            raise ValueError("stale " + name)


def evaluate(split):
    check()
    if split == "test":
        record = json.loads((ARCHIVE / "revision-lock.json").read_bytes())
        for path, digest in record["sha256"].items():
            if hashlib.sha256((HERE / path).read_bytes()).hexdigest() != digest:
                raise ValueError(path)
        if record["thresholds"] != json.loads(Path("guard-thresholds.json").read_bytes()):
            raise ValueError("revised thresholds changed")
    data = examples(split)
    previous = json.loads(Path(split + "-scores.json").read_bytes())
    hashes = {name: hashlib.sha256(x.tobytes()).hexdigest() for name, x, _ in data}
    if previous["inputs"] != hashes:
        raise ValueError("different inputs")
    predictions = {}
    for k in METHODS:
        predictions[k] = batch(k, data)
        print(split, k, flush=True)
    dump(split + "-guard-scores.json", {"inputs": hashes, "predictions": predictions})
    if split == "cal":
        levels = {name: threshold(rows) for name, rows in predictions.items()}
        dump("guard-thresholds.json", levels)
    else:
        levels = json.loads(Path("guard-thresholds.json").read_bytes())
    report = {k: summarize(v, levels[k]) for k, v in predictions.items()}
    levels.update(json.loads(Path("thresholds.json").read_bytes()))
    ref = previous["predictions"] | predictions
    comparisons = {
        k: paired(ref["guard"], ref[k], levels["guard"], levels[k])
        for k in ["cnn", "chirp", "guard_physics", "manual", "guard_reverse"]
    }
    stable_pairs = {
        k: paired(ref["stable"], ref[k], levels["stable"], levels[k])
        for k in ["cnn", "chirp", "guard", "stable_physics", "manual", "pure", "stable_reverse"]
    }
    dump(
        split + "-guard-summary.json",
        {"methods": report, "paired": comparisons, "stable_pairs": stable_pairs},
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=["build", "learn", "cal", "test"])
    stage = cli.parse_args().stage
    if stage == "build":
        compile_all()
    else:
        evaluate(stage)
