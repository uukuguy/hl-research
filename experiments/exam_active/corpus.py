"""Create a stem-only local view of the predeclared six papers. No answer fields."""

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAPERS = {f"{series}-{year}" for series in ("I", "II", "SH") for year in (2025, 2026)}


def rows(path):
    sha = json.loads((HERE.parent / "exam/sources.json").read_text())["insight.jsonl"][
        "sha256"
    ]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("unexpected edition")
    for line in data.splitlines():
        yield json.loads(line)


def normalized(stem):
    return re.sub(r"\s+|<[^>]*>", "", stem.split("A.")[0])


def read(path):
    past = set()
    held = {}
    for item in rows(path):
        stem = item["stem_html"]
        if item["year"] < 2025:
            past.add(normalized(stem))
        elif item["paper"] in PAPERS and item["type"] in ("单选", "多选", "填空"):
            if item["id"] in held:
                raise ValueError("duplicate ID")
            held[item["id"]] = stem
    assert {q.rsplit("-", 1)[0] for q in held} == PAPERS
    for q, stem in sorted(held.items()):
        cleaned = normalized(stem)
        yield (q, stem, cleaned in past)
        past.add(cleaned)


if __name__ == "__main__":
    print(json.dumps(list(read(Path(sys.argv[1]))), ensure_ascii=False))
