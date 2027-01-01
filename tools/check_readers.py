"""Exercise reader decisions in Chromium using a dated, network-free sample."""
import argparse
import json
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_check import Quiet

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from ledhot.build import render
from test_reader_context import sample_edition


def exercise(browser, url, width, shots):
    ctx = browser.new_context(viewport=dict(width=width, height=844 if width < 600 else 960),
                              locale="zh-CN", timezone_id="Asia/Shanghai", has_touch=width < 600,
                              is_mobile=width < 600, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    el = page.locator

    def visit(query):
        page.goto(url + query)
        expect(el("nav [aria-current]")).to_have_count(1)

    def snap(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, name)
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=shots / f"{name}-{width}.png", animations="disabled")

    def copy(selector):
        el(selector).click()
        return page.evaluate("navigator.clipboard.readText()")

    visit("?view=control")
    if width <= 860:
        for target in ("view=catalog", "desk=fiber"):
            expect(el(f".at-door a[href*='{target}']")).to_be_in_viewport()
    snap("start")
    visit("?view=atlas&mode=timeline&company=huidu&pick=huidu-ai")
    card_url = page.url
    card = el(".at-large [data-clip]")
    el(".at-large [data-story]").click()
    el("dialog [data-clip]").click()
    expect(card).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    expect(page).to_have_url(card_url)
    expect(card).to_have_text("已加入选题夹")
    card.click()
    el(".at-large [data-story]").click()
    expect(el("dialog [data-clip]")).to_have_attribute("aria-pressed", "false")
    ids = {e["id"] for key in ("events", "archive") for e in json.loads(el("#edition").text_content())[key]}
    story, when = (("nova-h23", "媒体报道日 2026-11-25") if "nova-h23" in ids
                   else ("hynamic-1330", "版本说明日 2026-11-02"))
    for ident in (story, "huidu-ai"):
        visit("?view=home&story=" + ident)
        label = el(".story-label")
        expect(label).to_contain_text("能力扩展" if ident == story else "发布会日期 2026-10-20")
        assert "新品发布" not in label.inner_text()
        close = el("dialog [data-action=close]").bounding_box()
        for part in el(".story-label div span").all():
            box = part.bounding_box()
            assert box["x"] + box["width"] <= close["x"] or box["y"] >= close["y"] + close["height"]
        el("dialog [data-clip]").click()
        snap(ident)
        page.keyboard.press("Escape")
        expect(el("#earnings")).to_be_visible()
        assert "story=" not in page.url
    visit("?view=saved&tab=clips")
    expect(el(f"[data-article={story}] .category")).to_have_text("能力扩展")
    with page.expect_download() as download:
        el("[data-packet]").click()
    packet = download.value.path().read_text("utf8")
    for required in (when + " · 能力扩展", "发布会日期 2026-10-20", "最近报道日 2026-10-21", "VP12"):
        assert required in packet, required
    assert "· 新品发布" not in packet
    el(f"[data-article={story}] .bookmark").click()
    el(f"[data-article={story}] [data-clip]").click()
    expect(el(f"[data-article={story}]")).to_have_count(0)
    visit("?view=saved")
    expect(el(f"[data-article={story}]")).to_have_count(1)

    visit("?view=atlas&mode=timeline&anchor=digibird&vs=novastar%2Chuidu&line=video&kind=product&span=30")
    el(".at-empty a").filter(has_text="90 天").click()
    expect(el("[data-atlas-filter=line]")).to_have_value("video")
    expect(el("[data-atlas-filter=kind]")).to_have_value("product")
    snap("timeline")
    link = copy("[data-copy-timeline]")
    assert parse_qs(urlsplit(link).query) == parse_qs(urlsplit(page.url).query)
    el("[data-peer-brief]").click()
    brief = el("#at-brief-text").input_value()
    assert "参照" not in brief and "## 小鸟科技" not in brief
    assert "## 诺瓦星云" in brief and "## 灰度科技" in brief and brief.endswith(link)
    page.keyboard.press("Escape")
    visit("?view=atlas&mode=timeline&group=all")
    el(".at-stream > [data-more]").click()
    row = el(".at-stream > [data-identity]").nth(21)
    key = row.get_attribute("data-identity")
    row.locator("summary").first.click()
    row.get_by_text("单独查看", exact=False).click()
    expect(el(".at-large")).to_have_attribute("data-identity", key)
    page.go_back()
    expect(row).to_have_attribute("data-identity", key)
    expect(row.locator(".at-content > details[open]")).to_have_count(1)
    expect(row.get_by_text("单独查看", exact=False)).to_be_in_viewport()
    visit("?view=atlas&mode=timeline&company=colorlight&line=network")
    for key in ("color-infocomm-cn", "color-asia"):
        expect(el(f"[data-identity='{key}'] .at-badge")).to_have_text("公开展示")
    for company, code, pdf_page in (("colorlight", "color", 14), ("tricolor", "tri", 123)):
        visit(f"?view=atlas&mode=reports&company={company}&report={code}Q")
        panel = el(".at-fin-aside")
        expect(panel.locator("h3")).to_contain_text("2026三季报")
        expect(panel).to_contain_text("只摘录整体营收")
        expect(panel.locator(f"a[href$='#page={pdf_page}']")).to_have_count(1)
        panel.scroll_into_view_if_needed()
        snap(code + "-q3")
        panel.get_by_text("查看分项表", exact=True).click()
        expect(panel.locator("h3")).to_contain_text("2026中报")
        expect(el(".at-breakdown")).to_be_visible()

    edition = json.loads(el("#edition").text_content())
    articles = {e["id"]: e for e in edition["events"]}
    filtered = "rgb-mini-forecast" not in articles
    day = "2026-12-24" if filtered else "2026-12-25"
    visit("?view=daily&day=" + day)
    # New sources can add reporting to an existing day without changing the
    # editorial examples. Derive both counters independently of the page.
    selection = edition["briefs"][day]
    publishers = {s["id"]: s["publisher"] for s in edition["sources"]}
    reports = [r for key in selection for r in articles[key]["reports"]]
    unique = {publishers[r["source"]] for r in reports}
    assert ("hcf10" if filtered else "rgb-mini-forecast") in selection and "leica-geovid" in selection
    expect(el(".digest-meta")).to_contain_text(f"{len(selection)} 条精选 · {len(reports)} 篇报道 · {len(unique)} 家出版方")
    full = copy("[data-action=copy-day]")
    short = copy("[data-action=copy-day-short]")
    assert "全球开售日 2026-09-17" in full and ("HCF10" if filtered else "Micro RGB") in full and "microled-info.com" in full
    assert "全球开售日 2026-09-17" in short and len(short) < len(full)
    snap("daily")
    visit("?view=daily&day=2026-12-22")
    assert ("digibird.com.cn" if filtered else "20261222-63347") in copy("[data-action=copy-day-short]")
    visit("?view=saved&tab=clips")
    el("[data-article=huidu-ai] [data-clip]").click()
    for ident in ("kinglight-outdoor" if filtered else "shanghai-cob-cinema", "leica-geovid", "xmu-red-ingan"):
        visit("?story=" + ident)
        el("dialog [data-clip]").click()
    page.goto(url + "column/")
    expect(el(".selected h3")).to_have_text("资料汇编")
    prompt = copy("[data-action=prompt]")
    assert "选题资料汇编" in prompt and "二手" not in prompt and "undefined" not in prompt
    el("[data-action=compose]").click()
    draft = el("#markdown").input_value()
    assert draft.startswith("# 选题资料汇编") and "二手" not in draft and "undefined" not in draft
    assert all(t in draft for t in ("晶台" if filtered else "电影屏", "徕卡", "厦大", "全球开售日 2026-09-17", "论文发表日 2026-12-02"))
    snap("studio")
    page.locator("nav [data-tab=questions]").click()
    el("[data-q=Q01]").click()
    expect(el(".selected h3")).to_contain_text("650 万")
    el("[data-action=materials-only]").click()
    expect(el(".selected h3")).to_have_text("资料汇编")
    ctx.close()
    assert not errors, errors
    print(f"OK {width}px: dates, clips, export, filters, back, report periods, digests, studio", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--widths", type=int, nargs="+", default=[390, 1440])
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--site-dir", type=Path, help="Use a full local 2026-12-27 edition instead of sample data")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        directory = args.site_dir or Path(tmp)
        if not args.site_dir:
            render(sample_edition(), directory)
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=directory)) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            browser = pw.chromium.launch()
            try:
                for width in args.widths:
                    exercise(browser, f"http://127.0.0.1:{server.server_port}/", width, args.screenshots)
            finally:
                browser.close()
                server.shutdown()


if __name__ == "__main__":
    main()
