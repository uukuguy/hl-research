"""Measure the public example pairs in separate Linux processes."""

import argparse
import json
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

from evaluate import PUBLIC_CASES, RANGE
from native import Native, compile_lib, digest, pair


def single(root, work, name, method):
    if method == "matcher":
        views = pair(root / "eth3d" / name)
        response = Native(work / "matcher.so").run(views, RANGE)
        return {
            "threads": 1,
            "seconds": response["seconds"],
            "workspace": response["bytes"],
        }
    import teacher

    with tempfile.TemporaryDirectory(dir=work) as scratch:
        p = Path(scratch)
        (p / name).symlink_to(
            (root / "eth3d" / name).resolve(), target_is_directory=True
        )
        teacher.run(root, p, p / "neural", 3)
        rec = json.loads((p / "neural" / (name + ".json")).read_bytes())
        assert digest(root / "neural/test" / (name + ".npy")) == rec["sha256"]
        return rec


def run(root, work):
    work.mkdir(exist_ok=True, parents=True)
    compile_lib(work / "matcher.so")
    rows = []
    for name in PUBLIC_CASES:
        row = {"scene": name}
        for method in ("matcher", "network"):
            out = subprocess.check_output(
                [
                    sys.executable,
                    __file__,
                    root,
                    work,
                    "--method",
                    method,
                    "--name",
                    name,
                ]
            )
            row[method] = json.loads(out.splitlines()[-1])
            print(
                name,
                method,
                round(row[method]["seconds"], 3),
                row[method]["process_kib"],
                flush=True,
            )
        rows.append(row)
    (work / "profile.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--method", choices=("network", "matcher"))
    p.add_argument("--name", choices=PUBLIC_CASES)
    args = p.parse_args()
    if args.method:
        result = single(**vars(args))
        result["process_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(result))
    else:
        run(args.root, args.work)
