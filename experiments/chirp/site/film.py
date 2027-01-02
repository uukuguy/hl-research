"""Render a data-driven 64 s film. Sensor audio and sonifications only."""

import argparse
import base64
import json
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright
from scipy.signal import resample_poly

SITE = Path(__file__).resolve().parent
FPS = 24
SECONDS = 64
AUDIO = 48000


def audio(segments):
    track = np.zeros(SECONDS * AUDIO)
    for start, data, gain in segments:
        x = resample_poly(data, 375, 16)
        x /= max(1e-8, abs(x).max())
        edge = np.arange(len(x)) / (0.060 * AUDIO)
        x *= np.clip(np.minimum(edge, edge[::-1]), 0, 1)
        begin = round(start * AUDIO)
        track[begin : begin + len(x)] += gain * x
    if abs(track).max() >= 1:
        raise ValueError("audio overload")
    with wave.open("sensors.wav", "wb") as f:
        f.setparams((1, 2, AUDIO, 0, "NONE", "not compressed"))
        f.writeframes(np.round(track * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    cli = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),
            args=["--disable-gpu", "--disable-webgl"],
        )
        page = browser.new_page(offline=True)
        page.set_content(Path("HL-Chirp.html").read_text())
        page.add_script_tag(content=(SITE / "film.js").read_text())
        matrix = json.loads((SITE.parent / "evidence/teacher.json").read_bytes())[
            "intervention"
        ]["scores"]
        sky = "data:image/webp;base64," + base64.b64encode(
            Path("sky.webp").read_bytes()
        ).decode("ascii")
        print(page.evaluate("a=>reel.init(a[0],a[1])", [sky, matrix]), flush=True)
        audio(page.evaluate("()=>reel.samples()"))

        def frame(t):
            raw = page.evaluate(
                "t=>reel.render(t).toDataURL('image/jpeg',0.95).split(',')[1]", t
            )
            return base64.b64decode(raw)

        if cli.preview:
            for t in [4, 13, 22, 30, 34, 37, 42, 47, 54, 62]:
                Path(f"cut{t}.jpg").write_bytes(frame(t))
        else:
            args = [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "image2pipe",
                "-framerate",
                str(FPS),
                "-vcodec",
                "mjpeg",
                "-i",
                "-",
                "-i",
                "sensors.wav",
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-crf",
                "17",
                "-threads",
                "3",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                "-metadata",
                "title=听见黑洞 · Heuristic Learning 01",
                "-metadata",
                "comment=GWOSC H1/L1 · CC BY 4.0 · processed sensor excerpts and analytic sonification",
                "HL-Chirp.mp4",
            ]
            proc = subprocess.Popen(args, stdin=subprocess.PIPE)
            try:
                for i in range(SECONDS * FPS):
                    proc.stdin.write(frame(i / FPS))
                    if i % 120 == 0:
                        print(i, "/", SECONDS * FPS, flush=True)
            finally:
                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError("encoding failed")
        browser.close()


if __name__ == "__main__":
    main()
