"""Check local search against a built edition with the live catalog cache.

Run after the offline build: python -X utf8 tools/check_search.py --shots .work/search
"""

import argparse
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from playwright.sync_api import expect, sync_playwright

from atlas_check import website


def exercise(page, base, width, theme, shots):
    el = page.locator
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: None if r.url.startswith(base) else errors.append(r.url))

    def params():
        return dict(parse_qsl(urlsplit(page.url).query))

    def fit(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (page.url, width)
        assert not errors, errors
        if shots and name:
            page.screenshot(path=shots / f"{width}-{theme}-{name}.png", animations="disabled")

    def search(q):
        if width <= 900:
            el(".mobile-search").click()
        else:
            page.keyboard.press("/")
        box = el("#search input")
        expect(box).to_be_focused()
        box.fill(q)
        box.press("Enter")
        assert params().get("q") == q, page.url
        fit(None)

    def back(url):
        page.go_back()
        expect(page).to_have_url(url)
        expect(el("#search input")).to_have_value(params().get("q", ""))

    def tags(*expected):
        expect(el(".catalog-entry .product-tags span")).to_have_text(list(expected))
        expect(el(".catalog-entry .product-tags span").first).to_be_visible()

    page.goto(base)
    data = json.loads(el("#edition").text_content())
    catalogs = {c["id"]: c for c in data["control"]["catalogs"]}
    compact = "HD-VP12/10/8/6"
    assert compact in catalogs["huidu-model"]["values"], "Build with the live .cache/catalog.json"
    if theme == "dark":
        el("#theme").click()
    expect(el("html")).to_have_attribute("data-theme", theme)

    # Starting on the professional homepage, keep source records separate from news.
    search("VP12")
    results = page.url
    expect(el(".feed-bar .updated")).to_have_text("0 条")
    expect(el(".search-total")).to_have_text(["产品与版本 1 项", "公司图谱 2 条"])
    expect(el(".search-hit").first).to_contain_text(compact)
    fit("home")
    el(".search-hit[href*='view=catalog']").click()
    assert params() == {"view": "catalog", "company": "huidu", "q": "VP12"}
    tags(compact)
    expect(el(".catalog-entry .section-bar a")).to_have_attribute("href", catalogs["huidu-model"]["url"])
    page.reload()
    tags(compact)
    fit("catalog")
    back(results)
    el(".search-hit[href*='line=video']").click()
    expect(el(".at-detail")).to_contain_text("VP12")
    expect(el(".at-detail .at-proof a").first).to_be_visible()
    back(results)
    el(".search-hit[href*='pick=huidu-ai']").click()
    expect(el(".at-large time")).to_have_text("2026-10-20")
    expect(el(".at-large .at-parts")).to_contain_text("按具体型号核对")
    expect(el(".at-large .at-proof a").first).to_be_visible()
    back(results)

    for q, label in (("VP6", compact), ("HDSetPro", "HDSetPro_V"), ("NovaLCT", "NovaLCT V"),
                     ("V5.9.4", "NovaLCT V5.9.4"), ("VMP", "VMP V"), ("LEDSetting", "LEDSetting V")):
        search(q)
        expect(el(".search-hit[href*='view=catalog']")).to_contain_text(label)
        if q == "V5.9.4":
            fit("version")
    expect(el(".search-hit[href*='pick=ledsetting-26']")).to_have_count(1)

    page.goto(base + "?view=catalog&company=huidu")
    for q in ("VP6", "VP12", "HD-VP12", compact):
        search(q)
        tags(compact)
        expect(el(".search-hit[href*='line=video']")).to_have_count(1)
    search("HDSetPro")
    tags("HDSetPro_V1.0.1.10")
    fit("software")
    search("V5.9.4")
    expect(el(".catalog-entry")).to_have_count(0)
    assert params()["company"] == "huidu"
    fit("scoped")
    el(".search-empty a").click()
    tags("NovaLCT V5.9.4")
    assert el(".catalog-note a").get_attribute("href").endswith("#page=28")
    el(".brand-nav a[href*='company=novastar']").click()
    assert params()["q"] == "V5.9.4"
    for q, value in [("NovaLCT　Ｖ５．９．４", "NovaLCT V5.9.4"), ("V5.9.2", "NovaLCT V5.9.2"),
                     ("VMP (Mac) 1.5.0", "Coex VMP V1.5.0 (Mac)"), ("诺瓦 BR840", "BR840")]:
        search(q)
        if q == "诺瓦 BR840":
            expect(el(".catalog-entry .product-tags span").first).to_have_text(value)
        else:
            tags(value)
        if "5.9.2" in q or "1.5.0" in q:
            expect(el(".catalog-note")).to_have_count(0)
    el(".search-heading a").click()
    assert params() == {"view": "catalog", "company": "novastar"}
    el(".brand-nav a").first.click()
    for q in ("2.6", "V2.6", "LEDSetting 2.6", "卡莱特 2.6"):
        search(q)
        tags("LEDSetting V2.6")
    search("2.2.6")
    tags("LEDSetting V2.2.6")
    expect(el(".catalog-note")).to_have_count(0)
    if "A10s Plus-N" in catalogs["nova-card"]["values"]:
        search("A10s Plus-N")
        expect(el(".catalog-entry .product-tags").get_by_text("A10s Plus-N", exact=True).first).to_be_visible()
    for q in ("VP1", "VP80", "HD-VP13", "VP3060", "V2.60", "594", "V2.6 V2.2.6", "DH7508SDH7512S"):
        search(q)
        expect(el(".catalog-entry")).to_have_count(0)

    # Check both source spellings in memory. Neither edit touches the published data.
    page.goto(base + "?view=atlas&mode=overview&company=tricolor")
    search("HD-VP12")
    expect(el(".at-results")).to_contain_text("VP12")
    expect(el("[data-identity=huidu-ai]")).to_have_count(1)
    fit("atlas")
    el("[data-identity=huidu-ai] summary").click()
    expect(el(".at-parts")).to_contain_text("按具体型号核对")
    for name in ("VP6 / 8 / 10 / 12", "VP6 / VP8 / VP10 / VP12"):
        page.evaluate("""name => {
            const event = data.atlas.changes.find(c => c.id === "huidu-ai");
            event.facets.find(f => f.line === "video").name = name;
        }""", name)
        for q in ("VP6", "VP8", "VP10", "VP12", "HD-VP6", "HD-VP12", compact):
            search(q)
            expect(el(".at-results a")).to_have_count(1)
            expect(el("[data-identity=huidu-ai]")).to_have_count(1)
            expect(el(".search-hit")).to_contain_text(compact)
    search("HDSetPro")
    expect(el(".at-results")).to_contain_text("HDSetPro")
    search("2019")
    expect(el(".at-milestone").filter(has_text="多合一视频处理器")).to_be_visible()
    search("5.9.4")
    expect(el("[data-identity=novalct-594-fix]")).to_have_count(1)
    el(".search-hit").click()
    tags("NovaLCT V5.9.4")

    # An old q-only URL remains a news search. News filters must not hide the atlas.
    page.goto(base + "?q=Micro+LED")
    expect(el("#feed .event").first).to_be_visible()
    expect(el(".search-hit")).to_have_count(0)
    fit("news")

    def news_ids(query):
        search(query)
        while el("#feed .load").count():
            el("#feed .load").click()
        return el("#feed .event").evaluate_all("rows => rows.map(e=>e.dataset.article)")

    micro = news_ids("Micro LED")
    assert micro == news_ids("MicroLED") == news_ids("Micro-LED")
    assert "rgb-mini-forecast" not in micro  # Micro RGB and Mini LED are separate terms.
    available = {e["id"] for e in data["events"] + data["archive"]}
    if "xmu-red-ingan" in available:
        for query in ("厦门大学", "厦大", "Xiamen University", "21.5%"):
            assert "xmu-red-ingan" in news_ids(query)
    if "rgb-mini-forecast" in available:
        forecast = news_ids("2878")
        assert "rgb-mini-forecast" in forecast and forecast == news_ids("2,878")
    if "cree-xd14" in available:
        cree = news_ids("Cree LED")
        assert "cree-xd14" in cree and "hcf10" not in cree
    search("NovaStar")
    tagged = {e["id"] for e in data["events"] + data["archive"]
              if "novastar" in (e.get("control") or {}).get("companies", [])}
    while el(".load").count():
        el(".load").click()
    assert tagged and tagged <= set(el("#feed .event").evaluate_all("rows => rows.map(e=>e.dataset.article)"))
    page.goto(base + "?view=home&source=huidu&range=7")
    search("HCF10")
    filtered = page.url
    assert params()["source"] == "huidu" and params()["range"] == "7"
    expect(el(".feed-bar .updated")).to_have_text("0 条")
    expect(el(".search-hit[href*='line=card']")).to_have_count(1)
    el(".search-empty a").click()
    expect(el("[data-article=hcf10]")).to_be_visible()
    back(filtered)
    el(".search-empty a").click()
    el("[data-article=hcf10] .bookmark").click()
    el(".search-heading [data-follow=q]").click()
    page.goto(base + "?view=saved&q=HCF10")
    expect(el("#feed .event")).to_have_count(1)
    expect(el(".search-links")).to_have_count(0)
    page.goto(base + "?view=saved&tab=follow")
    expect(el("[data-article=hcf10]")).to_be_visible()
    search("HD-VP6")
    expect(el(".search-hit").first).to_contain_text(compact)
    for q in ("---", "。／＿", ".*", "VP99", "</script><marquee>", "A+&%#?\"'[]", "x" * 100):
        search(q)
        expect(el("#feed .event")).to_have_count(0)
        expect(el(".search-total")).to_have_text(["产品与版本 0 项", "公司图谱 0 条"])
        expect(el("marquee")).to_have_count(0)
        expect(el(".empty")).to_be_visible()
        if q == "VP99":
            fit("empty")
    assert not errors, errors
    print(f"OK {width}px {theme} · catalog, models, versions, atlas evidence, news, saved, URLs and back", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    with website() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (390, 1440):
            for theme in ("light", "dark"):
                page = browser.new_page(viewport={"width": width, "height": 844 if width == 390 else 900},
                                        locale="zh-CN")
                exercise(page, base, width, theme, args.shots)
                page.close()
        browser.close()


if __name__ == "__main__":
    main()
