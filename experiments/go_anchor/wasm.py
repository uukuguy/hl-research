"""Build the public board module without a host or neural dependencies."""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

EXPORTS = "reset position allowed features width terminal turn area takes study play reason rank_moves best"


def build(out):
    cmd = [
        sys.executable,
        "-m",
        "ziglang",
        "cc",
        "-target",
        "wasm32-freestanding",
        "-std=c11",
        "-O3",
        "-ffp-contract=off",
        "-nostdlib",
        "-Wl,--no-entry",
        "-Wl,--export-memory",
        "-Wl,--strip-all",
    ]
    cmd += ["-Wl,--export=" + name for name in EXPORTS.split()]
    subprocess.run(
        [*cmd, "board.c", "-o", out], check=True, cwd=Path(__file__).resolve().parent
    )
    content = out.read_bytes()
    print(len(content), hashlib.sha256(content).hexdigest(), out.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    build(p.parse_args().out.resolve())
