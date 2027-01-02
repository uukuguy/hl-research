"""Exercise a built HL Research site in a fresh software-rendered Chromium."""

import argparse
import json
import re
import shutil
from itertools import pairwise
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

if __package__:
    from .lab_checks import STUDIES
else:
    from lab_checks import STUDIES

ROOT = Path(__file__).resolve().parents[1]
TRIAL = json.loads((ROOT / "experiments/adroit_study/trace.json").read_bytes())
TRACE = TRIAL["frames"]
CAP = TRIAL["cap"]
SIZES = ((320, 680), (390, 844), (768, 1024), (1024, 820), (1440, 900), (1920, 1080))


def width(page, size):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.evaluate("document.fonts.ready")
    overflow = page.evaluate("document.documentElement.scrollWidth-innerWidth")
    assert overflow <= 0, (page.title(), size, overflow)


def readout(page, name):
    return page.locator("#" + name).inner_text()


def download(page, selector, expected):
    with page.expect_download() as record:
        page.locator(selector).click()
    artifact = record.value
    assert artifact.path().read_bytes() == (ROOT / expected).read_bytes(), (
        artifact.suggested_filename
    )


def source_gallery(page):
    loc = page.locator
    expect(loc("#codeView .line-out")).to_have_count(1)
    selected = loc("#flyDraw").get_attribute("href")
    loc("#drawGates").click()
    href = loc("#flyDraw").get_attribute("href")
    assert href != selected
    pace = loc("#decision").text_content().split()[0]
    expect(loc("#codeView .line-out code")).to_have_text("return " + pace + ";")
    # Following the explicit link must preserve the exact course and wind.
    race = page.context.new_page()
    race.goto(urljoin(page.url, href))
    expect(race.locator("#key")).to_have_text(href.split("#race=")[1])
    expect(race.locator("#should")).to_contain_text(pace)
    assert "#race=" not in race.url
    race.close()
    for chapter in loc("#coreTabs button").all():
        chapter.click()
        expect(chapter).to_have_attribute("aria-pressed", "true")
        expect(loc("#codeView .src-files button").first).to_be_visible()
        for tab in loc("#codeView .src-files button").all():
            tab.click()
            expect(loc("#codeView .src-views button").first).to_have_attribute(
                "aria-pressed", "true"
            )
            link = loc("#codeView .src-ext").get_attribute("href")
            path = link.split("/blob/main/experiments/")[1].split("#")[0]
            src = (ROOT / "experiments" / path).read_text()
            loc("#codeView .src-views button").last.click()
            assert (
                loc("#codeView .src-row code").all_text_contents() == src.splitlines()
            ), path
    loc('[data-rule="06"]').click()
    expect(loc("#coreTabs [data-episode='06']")).to_have_attribute(
        "aria-pressed", "true"
    )


def landing(page, origin, draft):
    loc = page.locator
    page.goto(origin)
    expect(loc("#chapters button")).to_have_count(13)
    expect(loc("#chapters button").nth(10).locator("b")).to_have_text("代码进考场")
    source_gallery(page)
    guide = "assets/films/HL-Season-01.pdf"
    expect(loc(".season-guide")).to_have_attribute("href", guide)
    with urlopen(urljoin(origin, guide), timeout=30) as response:
        assert response.read() == (ROOT / "showcase" / guide).read_bytes()
    expect(loc("#matrix i")).to_have_count(384)
    assert loc("#matrix i.saved").count() == 36 and loc("#matrix i.lost").count() == 4
    for size in SIZES:
        width(page, size)
    loc("#links [href='#works']").click()
    assert loc(".sight").evaluate("svg=>getComputedStyle(svg).fill") == "none"
    for key, count in (("hold", 268), ("blind", 339), ("robust", 371)):
        loc(f'[data-policy="{key}"]').click()
        assert readout(page, "chartCount").split()[0] == str(count)
    for key, nums in (
        ("timed_trigger", [75, 106, 112]),
        ("false", [5, 13, 8]),
        ("wins", [110, 118, 126]),
    ):
        loc(f'[data-metric="{key}"]').click()
        assert loc("#bars meter").evaluate_all("a=>a.map(x=>x.value)") == nums
    loc("#bytesOpen").click()
    expect(loc("#allBytes i")).to_have_count(432)
    assert "8 / 20" in readout(page, "bitread")
    for value in ("0", "9", "25"):
        loc('.byte-steps button[value="' + value + '"]').click()
        assert loc("#step").input_value() == value
        assert loc(".command").count() == 3 and loc(".current").count() == 12
    loc("#goalX").fill("-1")
    loc("#goalY").fill("0.75")
    assert "8 / 20" not in readout(page, "bitread")
    assert loc("#motor i").count() == 24
    download(
        page,
        "a[download][href$='.wasm']",
        "experiments/atlas/artifacts/cpu/hl_tiny.wasm",
    )
    for size in SIZES[:3]:
        width(page, size)
        assert loc("dialog[open]").evaluate("el=>el.scrollWidth<=el.clientWidth")
    page.keyboard.press("Escape")
    width(page, SIZES[-2])
    for i, button in enumerate(loc("#chapters button").all()):
        button.click()
        assert readout(page, "chId").endswith(f"{i:02d}")
        assert readout(page, "chTitle") == button.locator("b").inner_text()
        if i == 6:
            expect(loc("#chLink")).to_have_attribute("href", "lab/flight.html")
        if i == 10:
            expect(loc("#chLink")).to_have_attribute("href", "lab/exam.html")
    page.keyboard.press("ArrowDown")
    assert readout(page, "chId").endswith("00")
    assert loc("#chLink").get_attribute("href") == "#adroit"
    if not draft:
        expect(loc(".storyboard button")).to_have_count(3)
        for step in (0, 30, 41, 60, 61, 151, 200):
            loc(f'[data-step="{step}"]').click()
            video = loc("#rig video")
            expect(video).to_be_visible()
            expect(video).to_have_js_property("videoWidth", 960, timeout=30000)
            expect(video).to_have_js_property("seeking", False)
            assert abs(video.evaluate("v=>v.currentTime") - step / 25) < 0.03
            assert readout(page, "angleReading") == f"{TRACE[step][0]:.2f}°"
            assert loc("#cap-path").evaluate("e=>e.points.length") == step + 1
            assert (
                loc("#cap-path").evaluate(
                    "e=>[...e.points].map(p=>[+p.x.toFixed(3),+p.y.toFixed(3)])"
                )
                == CAP[: step + 1]
            )
            assert (
                loc("#cap-pointer").get_attribute("transform")
                == "translate(" + ",".join(str(v) for v in CAP[step]) + ")"
            )
            assert loc(f'[data-step="{step}"]').get_attribute("aria-pressed") == "true"
            assert not loc(".sight").is_visible()
            assert (
                loc("#angleReading").evaluate("a=>a.classList.contains('good')")
                == TRACE[step][2]
            )
        loc("#superpose").click()
        assert loc(".sight").is_visible() and not loc("#rig video").is_visible()
        assert loc("#cap-path").evaluate("e=>e.points.length") == 201
        loc("#poseRun").click()
        expect(loc("#rig video")).to_have_js_property("paused", False, timeout=15000)
        expect(loc("#poseInput")).not_to_have_value("0")
        loc("#poseRun").click()
        assert loc("#rig video").evaluate("v=>v.paused")
        loc("#poseInput").fill("30")
        expect(loc("#angleReading")).to_have_text("49.41°")
        loc("#superpose").click()
    for key, seconds in (
        ("Alignment", 16),
        ("Adroit", 58),
        ("Chirp", 64),
        ("Flight", 29.28),
    ):
        loc(f'[data-film="{key}"]').click()
        expect(loc("#movie")).not_to_have_js_property("currentTime", 0, timeout=30000)
        assert abs(loc("#movie").evaluate("v=>v.duration") - seconds) < 1
        page.keyboard.press("Escape")
        expect(loc("#theater")).not_to_be_visible()
    width(page, SIZES[1])
    loc("#navTrigger").click()
    loc("#links [href='#season']").click()
    assert not loc("#links").is_visible()
    loc("#language").click()
    expect(loc("html")).to_have_attribute("lang", "en")
    expect(loc("#chapters button")).to_have_count(13)
    for size in SIZES:
        width(page, size)
    assert loc("#language").inner_text() == "中文"
    expect(loc("#coreTitle")).to_have_text("Which lines take over?")
    expect(loc("#flyDraw")).to_have_attribute(
        "href", re.compile(r"lab/flight.html\?lang=en#race=")
    )
    page.goto(urljoin(origin, "poster.html"))
    assert loc(".stages img").count() == 3
    assert loc(".stages b").all_inner_texts() == [
        f"{TRACE[i][0]:.2f}°" for i in (0, 30, 200)
    ]
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    page.goto(urljoin(origin, "trajectory.html"))
    assert loc(".rig .ghost").count() == 2
    assert loc("#cap-path").evaluate("e=>e.points.length") == 201
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    print(
        "Landing, bilingual catalog, byte inspector, films and poster passed",
        flush=True,
    )


def hand(page):
    loc = page.locator

    def done():
        expect(loc("#scrub")).to_be_enabled(timeout=30000)
        expect(loc("#status.ready")).to_be_visible(timeout=30000)
        return readout(page, "held")

    assert "50 / 50" in done()
    assert loc("#method").input_value() == "tiny"
    for step in (0, 30, 41, 43, 44, 51, 60, 61, 150, 200):
        loc("#scrub").fill(str(step))
        deg, mm, success = TRACE[step]
        assert abs(float(readout(page, "angle")[:-1]) - deg) < 0.08
        assert abs(float(readout(page, "gap").split()[0]) - mm) < 0.10
        assert (loc("#angle.pass,#gap.pass").count() == 2) == success
    loc("#example").click()
    assert "0 / 50" in done()
    loc("#compare").click()
    assert "50 / 50" in done()
    loc("#posterRun").click()
    assert "50 / 50" in done() and readout(page, "angle").startswith("2.8")
    download(page, "#save", "experiments/atlas/artifacts/cpu/hl_tiny.wasm")
    for size in SIZES:
        width(page, size)
    print("MuJoCo, trajectory, failure, recovery, poster and binary match", flush=True)


def chirp(page):
    loc = page.locator
    expect(loc("#onoise option")).to_have_count(8)
    expect(loc("#orbitVerdict")).to_contain_text("已找到合并")
    original = loc("#or").input_value(), loc("#oangle").input_value()
    loc("#pair").click(position={"x": 30, "y": 35})
    assert (loc("#or").input_value(), loc("#oangle").input_value()) != original
    loc("#merge").click()
    expect(loc("#orbitTime")).not_to_have_value("0")
    loc("#merge").click()
    loc("#orbitTime").fill("1000")
    expect(loc("#merge")).to_contain_text("重新合并")
    loc("#orbitStart").click()
    loc("#onoise").select_option("4")
    loc("#oGlitch").click()
    expect(loc("#oGlitch")).to_have_attribute("aria-pressed", "true")
    loc("#orbitClear").click()
    loc("#ostrength").fill("0")
    expect(loc("#orbitVerdict")).to_contain_text("背景未报警")
    expect(loc("#chirpAudio")).to_be_disabled()
    for preset, kind in (
        ("weak", "信号漏报"),
        ("start", "已找到合并"),
        ("loud", "信号漏报"),
        ("safe", "已找到合并"),
    ):
        loc(f'[data-preset="{preset}"]').click()
        expect(loc("#orbitVerdict")).to_contain_text(kind)
        if preset in ("loud", "safe"):
            expect(loc("#orbitScore")).to_contain_text(
                "1.38" if preset == "loud" else "7.56"
            )
    loc("#oJoint").click()
    expect(loc("#orbitVerdict")).to_contain_text("信号漏报")
    loc("#sweepGo").click()
    expect(loc("#sweepInfo")).to_contain_text("已完成", timeout=30000)
    loc("#sweepPlot").click()
    assert int(loc("#ostrength").input_value()) % 2 == 0
    loc("#toArchive").click()
    expect(loc("#outcome")).to_contain_text("19 ms")
    for key, text in zip(
        ("story", "primary", "primary", "primary"),
        ("背景误报", "定位正确", "2.829 s", "17 ms"),
        strict=True,
    ):
        loc("#" + key).click()
        expect(loc("#outcome")).to_contain_text(text)
    loc("#reset").click()
    loc("#blind").click()
    assert "?" in readout(page, "segments") and "含事件" not in readout(
        page, "segments"
    )
    loc(".seg").last.click()
    loc("#primary").click()
    expect(loc("#instruction")).to_contain_text("你选了")
    loc("#reset").click()
    for tab in ("evidence", "lab", "orbit", "source"):
        loc(f'[data-tab="{tab}"]').click()
        for size in SIZES:
            width(page, size)
    for suffix, ext in (("C", "c"), ("Wasm", "wasm")):
        download(page, "#save" + suffix, "experiments/chirp/cpu/relative." + ext)
    print(
        "Binary controls, 43 strengths, diagnostic, blind trial and detector exports passed",
        flush=True,
    )


def exam(page):
    loc = page.locator
    expect(loc("#status")).to_have_text("成功分成 3 组")
    for size in SIZES:
        width(page, size)
        assert loc(".rail").evaluate("x => x.scrollWidth<=x.clientWidth+1")
    expect(loc("#numbers button")).to_have_count(14)
    for stage in (0, 1):
        loc(f'#modes [data-stage="{stage}"]').click()
        expect(loc("#status")).to_have_text("有解，当前程序没找到")
        loc("#judge").click()
        expect(loc("#legend button")).to_have_count(3)
    loc('#bars [data-stage="2"]').click()
    expect(loc("#status")).to_have_text("成功分成 3 组")
    loc("#numbers button").nth(0).click()
    loc("#numbers button").nth(2).click()
    expect(loc("#status")).to_have_text("穷举确认无解")
    expect(loc("#judge")).not_to_be_visible()
    loc("#another").click()
    expect(loc("#status")).to_have_text("成功分成 3 组")
    loc("#original").click()
    loc("#miss").click()
    expect(loc("#displayName")).to_contain_text("26 项中抽走 10 和 13")
    expect(loc("#counterexamples button")).to_have_count(7)
    for b in loc("#counterexamples button").all():
        b.click()
        m, i, j = map(int, b.get_attribute("data-case").split("-"))
        expect(loc("#status")).to_have_text("有解，当前程序没找到")
        expect(loc("#judge")).to_contain_text("穷举")
        loc("#judge").click()
        expect(loc("#status")).to_have_text("另一份可行构造")
        expect(loc("#legend button")).to_have_count(m)
        expect(loc("#paths path")).to_have_count(9 * m)
        rows = loc("#legend button").evaluate_all(
            "bs=>bs.map(b=>b.firstChild.textContent)"
        )
        seen = set()
        for row in rows:
            xs = list(map(int, row.split()))
            assert len(xs) == 4 and len({q - p for p, q in pairwise(xs)}) == 1
            seen.update(xs)
        assert seen == set(range(1, 4 * m + 3)) - {i, j}
    loc("#original").click()
    download(page, "#download", "experiments/exam/policy.mjs")
    expect(loc("#omission option")).to_have_count(224)
    expect(loc(".candidate-bars i")).to_have_count(24)
    expect(loc("#testHits")).to_have_text("175 / 182")
    loc("#without").click()
    expect(loc("#answer")).to_have_text("没找到")
    expect(loc("#testHits")).to_have_text("153 / 182")
    expect(loc("#lines")).to_contain_text("attempt(2)")
    for a, b, hits, ties in ((2, 11, 140, 2), (7, 16, 140, 2), (1, 2, 175, 1)):
        loc("#omission").select_option(label=f"17 项 · 删 {a} 和 {b}")
        expect(loc("#testHits")).to_have_text(f"{hits} / 182")
        expect(loc("#ties")).to_have_text(str(ties))
        expect(loc("#seen")).to_have_text("222")
        expect(loc("#answer")).to_have_text("成功分成 3 组")
    loc("#restore").click()
    expect(loc("#seen")).to_have_text("223")
    expect(loc("#testHits")).to_have_text("175 / 182")
    download(page, "#downloadChoice", "experiments/exam/policy.mjs")
    width(page, SIZES[1])
    loc("#without").click()
    expect(loc("#testHits")).to_have_text("153 / 182")
    loc("#restore").click()
    expect(loc("#testHits")).to_have_text("175 / 182")
    print(
        "Gaokao pilot, 7 verified misses, feedback replay and exports passed",
        flush=True,
    )


def check(args):
    root = args.url.rstrip("/") + "/"
    errors = []
    with sync_playwright() as api:
        browser = api.chromium.launch(
            executable_path=args.chromium,
            headless=True,
            args=["--disable-gpu", "--disable-webgl", "--mute-audio"],
        )

        def new_page(offline=False):
            context = browser.new_context(
                reduced_motion="reduce", accept_downloads=True, offline=offline
            )
            page = context.new_page()
            page.set_default_timeout(30000)
            page.on("pageerror", lambda exc: errors.append(str(exc)[:300]))

            def request(r):
                u = urlparse(r.url)
                if u.scheme in ("http", "https") and (
                    offline or u.netloc != urlparse(root).netloc
                ):
                    errors.append("Unexpected request to " + u.netloc)

            page.on("request", request)
            page.on(
                "response",
                lambda r: (
                    errors.append(f"{r.status} {urlparse(r.url).path[:160]}")
                    if r.status >= 400
                    else None
                ),
            )
            page.on(
                "console",
                lambda msg: (
                    errors.append(msg.text[:220])
                    if msg.type == "error"
                    and "content security policy" in msg.text.lower()
                    else None
                ),
            )
            return page

        try:
            if args.only in ("all", "landing"):
                page = new_page()
                landing(page, root, args.draft)
                page.context.close()
            for name, fn in [
                ("hand", hand),
                ("chirp", chirp),
                ("exam", exam),
                *STUDIES.items(),
            ]:
                if args.only not in ("all", name):
                    continue
                for offline in [False, True] if args.offline_dir else [False]:
                    page = new_page(offline)
                    path = f"lab/{name}.html"
                    if offline:
                        page.set_content((args.offline_dir / path).read_text())
                    else:
                        page.goto(urljoin(root, path))
                    fn(page)
                    page.context.close()
            assert not errors, errors
        finally:
            if errors:
                print(errors[:6])
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:4174")
    parser.add_argument(
        "--offline-dir",
        type=Path,
        help="Also test standalone labs from this build directory with networking disabled",
    )
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument(
        "--only",
        choices=["all", "landing", "hand", "chirp", "exam", *STUDIES],
        default="all",
    )
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Skip only the 201-pose video on a local draft",
    )
    check(parser.parse_args())
