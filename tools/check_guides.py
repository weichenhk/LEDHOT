"""Check bilingual field notes, arithmetic, sharing and printable sheets locally or on Pages."""
import argparse
import functools
import json
import math
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright

from browser_check import Quiet


def check_early_switch(browser, base, offline=False):
    """Simulate a delayed main bundle and a second click before hashchange."""
    page = browser.new_page(viewport={"width":390, "height":844}, is_mobile=True, has_touch=True)
    page.route("**/guides.js*", lambda route: route.fulfill(content_type="application/javascript", body=""))
    try:
        for source, target, anchor in [
            ("guides/novalct-screen-configuration/", "en/novalct-screen-configuration/", "#no-screen"),
            ("en/led-controller-versions/", "guides/led-controller-versions/", "#huidu"),
        ]:
            page.goto(urljoin(base,source) + "?local=private#unrecognized")
            target_url = urljoin(base,target) + ("index.html" if offline else "")
            assert page.locator(".utilities [data-translation]").evaluate("el=>el.href") == target_url
            page.evaluate("""anchor => {
                document.querySelector('.jump-list a[href="' + anchor + '"]').click();
                document.querySelector('.utilities [data-translation]').click();
            }""",anchor)
            expect(page).to_have_url(target_url + anchor)
    finally:
        page.close()


def run(browser, base, site, width, dark, output):
    page = browser.new_page(viewport={"width": width, "height": 900},
                            color_scheme="dark" if dark else "light",
                            permissions=["clipboard-read", "clipboard-write"])
    page.set_default_timeout(5000)
    page.set_default_navigation_timeout(45000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("request", lambda req: errors.append(req.url) if not req.url.startswith(base) else None)
    el = page.locator
    count = 0

    def shot(name, selector=None):
        assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
          '.table-wrap, .fields, .field-links, .guide-actions, .port-strips')].every(
            n => n.scrollWidth <= n.clientWidth + 1)"""), (name, width)
        if output:
            file = output / f"{name}-{width}-{'dark' if dark else 'light'}.png"
            if selector:
                el(selector).screenshot(path=file)
            else:
                page.screenshot(path=file)

    def pdf(name):
        page.emulate_media(media="print")
        expect(el(".print-source")).to_be_visible()
        expect(el(".guide-actions")).to_be_hidden()
        if output:
            page.pdf(path=output / (name + ".pdf"), format="A4",
                     margin=dict(top="14mm", bottom="14mm", left="12mm", right="12mm"))
        page.emulate_media(media="screen")

    def clipboard():
        return page.evaluate("navigator.clipboard.readText()")

    page.goto(base)
    expect(page).to_have_title(el('meta[property="og:title"]').get_attribute("content"))
    page.goto(urljoin(base, "?view=control"))
    shot("entry", "#field-guides")
    el(".field-tools a[href*='novalct']").click()
    expect(el("h1")).to_contain_text("发送卡")
    el(".jump-list a[href='#no-screen']").click()
    el(".utilities [data-translation]").click()
    expect(el("html")).to_have_attribute("lang", "en")
    assert page.url.endswith("#no-screen")
    el("[data-copy-url]").click()
    assert clipboard() == site + "en/novalct-screen-configuration/#no-screen"
    shot("connection")
    for query, slug in [("NovaLCT 未检测到发送卡", "novalct-screen-configuration"),
                        ("LED显示屏分辨率怎么算", "led-display-calculator"),
                        ("LED显示屏报价明细", "led-display-quote")]:
        page.goto(urljoin(base, "?view=home&q=" + query))
        expect(el(f"#field-guides a[href*='{slug}']")).to_have_count(1)
    el("#field-guides a[href*='led-display-quote']").click()
    for zh in (True, False):
        expect(el("html")).to_have_attribute("lang", "zh-CN" if zh else "en")
        shot("unit-prices-" + str(zh), ".price-grid")
        with page.expect_download() as dl:
            el('a[download][href$=".xlsx"]').click()
        assert dl.value.path().read_bytes().startswith(b"PK\x03\x04")
        for name, amount in (("baseA", "10555"), ("baseB", "11856"), ("extraA", "2100"), ("extraB", "400")):
            el(f"[name={name}]").fill(amount)
        expect(el("output")).to_contain_text("¥399" if zh else "$399")
        el("[name=area]").fill("15")
        expect(el("output")).to_contain_text("843.67")
        expect(el("output")).to_contain_text("817.07")
        el("[name=currency]").select_option("USD" if zh else "CNY")
        expect(el("output")).to_contain_text("$399" if zh else "¥399")
        el("[name=area]").fill("0")
        expect(el("[data-print]")).to_be_disabled()
        expect(el("output")).not_to_contain_text("399")
        el('[aria-controls="worked-example"]').click()
        expect(el("output")).to_contain_text("$399")
        expect(el("[data-print]")).to_be_enabled()
        el('[aria-controls="my-quotes"]').click()
        expect(el("[data-print]")).to_be_disabled()
        el("[name=area]").fill("15")
        el(".quote-notes summary").click()
        el(".quote-notes textarea").first.fill("Private sample 45")
        el("[data-copy-url]").click()
        assert clipboard() == site + ("guides/led-display-quote/" if zh else "en/compare-led-wall-quotes/")
        shot("compare-" + str(zh), "[data-calc=quotes]")
        if width > 1000:
            pdf("compare-" + str(zh))
        if zh:
            el(".utilities [data-translation]").click()
    # Leave only the unknown field blank. The threshold must never become
    # a winning bid, a printable total or part of the supplier question.
    gap = el("[data-break-even]")
    el("[name=currency]").select_option("USD")
    for key, value in (("baseA", "100000"), ("baseB", "96000"), ("extraA", "0"), ("extraB", "")):
        el(f"[name={key}]").fill(value)
    expect(gap).to_contain_text("B breaks even at $4,000")
    expect(el("[data-print]")).to_be_disabled()
    expect(el("output")).to_contain_text("incomplete")
    el("[data-copy-text=supplier-question]").click()
    assert clipboard() == el("#supplier-question").inner_text()
    assert not any(ch.isdigit() for ch in clipboard()) and "Private" not in clipboard()
    shot("break-even", "[data-calc=quotes]")
    for value, text in (("3999.99", "B costs $0.01 less"), ("4000", "Equal totals"),
                        ("4000.01", "A costs $0.01 less")):
        el("[name=extraB]").fill(value)
        expect(el("output")).to_contain_text(text)
        expect(gap).to_be_hidden()
    el("[name=extraB]").fill("")
    el("[name=extraA]").fill("")
    expect(gap).to_contain_text("Both offers")
    el("[name=extraB]").fill("0")
    expect(gap).to_contain_text("A is already $4,000 above B")
    el("[name=baseA]").fill("96000")
    expect(gap).to_contain_text("confirmed zero")
    el("[name=currency]").select_option("CNY")
    el("[name=baseA]").fill("95999.99")
    expect(gap).to_contain_text("A breaks even at ¥0.01")
    el('[aria-controls="worked-example"]').click()
    expect(gap).to_be_hidden()
    el('[aria-controls="my-quotes"]').click()
    expect(gap).to_be_visible()
    el("[name=baseA]").fill("-1")
    expect(gap).to_be_hidden()
    el("[data-reset]").click()
    expect(gap).to_be_hidden()
    el(".mast nav a[href*='led-wall-calculator']").click()
    for zh in (False, True):
        expect(el("html")).to_have_attribute("lang", "zh-CN" if zh else "en")
        output_text = el("output")
        expect(output_text).to_contain_text("5∶3")
        el("[name=layout]").select_option("fit")
        for key, value in (("targetW", "5.2"), ("targetH", "3.1")):
            el(f"[name={key}]").fill(value)
        expect(output_text).to_contain_text("10 × 6 = 60")
        expect(output_text).to_contain_text("200 mm")
        expect(output_text).to_contain_text("100 mm")
        el("[name=layout]").select_option("cover")
        expect(output_text).to_contain_text("11 × 7 = 77")
        expect(output_text).to_contain_text("300 mm")
        expect(output_text).to_contain_text("400 mm")
        expect(output_text).to_contain_text("1,408 × 896")
        expect(output_text).to_contain_text("整行走线最少网口 · 3" if zh else "full rows · 3")
        if not zh:
            el("[data-brief] summary").click()
            brief = el("#supplier-brief")
            for text in ("Cover at least 5.2 × 3.1 m", "11 × 7 = 77", "650,000", "full rows · 3"):
                expect(brief).to_contain_text(text)
            el("[data-copy-text=supplier-brief]").click()
            handoff = brief.text_content()
            assert clipboard().replace("\r\n", "\n") == handoff
            with page.expect_download() as saved:
                el("[data-download-brief]").click()
            assert saved.value.path().read_text(encoding="utf-8-sig").strip() == handoff
            el("[name=budget]").fill("100")
            expect(el("[data-brief]")).to_be_hidden()
            assert not brief.text_content()
            el("[name=budget]").fill("650000")
            expect(brief).to_be_visible()
            shot("supplier", "[data-brief]")
        shot("size-" + str(zh), "[data-calc=wall]")
        if width > 1000:
            pdf("size-" + str(zh))
        el("[name=layout]").select_option("fit")
        if not zh:
            expect(brief).to_contain_text("Fit inside 5.2 × 3.1 m")
            expect(brief).to_contain_text("10 × 6 = 60")
        for too_small in ("0.01", "", "0", "2.9999"):
            el("[name=targetW]").fill(too_small)
            expect(el(".screen")).to_be_hidden()
            expect(el("[data-print]")).to_be_disabled()
        el("[name=targetW]").fill("5000")
        expect(el("[data-print]")).to_be_disabled()
        el("[name=targetW]").fill("5.005")
        el("[name=width]").fill("500.5")
        el("[name=targetH]").fill("3")
        for mode in ("fit", "cover"):
            el("[name=layout]").select_option(mode)
            expect(output_text).to_contain_text("10 × 6 = 60")
            expect(output_text).to_contain_text("尺寸恰好吻合" if zh else "Exact size match")
        el("[data-reset]").click()
        expect(el("[name=layout]")).to_have_value("grid")
        expect(output_text).to_contain_text("983,040")
        with page.expect_popup() as opened:
            el("a[href*='?example=mx40']").click()
        preset = opened.value
        mx_result = preset.locator("output")
        expect(mx_result).to_contain_text("6,635,520")
        expect(mx_result).to_contain_text("至少 22 口" if zh else "≥ 22 ports")
        expect(mx_result).to_contain_text("整行走线最少网口 · 单口放不下" if zh else "full rows · Cannot fit")
        expect(mx_result).to_contain_text("整列走线最少网口 · 18" if zh else "full columns · 18")
        expect(preset.locator("[data-budget-note]")).to_contain_text("A10s Pro")
        preset.locator("[name=budget]").fill("663552")
        expect(preset.locator("[data-budget-note]")).to_be_hidden()
        expect(mx_result).to_contain_text("至少 20 口" if zh else "≥ 20 ports")
        preset.locator("[data-reset]").click()
        expect(preset.locator("[name=budget]")).to_have_value("659722")
        preset.close()
        if not zh:
            el(".utilities [data-translation]").click()
    assert page.evaluate("localStorage.length") == 0

    page.goto(urljoin(base, "?view=control"))
    expect(el("#field-guides [data-vendor]")).to_have_count(3)
    el("#field-guides a[href*='novastar-h2']").click()
    for lang in ("zh-CN", "en"):
        expect(el("html")).to_have_attribute("lang", lang)
        zh = lang == "zh-CN"
        expect(page.get_by_role("group", name="分享与订阅" if zh else "Share and subscribe",
                                exact=True)).to_be_visible()
        assert el(".crumb a").evaluate("a => getComputedStyle(a).textDecorationLine.includes('underline')")
        expect(el("output")).to_contain_text("7,177,600")
        expect(el("output")).to_contain_text("4,800,000")
        shot("port-" + lang, ".fiber-budget")
        if not dark:
            pdf("h2-" + lang)
        historical = el("[data-ceilings]")
        historical.locator("summary").click()
        el("[name=width]").fill("6000")
        el("[name=height]").fill("4000")
        expect(historical).to_contain_text("3,200,000")
        expect(historical).to_contain_text("17,600,000")
        el("[name=width]").fill("5200")
        expect(historical).to_contain_text("等于整机上限" if zh else "At the published maximum")
        historical.locator("summary").click()
        for bits, receiver, cap in [(8, "unknown", 6500000), (10, "common", 3250000),
                                    (10, "specified", 4800000)]:
            el("[name=bits]").select_option(str(bits))
            if bits == 10:
                el("[name=receiver]").select_option(receiver)
            else:
                expect(el("[name=receiver]")).to_be_hidden()
            for cards in (1, 2):
                el("[name=cards]").select_option(str(cards))
                for w, h, x, y in [(7680, 4320, 480, 480), (9600, 4800, 480, 480),
                                   (640, 360, 320, 180), (3000, 3000, 3000, 3000),
                                   (1921, 1080, 480, 360)]:
                    page.evaluate("""values => {
                      for (const [name, value] of Object.entries(values))
                        document.querySelector('[name='+name+']').value=value;
                      document.querySelector('[name=width]').dispatchEvent(new Event('input',{bubbles:true}));
                    }""", dict(width=w, height=h, cabW=x, cabH=y))
                    answer = el("output").inner_text()
                    assert f"{w*h:,}" in answer and f"{cap*4*cards:,}" in answer, answer
                    if w*h > cap*4*cards:
                        assert f"{w*h-cap*4*cards:,}" in answer, answer
                    if w % x or h % y:
                        assert ("无法整除" if zh else "does not match") in answer
                        assert ("按整箱" if zh else "Whole-cabinet minimum") not in answer
                    elif x*y > cap:
                        assert ("一个整箱" if zh else "One whole cabinet") in answer
                    else:
                        minimum = math.ceil((w//x)*(h//y) / (cap//(x*y)))
                        assert (f"按整箱至少 {minimum} 口" if zh else
                                f"Whole-cabinet minimum {minimum}") in answer, answer
                    count += 1
        for bad in ("", "0", "-5", "2.5", "100001"):
            el("input[name=width]").fill(bad)
            expect(el("[data-print]")).to_be_disabled()
            expect(historical).to_be_hidden()
            assert "4,800,000" not in el("output").inner_text()
        el("[data-reset]").click()
        expect(el("[name=receiver]")).to_have_value("unknown")
        expect(el("[data-print]")).to_be_enabled()
        el("[data-copy-text]").click()
        assert clipboard() == el("#h2-request").inner_text().strip()
        if zh:
            el(".utilities [data-translation]").click()
    el(".related a[href*='controller-versions']").click()
    expect(page.get_by_role("navigation", name="Jump to a vendor")).to_be_visible()
    el(".jump-list a[href='#huidu']").click()
    el("[data-copy-url]").click()
    assert clipboard() == site + "en/led-controller-versions/#huidu", clipboard()
    el(".utilities [data-translation]").click()
    assert page.url.endswith("#huidu")
    expect(page.get_by_role("navigation", name="按厂商定位")).to_be_visible()
    expect(el("#huidu")).to_contain_text("灰度")
    shot("versions")
    el("[data-copy-feed]").click()
    assert clipboard() == site + "guides/feed.xml"
    page.goto(page.url.split("#")[0] + "?project=do-not-share#private")
    el("[data-copy-url]").click()
    assert clipboard() == site + "guides/led-controller-versions/"
    el(".related a[href*='receiving-card-handover']").click()
    for lang in ("zh-CN", "en"):
        boxes = el(".check-sheet input")
        expect(boxes).to_have_count(7)
        boxes.first.check()
        boxes.nth(5).check()
        expect(el("output")).to_contain_text("2 / 7")
        shot("checklist-" + lang, ".check-sheet")
        if not dark:
            pdf("handover-" + lang)
        el("[data-sheet-reset]").click()
        expect(el("output")).to_contain_text("0 / 7")
        assert page.evaluate("localStorage.length") == 0
        if lang == "zh-CN":
            el(".utilities [data-translation]").click()
    page.goto(urljoin(base, "?view=home&q=rcfgx"))
    expect(el("#field-guides [data-vendor]")).to_have_count(1)
    expect(el(".search-empty")).to_contain_text("上方资料")
    shot("search")
    for query, slug in (("换接收卡", "led-wall-receiving-card-handover"),
                        ("整屏映射", "led-wall-receiving-card-handover"),
                        ("矩阵模式", "led-controller-versions"), ("维保报价", "led-maintenance-cost"),
                        ("备件成本", "led-maintenance-cost")):
        page.goto(urljoin(base, "?view=home&q=" + query))
        expect(el("#field-guides [data-vendor]")).to_have_count(1)
        expect(el(f"#field-guides a[href*='{slug}']")).to_be_visible()
    el("#field-guides [data-vendor]").click()
    expect(el("h1")).to_contain_text("备件成本")
    page.goto(urljoin(base, "?view=home&q=H2%20备件成本"))
    expect(el("#field-guides")).to_have_count(0)
    page.goto(urljoin(base, "?company=kystar"))
    el("#field-guides [data-vendor]").click()
    assert page.url.endswith("#kystar")
    page.goto(urljoin(base, "en/index.html"))
    for i, feed in enumerate(("guides.xml", "feed.xml")):
        el("#updates [data-copy-feed]").nth(i).click()
        assert clipboard() == site + "en/" + feed
        el("#updates summary").nth(i).click()
    shot("field-notes", "#updates")
    el("#updates a[href='#editorial']").click()
    expect(el("#editorial")).to_have_attribute("open", "")
    # Deny clipboard writes as on a restricted browser. The fallback should
    # disappear when inputs change and must not affect subsequent navigation.
    page.goto(urljoin(base, "en/led-wall-calculator/index.html?project=private"))
    page.evaluate("Object.defineProperty(navigator,'clipboard',{value:null, configurable:true})")
    el("[data-brief] summary").click()
    el("[data-copy-text=supplier-brief]").click()
    manual = el("[data-brief] .copy-result textarea")
    expect(manual).to_have_value(el("#supplier-brief").text_content())
    assert "private" not in manual.input_value()
    el("[name=cols]").fill("4")
    expect(manual).to_have_count(0)
    page.goto(urljoin(base, "en/index.html"))
    el("#field-guides a[href$='#colorlight']").click()
    expect(el("#colorlight")).to_contain_text("HCF10")
    shot("version-en")
    assert not errors, errors
    page.close()
    print(f"OK {width}px {'dark' if dark else 'light'} · {count} calculations, share, links and handover", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--dist", type=Path, default=Path("dist"))
    target.add_argument("--url", help="Published HTTPS directory URL, including any project subpath")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    if args.url:
        base = args.url.rstrip("/") + "/"
        if not base.startswith("https://") or "?" in base or "#" in base:
            parser.error("Use an HTTPS directory without query parameters or fragments")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for width, dark in [(1280, False), (390, True)]:
                    run(browser, base, base, width, dark, args.output)
            finally:
                browser.close()
        return
    data = json.loads((args.dist / "api/v1.json").read_bytes())
    handler = functools.partial(Quiet, directory=str(args.dist))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        try:
            check_early_switch(browser, f"http://127.0.0.1:{server.server_port}/", data["offline"])
            for width, dark in [(1440, False), (390, True), (320, False)]:
                run(browser, f"http://127.0.0.1:{server.server_port}/", data["site"], width, dark, args.output)
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
