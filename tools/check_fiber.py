"""Offline Playwright regression for the 10G desk. Run after ledhot.build --offline."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(browser, url, width, shots):
    mobile = width <= 480
    ctx = browser.new_context(viewport={"width": width, "height": 844 if mobile else 980},
                              locale="zh-CN", is_mobile=mobile, has_touch=mobile)
    ctx.grant_permissions(["clipboard-write", "clipboard-read"], origin=url)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(6000)
    el = page.locator
    tool = el(".fiber-tool")
    wall, box = el("#port-result"), el("#capacity-result")
    xa, hcf = box.locator(".rect-card").first, box.locator(".rect-card").last

    def snap(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert tool.evaluate("el => [el, ...el.querySelectorAll('table, button, .fiber-result, .rect-card')]"
                             ".every(x => x.scrollWidth <= x.clientWidth + 1)"), name
        if shots:
            expect(el("#toast")).to_be_hidden()
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=shots / f"fiber-{width}-{name}.png", animations="disabled",
                            full_page=True, clip=tool.bounding_box())

    def size(key, w, h):
        el(f"#{key}-w").fill(str(w))
        el(f"#{key}-h").fill(str(h))

    def preset(w, h, bits, hz):
        button = el(f'[data-example="{w},{h},{bits},{hz}"]')
        expect(button).to_have_text(f"{w}×{h} · {bits} bit · {hz} Hz")
        button.press("Enter")
        expect(button).to_be_focused()
        for field, value in zip(("box-w", "box-h", "depth", "frame"), (w, h, bits, hz)):
            expect(el("#" + field)).to_have_value(str(value))

    def copy(selector):
        el(selector).click()
        expect(el("#toast")).to_contain_text("已复制")
        return page.evaluate("navigator.clipboard.readText()")

    page.goto(url + "/?view=control")
    el('.compare-card a[href*="desk=fiber"]').click()
    expect(tool).to_be_visible()
    expect(el("#wall-w")).to_have_value("3840")
    expect(el("#wall-h")).to_have_value("2160")
    expect(hcf).to_contain_text("12 bit、960×540、60 Hz")
    expect(hcf.locator("svg")).to_have_count(1)
    assert el(".fiber-ports td").all_text_contents() == ["659.7", "494.7", "439.8", "329.8", "247.3", "219.9"]
    snap("default")

    preset(640, 480, 12, 60)
    expect(xa).to_contain_text("宽 640 超过 620")
    expect(xa).to_contain_text("宽超 20 列")
    size("box", 620, 512)
    expect(xa.locator(".within")).to_be_visible()
    el("#box-w").press("ArrowUp")
    expect(xa).to_contain_text("宽 621 超过 620")
    preset(960, 540, 8, 60)
    expect(wall).to_contain_text("650 万")
    expect(wall).to_contain_text("659.7 万")
    expect(hcf).to_contain_text("8 bit 单卡带载未确认")
    size("box", 1024, 512)
    expect(xa.locator(".within")).to_be_visible()
    el("#depth").select_option("10")
    expect(xa.locator(".within")).to_be_visible()
    size("box", 512, 1024)
    expect(xa).to_contain_text("高 1024 超过 512")
    expect(xa).to_contain_text("不能默认旋转")
    snap("portrait")

    preset(768, 432, 10, 120)
    expect(wall).to_contain_text("8,294,400 像素 ÷ 2,473,000")
    expect(wall).to_contain_text("至少 4 个主用发送光口")
    expect(xa).to_contain_text("无法判断")
    expect(hcf).to_contain_text("10 bit 单卡带载未确认")
    expect(box.locator("svg")).to_have_count(0)
    snap("4k")
    text = copy("[data-copy-fiber]")
    for value in ("3840×2160", "768×432", "10 bit · 120 Hz", "2,473,000", "至少 4 个主用发送光口",
                  "逐口分箱", "不含备份", "报价", "HCF10 · 待确认", "XA100 OPT · 待确认", "不能套用"):
        assert value in text, value
    for path in ("#even-at-higher-bit-depth-the-loading-capacity-per-port-remains-impressive",
                 "#why-choose-10g", "#specifications", "#receiving-card",
                 "/technology/15622.html", "OutputCard#interface"):
        link = tool.locator(f'a[href$="{path}"]').first
        assert link.get_attribute("href") in text and link.get_attribute("target") == "_blank", path
    assert "support.colorlightinside.com" not in text and "图 3" in text and "图 4" in text
    for figure in ("图 3", "图 4"):
        link = tool.locator("table a").filter(has_text=figure)
        assert link.get_attribute("href").endswith("/technology/15622.html")
    if shots:
        (shots / f"fiber-{width}-checklist.txt").write_text(text, encoding="utf-8", newline="\n")

    el("#depth").select_option("12")
    expect(hcf).to_contain_text("12 bit、768×432、120 Hz")
    expect(hcf.locator(".within")).to_be_visible()
    el("#box-h").press("ArrowUp")
    expect(hcf).to_contain_text("高 433 超过 432")
    el("#theme").click()
    expect(el("html")).to_have_attribute("data-theme", "dark")
    snap("dark")
    # Two optical links have enough pixels, but fit only 24 of the 25 whole cabinets.
    size("wall", 5120, 2560)
    size("box", 1024, 512)
    el("#frame").select_option("60")
    el("#depth").select_option("8")
    expect(el("#pixel-limit")).to_contain_text("至少 2 个")
    expect(el("#box-limit")).to_contain_text("至少 3 个")
    packed = copy("[data-copy-fiber]")
    assert "共 25 箱" in packed and "最多带 12 个整箱" in packed and "整箱不跨口 · 至少 3 个" in packed
    size("wall", 6144, 3072)
    expect(el("#box-limit")).to_contain_text("至少 3 个")
    expect(el(".board-alert")).to_contain_text("17,694,720 像素。整屏总量已超出单板上限")
    size("wall", 5120, 2560)
    expect(el(".board-alert")).to_have_count(0)
    el("#depth").select_option("12")
    expect(wall).to_contain_text("13,194,440")
    el("#depth").select_option("8")
    el("#box-w").fill("1023")
    expect(el("#box-limit")).to_contain_text("无法整箱拼齐")
    size("box", 5120, 2560)
    expect(el("#box-limit")).to_contain_text("单口放不下一箱")
    # Exactly one port, then one pixel-wide column beyond that port.
    for hz, row in [(60, [6597, 4947, 4398]), (120, [3298, 2473, 2199])]:
        el("#frame").select_option(str(hz))
        for bits, kilo in zip((8, 10, 12), row):
            el("#depth").select_option(str(bits))
            size("wall", kilo, 1000)
            expect(wall).to_contain_text(f"{kilo*1000:,} 像素/口")
            expect(wall).to_contain_text("至少 1 个")
            el("#wall-w").press("ArrowUp")
            expect(wall).to_contain_text("至少 2 个")
    size("wall", 2473, 3000)
    preset(768, 432, 10, 120)
    expect(wall).to_contain_text("至少 3 个")
    el(".intro [data-follow]").click()
    expect(wall).to_contain_text("7,419,000")
    expect(box).to_contain_text("768×432")
    second = copy("[data-copy-list]")
    assert "2473×3000" in second and "至少 3 个" in second and "8,294,400" not in second

    for field, target, stable in [("wall-w", wall, box), ("box-h", box, el("#pixel-limit"))]:
        original = el("#" + field).input_value()
        previous = stable.inner_text()
        for bad in ("", "0", "-1", "32769", "2.5"):
            el("#" + field).fill(bad)
            expect(target).to_contain_text("请输入")
            assert "像素" not in target.inner_text() and stable.inner_text() == previous
        el("[data-copy-fiber]").click()
        expect(el("#toast")).to_contain_text("未复制")
        expect(el("#" + field)).to_be_focused()
        assert page.evaluate("navigator.clipboard.readText()") == second
        snap("invalid-" + field)
        el("#" + field).fill(original)
    size("wall", 32768, 32768)
    expect(wall).to_contain_text("1,073,741,824")
    size("wall", 1, 1)
    expect(wall).to_contain_text("至少 1 个")
    page.goto(url + "/?view=topics&desk=fiber")
    expect(tool).to_be_visible()
    el(".intro a[href='?view=topics']").click()
    el('.desk-card a[href*="desk=cards"]').first.click()
    assert "COEX" not in copy("[data-copy-list]")
    el(".intro a[href='?view=topics']").click()
    el('.desk-card a[href*="desk=fiber"]').first.click()
    expect(tool).to_be_visible()
    assert not errors, errors
    ctx.close()
    print(f"OK {width}px: presets, receiver limits, COEX chart, clipboard, invalid input, keyboard, theme and navigation", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--widths", type=int, nargs="+", default=[1440, 390])
    args = parser.parse_args()
    if not (args.dist / "index.html").is_file():
        parser.error("Build the static site first or specify --dist")
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(args.dist))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as api:
                browser = api.chromium.launch()
                for width in args.widths:
                    exercise(browser, f"http://127.0.0.1:{server.server_port}", width, args.screenshots)
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
