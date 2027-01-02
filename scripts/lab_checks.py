"""Interaction tests for self-contained labs, both live and offline."""

import re
from pathlib import Path

from playwright.sync_api import expect


def narrow(page):
    for width in (360, 390, 790, 1440):
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (
            width
        )
    expect(page.locator("#notice")).to_be_hidden()


def dispatch(page, selector, value):
    page.locator(selector).evaluate(
        "(e,x)=>{e.value=x??e.max;e.dispatchEvent(new Event('input',{bubbles:true}))}",
        value,
    )


def flight(page):
    loc = page.locator
    expect(loc("#go")).to_be_enabled()
    narrow(page)
    keys = set()

    def draw():
        key = loc("#key").text_content()
        gates, wind = key.split("-")
        assert len(gates) == len(wind) == 8 and int(gates, 16) and int(wind, 16)
        assert gates not in keys and wind not in keys
        keys.update([gates, wind])
        return key

    draw()
    loc("#codeDraw").click()
    draw()
    expect(loc("#raceSource .line-out")).to_have_count(1)
    for _ in range(8):
        loc("#shuffle").click()
        draw()
    loc("#seed summary").click()
    loc("#entry").fill("00000000-aaaaaaaa")
    loc("#restore").click()
    expect(loc("#invalid")).not_to_be_empty()
    key = "46A1D523-DB4E2795"
    loc("#entry").fill(key)
    loc("#restore").click()
    expect(loc("#key")).to_have_text(key)
    expect(loc("#should")).to_contain_text("5.0")
    expect(loc("#raceSource .line-out code")).to_have_text("return 5.0;")
    loc("#raceSource .src-files button").nth(1).click()
    expect(loc("#raceSource .line-out code")).to_have_text("return 5.0")
    loc("#raceSource .src-views button").last.click()
    expect(loc("#raceSource .src-body")).to_contain_text("def choose(gates)")
    loc("#raceSource .src-files button").nth(0).click()
    loc("#go").click()
    expect(loc("#go")).to_have_text("暂停")
    loc("#go").click()
    expect(loc("#go")).to_have_text("继续")
    dispatch(page, "#scrub", None)
    expect(loc("#elapsed")).to_have_text("16.29")
    expect(loc("#gates")).to_have_text("09")
    loc("#gatelist button").nth(3).click()
    expect(loc("#gates")).to_have_text("04")
    expect(loc("#section")).to_be_visible()
    loc("#section").click()
    loc("#pace").select_option("6")
    dispatch(page, "#scrub", None)
    expect(loc("#elapsed")).to_have_text("4.68")
    expect(loc("#finish")).to_contain_text("03")
    expect(loc("#gates")).to_have_text("02")
    assert float(loc("#space").text_content()) < 0
    for name in ("wide", "fpv", "chase"):
        cam = loc(f'[data-view="{name}"]')
        cam.click()
        expect(cam).to_have_attribute("aria-pressed", "true")
    loc("#replay").click()
    expect(loc("#key")).to_have_text(key)
    dispatch(page, "#scrub", None)
    loc("#go").click()
    assert draw() != key
    expect(loc("#go")).to_have_text("暂停")
    loc("#go").click()
    loc("#language").click()
    expect(loc("#shuffle")).to_contain_text("New course")
    narrow(page)
    assert "undefined" not in loc("#choices").text_content()
    print(
        "Flight: new draws, replay, gate clearance, policy, pace and cameras passed",
        flush=True,
    )


def stereo(page):
    loc = page.locator
    expect(loc("#run")).to_be_enabled(timeout=30000)
    narrow(page)
    assert loc("#candidate").text_content().endswith("px")
    old = loc("#xy").text_content()
    loc("#left").click(position={"x": 51, "y": 128})
    assert old != loc("#xy").text_content()
    loc("#left").press("ArrowLeft")
    for m in ("teacher", "truth", "right", "code", "error", "cloud"):
        loc(f'[data-mode="{m}"]').click()
        assert loc("#rightLabel").text_content()
    loc("#keep").check()
    dispatch(page, "#yaw", -15)
    for i in (0, 1, 2):
        loc(f'[data-case="{i}"]').click()
    loc('[data-mode="code"]').click()
    expect(loc("#stereoSource .line-out")).to_have_count(0)
    loc("#run").click()
    expect(loc("#progress")).to_contain_text("逐像素吻合", timeout=90000)
    expect(loc("#stereoSource .line-out")).to_have_count(1)
    old = loc("#pixelDecision").text_content()
    loc("#nextPixel").click()
    assert loc("#pixelDecision").text_content() != old
    loc("#prevPixel").click()
    assert loc("#pixelDecision").text_content() == old
    loc("#stereoSource .src-files button").last.click()
    expect(loc("#stereoSource .src-body")).to_contain_text("action & 8")
    loc("#language").click()
    expect(loc("#stereoSource .line-out")).to_have_count(1)
    expect(loc("#progress")).to_contain_text("Pixel match")
    expect(loc("#bars div")).to_have_count(4)
    narrow(page)
    print(
        "Stereo: cameras, depth, masks, point cloud and WASM recomputation passed",
        flush=True,
    )


def speech(page):
    loc = page.locator
    ready = loc("#play")
    expect(ready).to_be_enabled(timeout=30000)
    narrow(page)
    expect(loc("#bank button")).to_have_count(5)
    expect(loc("#audioSource .line-out")).to_have_count(1)
    expect(loc("#metrics [data-k=teacher]")).to_contain_text("0.692")
    ready.click()
    expect(ready).to_contain_text("暂停")
    expect(loc("#clock")).to_have_text(re.compile(r"\d\.[2-9]\d s"))
    loc("#bank button").nth(1).click()
    ready.click()
    expect(loc("#track")).to_have_text("神经网络")
    assert float(loc("#time").input_value()) > 0.09
    loc("#blind").click()
    expect(loc("#source")).to_be_hidden()
    expect(loc("#bank")).not_to_contain_text("STOI")
    loc("#bank button").nth(3).click()
    expect(loc("#track")).to_contain_text("D")
    loc("#blind").click()
    expect(loc("#source")).to_be_visible()
    loc("#signal").click(position={"x": 99, "y": 100})
    loc("#signal").press("ArrowRight")
    loc("#stage").select_option("11")
    expect(loc("#audioSource .line-out")).to_have_count(1)
    loc("#audioSource .src-files button").nth(1).click()
    expect(loc("#audioSource .src-body")).to_contain_text("np.where")
    for i in (1, 2):
        loc(f'[data-sound="{i}"]').click()
        expect(ready).to_be_enabled(timeout=30000)
        expect(loc("#bank button")).to_have_count(5)
    loc('[data-sound="0"]').click()
    dispatch(page, "#level", 120)
    loc("#level").dispatch_event("change")
    expect(ready).to_be_enabled(timeout=30000)
    expect(loc("#bank button")).to_have_count(4)
    expect(loc("#bank")).not_to_contain_text("神经网络")
    expect(loc("#bank")).not_to_contain_text("STOI")
    loc("#language").click()
    loc('[data-group="gust"]').click()
    expect(loc("#metrics [data-k=teacher]")).to_contain_text("0.713")
    expect(loc("#bank")).to_contain_text("Revised program")
    narrow(page)
    print(
        "Speech playback, blind tracks, live branches, mixtures and local computation passed",
        flush=True,
    )


def cyclone(page):
    loc = page.locator
    expect(loc("#reveal")).to_be_enabled(timeout=30000)
    expect(loc("#storms option")).to_have_count(201)
    narrow(page)
    expect(loc("#outcome")).to_be_hidden()
    loc("#sea").click(position={"x": 224, "y": 143})
    expect(loc("#prediction")).to_contain_text("°")
    loc("#sea").press("ArrowRight")
    loc("#reveal").click()
    expect(loc("#report")).to_contain_text("你的预测")
    expect(loc("#report")).not_to_contain_text("无参考")
    loc("#new").click()
    expect(loc("#trial")).to_be_visible()
    loc("#tryIt").click()
    expect(loc("#toggleEffect")).to_contain_text("+128.4")
    expect(loc("#report")).to_contain_text("关闭一项")
    loc("#barijat").click()
    expect(loc("#report")).to_have_text("天气模型177 km")
    expect(loc("#alter")).to_be_hidden()
    loc("#storms").select_option("2024274N14328")
    loc("#reveal").click()
    expect(loc("#report")).to_contain_text("漏报")
    loc('[data-horizon="20"]').click()
    expect(loc("#report")).to_contain_text("无参考")
    loc("#barijat").click()
    expect(loc("#report")).to_contain_text("修订代码723 km")
    expect(loc("#vector")).to_contain_text("+856 km")
    loc("#term").select_option("2")
    expect(loc("#toggleEffect")).to_contain_text("-7.5")
    loc("#term").select_option("-1")
    expect(loc("#report")).not_to_contain_text("关闭一项")
    loc("#trackSource .src-files button").nth(1).click()
    expect(loc("#trackSource .src-body")).to_contain_text("const z0")
    loc("#inward").click()
    loc("#outward").click()
    loc("#fit").click()
    loc("#animate").click()
    expect(loc("#animate")).to_contain_text("暂停")
    loc("#animate").click()
    dispatch(page, "#slider", 20)
    expect(loc("#hour")).to_have_text("+120 h")
    loc("#language").click()
    expect(loc("#new")).to_have_text("New case")
    loc('[data-at="120"]').click()
    expect(loc('[data-score="program"]')).to_contain_text("1228.5")
    expect(loc("#groupSize")).to_contain_text("126 storms")
    narrow(page)
    print(
        "Cyclone map, archive, intervention, observed errors and missing tracks passed",
        flush=True,
    )


def go(page):
    loc = page.locator
    expect(loc("#loading")).to_be_hidden()
    expect(loc("#turn")).to_contain_text("96")
    expect(loc("#picks")).to_be_hidden()
    narrow(page)
    loc("#answer").click()
    expect(loc("#choices button").first).to_have_text("E13")
    expect(loc("#why")).to_contain_text("H2")
    expect(loc("#rule")).to_have_value("3")
    expect(loc("#goSource .line-out")).to_contain_text("+0.5400")
    loc("#ablate").click()
    expect(loc("#impact")).to_contain_text("E13 → H2")
    expect(loc("#impact")).to_contain_text("245")
    loc("#cross").click()
    expect(loc("#impact")).to_contain_text("D9 → D1")
    expect(loc("#turn")).to_contain_text("108")
    loc("#compare button").nth(2).click()
    choice = loc("#candidate").input_value()
    loc("#trace").click()
    expect(loc("#candidate")).to_have_value(choice)
    loc("#branch").click()
    loc("#goban").press("Enter")
    expect(loc("#turn")).to_contain_text("110")
    loc("#undo").click()
    expect(loc("#turn")).to_contain_text("108")
    loc("#white").click()
    expect(loc("#turn")).to_contain_text("2")
    loc("#pass").click()
    expect(loc("#turn")).to_contain_text("4")
    loc("#hint").click()
    expect(loc("#choices button")).to_have_count(5)
    loc('[data-mode="replay"]').click()
    expect(loc("#games option")).to_have_count(24)
    dispatch(page, "#progress", 20)
    loc("#ahead").click()
    expect(loc("#count")).to_contain_text("21 /")
    loc("#end").click()
    expect(loc("#reply")).to_contain_text("100.5")
    with page.expect_download() as save:
        loc("#record").click()
    assert (
        save.value.path().read_bytes()
        == (
            Path(__file__).resolve().parents[1]
            / "experiments/go_anchor/games/kata1-11719-b.sgf"
        ).read_bytes()
    )
    loc("#language").click()
    expect(loc("#reply")).to_contain_text("White wins")
    loc('[data-mode="play"]').click()
    expect(loc("#turn")).to_contain_text("Move 4")
    loc('[data-mode="guess"]').click()
    pos = loc("#case").inner_text(), loc("#turn").inner_text()
    loc("#fresh").click()
    assert pos != (loc("#case").inner_text(), loc("#turn").inner_text())
    loc("#guessPass").click()
    expect(loc("#compare button")).to_have_count(4)
    narrow(page)
    print(
        "Go move choices, exact branches, ablation, replay, SGF and human play passed",
        flush=True,
    )


STUDIES = {
    "flight": flight,
    "stereo": stereo,
    "speech": speech,
    "cyclone": cyclone,
    "go": go,
}
