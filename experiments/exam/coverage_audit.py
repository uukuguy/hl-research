"""Compare question coverage, independent of any candidate's exam performance."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "sources.json").read_bytes())


def read_source(name, directory):
    spec = SOURCES[name]
    if directory is None:
        url = "https://raw.githubusercontent.com/{repo}/{revision}/{path}".format(
            **spec
        )
        with urlopen(url, timeout=45) as response:
            data = response.read(16 * 1024 * 1024)
    else:
        data = (directory / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"Unrecognized input {name}")
    return data


def paper_id(category):
    # Variants include a trailing space. Do not guess which paper a malformed
    # long category belongs to, and never pass the category to a solver.
    label = "".join(unicodedata.normalize("NFKC", category).split())
    return {"新课标I": "I-2024", "新课标II": "II-2024"}.get(label)


def compare(rows, reference):
    ref, selected = {}, {}
    for item in reference:
        no = int(item["no"])
        if no in ref or item["optional"]:
            raise ValueError("Unexpected duplicate or optional item")
        ref[no] = item
    if set(ref) != set(range(1, 20)) or sum(d["score"] for d in ref.values()) != 150:
        raise ValueError("The comparison paper is incomplete")
    mismatched_points, mismatched_choices = [], []
    for item in rows:
        match = re.match(r"^(\d+)(?:[.．、]|\s)", item["question"].strip())
        if not match:
            raise ValueError("Unnumbered selection")
        no = int(match[1])
        if no in selected or no not in ref or ref[no]["type"] not in {"多选", "单选"}:
            raise ValueError("Bad or duplicate question number")
        selected[no] = item
        if ref[no]["score"] != item["score"]:
            mismatched_points.append(no)
        key = re.match(r"[A-D]+", re.sub("<[^>]+>", "", ref[no]["answer_html"]).strip())
        if not key or set(key[0]) != set("".join(item["answer"])):
            mismatched_choices.append(no)
    missing = sorted(set(ref) - set(selected))
    return {
        "items": len(selected),
        "reference_items": len(ref),
        "dataset_points": sum(d["score"] for d in selected.values()),
        "covered_reference_points": sum(ref[no]["score"] for no in selected),
        "reference_points": sum(v["score"] for v in ref.values()),
        "absent": missing,
        "absent_long_response_points": sum(
            ref[no]["score"] for no in missing if ref[no]["type"] == "解答"
        ),
        "weight_conflicts": sorted(mismatched_points),
        "key_conflicts": sorted(mismatched_choices),
    }


def report(directory):
    by_file, flags, paper, legacy = {}, [], {}, {"mc": 0, "blank": 0, "written": 0}
    for name in SOURCES:
        if name.endswith(".jsonl"):
            continue
        entries = json.loads(read_source(name, directory))["example"]
        by_file[name] = len(entries)
        if name.startswith("2010-"):
            key = (
                "mc" if "MCQs" in name else ("blank" if "Blank" in name else "written")
            )
            legacy[key] += len(entries)
        if name.startswith("GAOKAO-MM-"):
            image_links = sum(len(d["picture"]) for d in entries)
        if name == "GAOKAO-Bench-Updates-2023_Math_MCQs.json":
            flags = [
                d["index"]
                for d in entries
                if re.search(r"[=$]|所以|故选", d["category"])
            ]
        if name == "GAOKAO-Bench-Updates-2024_Math_MCQs.json":
            for row in entries:
                if ident := paper_id(row["category"]):
                    paper.setdefault(ident, []).append(row)
    refs = [
        json.loads(s)
        for s in read_source("insight.jsonl", directory).splitlines()
        if b"I-2024-" in s
    ]
    assert set(paper) == {"I-2024", "II-2024"}
    return {
        "files": by_file,
        "records": sum(by_file.values()),
        "legacy": legacy,
        "image_references": image_links,
        "2023_suspect_category_indices": flags,
        "overlap_2024": {
            name: compare(items, [d for d in refs if d["paper"] == name])
            for name, items in paper.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument(
        "--fetch",
        action="store_true",
        help="Read the pinned public sources without saving them",
    )
    which.add_argument(
        "--local", type=Path, help="Directory containing the ten named inputs"
    )
    args = parser.parse_args()
    print(json.dumps(report(args.local), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
