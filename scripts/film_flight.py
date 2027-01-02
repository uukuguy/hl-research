"""Re-render the silent 25 fps Flightmare short. Requires Playwright, Chromium and ffmpeg."""

import argparse
import base64
import math
import shutil
import subprocess
from pathlib import Path

from labpack import render
from playwright.sync_api import sync_playwright


def film(work, out, chromium, smoke=False):
    work.mkdir(parents=True, exist_ok=True)
    html = render("flight", movie=True)
    html = (
        html[: html.index("<body>")]
        + """<body style="margin:0">
    <canvas id="world" style="width:1600px;height:900px"></canvas>
    <canvas id="movie" width="1600" height="900"></canvas>
    """
        + html[html.index('<script type="module">') :]
    )
    with sync_playwright() as api:
        browser = api.chromium.launch(
            executable_path=chromium,
            args=[
                "--enable-unsafe-swiftshader",
                "--use-angle=swiftshader",
                "--disable-dev-shm-usage",
            ],
        )
        page = browser.new_page(offline=True, viewport={"width": 1600, "height": 900})
        page.on("pageerror", lambda e: print(str(e)[:280], flush=True))
        page.set_content(html)
        page.wait_for_function(
            "Number.isFinite(window.movie?.duration)", timeout=120000
        )
        n = math.ceil(page.evaluate("movie.duration") * 25)
        print(n, "frames", flush=True)
        for frame in [24, 102, 177, 302, 372, 507, 670] if smoke else range(n):
            target = work / f"flight-{frame:05d}.jpg"
            if target.exists():
                continue
            data = page.evaluate("(t)=>movie.frame(t)", frame / 25)
            target.write_bytes(base64.b64decode(data))
            if frame % 25 == 0 or smoke:
                print(frame, flush=True)
        browser.close()
    if not smoke:
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-framerate",
                "25",
                "-i",
                str(work / "flight-%05d.jpg"),
                "-frames:v",
                str(n),
                "-an",
                "-c:v",
                "libx264",
                "-threads",
                "3",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out),
            ],
            check=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "work", type=Path, help="use a clean directory when changing the storyboard"
    )
    p.add_argument("out", type=Path)
    p.add_argument("--chromium", default=shutil.which("chromium"))
    p.add_argument("--smoke", action="store_true")
    film(**vars(p.parse_args()))
