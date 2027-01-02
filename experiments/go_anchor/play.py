"""Cross-check 19x19 GTP opponents against a separately pinned public referee."""

import argparse
import hashlib
import importlib.util
import json
import os
import re
import select
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path

MODEL = "kata1-b6c96-s65341184-d9428755.txt.gz"
PINS = {
    MODEL: "c99f9f4ce544bcf9f742b6a73ca4112a8507681782873f555227bd0469eec0e6",
    "kata.cfg": "d057c3f4e1d254791c4e017c61cb82f6b1a93dc4a858a6ea25ecbe75ad6af065",
    "referee.py": "942b01df3d52bc608d25916df8791460d2611c200fc44eee7c23208d63ca6ac2",
}
SEEDS = (11719, 36709, 47189, 82007)
BLACK_WHITE = ("B", "W")
CONTROL = "kata1"
RULES = {
    "ko": "POSITIONAL",
    "scoring": "AREA",
    "suicide": False,
    "tax": "NONE",
    "whiteHandicapBonus": "0",
    "hasButton": False,
    "friendlyPassOk": False,
}


def load(root):
    for file, sha in PINS.items():
        if hashlib.sha256((root / file).read_bytes()).hexdigest() != sha:
            raise ValueError("Unexpected release: " + file)
    spec = importlib.util.spec_from_file_location("referee", root / "referee.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Engine:
    def __init__(self, argv):
        self.proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
        self.wall = 0.0

    def query(self, request):
        self.proc.stdin.write(request.encode() + b"\n")
        output = b""
        stop = time.monotonic() + 180
        while not output.endswith(b"\n\n"):
            incoming, _, _ = select.select(
                [self.proc.stdout], [], [], max(0, stop - time.monotonic())
            )
            if not incoming:
                raise TimeoutError(request)
            chunk = os.read(self.proc.stdout.fileno(), 4096)
            if not chunk:
                raise RuntimeError(f"protocol ended on {request}")
            output += chunk
        if not output.startswith(b"="):
            raise ValueError(request + " " + output.decode())
        return output[1:].decode().strip()

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=10)
        self.proc.stdout.close()


def launch(ctx, root, name, seed, kata, gnu):
    if name == "gnu":
        command = [
            gnu,
            "--mode",
            "gtp",
            "--quiet",
            "--level",
            "10",
            "--seed",
            str(seed),
            "--chinese-rules",
            "--positional-superko",
            "--never-resign",
            "--capture-all-dead",
            "--play-out-aftermath",
        ]
        expect = ("GNU Go", "3.8")
    else:
        visits = name.removeprefix("kata")
        command = [
            kata,
            "gtp",
            "-config",
            root / "kata.cfg",
            "-model",
            root / MODEL,
            "-override-config",
            f"nnRandSeed={seed},searchRandSeed={seed},maxVisits={visits}",
        ]
        expect = ("KataGo", "1.18.1+b6c96-s65M")
    engine = Engine(command)
    ctx.callback(engine.close)
    for req in ("boardsize 19", "clear_board", "komi 7.5"):
        engine.query(req)
    if (engine.query("name"), engine.query("version")) != expect:
        raise ValueError("engine mismatch")
    if name != "gnu":
        assert json.loads(engine.query("kata-get-rules")) == RULES
        assert engine.query("kata-get-param maxVisits") == visits
        assert engine.query("kata-get-param numSearchThreads") == "1"
    return engine


def result(board, scores):
    a, b = board.area()
    margin = a - b - 7.5
    winner = "B" if margin > 0 else "W"
    agree = all(s.startswith(winner + "+") for s in scores)
    return {
        "area": [a, b],
        "raw_black_margin": margin,
        "engine_scores": scores,
        "winner": winner if agree else "unresolved",
    }


def play(root, referee, names, seed, kata, gnu):
    board = referee.Board()
    record = {"players": names, "seed": seed, "moves": [], "winner": "unresolved"}
    with ExitStack() as ctx:
        engines = [
            launch(
                ctx,
                root,
                name,
                seed if name == CONTROL else seed ^ 0x1A2B3C4D,
                kata,
                gnu,
            )
            for name in names
        ]
        for ply in range(1536):
            side = ply % 2
            active = engines[side]
            color = BLACK_WHITE[side]
            start = time.monotonic()
            move = active.query("genmove " + color).upper()
            active.wall += time.monotonic() - start
            if not re.fullmatch(r"PASS|[A-HJ-T](?:[1-9]|1[0-9])", move):
                raise ValueError(move)
            board.play(referee.action(move))
            record["moves"].append(move)
            engines[1 - side].query(f"play {color} {move}")
            if board.passes == 2:
                break
        record["genmove_seconds"] = [round(e.wall, 3) for e in engines]
        if board.passes == 2:
            record.update(result(board, [e.query("final_score") for e in engines]))
    return record


def sgf(row):
    def point(move):
        if move == "PASS":
            return ""
        return chr(ord("a") + "ABCDEFGHJKLMNOPQRST".index(move[0])) + chr(
            ord("a") + 19 - int(move[1:])
        )

    b, w = row["players"]
    header = f"(;GM[1]FF[4]CA[UTF-8]SZ[19]KM[7.5]RU[Chinese]PB[{b}]PW[{w}]"
    if row["winner"] in BLACK_WHITE:
        header += f"RE[{row['winner']}+{abs(row['raw_black_margin'])}]"
    return (
        header
        + "".join(
            f";{BLACK_WHITE[i % 2]}[{point(m)}]" for i, m in enumerate(row["moves"])
        )
        + ")\n"
    )


def run(root, output, kata, gnu):
    ref = load(root)
    output.mkdir(parents=True, exist_ok=True)
    for seed in SEEDS:
        for challenge in ("gnu", "kata32"):
            for first in (True, False):
                file = output / f"{challenge}-{seed}-{'b' if first else 'w'}.json"
                if file.exists():
                    row = json.loads(file.read_bytes())
                else:
                    peers = [challenge, CONTROL] if first else [CONTROL, challenge]
                    row = play(root, ref, peers, seed, kata, gnu)
                    file.write_text(json.dumps(row, separators=(",", ":")) + "\n")
                file.with_suffix(".sgf").write_text(sgf(row))
                print(
                    file.stem,
                    len(row["moves"]),
                    row["winner"],
                    row.get("engine_scores"),
                    row["genmove_seconds"],
                    flush=True,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--kata", default="katago")
    p.add_argument("--gnu", default="gnugo")
    run(**vars(p.parse_args()))
