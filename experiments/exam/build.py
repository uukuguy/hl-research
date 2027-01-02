"""Bundle the exam study into a self-contained static HTML page."""

import base64
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / "showcase/assets/fonts"


def read(name):
    return (HERE / name).read_text()


def feedback_script():
    spec = importlib.util.spec_from_file_location(
        "sensitivity", HERE / "sensitivity.py"
    )
    analysis = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(analysis)
    return analysis.replay_source()


def make_page():
    records = json.loads(read("result.json"))
    for name, expected in records["inputs"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Evidence changed in {name}")
    stages = read("stages.js")
    if (
        stages.split("function stage2(")[-1]
        != read("policy.mjs").split("export function solve(")[-1]
    ):
        raise ValueError("Independent executable differs from interactive policy")
    css = read("lab.css")
    for slot, name in [("SPACE", "space-grotesk"), ("PLEX", "plex")]:
        data = base64.b64encode((FONTS / (name + ".woff2")).read_bytes()).decode()
        css = css.replace("__" + slot + "__", "data:font/woff2;base64," + data)
        notice = (FONTS / (name + "-LICENSE.txt")).read_text()
        css += "\n/* " + notice.replace("*/", "* /") + " */\n"
    visual = {k: records[k] for k in ["question", "totals"]}
    visual["cases"] = [c for c in records["cases"] if c["split"] == "question"]
    app = read("lab.js").replace(
        "__RECORDS__", json.dumps(visual, separators=(",", ":"))
    )
    return (
        read("lab.html")
        .replace("__STYLES__", css)
        .replace("__PROGRAMS__", stages)
        .replace("__LEARN__", feedback_script())
        .replace("__APP__", app)
    )


def write(target):
    target.write_bytes(make_page().encode("utf-8"))


if __name__ == "__main__":
    import sys

    write(Path(sys.argv[1]))
