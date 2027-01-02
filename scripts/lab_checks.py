"""Interaction tests for self-contained labs, both live and offline."""

import re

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


STUDIES = {"flight": flight, "stereo": stereo, "speech": speech}
