"""Render the repository cover and episode 00 poster from local HTML."""

import argparse
import base64
import re
import shutil
from pathlib import Path

from build import WEB, include
from playwright.sync_api import sync_playwright


def html(source):
    template = (WEB / f"{source}.html").read_text()
    if source in ("trajectory", "film"):
        template = include(template, "COMPOSITION", "composition.html")

    def embed_asset(match):
        asset = WEB / match[0]
        mime = "image/webp" if asset.suffix == ".webp" else "font/woff2"
        return f"data:{mime};base64," + base64.b64encode(asset.read_bytes()).decode()

    doc = re.sub(
        r'<link rel="stylesheet" href="([\w-]+\.css)"\s*/?>',
        lambda m: "<style>" + (WEB / m[1]).read_text() + "</style>",
        template,
    )
    return re.sub(
        r"assets/(?:fonts/[\w-]+\.woff2|(?:adroit/)?\w+\.webp)", embed_asset, doc
    )


def render(output: Path, chromium: str | None):
    with sync_playwright() as runner:
        browser = runner.chromium.launch(
            executable_path=chromium, args=["--disable-gpu"]
        )
        page = browser.new_page(offline=True, reduced_motion="reduce")
        output.mkdir(exist_ok=True, parents=True)
        for source, name, width in [
            ("cover", "cover.jpg", 1600),
            ("trajectory", "three-poses.png", 2560),
            ("poster", "alignment.png", 2560),
        ]:
            page.set_viewport_size({"width": width, "height": width * 9 // 16})
            page.set_content(html(source))
            page.evaluate("document.fonts.ready")
            if not page.evaluate(
                "Array.from(document.images, i=>i.naturalWidth).every(Boolean)"
            ):
                raise RuntimeError(f"Missing images for {source}")
            opts = {"quality": 94} if name.endswith(".jpg") else {}
            page.screenshot(path=output / name, animations="disabled", **opts)
            print(output / name)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    options = parser.parse_args()
    render(options.out, options.chromium)
