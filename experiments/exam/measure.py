"""Reproduce the development decisions and validate every emitted partition."""

import argparse
import json
import subprocess
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path

from verify import possible, valid

HERE = Path(__file__).resolve().parent


def show_witness(k, m, i, j):
    """Find an explanation of a miss, separately from scoring or policy code."""

    def partition(rest):
        if not rest:
            return []
        start = min(rest)
        for nxt in sorted(rest - {start}):
            g = [start + (nxt - start) * t for t in range(k)]
            if not set(g).issubset(rest):
                continue
            other = partition(rest - set(g))
            if other is not None:
                return [g, *other]
        return None

    groups = partition(set(range(1, k * m + 3)) - {i, j})
    assert valid(k, m, i, j, groups)
    return groups


def expected_cases():
    return {
        "dev": {(5, m) for m in range(1, 4)},
        "question": {(4, m) for m in range(1, 8)},
        "other": set(product([3, 6, 7, 8, 9], range(1, 6)))
        | {(5, m) for m in range(4, 7)},
    }


def measure(batch):
    pending = expected_cases()
    tables, judgments = [], []
    totals = {
        s: {"inputs": 0, "possible": 0, "hits": [0] * 4, "lost": [0, 0]}
        for s in pending
    }
    for row in batch["results"]:
        k, m, split = row["k"], row["m"], row["split"]
        pending[split].remove((k, m))
        truth = possible(k, m)
        outcomes = [set() for _ in range(4)]
        pairs = combinations(range(1, k * m + 3), 2)
        for expected, (i, j, entries) in zip(pairs, row["answers"], strict=True):
            if expected != (i, j) or len(entries) != 4:
                raise ValueError("Incomplete case list")
            for a, groups in enumerate(entries):
                if groups is None:
                    continue
                if (i, j) not in truth or not valid(k, m, i, j, groups):
                    raise ValueError(f"Invalid witness {k, m, i, j, a}")
                outcomes[a].add((i, j))
        diff = sorted(truth - outcomes[2])
        hits = list(map(len, outcomes))
        losses = [len(outcomes[a] - outcomes[a + 1]) for a in range(2)]
        total = totals[split]
        total["inputs"] += len(row["answers"])
        total["possible"] += len(truth)
        for a, n in enumerate(hits):
            total["hits"][a] += n
        for a, n in enumerate(losses):
            total["lost"][a] += n
        if outcomes[2] != outcomes[3]:
            raise ValueError("The declared expert reference behaves differently")
        tables.append(
            {
                "split": split,
                "k": k,
                "m": m,
                "inputs": len(row["answers"]),
                "possible": len(truth),
                "hits": hits,
                "lost": losses,
                "missed": diff,
            }
        )
        if split == "question":
            examples = [{"pair": p, "groups": show_witness(k, m, *p)} for p in diff]
            judgments.append({"m": m, "possible": sorted(truth), "examples": examples})
    if any(pending.values()):
        raise ValueError("Omitted configurations")
    inputs = ["PROTOCOL.md", "study.mjs", "policy.in", "verify.py", "measure.py"]
    digests = {f: sha256((HERE / f).read_bytes()).hexdigest() for f in inputs}
    digests["policy.mjs"] = sha256(batch["policy"].encode()).hexdigest()
    return {
        "inputs": digests,
        "history": batch["history"],
        "totals": totals,
        "cases": tables,
        "question": judgments,
    }


def outputs():
    batch = json.loads(subprocess.check_output(["node", "study.mjs"], cwd=HERE))
    result = measure(batch)
    return {
        "result.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "policy.mjs": batch["policy"],
        "stages.js": "\n\n".join(batch["blocks"]) + "\n",
    }


def run(write=False):
    for filename, body in outputs().items():
        location = HERE / filename
        if write:
            location.write_bytes(body.encode("utf-8"))
        elif location.read_bytes() != body.encode("utf-8"):
            raise RuntimeError(f"Mismatch in {filename}")
        if filename == "result.json":
            print(json.dumps(json.loads(body)["totals"], ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Generate local release records"
    )
    run(parser.parse_args().write)
