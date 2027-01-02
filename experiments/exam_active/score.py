"""Score a sealed answer file separately. Never imports the learner or answers into it."""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from corpus import read, rows

STATES = ("correct", "wrong", "skip")


def mark(resp, item):
    if not resp or "skip" in resp:
        return "skip"
    raw = re.sub("<[^>]+>", "", item["answer_html"]).strip().strip("$")
    if item["type"] in ("单选", "多选"):
        key = re.match(r"^[ABCD]+", raw)
        if key is None:
            raise ValueError("unreadable key")
        good = key.group() == resp["choice"]
    else:
        # Reject unknown key syntax for manual review. Never execute TeX.
        if m := re.fullmatch(r"\\sqrt\s*\{?(\d+)\}?", raw):
            expect = f"sqrt({m[1]})"
        elif m := re.fullmatch(r"\[(-?\d+),\s*(-?\d+)\]", raw):
            expect = f"Interval({m[1]}, {m[2]})"
        elif re.fullmatch("-?[0-9]+", raw):
            expect = raw
        else:
            raise ValueError("unsupported fill-in key")
        good = [expect] == resp["value"]
    return "correct" if good else "wrong"


def counts(series):
    c = Counter(series)
    return {s: c[s] for s in STATES}


def grade(data, path):
    doc = json.loads(path.read_bytes())
    items = doc["items"]
    if set(items) != {i for i, _, _ in read(data)}:
        raise ValueError("incomplete exam")
    labels = {r["id"]: r for r in rows(data) if r["id"] in items}
    results = {
        name: {i: mark(line.get(name), labels[i]) for i, line in items.items()}
        for name in doc["seeds"]
        if name != "identical"
    }
    active = results["active"]
    tally = Counter()
    for name, seeds in doc["seeds"].items():
        if seeds:
            marks = results["active" if name == "identical" else name]
            tally[tuple(counts(marks.values()).values())] += len(seeds)
    return {
        "responses_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "overlap": [i for i, line in items.items() if line["overlap"]],
        "controls": {
            k: counts(results[k].values()) for k in ("active", "expert", "initial")
        },
        "identical_source": len(doc["seeds"]["identical"]),
        "random": [
            {**dict(zip(STATES, k, strict=True)), "seeds": v}
            for k, v in sorted(tally.items())
        ],
        "papers": {
            q: counts(s for i, s in active.items() if i.rsplit("-", 1)[0] == q)
            for q in sorted({i.rsplit("-", 1)[0] for i in items})
        },
        "uses": {
            i: items[i]["active"]["calls"] for i, s in active.items() if s != "skip"
        },
        "by_id": active,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {
                name: grade(Path(sys.argv[1]), Path(p))
                for name, p in zip(("automatic", "assisted"), sys.argv[2:])
            },
            indent=2,
        )
    )
