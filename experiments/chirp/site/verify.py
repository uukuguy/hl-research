"""Hermetic functional tests for the HTML, using only a local browser engine."""

import json
import os
import shutil
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = Path("HL-Chirp.html")


def main():
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        b = p.chromium.launch(
            executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),
            headless=True,
            args=["--disable-gpu", "--disable-webgl", "--mute-audio"],
        )
        ctx = b.new_context(
            offline=True, accept_downloads=True, viewport={"width": 1376, "height": 868}
        )
        errors = []
        t = ctx.new_page()
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.on(
            "request",
            lambda r: (
                errors.append(r.url[:100]) if r.url.startswith(("https:", "http:")) else None
            ),
        )
        t.set_content(HTML.read_text())
        assert "19 ms" in t.locator("#outcome").inner_text()
        checks = t.evaluate("""()=>{
          let checked=0;
          for (const row of DATA.examples) {
            const x=new Float32Array(decode64(row.f32).buffer);
            for(const [name,base] of Object.entries(DATA.wasm)){
              const fn=engine(decode64(base));
              for(let i=0;i<3;i++){
                const y=fn(x.subarray(i*N*2,(i+1)*N*2));
                if(!Number.isFinite(y.score))throw Error('bad signal');
                if(!row.pred[name])continue;
                if(y.time!==row.pred[name].times[i]||y.k!==row.pred[name].branch[i]||
                   Math.abs(y.score-row.pred[name].scores[i])>1e-4)throw Error(name+row.id);
                checked++;
              }
            }
          }return checked
        }""")
        assert checks >= 100
        for button, text in zip(
            ["story", "primary", "primary", "primary"],
            ["背景误报", "定位正确", "2.829 s", "17 ms"],
            strict=True,
        ):
            t.locator("#" + button).click()
            assert text in t.locator("#outcome").inner_text()
        t.locator("#primary").click()
        t.locator("#glitch").click()
        t.locator("#reverse").click()
        t.locator("#primary").click()
        assert "输入已改动" in t.locator("#detail").inner_text()
        t.locator("#reset").click()
        for button in ["hear", "tone"]:
            t.locator("#" + button).click()
            t.locator("#" + button + "[data-playing]").wait_for(timeout=3000)
            t.locator("#" + button).click()
        t.locator("#blind").click()
        assert (
            "?" in t.locator("#segments").inner_text()
            and "含事件" not in t.locator("#segments").inner_text()
        )
        t.locator(".seg").last.click()
        t.locator("#primary").click()
        assert "你选了" in t.locator("#instruction").inner_text()
        t.locator("#reset").click()
        for width in [320, 390, 768, 950, 1024, 1280, 1920]:
            t.set_viewport_size({"width": width, "height": 840})
            for tab in ["evidence", "source", "lab"]:
                t.locator(f'[data-tab="{tab}"]').click()
                assert t.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                    width,
                    tab,
                )
        t.locator('[data-tab="source"]').click()
        for button, ext in [("saveC", "c"), ("saveWasm", "wasm")]:
            with t.expect_download(timeout=5000) as dl:
                t.locator("#" + button).click()
            dest = Path(tmp) / ext
            dl.value.save_as(dest)
            assert dest.read_bytes() == (ROOT / "cpu" / ("relative." + ext)).read_bytes()
        assert not errors, errors
        print(
            json.dumps(
                {
                    "wasm_checks": checks,
                    "widths": 7,
                    "requests": 0,
                    "downloads": 2,
                    "bytes": HTML.stat().st_size,
                }
            )
        )
        ctx.close()
        b.close()


if __name__ == "__main__":
    main()
