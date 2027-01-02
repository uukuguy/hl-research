"""Print a six-page research brief from verified counters and unmodified simulator renders."""

import base64
import json
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

LAB = Path(__file__).resolve().parents[1]
STORE = Path(os.environ["ATLAS_STORAGE"])


def read(name):
    return json.loads((LAB / "results" / name).read_text())


def still(name):
    path = STORE / "movie" / (name + ".png")
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return '<img alt="MuJoCo 原生物理帧" src="data:image/png;base64,' + data + '">'


def chart(scores, mode, methods):
    html = ""
    for k, label, color in methods:
        z = scores["metrics"][k][mode]
        pct = 100 * z["passed"] / z["n"]
        html += f'<div class="row"><span>{label}</span><div><b style="width:{pct:.4f}%;background:{color}"></b></div><strong>{z["passed"]}/{z["n"]}</strong></div>'
    return html


def table(cols, rows, highlight=0):
    cells = "".join(f"<th>{i}</th>" for i in cols)
    content = ""
    for i, row in enumerate(rows):
        line = "".join(f"<td>{v}</td>" for v in row)
        content += '<tr class="' + ("best" if i == highlight else "") + '">' + line + "</tr>"
    return f"<table><thead><tr>{cells}</tr></thead><tbody>{content}</tbody></table>"


def scene(d, head, methods, cols, index=0):
    rows = [[label, *[d["metrics"][k][c]["passed"] for c in cols]] for k, label in methods]
    return table(head, rows, index)


def content():
    one, two, three = (read(n + "/scores.json") for n in ("hand", "generalize", "reflex"))
    assert sum(x["n"] for x in (one, two, three)) == 44032
    ecg = read("ecg/ecg-results.json")["summary"]
    m4 = read("m4/m4-results.json")["scores"]
    used = dict(
        INITIAL=still("start-0"),
        FLICK=still("start-13"),
        END=still("start-160"),
        OPEN=still("open-450"),
        CLOSED=still("corrected-450"),
        A=scene(
            one,
            ["程序", "标准 /1024", "电机 /256", "平移 /256", "质量 /256"],
            [
                ("tiny", "432 B 极简版"),
                ("shield", "504 B 偏差筛选版"),
                ("hold", "原稳健版"),
                ("feedback", "A100 反馈版"),
                ("bc", "自训行为克隆网络"),
                ("dapg", "公开 DAPG 网络"),
            ],
            ["original", "bias", "offset", "mass"],
        ),
        B=chart(
            two,
            "offset",
            [
                ("hold", "原稳健版", "#8296a8"),
                ("blind", "新程序遮住偏移", "#387091"),
                ("robust", "新程序读取偏移", "#0e8978"),
            ],
        ),
        C=scene(
            two,
            ["程序", "标准", "电机", "平移", "质量", "组合 A", "组合 B"],
            [
                ("robust", "起点感知版"),
                ("blind", "遮住偏移"),
                ("hold", "原稳健版"),
                ("bc", "行为克隆"),
                ("dapg", "DAPG"),
            ],
            ["original", "bias", "offset", "mass", "together", "wide"],
        ),
        D=table(
            ["三段任务", "动作树", "加纠偏", "救回", "损失", "净增百分点"],
            [
                [
                    label,
                    *[
                        str(three["metrics"][k][mode]["passed"])
                        + "/"
                        + str(three["metrics"][k][mode]["n"])
                        for k in ["graph", "reflex"]
                    ],
                    p["wins"],
                    p["losses"],
                    f"{p['difference'] * 100:+.2f}",
                ]
                for mode, label in [
                    ("switch", "不加外力"),
                    ("push", "1.5 N 推力"),
                    ("strong", "2.25 N 推力"),
                ]
                for p in three["paired"]
                if p["mode"] == mode
            ],
            1,
        ),
        E=table(
            ["检测器", "普通 ±150 ms", "普通 ±50 ms", "起搏 ±50 ms"],
            [
                [
                    name,
                    *[
                        f"{100 * ecg[g][k][j]['f1']:.3f}%"
                        for g, j in [("test", 0), ("test", 1), ("paced", 1)]
                    ],
                ]
                for k, name in [
                    ("program", "学习后的程序"),
                    ("cnn", "自训神经网络"),
                    ("xqrs", "WFDB XQRS"),
                ]
            ],
        ),
        F=table(
            ["方案", "sMAPE", "MASE", "OWA ↓"],
            [
                [name, *[f"{m4[k]['all'][stat]:.4f}" for stat in ["smape", "mase", "owa"]]]
                for k, name in [
                    ("hl", "学习后的程序"),
                    ("118", "冠军提交 118"),
                    ("Theta", "Theta"),
                    ("Naive2", "Naive2"),
                ]
            ],
        ),
    )
    src = (LAB / "site/brief.html").read_text()
    for k, v in used.items():
        tag = "@@" + k + "@@"
        assert tag in src
        src = src.replace(tag, v)
    assert "@@" not in src
    return src


def build():
    html = content()
    with sync_playwright() as client:
        browser = client.chromium.launch(
            headless=True,
            executable_path=shutil.which("chromium"),
            args=["--disable-gpu", "--disable-webgl"],
        )
        context = browser.new_context(offline=True, viewport={"width": 794, "height": 1123})
        page = context.new_page()
        page.set_content(html)
        page.emulate_media(media="print")
        page.evaluate("document.fonts.ready")
        layout = page.evaluate("""Array.from(document.querySelectorAll('article')).map(a => {
            const body=a.querySelector('main').getBoundingClientRect(),foot=a.querySelector('footer').getBoundingClientRect()
            return [Math.round(foot.top-body.bottom),a.scrollWidth-a.clientWidth,a.scrollHeight-a.clientHeight]
        })""")
        print("Free height and overflow px", layout, flush=True)
        assert len(layout) == 6 and all(x >= 8 and w == 0 and h <= 1 for x, w, h in layout)
        page.pdf(
            path=STORE / "HL-Atlas.pdf",
            prefer_css_page_size=True,
            print_background=True,
            tagged=True,
            outline=True,
        )
        browser.close()


if __name__ == "__main__":
    build()
