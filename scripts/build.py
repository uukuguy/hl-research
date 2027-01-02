"""Build the public site with the standard library. Copy only reviewed assets."""

import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
import re
import shutil
from pathlib import Path

if __package__:
    from . import labpack, programs
else:
    import labpack
    import programs

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "showcase"
EXPERIMENTS = ROOT / "experiments"
STUDY = EXPERIMENTS / "adroit_study"
ATLAS = EXPERIMENTS / "atlas"
ASSETS = [
    "assets/hl.svg",
    "assets/pen.webp",
    "assets/sky.webp",
    "assets/flight.webp",
    "assets/films/HL-Flight.mp4",
    "assets/adroit/0.webp",
    "assets/adroit/30.webp",
    "assets/adroit/200.webp",
    "assets/adroit/alignment.webp",
    "assets/adroit/alignment.png",
    "assets/adroit/p0.webp",
    "assets/adroit/p30.webp",
    "assets/adroit/three-poses.png",
    "assets/films/HL-Adroit.mp4",
    "assets/films/HL-Alignment.mp4",
    "assets/films/HL-Season-01.pdf",
    "assets/films/HL-Atlas.pdf",
    "assets/films/HL-Chirp.pdf",
    "assets/films/HL-Chirp.mp4",
    "composition.css",
    "landing.css",
    "main.mjs",
    "source.css",
    "source-view.mjs",
    "programs.css",
    "programs.mjs",
    "tracer.mjs",
    "season.mjs",
    "drawing.mjs",
    "poster.css",
    "sequence.css",
    "404.html",
] + [
    f"assets/fonts/{family}{suffix}"
    for family in ("manrope", "space-grotesk", "plex")
    for suffix in (".woff2", "-LICENSE.txt")
]
DOMAIN = "https://heuristic-learning.vercel.app"


def read(path):
    return json.loads(path.read_bytes())


def checked(data, sha):
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Unexpected binary. Check source release.")
    return data


def evidence():
    offsets = {name: {} for name in ("hold", "blind", "robust")}
    with gzip.open(ATLAS / "results/generalize/episodes.jsonl.gz", "rt") as rows:
        for line in rows:
            row = json.loads(line)
            if row["mode"] == "offset" and row["method"] in offsets:
                dest = offsets[row["method"]]
                if row["seed"] in dest:
                    raise ValueError("Duplicate trial")
                dest[row["seed"]] = int(row["held"])
    keys = sorted(offsets["blind"])
    if any(sorted(by_seed) != keys for by_seed in offsets.values()):
        raise ValueError("The offset trials are not paired")
    series = {k: [v[t] for t in keys] for k, v in offsets.items()}
    changes = [b - a for a, b in zip(series["blind"], series["robust"], strict=True)]
    if (
        len(keys),
        *[sum(series[k]) for k in offsets],
        changes.count(1),
        changes.count(-1),
    ) != (384, 268, 339, 371, 36, 4):
        raise ValueError("Adroit prose requires review")
    r = read(EXPERIMENTS / "chirp/evidence/transfer-summary.json")["combined"]["cal"]
    metrics = {
        m: [r[name][m] for name in ("cnn", "relative", "relative_physics")]
        for m in ("wins", "timed_trigger", "false")
    }
    if metrics != {
        "wins": [110, 118, 126],
        "timed_trigger": [75, 106, 112],
        "false": [5, 13, 8],
    }:
        raise ValueError("CHIRP prose requires review")
    trace = read(STUDY / "trace.json")["frames"]
    if len(trace) != 201 or any(
        bool(t[2]) != (41 <= i <= 43 or i >= 61) for i, t in enumerate(trace)
    ):
        raise ValueError("Trace changed")
    if [round(trace[t][0], 2) for t in (0, 30, 200)] != [89.95, 49.41, 2.84]:
        raise ValueError("Review the measured angles printed on the posters")
    return {"series": series, "metrics": metrics, "trace": trace}


def trajectory_markup():
    cap = read(STUDY / "trace.json")["cap"]
    if len(cap) != 201 or any(not (0 <= x <= 800 and 0 <= y <= 600) for x, y in cap):
        raise ValueError("Unexpected trajectory projection")
    milestones = [cap[i] for i in [0, 30, 200]]
    if milestones != [[508.297, 179.881], [616.725, 147.951], [363.685, 117.534]]:
        raise ValueError("Check the time label positions against the new scene")
    return " ".join(f"{x},{y}" for x, y in cap)


def include(html, slot, src):
    marker = "<!-- " + slot + " -->"
    if html.count(marker) != 1:
        raise ValueError(marker)
    part = (WEB / src).read_text()
    if src == "composition.html":
        part = part.replace("__CAP_TRACK__", trajectory_markup())
    return html.replace(marker, part)


def headers(out):
    """Only each reviewed inline script is allowed in its respective lab."""
    config = read(WEB / "vercel.json")
    for lab in ("hand", "chirp", "exam", *labpack.LABS):
        path = f"lab/{lab}.html"
        contents = (out / path).read_text()
        scripts = re.findall(
            r'<script(?: type="module")?>(.*?)</script>', contents, re.DOTALL
        )
        if len(scripts) != 1:
            raise ValueError(f"Check inline scripts in {lab}")
        digest = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode(
            "ascii"
        )
        # The official MuJoCo JS binding constructs invokers dynamically.
        # The detector needs WebAssembly compilation only.
        capability = {
            "hand": " 'unsafe-eval'",
            "chirp": " 'wasm-unsafe-eval'",
            "exam": "",
            "speech": "",
            "cyclone": "",
            "go": " 'wasm-unsafe-eval'",
            "flight": " 'wasm-unsafe-eval'",
            "stereo": " 'wasm-unsafe-eval'",
        }[lab]
        resources = (
            "font-src data:; "
            if lab in ("exam", "flight", "cyclone", "go")
            else "font-src data:; worker-src blob:; "
            if lab in ("stereo", "speech")
            else "worker-src blob:; media-src blob:; "
        )
        csp = (
            f"default-src 'none'; script-src 'sha256-{digest}'{capability}; "
            f"{resources}style-src 'unsafe-inline'; img-src data:; "
            "connect-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'none'"
        )
        config["headers"].append(
            {
                "source": "/" + path,
                "headers": [{"key": "Content-Security-Policy", "value": csp}],
            }
        )
    (out / "vercel.json").write_text(json.dumps(config, indent=2) + "\n")


def assemble(destination, origin, draft=False):
    if not re.fullmatch(r"https://[a-z0-9.-]+", origin):
        raise ValueError("Origin must be an HTTPS domain without a trailing slash")
    out = destination.resolve()
    if out == ROOT or ROOT in out.parents and out != ROOT / "dist":
        raise ValueError("For in-tree builds, use the dist directory")
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"Build into an empty directory: {out}")
    out.mkdir(exist_ok=True, parents=True)
    for name in ASSETS + (
        [] if draft else ["assets/cover.jpg", "assets/adroit/trajectory.mp4"]
    ):
        target = out / name
        target.parent.mkdir(exist_ok=True, parents=True)
        path = WEB / name
        if path.is_symlink() or not path.resolve().is_relative_to(WEB):
            raise ValueError("No linked assets")
        shutil.copyfile(path, target)
    html = (WEB / "index.html").read_text()
    programs.export(out)
    for slot in ["composition", "chirp", "catalog", "more", "programs"]:
        html = include(html, slot.upper(), slot + ".html")
    (out / "index.html").write_text(html.replace("__BASE__", origin))
    poster = (WEB / "poster.html").read_text()
    trajectory = include(
        (WEB / "trajectory.html").read_text(), "COMPOSITION", "composition.html"
    )
    (out / "poster.html").write_text(poster.replace("__BASE__", origin))
    (out / "trajectory.html").write_text(trajectory.replace("__BASE__", origin))
    data = json.dumps(evidence(), separators=(",", ":"))
    (out / "evidence.mjs").write_text("export default " + data + ";\n")
    (out / "assets/demo").mkdir(exist_ok=True)
    wasm = checked(
        (ATLAS / "artifacts/cpu/hl_tiny.wasm").read_bytes(),
        "96b24bd3af52457c0fbe1fc2553523b1a1c84be32960f373d45acba994e377db",
    )
    if (
        len(wasm) != 432
        or wasm[-240:] != (ATLAS / "artifacts/tiny.bin").read_bytes()[-240:]
    ):
        raise ValueError("Inspect motion packing")
    (out / "assets/demo/hl_tiny.wasm").write_bytes(wasm)
    (out / "lab").mkdir(exist_ok=True)
    adroit = checked(
        gzip.decompress((STUDY / "HL-Adroit.html.gz").read_bytes()),
        "94844f2bc0a945df48e5b78fc3b8a5400d794a517df5aa6418b5cfc6d6a515a3",
    )
    (out / "lab/hand.html").write_bytes(adroit)
    for name, directory in (("chirp", "chirp_orbit"), ("exam", "exam")):
        spec = importlib.util.spec_from_file_location(
            name, EXPERIMENTS / directory / "build.py"
        )
        lab = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lab)
        lab.write(out / f"lab/{name}.html")
    labpack.publish(out / "lab")
    headers(out)
    print("Output", out, "files", sum(1 for f in out.rglob("*") if f.is_file()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--origin", default=DOMAIN)
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Local layout only: skip large generated preview assets",
    )
    args = parser.parse_args()
    assemble(args.out, args.origin, args.draft)
