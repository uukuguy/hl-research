"""Check all 362 alternatives at sampled turns with an independent bitboard referee."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from dataset import Player, paths
from play import load, result, sgf


def trial(b, m):
    # The reference stores full past boards. Restore its state after a probe.
    old = (b.stones, b.passes, b.ply)
    try:
        b.play(m)
    except ValueError as err:
        assert (b.stones, b.passes, b.ply) == old
        return {"occupied": 1, "suicide": 2, "superko": 3}[str(err)]
    if m != 361:
        b.history.remove(b.stones)
    b.stones, b.passes, b.ply = old
    return 0


def alternatives(b, a, counts):
    for m in range(362):
        verdict = trial(b, m)
        assert a.lib.reason(m) == verdict, (b.ply, m, verdict)
        counts[verdict] += 1


def replay(a, ref, moves, counts, stride):
    a.lib.reset()
    b = ref.Board()
    for m in moves:
        a.check(b)
        if b.ply % stride == 0:
            alternatives(b, a, counts)
        b.play(m)
        assert a.lib.play(m)
    a.check(b)
    return b


def validate(root, work, panel, games, stride):
    ref = load(root)
    a = Player(work)
    counts = Counter()
    # One true ko, illegal immediate recapture and a different board after a pass.
    ko = [
        ref.action(v) for v in ["D5", "D4", "C4", "C3", "E4", "E3", "Q16", "D2", "D3"]
    ]
    b = replay(a, ref, ko, counts, 1)
    alternatives(b, a, counts)
    assert a.lib.reason(ref.action("D4")) == 3
    for m in (361, ref.action("Q4"), ref.action("D4"), 361, 361):
        b.play(m)
        assert a.lib.play(m)
        a.check(b)
    assert not a.lib.play(361) and a.lib.best(0) == -1
    n = 0
    plies = 0
    if panel:
        for file in paths(work, panel):
            with np.load(file) as pack:
                moves = pack["action"].tolist()
            replay(a, ref, moves, counts, stride)
            n += 1
            plies += len(moves)
    if games:
        for file in sorted(games.glob("*.json")):
            row = json.loads(file.read_bytes())
            moves = list(map(ref.action, row["moves"]))
            b = replay(a, ref, moves, counts, stride)
            if b.passes == 2:
                assert ref.replay(moves) == b.area()
                assert all(
                    row[k] == v for k, v in result(b, row["engine_scores"]).items()
                )
            else:
                assert b.ply >= 1536 and row["winner"] == "unresolved"
            assert file.with_suffix(".sgf").read_text() == sgf(row)
            n += 1
            plies += len(moves)
    print(
        "records",
        n,
        "moves",
        plies,
        "alternatives incl ko example",
        sum(counts.values()),
        dict(counts),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--panel", choices=("train", "dev", "test"))
    p.add_argument("--games", type=Path)
    p.add_argument("--stride", type=int, default=17)
    validate(**vars(p.parse_args()))
