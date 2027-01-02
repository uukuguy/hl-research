"""Six-page illustrated report. The tables and diagrams read the sealed results."""

import base64
import json
import os
import shutil
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent
E = SITE.parent / "evidence"


def data(name):
    return json.loads((E / name).read_bytes())


def grid(rows, columns, focus):
    out = []
    for title, metric in rows:
        tag = ' class="mark"' if title == focus else ""
        tds = "".join("<td>" + str(metric[k]) + "</td>" for k in columns)
        out.append("<tr" + tag + "><td>" + title + "</td>" + tds + "</tr>")
    return "".join(out)


def heat():
    scores = data("teacher.json")["intervention"]["scores"]
    p = ['<svg width="100%" viewBox="0 0 503 302" style="display:block">']
    for i in range(24):
        for j in range(18):
            idx = 23 - j if j < 9 else j - 9
            z = max(0, min((scores[i][idx] + 1) / 32, 1))
            color = f"rgb({int(21 + 228 * z * z)},{int(44 + 155 * z)},{int(70 + 35 * z)})"
            border = (
                ' stroke="white" stroke-width="1.5"'
                if j == (0 if i < 6 else 1 if i < 12 else 2)
                else ""
            )
            p.append(
                f'<rect x="{48 + 19 * i}" y="{9 + 15 * j}" width="16.6" height="12.8" rx=".6" fill="{color}"{border}/>'
            )
    p.append('<path d="M44 142.5h457" stroke="white" opacity=".6"/>')
    for y, tone in [(48, "升频"), (238, "降频")]:
        p.append(f'<text fill="#bcd3de" x="2" y="{y}" font-size="15">{tone}</text>')
    for i in [1, 6, 12, 18, 24]:
        p.append(
            f'<text fill="#bcd3de" x="{48 + 19 * (i - 1) + 8}" y="300" font-size="15" text-anchor="middle">{i}</text>'
        )
    return "".join(p) + "</svg>"


def plot():
    item = next(
        r
        for r in json.loads(Path("clips/manifest.json").read_bytes())["records"]
        if r["id"].startswith("GW250114")
    )
    values = np.fromfile(
        Path("clips") / item["split"] / (item["id"] + ".f32"), dtype="<f4"
    ).reshape(3, 2, -1)[1]
    a = item["truth"]
    t0 = round((a - 0.22) * 2048)
    p = ['<svg viewBox="0 0 1080 220" width="100%" style="display:block">']
    for j, name, col, y in [(0, "H1", "#74e0ed", 64), (1, "L1", "#b7a8fd", 164)]:
        z = values[j, t0 : t0 + 768]
        line = " ".join(
            f"{90 + i * 1.28:.2f},{y - float(v) / 9.5:.2f}" for i, v in enumerate(z)
        )
        p.append(f'<text x="6" y="{y + 5}" font-size="18" fill="{col}">{name}</text>')
        p.append(f'<path d="M88 {y}h985" stroke="#254156"/>')
        p.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.55" points="{line}"/>')
    x = 90 + (a * 2048 - t0) * 1.28
    for sign in [-1, 1]:
        y = 90 + float((abs(values).max(axis=0)[t0 : t0 + 768]).argmax()) * 1.28
        p.append(
            f'<path d="M{y + sign * 82} 9v206" stroke="#ffb670" stroke-dasharray="5 5" stroke-width="1.2"/>'
        )
    p.append(
        f'<rect x="{y - 82}" y="9" width="164" height="206" fill="#ffb670" fill-opacity=".10"/>'
    )
    p.append(
        '<text x="86" y="17" font-size="15" fill="#ffbf7a">橙色区间以最大样本为中心，示意屏蔽范围</text>'
    )
    p.append(f'<path d="M{x:.1f} 9v206" stroke="#eef3ef" stroke-width="1.5"/>')
    p.append(
        '<text x="1070" y="17" font-size="15" text-anchor="end" fill="#d5e1ea">白线为目录时刻</text>'
    )
    return "".join(p) + "</svg>"


def main():
    doc = (SITE / "brief.html").read_text()
    t = data("test-summary.json")["methods"] | data("test-guard-summary.json")["methods"]
    l = data("transfer-summary.json")["combined"]["cal"]
    first = [
        ("卷积神经网络", t["cnn"]),
        ("初版", t["chirp"]),
        ("第二版", t["guard"]),
        ("第三版", t["stable"]),
    ]
    last = [
        ("卷积神经网络", l["cnn"]),
        ("第三版 · 绝对峰值", l["stable"]),
        ("第四版 · 相对峰值", l["relative"]),
        ("无教师物理程序 · 相对峰值", l["relative_physics"]),
        ("反转网络反馈 · 相对峰值", l["relative_reverse"]),
    ]
    doc = doc.replace("__IMAGE__", base64.b64encode(Path("sky.webp").read_bytes()).decode())
    doc = doc.replace("__HEAT__", heat()).replace("__WAVE__", plot())
    doc = doc.replace("__FIRST__", grid(first, ["wins", "timed_trigger"], "第三版"))
    doc = doc.replace(
        "__LATER__",
        grid(last, ["wins", "timed_trigger", "false", "wrong_time"], "第四版 · 相对峰值"),
    )
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),
            args=["--disable-gpu"],
        )
        t = b.new_page(offline=True, viewport={"width": 1220, "height": 820})
        t.set_content(doc)
        t.emulate_media(media="print")
        t.evaluate("document.fonts.ready")
        bounds = t.evaluate("""Array.from(document.querySelectorAll('section'),s=>{
            const footer=s.querySelector('footer').getBoundingClientRect().top;
            const box=s.querySelector('footer').previousElementSibling.getBoundingClientRect();
            return [Math.round(footer-box.bottom),s.scrollWidth,s.scrollHeight]})""")
        print(bounds)
        t.pdf(
            path="HL-Chirp.pdf", print_background=True, prefer_css_page_size=True, tagged=True
        )
        b.close()
        assert len(bounds) == 6 and all(d > 4 and w <= 1220 and h <= 820 for d, w, h in bounds)


if __name__ == "__main__":
    main()
