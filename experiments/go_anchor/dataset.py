"""Build candidate matrices in move order, independent of the neural runtime."""

import argparse
import ctypes as C
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from play import load
from probe import PANELS

HERE = Path(__file__).resolve().parent
FEATURES = re.findall(
    r"\b[A-Z][A-Z0-9_]+\b",
    (HERE / "features.h")
    .read_text()
    .split("enum Feature {")[1]
    .split("FEATURE_COUNT")[0],
)
MOVES = np.arange(362, dtype=np.uint16)


class Player:
    def __init__(self, work, policy=""):
        so = work / ((policy or "train") + ".so")
        args = [
            "cc",
            "-std=c11",
            "-O3",
            "-ffp-contract=off",
            "-shared",
            "-fPIC",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-o",
            so,
            HERE / "board.c",
        ]
        if not policy:
            args.append("-DTRAINING")
        elif policy != "policy":
            args += ['-DHEADER_NAME="' + policy + '.h"', "-I", work]
        subprocess.run(args, check=True)
        self.lib = C.CDLL(str(so.absolute()))
        assert self.lib.width() == len(FEATURES)
        for name in ("position", "features", "allowed", "rank_moves"):
            getattr(self.lib, name).restype = C.c_void_p
        self.lib.reset()
        self.allowed = np.ctypeslib.as_array(
            (C.c_uint8 * 362).from_address(self.lib.allowed())
        ).view(bool)
        self.features = np.ctypeslib.as_array(
            (C.c_uint8 * (362 * len(FEATURES))).from_address(self.lib.features())
        ).reshape(362, -1)
        self.scores = np.ctypeslib.as_array(
            (C.c_float * 362).from_address(self.lib.rank_moves(0))
        )

    def key(self, t):
        return C.string_at(self.lib.position(), 361) + bytes([t % 2])

    def check(self, b):
        assert self.lib.turn() == b.ply
        u = np.frombuffer(self.key(b.ply)[:-1], dtype="u1")
        assert b.stones == tuple(
            int.from_bytes(np.packbits(u == i, bitorder="little"), "little")
            for i in (1, 2)
        )
        assert b.area() == (self.lib.area(1), self.lib.area(2))
        assert self.lib.terminal() == (b.passes >= 2 or b.ply >= 1536)


def paths(work, panel):
    first, n = PANELS[panel]
    for i in range(first, first + n):
        yield work / f"{panel}-{i}.npz"


def matrix(root, work, panel):
    ref = load(root)
    player = Player(work)
    omit = set()
    for earlier in PANELS:
        if earlier == panel:
            break
        for file in paths(work, earlier):
            player.lib.reset()
            with np.load(file) as d:
                for t, m in enumerate(d["action"]):
                    omit.add(player.key(t))
                    assert player.lib.play(int(m))

    # Readers can hold memory maps for several minutes. Never truncate a
    # mapped file, even if a rerun would produce identical bytes.
    with tempfile.TemporaryDirectory(dir=work) as staging:
        build(player, ref, work, panel, omit, Path(staging))
        for ext in (".u8", ".f32", ".i16", "-rows.npy"):
            (Path(staging) / (panel + ext)).replace(work / (panel + ext))


def build(player, ref, work, panel, omit, out):
    rows = []
    masked = []
    with (
        (out / (panel + ".u8")).open("wb") as xf,
        (out / (panel + ".f32")).open("wb") as yf,
        (out / (panel + ".i16")).open("wb") as mf,
    ):
        for i, file in enumerate(paths(work, panel)):
            player.lib.reset()
            board = ref.Board()
            with np.load(file) as d:
                actions, soft = d["action"], d["soft"]
            for t, (m, p) in enumerate(zip(actions, soft, strict=True)):
                player.lib.study()
                if t % 37 == 0:
                    player.check(board)
                allowed = player.allowed
                key = player.key(t)
                masked.append(float(p[~allowed].sum()))
                if key not in omit:
                    legal = p[allowed]
                    assert legal.sum() > 0 and p[m] > 0
                    player.features[allowed].tofile(xf)
                    (legal / legal.sum()).tofile(yf)
                    MOVES[allowed].tofile(mf)
                    rows.append((i, t, len(legal)))
                assert player.lib.play(int(m))
                board.play(int(m))
            player.check(board)
    np.save(out / (panel + "-rows.npy"), np.array(rows, dtype=np.int32))
    print(
        panel,
        len(rows),
        "removed",
        len(masked) - len(rows),
        "candidates",
        sum(r[2] for r in rows),
        "illegal mass mean, max",
        np.mean(masked),
        max(masked),
        flush=True,
    )


def read(work, panel):
    games, plies, sizes = np.load(work / (panel + "-rows.npy")).T
    X = np.memmap(
        work / (panel + ".u8"),
        mode="r",
        dtype=np.uint8,
        shape=(int(sizes.sum()), len(FEATURES)),
    )
    y = np.memmap(work / (panel + ".f32"), mode="r", dtype=np.float32)
    ids = np.memmap(work / (panel + ".i16"), mode="r", dtype=np.uint16)
    assert len(X) == len(y) == len(ids)
    return X, y, ids, games, plies, sizes


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("panel", choices=PANELS)
    matrix(**vars(p.parse_args()))
