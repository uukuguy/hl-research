"""A local-only Chromium test. No server, account or external resource."""

import hashlib
import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(os.environ["ATLAS_STORAGE"])


def run(path, thorough=True):
    with sync_playwright() as api:
        browser = api.chromium.launch(
            headless=True,
            executable_path=shutil.which("chromium"),
            args=["--disable-gpu", "--disable-webgl", "--disable-background-networking"],
        )
        context = browser.new_context(
            offline=True,
            viewport={"width": 1365, "height": 1024},
            reduced_motion="reduce",
            accept_downloads=True,
        )
        errors = []
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda e: print("console", e.type, e.text[:250], flush=True))
        page.on(
            "request",
            lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None,
        )
        page.set_default_timeout(30000)
        # Test the bytes in a blank, isolated document. No local filesystem
        # access, navigation, browser profile or special URL permission required.
        page.set_content(path.read_text())

        def wait():
            page.wait_for_function(
                "document.querySelector('#status').classList.contains('miss')||document.querySelector('#busy').hidden && !document.querySelector('#scrub').disabled"
            )
            status = page.locator("#status").inner_text()
            if "失败" in status:
                raise RuntimeError(page.locator("#busy").inner_text())
            held = page.locator("#held").inner_text()
            print(
                page.locator("#method").input_value(),
                status,
                held,
                page.locator("#angle").inner_text(),
                page.locator("#gap").inner_text(),
                flush=True,
            )
            return held

        try:
            assert "50 / 50" in wait()
            page.screenshot(path=OUT / "desktop.png", full_page=True)
            if not thorough:
                return
            page.click("#example")
            assert "未通过" in page.locator("#result").inner_text() or "0 / 50" in wait()
            assert "未通过" in page.locator("#result").inner_text()
            page.screenshot(path=OUT / "fail.png")
            page.click("#compare")
            assert "50 / 50" in wait()
            if page.locator("#offsetRow").is_visible():
                page.click("#offsetRow .switch")
                wait()
                page.click("#example")
                assert "0 / 50" in wait()
                page.click("#compare")
                assert "50 / 50" in wait()
                page.screenshot(path=OUT / "shift.png")
                page.click("#offsetRow .switch")
                wait()
            for name in ("shield", "tiny", "feedback", "hold", "graph", "robust", "reflex"):
                if not (OUT / f"cpu/hl_{name}.wasm").exists():
                    continue
                page.select_option("#method", name)
                wait()
                with page.expect_download() as dl:
                    page.click("#save")
                downloaded = dl.value
                assert downloaded.suggested_filename == f"hl_{name}.wasm"
                assert downloaded.path().read_bytes() == (OUT / f"cpu/hl_{name}.wasm").read_bytes()
            page.click("#multi")
            assert "20" in wait()
            page.screenshot(path=OUT / "multi.png")
            if page.locator("#method option[value=reflex]").count():
                page.click("#example")
                assert "20/20 · 20/20 · 0/20" in wait()
                page.click("#compare")
                assert "20/20 · 20/20 · 20/20" in wait()
                page.screenshot(path=OUT / "corrected.png")
            page.click("#compare")
            wait()
            page.click("#random")
            wait()
            page.click("#single")
            wait()
            page.locator("#map").click(position={"x": 20, "y": 12})
            wait()
            page.locator("#beta").fill("0.25")
            page.locator("#beta").press("Enter")
            wait()
            assert page.locator("#beta").input_value() == "0.25"
            page.locator("#scrub").focus()
            page.keyboard.press("Home")
            assert page.locator("#scrub").input_value() == "0"
            page.locator("#playButton").click()
            page.wait_for_function("Number(document.querySelector('#scrub').value)>5")
            page.locator("#playButton").click()
            for w, h in [(1024, 860), (768, 980), (390, 844), (320, 690)]:
                page.set_viewport_size({"width": w, "height": h})
                page.screenshot(path=OUT / f"desktop-{w}.png", full_page=w == 390)
                width = page.evaluate("document.documentElement.scrollWidth")
                assert width <= w, (w, width)
            assert not errors, errors
            print("PASS", path.name, hashlib.sha256(path.read_bytes()).hexdigest())
        except Exception:
            print("errors", errors)
            page.screenshot(path=OUT / "test-error.png")
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--quick" not in sys.argv)
