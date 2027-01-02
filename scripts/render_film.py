"""Typeset the silent demonstration from the 201 original Blender renders."""

import argparse
import base64
import json
import shutil
import subprocess
from pathlib import Path

from build import STUDY, WEB
from playwright.sync_api import sync_playwright
from render_print import html

# One 25 fps video frame per 10 ms physics step, with explicit pauses.
PAUSES = {0: 34, 30: 22, 41: 35, 51: 15, 60: 44, 200: 49}


def export(frames, output, chromium, proofs=False):
    states = json.loads((STUDY / "trace.json").read_bytes())["frames"]
    if len(states) != 201 or not all(item[2] for item in states[-50:]):
        raise ValueError("Check trial and scoring before publishing")
    if not proofs and output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    player = (WEB / "tracer.mjs").read_text().replace("export function", "function")
    playhead = (WEB / "film.mjs").read_text()
    with sync_playwright() as runner:
        browser = runner.chromium.launch(
            executable_path=chromium, args=["--disable-gpu"]
        )
        page = browser.new_page(
            offline=True,
            reduced_motion="reduce",
            viewport={"width": 1920, "height": 1080},
        )
        page.set_content(html("film"))
        page.evaluate("document.fonts.ready")
        page.evaluate(
            "() => {"
            + player
            + """
          const rig = document.getElementById("rig");
          rig.classList.remove("overlap");
          window.track=penTrajectory(rig);
        """
            + playhead
            + "\nwindow.paint=writeShot;}"
        )

        def shot(i):
            picture = base64.b64encode((frames / f"p-{i}.png").read_bytes()).decode()
            page.evaluate(
                "([photo,tick,row])=>paint(photo,tick,row)", [picture, i, states[i]]
            )
            return page.screenshot(animations="disabled")

        if proofs:
            page.set_viewport_size({"width": 960, "height": 540})
            for i in (*PAUSES, 61, 175):
                (output.parent / f"proof-{i}.png").write_bytes(shot(i))
        else:
            cmd = [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "image2pipe",
                "-framerate",
                "25",
                "-c:v",
                "png",
                "-i",
                "pipe:0",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-threads",
                "4",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-n",
                str(output),
            ]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
                for i in range(len(states)):
                    frame = shot(i)
                    for _ in range(1 + PAUSES.get(i, 0)):
                        encoder.stdin.write(frame)
                    if i % 50 == 0:
                        print(f"Rendered through step {i}", flush=True)
                encoder.stdin.close()
                if encoder.wait():
                    raise RuntimeError("Video encoding failed")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "frames", type=Path, help="Directory containing p-0.png through p-200.png"
    )
    parser.add_argument("output", type=Path, help="New MP4 path")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument(
        "--proofs",
        action="store_true",
        help="Output eight layout checks beside the requested file",
    )
    args = parser.parse_args()
    export(args.frames, args.output, args.chromium, args.proofs)
