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
    expect(el("#field-guides [data-vendor]")).to_have_count(3)
    el("#field-guides a[href*='novastar-h2']").click()
    for lang in ("zh-CN", "en"):
        expect(el("html")).to_have_attribute("lang", lang)
        zh = lang == "zh-CN"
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
    el(".jump-list a[href='#huidu']").click()
    el("[data-copy-url]").click()
    assert clipboard() == site + "en/led-controller-versions/#huidu", clipboard()
    el(".utilities [data-translation]").click()
    assert page.url.endswith("#huidu")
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
    page.goto(urljoin(base, "?company=kystar"))
    el("#field-guides [data-vendor]").click()
    assert page.url.endswith("#kystar")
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
            for width, dark in [(1440, False), (390, True), (320, False)]:
                run(browser, f"http://127.0.0.1:{server.server_port}/", data["site"], width, dark, args.output)
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
