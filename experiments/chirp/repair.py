"""Post-outcome counterexample repair, not a holdout experiment. Replay all old clips."""

import json
from pathlib import Path

from evaluate import dump
from export import SPLITS
from score import outcome, summarize
from transfer import ratio

from emit import build
from inputs import examples

BEFORE = """            if (k<N && __builtin_fabsf(signals[d][k])>192) until=k+64;"""
AFTER = """            if (k<N && __builtin_fabsf(signals[d][k])>192) {
                /* A nearby crossing at the other site may be a real loud source. */
                int shared=0;
                for (int h=k-20;h<=k+20;h++)
                    if (h>=0 && h<N && __builtin_fabsf(signals[1-d][h])>192) shared=1;
                if (!shared) until=k+64;
            }"""


def main():
    from evaluate import batch

    src = ratio("relative")
    if src.count(BEFORE) != 1:
        raise ValueError("different base")
    Path("joint.c").write_text(src.replace(BEFORE, AFTER))
    build("joint", True)
    level = json.loads(Path("transfer-thresholds.json").read_bytes())["cal"]["relative"]
    reports = {}
    for split in SPLITS:
        data = examples(split)
        a = batch("relative", data)
        b = batch("joint", data)
        changes = []
        for r, s in zip(a, b, strict=True):
            if r != s:
                changes.append(
                    {"id": r["id"], "before": outcome(r, level), "after": outcome(s, level)}
                )
        reports[split] = {
            "changes": changes,
            "before": summarize(a, level),
            "after": summarize(b, level),
        }
        dump(split + "-joint.json", b)
    dump("retrospective.json", reports)


if __name__ == "__main__":
    main()
