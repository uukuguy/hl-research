"""Assemble the offline browser lab, drawing a procedural hero with Canvas."""

import base64
import json
import os
import re
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
OUT = Path("HL-Chirp.html")
CASES = [
    ("GW150914-", "首次探测", [0, 1, 2]),
    ("GW191204_171526", "尖峰误判", [0, 1, 2]),
    ("GW250114_082203", "过强的真信号", [1, 2, 0]),
    ("GW230627_015337", "清晰的双站信号", [0, 2, 1]),
    ("GW230803_033412", "定位失败", [2, 1, 0]),
    ("GW240512_024139", "背景胜出", [1, 2, 0]),
    ("GW250328_054027", "较晚的观测期", [2, 0, 1]),
    ("GW250818_020858", "选段对，时间错", [2, 1, 0]),
]
EPOCH = {
    "learn": "开发",
    "cal": "校准 O3b",
    "test": "第一次留出 O4a",
    "o4b": "第二次留出 O4b",
    "o4c": "第二次留出 O4c",
}


def enc(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def read(key):
    return json.loads((ROOT / "evidence" / key).read_bytes())


def illustration():
    with sync_playwright() as p:
        chrome = os.environ.get("CHROMIUM") or shutil.which("chromium")
        browser = p.chromium.launch(
            executable_path=chrome, headless=True, args=["--disable-gpu"]
        )
        t = browser.new_page()
        t.set_content("<canvas width=1664 height=560></canvas>")
        t.add_script_tag(content=(SITE / "sky.js").read_text())
        src = t.evaluate(
            """()=>{const c=document.querySelector('canvas');skyImage(c);return c.toDataURL('image/webp',.94)}"""
        )
        Path("sky.webp").write_bytes(base64.b64decode(src.split(",")[1]))
        browser.close()
    return src


def payload():
    m = json.loads(Path("clips/manifest.json").read_bytes())
    items = []
    for prefix, title, order in CASES:
        row = next(r for r in m["records"] if r["id"].startswith(prefix))
        f = Path("clips") / row["split"] / (row["id"] + ".f32")
        item = {k: row[k] for k in ["id", "truth", "pred", "split", "gps"]}
        item.update(title=title, f32=enc(f), order=order, epoch=EPOCH[row["split"]])
        items.append(item)
    files = {
        x: (ROOT / "cpu" / (x + ".wasm"))
        for x in [
            "relative",
            "stable",
            "guard",
            "chirp",
            "joint",
            "relative_physics",
            "pure",
            "relative_reverse",
        ]
    }
    report = {
        "later": read("transfer-summary.json")["combined"],
        "speed": read("timings-all.json")["methods"],
        "first": read("test-summary.json")["methods"]
        | read("test-guard-summary.json")["methods"],
    }
    note = (ROOT / "NOTICE.md").read_text().split("## Program")[0]
    note = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", note)
    levels = m["levels"] | {"joint": m["levels"]["relative"]}
    return {
        "examples": items,
        "levels": levels,
        "sizes": {k: v.stat().st_size for k, v in files.items()},
        "wasm": {k: enc(v) for k, v in files.items()},
        "report": report,
        "envelope": read("teacher.json")["envelope"],
        "code": (ROOT / "cpu/relative.c").read_text(),
        "notice": note.replace("## ", ""),
        "story": [
            "1 / 4　这段背景里，汉福德出现很大的尖峰。初版给它 758 分，真正的合并只有约 11 分。点击右下方按钮继续。",
            "2 / 4　第三版屏蔽孤立尖峰周围各 31 毫秒，背景降到约 5 分。现在代码找到了合并。换一件更难的真事试试。",
            "3 / 4　GW250114 的信号在两站都很强。第四版沿用的屏蔽规则误伤真信号，峰时偏了 2.83 秒。试试保护两站共同增强的样本。",
            "4 / 4　在约 10 毫秒内两站同时越线，就保留它们。误差降到约 17 毫秒。这次修复看过答案，尚未独立验证。",
        ],
    }


def main():
    raw = (SITE / "index.html").read_text()
    style = (SITE / "style.css").read_text().replace("__SKY__", illustration())
    js = "\n".join((SITE / n).read_text() for n in ("signal.js", "ui.js"))
    assert "</script" not in js
    data = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    raw = (
        raw.replace("/* SKIN */", style).replace("/* CODE */", js).replace("__PAYLOAD__", data)
    )
    OUT.write_text(raw)
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
