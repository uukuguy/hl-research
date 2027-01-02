"""Follow-up with fully separate O4b and O4c. Do not modify the first experiment."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from evaluate import batch, dump
from revision import check, revised
from score import paired, summarize, threshold

from emit import HERE, build
from inputs import examples

RELATIVE = {
    "relative": "stable",
    "relative_physics": "pure",
    "relative_reverse": "stable_reverse",
}
METHODS = ["cnn", "stable", "pure", *RELATIVE]
ARCHIVE = HERE / "evidence"


def ratio(name):
    source = revised(RELATIVE[name])
    tail = """    return best;"""
    edit = """    /* Dimensionless evidence. The local scale is estimated from this clip alone. */
    double sum=0;
    for (int j=308;j<3891;++j) sum+=result[j];
    if (sum>0) for (int j=308;j<3891;++j)
        result[j]=(float)(result[j]*(3891-308)/sum);
    return best;"""
    if source.count(tail) != 1:
        raise ValueError("wrong detector")
    return source.replace(tail, edit)


def compile_all():
    for name in RELATIVE:
        Path(name + ".c").write_text(ratio(name))
        build(name, True)


def read_archive(split):
    records = {}
    for part in ["", "-guard"]:
        path = ARCHIVE / (split + part + "-scores.json.gz")
        records.update(json.loads(gzip.decompress(path.read_bytes()))["predictions"])
    return records


def design():
    check()
    all_thresholds = {}
    for split in ["learn", "cal", "test"]:
        data = examples(split)
        measurements = {k: batch(k, data) for k in RELATIVE}
        dump(split + "-relative.json", measurements)
        held = read_archive(split)
        observations = {k: held[k] for k in METHODS if k in held} | measurements
        all_thresholds[split] = {k: threshold(r) for k, r in observations.items()}
    # O3b is the original calibration. O4a is allowed only for the stated recalibration.
    dump("transfer-thresholds.json", all_thresholds)


def verify():
    check()
    lock = json.loads((ARCHIVE / "transfer-lock.json").read_bytes())
    for key, sha in lock["sha256"].items():
        if hashlib.sha256((HERE / key).read_bytes()).hexdigest() != sha:
            raise ValueError("changed " + key)
    for name in RELATIVE:
        if ratio(name) != Path(name + ".c").read_text():
            raise ValueError("stale " + name)
    return lock["thresholds"]


def capture(split):
    verify()
    xs = examples(split)
    hashes = {name: hashlib.sha256(x.tobytes()).hexdigest() for name, x, _ in xs}
    preds = {}
    for name in METHODS:
        preds[name] = batch(name, xs)
        print(split, name, len(xs), flush=True)
    dump(split + "-later.json", {"inputs": hashes, "predictions": preds})


def report(rows, levels):
    views = {}
    for cal in ("cal", "test"):
        level = levels[cal]
        views[cal] = {k: summarize(rows[k], level[k]) for k in METHODS}
    views["pairs"] = {}
    for name in ("cnn", "stable", "pure", "relative_physics", "relative_reverse"):
        for cal in ("cal", "test"):
            key = name + "_" + cal
            views["pairs"][key] = paired(
                rows["relative"], rows[name], levels["cal"]["relative"], levels[cal][name]
            )
    return views


def finish():
    levels = verify()
    combined = {k: [] for k in METHODS}
    reports = {}
    groups = set()
    for split in ("o4b", "o4c"):
        preds = json.loads(Path(split + "-later.json").read_bytes())["predictions"]
        for name in METHODS:
            combined[name].extend(preds[name])
        ids = {r["id"] for r in preds["cnn"]}
        if ids & groups:
            raise ValueError("repeated event")
        groups.update(ids)
        reports[split] = report(preds, levels)
    reports["combined"] = report(combined, levels)
    dump("transfer-summary.json", reports)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("part", choices=["build", "design", "o4b", "o4c", "report"])
    part = parser.parse_args().part
    if part == "build":
        compile_all()
    elif part == "design":
        design()
    elif part == "report":
        finish()
    else:
        capture(part)
