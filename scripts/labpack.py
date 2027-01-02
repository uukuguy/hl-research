"""A strict list of offline studies. No remote assets, fetches or extra runtimes."""

import base64
import gzip
import json
import re
from hashlib import sha256
from pathlib import Path

if __package__:
    from . import programs
else:
    import programs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FONTS = ROOT / "showcase/assets/fonts"
LABS = ("flight", "stereo", "speech", "cyclone", "go")
PINS = {
    "go/board.wasm": "b6cddda6be18cea5ee2fe0c6ab91cfa6716fc0592a84ebad0f0a9089becc255a",
    "go/questions.json.gz": "9a4e49603b8a4e8664606c14394bcc451f4ab01c54dbb276902e03bbc2eef7e4",
    "cyclone/starts.json.gz": "84b3a050ce1f28e55211a22b2b9fbc08dd017b3721a69375081418d8d036a9df",
    "cyclone/earth.jpg": "dc02ff1dd684546b5dcb9406d8c16bcbeeea520c2cb90524b1bc5c7da78017f4",
    "speech/listening.pcm.gz": "3e8341f3c4d79f3eaebf1e1305527a79c1ed899ef923cdc2c8c4061219fbfb14",
    "stereo/match.wasm": "b2e5e07dc3b5c51dbeb7ee0392b28216eb1f3035ba8786cbe3a39406b77ea43f",
    "stereo/cases.bin.gz": "9c70566f6b31a0440392bc75a4321e49d767a96611864aa3d300ad346715e050",
    "flight/race.wasm": "97347d0e5a8bf019f54a81c35f32ec71b1b723eb5c9057f28e19c28a4b10830d",
    "flight/three.js.gz": "4f918e7b73c7806d4c52d83af461b85e602c5ee46ff7604ed568e77bc8b56561",
}


def data(content):
    return base64.b64encode(content).decode("ascii")


def compact(obj):
    return json.dumps(
        obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", r"\u003c")


def render(name, *, movie=False):
    if name not in LABS:
        raise ValueError(name)
    path = ROOT / "experiments" / ("go_anchor" if name == "go" else name)

    def plain(src):
        f = path / src
        if f.is_symlink() or f.resolve().parent != path:
            raise ValueError(src)
        return f.read_text()

    def binary(src):
        f = path / src
        digest = PINS[name + "/" + src]
        raw = f.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Review the build of {name}/{src}")
        return raw

    fonts = []
    notices = []
    for key, family, weight in (
        ("Manrope", "manrope", "400 800"),
        ("Space", "space-grotesk", "400 700"),
        ("Plex", "plex", "400"),
    ):
        bits = data((FONTS / (family + ".woff2")).read_bytes())
        fonts.append(
            "@font-face{font-family:"
            + key
            + ";font-weight:"
            + weight
            + ";font-display:swap;src:url(data:font/woff2;base64,"
            + bits
            + ") format('woff2')}"
        )
        notices.append((FONTS / (family + "-LICENSE.txt")).read_text())
    script = [(HERE / "labs.mjs").read_text()]
    if name == "flight":
        notices += [
            plain(k + "-LICENSE.txt") for k in ("THREE", "FLIGHTMARE", "RUNTIME")
        ]
        script += [
            gzip.decompress(binary("three.js.gz")).decode(),
            "const raceBytes = unpack('" + data(binary("race.wasm")) + "');",
            programs.flight(),
            plain("race.mjs"),
            plain("draw.mjs"),
            plain("scene.mjs"),
            plain("projection.mjs"),
        ]
    if name == "stereo":
        notices.append(plain("DATA-LICENSE.txt"))
        script += [
            "const caseInfo=" + compact(json.loads(plain("cases.json"))) + ";",
            "const samples64='" + data(binary("cases.bin.gz")) + "';",
            "const stereoBytes=unpack('" + data(binary("match.wasm")) + "');",
            plain("recompute.mjs"),
        ]
    if name == "speech":
        notices.append(plain("DATA-LICENSE.txt"))
        # Worker functions are taken from exactly the files exercised in Node.
        pre, body = plain("filter.mjs").split("// @imports")
        implementation = pre + body.split("// @end")[1]
        worker = "\n".join(
            [plain("voice-core.mjs"), implementation, plain("worker.mjs")]
        )
        script += [
            "const listening=" + compact(json.loads(plain("listening.json"))) + ";",
            "const waves64='" + data(binary("listening.pcm.gz")) + "';",
            "const measures="
            + compact(json.loads(plain("audition.json"))["results"])
            + ";",
            "const v1=" + compact(json.loads(plain("trees.json"))["teacher"]) + ";",
            "const voiceLines=" + compact(json.loads(plain("voice-lines.json"))) + ";",
            "const workerModule="
            + compact(worker.replace("export function ", "function "))
            + ";",
            plain("voice-core.mjs"),
            implementation,
        ]
    if name == "cyclone":
        notices.extend([plain("DATA.txt"), plain("LICENSE-WEATHERNEXT.txt")])
        script += [
            plain("second.mjs"),
            plain("without.mjs"),
            "const removal=" + compact(json.loads(plain("ablation.json"))) + ";",
            plain("path.mjs").replace(
                "export function pathOf(", "function pathOfFirst("
            ),
            plain("sphere.mjs"),
            plain("map.mjs"),
            "const earthTexture='data:image/jpeg;base64,"
            + data(binary("earth.jpg"))
            + "';",
            "const airSample=" + compact(json.loads(plain("global.json"))) + ";",
            "const windowPack='" + data(binary("starts.json.gz")) + "';",
            "const trackTests="
            + compact(json.loads(plain("results-test-second.json")))
            + ";",
            "const firstTest="
            + compact(json.loads(plain("results-test.json"))["methods"]["program"])
            + ";",
        ]
    if name == "go":
        stats = json.loads(plain("test.json"))
        del stats["games_breakdown"]
        script += [
            plain("explain.mjs"),
            plain("paint.mjs"),
            "const goBytes=unpack('" + data(binary("board.wasm")) + "');",
            "const goQuestions='" + data(binary("questions.json.gz")) + "';",
            "const goResults=" + compact(stats) + ";",
            "const omission=" + compact(json.loads(plain("without.json"))) + ";",
            "const goGames=" + compact(json.loads(plain("games.json"))) + ";",
        ]
    extra_css = ""
    if not movie and name in LABS:
        case = {
            "flight": "06",
            "stereo": "02",
            "speech": "03",
            "cyclone": "05",
            "go": "09",
        }[name]
        script.extend(
            [
                (programs.WEB / "source-view.mjs").read_text(),
                "const labSources=" + compact(programs.files(case)) + ";",
            ]
        )
        extra_css = (programs.WEB / "source.css").read_text()
        if name == "stereo":
            script.append("const lineTree=" + compact(programs.stereo_map()) + ";")
    script.append(plain("movie.mjs" if movie else "lab.mjs"))
    body = plain("lab.html")
    intro = (HERE / "labs.css").read_text()
    content = "\n".join(script)
    if re.search(r"</script\b", content, re.IGNORECASE):
        raise ValueError("Inline code must not close its script element")
    for slot, value in (
        ("CSS", "\n".join(fonts + [intro, extra_css, plain("lab.css")])),
        ("SCRIPT", content),
        ("LICENSE", "<!--\n" + "\n".join(notices).replace("-->", "-- >") + "\n-->"),
    ):
        marker = "@@" + slot + "@@"
        if body.count(marker) != 1:
            raise ValueError(marker)
        body = body.replace(marker, value)
    return body


def publish(labs):
    labs.mkdir(exist_ok=True, parents=True)
    for name in LABS:
        (labs / (name + ".html")).write_text(render(name))


if __name__ == "__main__":
    import sys

    publish(Path(sys.argv[1]))
