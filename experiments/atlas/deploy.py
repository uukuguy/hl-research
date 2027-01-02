"""Rehydrate public experiment artifacts without running any search. Standard library only."""

import argparse
import gzip
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from audit import ROOT, STORE, check, digest

sys.path.insert(0, str(ROOT / "hand"))
import export_c

URLS = {
    "dapg": (
        "pen-v0.pickle",
        "https://raw.githubusercontent.com/aravindr93/hand_dapg/9a1de23df6574e1b94e1da742e3326eb1f61c013/dapg/policies/pen-v0.pickle",
        "061dba4907a76b83139ae5a8d0809faa9774dd028d12ce869036b620bd728740",
    ),
    "expert": (
        "expert.hdf5",
        "https://huggingface.co/datasets/farama-minari/D4RL/resolve/main/pen/expert-v2/data/main_data.hdf5",
        "5f529c204ca187cf7f1bd1335a366247f006fb6d09114f8ac1a58d997970667d",
    ),
    "mitdb": (
        "mitzip",
        "https://physionet.org/static/published-projects/mitdb/mit-bih-arrhythmia-database-1.0.0.zip",
        "47b26926927c11bd9174154d367c811afc1b186f650f8a205931ca8c520f0a87",
    ),
    "nstdb": (
        "nstdb.checked.zip",
        "https://physionet.org/static/published-projects/nstdb/mit-bih-noise-stress-test-database-1.0.0.zip",
        "14a38a740c0a5f80eeec7e4352d7e0569cb3ca9692f7d0360b19342e1fa25332",
    ),
}


def install(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(
                f"Refusing to overwrite different local file {path}. Use an empty ATLAS_STORAGE."
            )
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as f:
        f.write(data)


def fetch(name, folder=STORE):
    file, url, sha = URLS[name]
    dest = folder / "sets" / file
    if dest.exists():
        if digest(dest) != sha:
            raise ValueError("File has unexpected digest: " + file)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path = Path(tmp) / "download"
        subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--proto",
                "=https",
                "--max-time",
                "600",
                "--output",
                str(path),
                url,
            ],
            check=True,
        )
        if digest(path) != sha:
            raise ValueError("Unexpected download: " + file)
        os.link(path, dest)
    print("Verified", file, sha)


def materialize(folder=STORE):
    bundled = ROOT / "artifacts"
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp)
        for p in sorted(bundled.rglob("*")):
            if not p.is_file():
                continue
            target = stage / p.relative_to(bundled)
            raw = p.read_bytes()
            if p.name.endswith(".txt.gz"):
                target = target.with_suffix("")
                raw = gzip.decompress(raw)
            install(target, raw)
        for kind in ("tiny", "shield", "hold", "graph", "feedback"):
            export_c.generate(kind, stage)
        sys.path.insert(0, str(ROOT / "generalize"))
        if (stage / "robust.bin").exists():
            import make

            make.emit("robust", stage)
        if (stage / "wrist.json").exists():
            import make

            sys.path.insert(0, str(ROOT / "reflex"))
            import embed

            install(stage / "reflex.bin", (stage / "plan.bin").read_bytes())
            make.emit("reflex", stage, embed.template(stage))
        for path in sorted((ROOT / "freeze").glob("*.json")):
            meta = json.loads(path.read_text())
            for name, expected in meta["source"].items():
                if digest(ROOT / name) != expected:
                    raise ValueError("Source changed: " + name)
            for name, expected in meta["artifact"].items():
                if name.startswith("sets/") or (name.startswith("m4-") and name.endswith(".npy")):
                    continue
                if digest(stage / name) != expected:
                    raise ValueError("Unexpected artifact: " + name)
        paths = [p for p in stage.rglob("*") if p.is_file()]
        for p in paths:
            install(folder / p.relative_to(stage), p.read_bytes())
    print("Verified unpacked files", len(paths))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", nargs="+", choices=list(URLS), default=())
    parser.add_argument(
        "--check",
        nargs="+",
        default=(),
        help="also verify all external files of a freeze, e.g. adroit-v1",
    )
    args = parser.parse_args()
    materialize()
    for key in args.fetch:
        fetch(key)
    for key in args.check:
        check(key)
        print("Verified lock", key)
