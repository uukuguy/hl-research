"""After publication: compare three independent decisions on each archived trial.

Reads only saved predictions and development timestamps. No re-fitting or
editing the original study. Accept a path to an extracted HL-Chirp directory.
"""

import argparse
import gzip
import json
from itertools import product
from pathlib import Path
from statistics import median

METHODS = ("cnn", "relative", "relative_physics")
DEFAULT = Path(__file__).resolve().parents[1] / "chirp"


def intersection(decisions):
    """Partition trials by which methods pass. Use IDs, never row positions."""
    keys = set(decisions[METHODS[0]])
    if not keys or any(set(decisions[m]) != keys for m in METHODS):
        raise ValueError("expected identical, non-empty trial sets")
    groups = {"".join(code): [] for code in product("01", repeat=len(METHODS))}
    for trial in sorted(keys):
        code = "".join("1" if decisions[m][trial] else "0" for m in METHODS)
        groups[code].append(trial)
    return groups


def signed_bias(rows):
    # All 46 event clips, including cases missed by the detector.
    return median(r["times"][1] - r["truth"] for r in rows)


def score(rows, offset, threshold):
    decisions = {}
    errors = []
    correct_clip = alerts = false = 0
    for row in rows:
        trial = row["id"]
        if trial in decisions:
            raise ValueError(f"repeated trial {trial}")
        left, center, right = row["scores"]
        error = abs(row["times"][1] - offset - row["truth"])
        wins = center > max(left, right)
        correct_clip += wins
        decisions[trial] = wins and error <= 0.2
        alerts += center > threshold and error <= 0.2
        false += (left > threshold) + (right > threshold)
        errors.append(error)
    return decisions, {
        "n": len(rows),
        "correct_clip": correct_clip,
        "correct_clip_and_time": sum(decisions.values()),
        "timed_alert": alerts,
        "background_alert": false,
        "median_abs_error_ms": round(median(errors) * 1000, 3),
    }


def report(root=DEFAULT):
    def read(name):
        raw = (root / "evidence" / name).read_bytes()
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)

    development = read("learn-scores.json.gz")["predictions"] | read(
        "learn-relative.json.gz"
    )
    levels = read("transfer-lock.json")["thresholds"]["cal"]
    bias = {name: signed_bias(development[name]) for name in METHODS}
    phases = {
        phase: read(phase + "-later.json.gz")["predictions"] for phase in ("o4b", "o4c")
    }
    phases["combined"] = {m: phases["o4b"][m] + phases["o4c"][m] for m in METHODS}
    seen = set()
    for group in (development, phases["combined"]):
        labels = {r["id"]: r["truth"] for r in group["cnn"]}
        for m in METHODS:
            if (
                len(group[m]) != len(labels)
                or {r["id"]: r["truth"] for r in group[m]} != labels
            ):
                raise ValueError("missing, duplicated or inconsistent trial")
        ids = {key.rsplit("-v", 1)[0] for key in labels}
        if seen & ids or len(ids) != len(labels):
            raise ValueError("reused event")
        seen.update(ids)

    data = {
        "status": "retrospective, not a new holdout",
        "bit_order": list(METHODS),
        "development_n": len(development["cnn"]),
        "development_signed_bias_ms": {k: round(1000 * v, 4) for k, v in bias.items()},
    }
    for label, adjust in (("original", False), ("time_offset", True)):
        out = {}
        for phase, group in phases.items():
            decisions, metrics = {}, {}
            for m in METHODS:
                decisions[m], metrics[m] = score(
                    group[m], bias[m] if adjust else 0, levels[m]
                )
            cells = intersection(decisions)
            out[phase] = {
                "metrics": metrics,
                "counts": {k: len(v) for k, v in cells.items()},
                "disagreements": {
                    k: v for k, v in cells.items() if k not in ("111", "000")
                },
            }
        data[label] = out
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=DEFAULT)
    print(json.dumps(report(parser.parse_args().root), indent=2))
