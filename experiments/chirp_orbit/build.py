"""Build an offline laboratory from the published CHIRP detectors and eight real backgrounds."""

import argparse
import base64
import gzip
import hashlib
import json
import re
from pathlib import Path

LAB = Path(__file__).resolve().parent
CHIRP = LAB.parent / "chirp"
SITE = CHIRP / "site"
SNAPSHOT = "70b1ef9e154bb7512b9e5784f2fedcc4c056be287659b4e2928962e9e6da90a2"
METHODS = [
    "relative",
    "stable",
    "guard",
    "chirp",
    "joint",
    "relative_physics",
    "pure",
    "relative_reverse",
]


def encode(blob):
    return base64.b64encode(blob).decode("ascii")


def data():
    archive = (LAB / "samples.json.gz").read_bytes()
    if hashlib.sha256(archive).hexdigest() != SNAPSHOT:
        raise ValueError(
            "The data snapshot has changed. Check provenance before rebuilding."
        )
    source = json.loads(gzip.decompress(archive))
    for r in source["examples"]:
        if len(base64.b64decode(r["f32"], validate=True)) != 393216:
            raise ValueError(r["id"])

    def read(name):
        return json.loads((CHIRP / "evidence" / name).read_bytes())

    binaries = {k: (CHIRP / "cpu" / (k + ".wasm")).read_bytes() for k in METHODS}
    source["report"] = {
        "later": read("transfer-summary.json")["combined"],
        "speed": read("timings-all.json")["methods"],
        "first": read("test-summary.json")["methods"]
        | read("test-guard-summary.json")["methods"],
    }
    source["wasm"] = {k: encode(v) for k, v in binaries.items()}
    source["sizes"] = {k: len(v) for k, v in binaries.items()}
    source["code"] = (CHIRP / "cpu/relative.c").read_text()
    source["envelope"] = read("teacher.json")["envelope"]
    note = (CHIRP / "NOTICE.md").read_text().split("## Program")[0]
    source["notice"] = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", note).replace("## ", "")
    return source


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("CHIRP template mismatch: " + old)
    return text.replace(old, new)


def page():
    html = (SITE / "index.html").read_text()
    for old, new in [
        ("听见黑洞 · 关掉神经网络之后 01", "听见黑洞 · Heuristic Learning 01"),
        ("关掉神经网络之后　/　01", "HEURISTIC LEARNING　 /　 01"),
        (
            '<button data-tab="lab" class="active">实验台</button>',
            '<button data-tab="orbit" class="active">双星实验</button><button data-tab="lab">实测档案</button>',
        ),
        (
            '<section id="lab" class="tab">',
            (LAB / "orbit.html").read_text()
            + '\n<section id="lab" class="tab" hidden>',
        ),
        (
            "<h1>听见黑洞</h1>\n      <p>两座",
            '<h2 class="archives">观测档案</h2>\n      <p>两座',
        ),
        (
            "只用 <strong>3,642 字节</strong>的程序，找到双黑洞合并的瞬间。",
            "用 <strong>3,642 字节</strong>的程序，尝试找到合并时刻。",
        ),
    ]:
        html = replace(html, old, new)
    sky = LAB.parents[1] / "showcase/assets/sky.webp"
    css = (
        replace(
            (SITE / "style.css").read_text(),
            "__SKY__",
            "data:image/webp;base64," + encode(sky.read_bytes()),
        )
        + "\n"
        + (LAB / "orbit.css").read_text()
    )
    signal = replace(
        (SITE / "signal.js").read_text(),
        "['hear','tone']",
        "['hear','tone','chirpAudio','mixAudio']",
    )
    signal = replace(
        signal,
        "document.getElementById('timecap').textContent",
        "document.getElementById(document.getElementById('orbit').hidden?'timecap':'orbitTip').textContent",
    )
    ui = replace(
        (SITE / "ui.js").read_text(),
        "setTimeout(render,90)",
        "setTimeout(()=>{if(!$('lab').hidden)render()},90)",
    )
    ui = replace(
        ui,
        "elapsed=performance.now()-t0;\n  render();",
        "elapsed=performance.now()-t0;\n  if(!$('lab').hidden)render();",
    )
    core = replace(
        (LAB / "binary.mjs").read_text(), "export const Binary", "const Binary"
    )
    js = "\n".join(
        [
            signal,
            ui,
            core,
            (LAB / "scene.js").read_text(),
            (LAB / "charts.js").read_text(),
            (LAB / "orbit.js").read_text(),
        ]
    )
    if "</script" in js:
        raise ValueError("Unsafe script delimiter")
    payload = json.dumps(data(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return replace(
        replace(replace(html, "/* SKIN */", css), "/* CODE */", js),
        "__PAYLOAD__",
        payload,
    )


def write(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(page().encode())
    print(path, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "out", type=Path, nargs="?", default=Path("HL-Chirp-Orbit.html")
    )
    write(parser.parse_args().out)
