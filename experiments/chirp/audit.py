"""Verify frozen inputs, calibration and published metrics. Standard library only."""

import gzip
import hashlib
import json
import math
from pathlib import Path

from score import paired, summarize, threshold

ROOT = Path(__file__).resolve().parent
E = ROOT / "evidence"


def read(name):
    data = (E / name).read_bytes()
    return json.loads(gzip.decompress(data) if name.endswith(".gz") else data)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def seals():
    for name in ("freeze.json", "revision-lock.json", "transfer-lock.json"):
        for key, sha in read(name)["sha256"].items():
            check(hashlib.sha256((ROOT / key).read_bytes()).hexdigest() == sha, key)
    check(
        hashlib.sha256((E / "freeze.json").read_bytes()).hexdigest()
        == read("calibration.json")["sha256"],
        "calibration",
    )
    for file in (ROOT / "cpu").glob("*.wasm"):
        check(file.read_bytes()[:8] == b"\0asm\x01\0\0\0", file.name)


def original_rows(split):
    rows = {}
    for k in ("", "-guard"):
        rows.update(read(split + k + "-scores.json.gz")["predictions"])
    rows.update(read(split + "-relative.json.gz"))
    return rows


def later_rows():
    views = [read(s + "-later.json.gz")["predictions"] for s in ("o4b", "o4c")]
    return {name: views[0][name] + views[1][name] for name in views[0]}


def sensitivity(rows):
    # Descriptive only. Equal-count thresholds and tolerances are chosen after testing.
    result = {}
    for name, items in rows.items():
        bg = sorted(
            (s for row in items for s in (row["scores"][0], row["scores"][2])), reverse=True
        )
        pos = [row["scores"][1] for row in items if abs(row["times"][1] - row["truth"]) <= 0.2]
        winners = [r for r in items if r["scores"][1] > max(r["scores"][0], r["scores"][2])]
        fixed = {}
        for n in (0, 5, 8, 13, 29):
            limit = bg[n]
            fixed[str(n)] = {
                "actual_false": sum(s > limit for s in bg),
                "timed_trigger": sum(s > limit for s in pos),
            }
        result[name] = {
            "rank_only": len(winners),
            "timed_wins": {
                str(ms): sum(abs(r["times"][1] - r["truth"]) <= ms / 1000 for r in winners)
                for ms in (100, 200, 250, 350, 500)
            },
            "same_background_count": fixed,
        }
    return result


def verify():
    seals()
    lv1 = read("calibration.json")["thresholds"]
    lv2 = read("revision-lock.json")["thresholds"]
    levels = read("transfer-lock.json")["thresholds"]
    seen = set()
    counts = {}
    for split in ("learn", "cal", "test", "o4b", "o4c"):
        inv = read(split + "-inventory.json")
        eligible = [r["id"] for r in inv if r["status"] == "eligible"]
        counts[split] = len(eligible)
        for name in eligible:
            key = name.rsplit("-v", 1)[0]
            check(key not in seen, "duplicate " + key)
            seen.add(key)
        if split in ("learn", "cal", "test"):
            rows = original_rows(split)
            for suffix, group in [("", lv1), ("-guard", lv2)]:
                published = read(split + suffix + "-summary.json")
                for k, level in group.items():
                    check(summarize(rows[k], level) == published["methods"][k], (split, k))
                    if split == "cal":
                        check(level == threshold(rows[k]), (split, "threshold", k))
                for field, primary in (
                    [("paired", "guard"), ("stable_pairs", "stable")]
                    if suffix
                    else [("paired", "chirp")]
                ):
                    for k, v in published[field].items():
                        check(
                            v == paired(rows[primary], rows[k], group[primary], (lv1 | lv2)[k]),
                            (primary, k),
                        )
            for k, level in levels[split].items():
                check(threshold(rows[k]) == level, (split, k, "transfer"))
        else:
            rows = read(split + "-later.json.gz")["predictions"]
        truth = [r["truth"] for r in rows["cnn"]]
        for key, series in rows.items():
            check([r["id"] for r in series] == eligible, (split, key, "ids"))
            check([r["truth"] for r in series] == truth, (split, key, "labels"))
            check(
                all(
                    len(r["scores"]) == len(r["times"]) == 3
                    and all(math.isfinite(x) for x in r["scores"] + r["times"])
                    for r in series
                ),
                key,
            )
            if key == "relative":
                check(
                    all(
                        r["times"] == q["times"]
                        for r, q in zip(series, rows["stable"], strict=True)
                    ),
                    "peak times",
                )
        for method, audit in read("audit-all.json").items():
            if split in audit:
                sample = summarize(rows[method], (lv1 | lv2 | levels["cal"])[method])
                check(
                    all(audit[split][k] == sample[k] for k in audit[split]),
                    (split, method, "wasm"),
                )
                check(
                    audit["maxDelta"] == 0
                    and audit["bytes"] == (ROOT / "cpu" / (method + ".wasm")).stat().st_size,
                    method,
                )
    ref = read("transfer-summary.json")
    for split in ("o4b", "o4c", "combined"):
        rows = (
            later_rows()
            if split == "combined"
            else read(split + "-later.json.gz")["predictions"]
        )
        for key, series in rows.items():
            for stage in ("cal", "test"):
                check(
                    summarize(series, levels[stage][key]) == ref[split][stage][key],
                    (split, key, stage),
                )
                if key != "relative":
                    pair = paired(
                        rows["relative"], series, levels["cal"]["relative"], levels[stage][key]
                    )
                    check(
                        pair == ref[split]["pairs"][key + "_" + stage],
                        (split, key, stage, "paired"),
                    )
    return counts


if __name__ == "__main__":
    print(verify())
    print(json.dumps(sensitivity(later_rows()), indent=2))
