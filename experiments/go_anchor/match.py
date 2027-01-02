"""Paired full games with predeclared openings. Never load a model into the C player."""

import argparse
import json
import re
import time
from contextlib import ExitStack
from pathlib import Path

from dataset import Player
from play import BLACK_WHITE, SEEDS, launch, load, result, sgf
from probe import gtp

OPENINGS = dict(
    zip(SEEDS, ("", "D4 Q16", "Q4 D16 C4 Q17", "D3 R16 C16 Q4 F17 O3"), strict=True)
)
OPPONENTS = ("hand", "kata1", "gnu")


def game(root, ref, a, side, opponent, seed, kata, gnu):
    b = ref.Board()
    names = ["code", "code"]
    names[1 - side] = opponent
    prefix = OPENINGS[seed].split()
    row = {
        "players": names,
        "seed": seed,
        "prefix": len(prefix),
        "moves": [],
        "winner": "unresolved",
    }
    gen = [0.0, 0.0]
    with ExitStack() as ctx:
        peer = (
            None if opponent == "hand" else launch(ctx, root, opponent, seed, kata, gnu)
        )
        a.lib.reset()
        for t in range(1536):
            color = BLACK_WHITE[t % 2]
            external = peer is not None and t % 2 != side and t >= len(prefix)
            start = time.perf_counter()
            if t < len(prefix):
                move = prefix[t]
            elif external:
                move = peer.query("genmove " + color).upper()
            else:
                # The code sees the history of both players. Neither engine
                # can query the other player's scores.
                move = gtp(a.lib.best(int(t % 2 == side)))
            if t >= len(prefix):
                gen[t % 2] += time.perf_counter() - start
            assert re.fullmatch(r"PASS|[A-HJ-T](?:[1-9]|1[0-9])", move)
            m = ref.action(move)
            assert a.lib.play(m)
            b.play(m)
            if peer is not None and not external:
                peer.query(f"play {color} {move}")
            row["moves"].append(move)
            if b.passes >= 2:
                break
        a.check(b)
        row["genmove_seconds"] = [round(v, 4) for v in gen]
        if b.passes == 2:
            assert b.area() == ref.replay([ref.action(m) for m in row["moves"]])
            row.update(result(b, [] if peer is None else [peer.query("final_score")]))
        return row


def run(root, work, output, kata, gnu, opponent, policy):
    ref = load(root)
    output.mkdir(parents=True, exist_ok=True)
    a = Player(work, policy)
    for peer in [opponent] if opponent else OPPONENTS:
        for seed in SEEDS:
            for side in (0, 1):
                file = output / f"{peer}-{seed}-{'bw'[side]}.json"
                if file.exists():
                    row = json.loads(file.read_bytes())
                else:
                    row = game(root, ref, a, side, peer, seed, kata, gnu)
                    file.write_text(json.dumps(row, separators=(",", ":")) + "\n")
                file.with_suffix(".sgf").write_text(sgf(row))
                print(
                    file.stem,
                    len(row["moves"]),
                    row["winner"],
                    row.get("raw_black_margin"),
                    row.get("engine_scores"),
                    row["genmove_seconds"],
                    flush=True,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--kata", default="katago")
    p.add_argument("--gnu", default="gnugo")
    p.add_argument("--opponent", choices=OPPONENTS)
    p.add_argument("--policy", default="policy")
    run(**vars(p.parse_args()))
