"""Exercise the static site in Chromium, locally or at the public URL."""
import argparse
import functools
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise_atlas(page, width, shots):
    el = page.locator

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("""() => {
            const a = document.querySelector("nav").getBoundingClientRect();
            const b = document.querySelector(".actions").getBoundingClientRect();
            return a.bottom <= b.top || a.top >= b.bottom || a.right <= b.left+1;
        }"""), "Navigation overlaps controls"

    def snap(name):
        fit()
        if shots:
            page.screenshot(path=shots/f"atlas-{name}-{width}.png")

    el("nav [data-view=atlas]").click()
    expect(el(".at-lane")).to_have_count(page.evaluate("Object.keys(data.atlas.lanes).length"))
    assert "参照" not in el(".atlas").inner_text()
    expect(el("#at-anchor")).to_have_count(0)
    expect(el("[data-rival]:checked")).to_have_count(0)
    expect(el(".at-chip-list a[href*='company=megapixel']").first).to_be_visible()
    expect(el(".at-chip-list a[href*='company=digibird']").first).to_be_visible()
    snap("compare")
    el(".at-method summary").click()
    expect(el(".at-method")).to_contain_text("市场份额")
    assert el(".at-method .at-proof a").count() >= 6
    el(".at-method summary").click()
    el("#sector-select").select_option("optical")
    expect(el(".at-company-list")).to_contain_text("LightBundle")
    el("#sector-select").select_option("driver")
    expect(el(".at-company-list")).to_contain_text("MBI5264")
    el("#atlas-company").click()
    search = el(".option-picker input")
    search.fill("no-such-company-999")
    expect(el("#picker-list [role=option]")).to_have_count(0)
    search.press("Escape")
    expect(el("#atlas-company")).to_have_value("")
    el("#atlas-company").click()
    search.fill("Macro block")
    search.press("Enter")
    expect(el(".at-profile")).to_contain_text("聚积科技")
    expect(el(".at-branch .at-proof a").first).to_have_attribute("href","https://www.mblock.com.tw/cn/Driver_ICs/LED_Driver_ICs/detail/92")
    el("nav [data-view=atlas]").click()
    el(".at-editor summary").click()
    el("#peer-query").fill("Tessera")
    expect(el("[data-rival][value=brompton]")).to_be_visible()
    expect(el("[data-rival][value=digibird]")).not_to_be_visible()
    el("[data-rival][value=brompton]").check()
    el("#peer-query").fill("")
    for name in ("digibird", "tricolor"):
        el(f"[data-rival][value={name}]").check()
    expect(el("#peer-count")).to_contain_text("3 家")
    el("[data-compare-set]").click()
    expect(el(".at-grid thead th")).to_have_count(4)
    assert "anchor=" not in page.url
    assert {n.strip() for n in el(".at-grid thead th a").all_text_contents()} == {"小鸟科技","淳中科技","Brompton"}
    assert len(set(el(".at-grid thead th:not(:first-child)").evaluate_all(
        "(nodes)=>nodes.map(n=>getComputedStyle(n).backgroundColor)"))) == 1
    snap("custom")
    with page.expect_download() as feed:
        el("[data-group-opml]").click()
    outlines=feed.value.path().read_text("utf8")
    assert "digibird.xml" in outlines and "tricolor.xml" in outlines
    assert "novastar.xml" not in outlines and "brompton.xml" in outlines
    el(".at-tabs a[href*='mode=timeline']").click()
    assert set(el(".at-stream h3").first.inner_text().split("、")) == {"小鸟科技","淳中科技","Brompton"}
    el("[data-peer-brief]").click()
    briefing=el("#at-brief-text").input_value()
    assert "## 小鸟科技" in briefing and "## 淳中科技" in briefing and "## 诺瓦星云" not in briefing
    assert "## Brompton" in briefing and "参照" not in briefing
    el("[data-brief-copy]").click()
    expect(el("#dialog-toast")).to_contain_text("简报已复制")
    with page.expect_download() as attachment:
        el("[data-brief-file]").click()
    assert attachment.value.path().read_text("utf-8-sig")==briefing
    page.keyboard.press("Escape")
    page.reload()
    assert set(el(".at-stream h3").first.inner_text().split("、")) == {"小鸟科技","淳中科技","Brompton"}
    fit()
    el("nav [data-view=atlas]").click()
    expect(el(".at-comparison")).to_contain_text("小鸟科技")
    if el(".at-health").count():
        el(".at-health summary").click()
        expect(el(".at-health")).to_contain_text("卡莱特")
        el(".at-health summary").click()
    # A saved comparison URL keeps all three previously visible companies as peers.
    page.goto(page.url.split("?")[0]+"?view=atlas&mode=compare&anchor=digibird&vs=novastar,tricolor")
    expect(el(".at-grid thead th")).to_have_count(4)
    assert "参照" not in el(".atlas").inner_text()
    page.goto(page.url.split("?")[0]+"?view=atlas&mode=timeline&company=novastar&pick=nova-taishan")
    expect(el(".at-large")).to_contain_text("北京嗨动")
    expect(el(".at-large")).to_contain_text("光纤坐席")
    el(".at-large a[href*='desk=av']").click()
    expect(el("[data-seat]")).to_have_count(5)
    el("[data-seat][value=ipc]").uncheck()
    expect(el(".seat-total")).to_contain_text("4 项")
    el(".seat-lab details").nth(1).locator("summary").click()
    expect(el(".seat-lab")).to_contain_text("接管")
    with page.expect_download() as sheet:
        el("[data-seat-file]").click()
    tasks=sheet.value.path().read_text("utf-8-sig")
    assert "一套键鼠接管不同主机" in tasks and "摄像机网络视频解码" not in tasks
    assert "BUAA" in tasks or "buaa.edu.cn" in tasks
    el("[data-seat-copy]").click()
    expect(el("#toast")).to_contain_text("已复制")
    snap("checklist")
    page.go_back()
    el(".at-tabs a[href*='mode=links']").click()
    expect(el(".at-relationship").filter(has_text="HYNAMIC")).to_have_count(1)
    expect(el(".at-relationship").filter(has_text="PIXELHUE")).to_have_count(1)
    el("#atlas-company").select_option("digibird")
    expect(el(".at-trades")).to_contain_text("3,970,504.50")
    expect(el(".at-trades")).to_contain_text("6,310,613.40")
    expect(el(".at-trades a[href$='#page=165']")).to_have_count(2)
    snap("relationships")
    el(".at-tabs a[href*='mode=compare']").click()
    el("[data-rss-file='feeds/atlas.xml']").click()
    expect(el("#toast")).to_contain_text("订阅地址已复制")
    el("#sector-select").select_option("card")
    n = el(".at-company-card").count()
    assert n >= 10
    el("[data-watch-rivals]").click()
    expect(el(".at-actions a")).to_contain_text(f"已关注 {n} 家")
    page.reload()
    expect(el(".at-actions a")).to_contain_text(f"已关注 {n} 家")
    follows = page.evaluate("JSON.parse(localStorage.getItem('ledhot.1.follow'))")
    assert {"unilumin","novastar","colorlight","kystar","huidu"} <= {f["id"] for f in follows}
    assert {"brompton","mooncell","digibird"} <= {f["id"] for f in follows}
    el('.at-company-card .at-card-title[href*="company=colorlight"][href*="line=card"]').first.click()
    expect(el(".at-detail")).to_contain_text("HC6")
    expect(el(".at-detail")).to_contain_text("HCF10")
    snap("cards")
    el('.at-detail a[href*="pick=hcf10"]').click()
    expect(el(".at-large")).to_contain_text("10G")
    expect(el(".at-large .at-proof a[href*='#page=11']")).to_have_count(1)
    if el(".at-large [data-story]").count():
        el(".at-large [data-story]").click()
        expect(el("dialog .at-context")).to_contain_text("型号扩展")
        el("dialog .at-context a[href*='pick=hcf10']").first.click()
        expect(el("dialog")).not_to_be_visible()
    el(".at-tabs a[href*='mode=timeline']").click()
    el(".at-firms a").first.click()
    el("[data-atlas-filter=kind]").select_option("product")
    el("[data-atlas-filter=line]").select_option("card")
    expect(el(".at-event[data-identity=huidu-ai]")).to_have_count(1)
    expect(el(".at-event[data-identity=kystar-331]")).to_have_count(1)
    expect(el(".at-event[data-identity=bird-vwc3]")).to_have_count(1)
    el(".at-event[data-identity=huidu-ai] summary").click()
    expect(el(".at-event[data-identity=huidu-ai] .at-parts>div")).to_have_count(4)
    expect(el(".at-parts").first).to_contain_text("小灰云星空")
    el(".at-event[data-identity=huidu-ai] summary").click()
    el(".at-event[data-identity=kystar-331] summary").click()
    expect(el(".at-event[data-identity=kystar-331] .at-analysis")).to_contain_text("末位")
    el(".at-undated > summary").click()
    expect(el(".at-undated")).to_contain_text("DP3269S")
    el("[data-atlas-filter=span]").select_option("30")
    expect(el(".at-undated")).to_have_count(0)
    snap("timeline")
    el(".at-tabs a[href*='mode=history']").click()
    el("#atlas-company").select_option("huidu")
    el("[data-atlas-filter=year]").select_option("2019")
    expect(el(".at-milestone").first).to_contain_text("多合一")
    expect(el(".at-milestone time").first).to_have_text("2019")
    expect(el(".at-milestone time").last).to_have_text("2009")
    snap("history")
    el(".at-tabs a[href*='mode=reports']").click()
    expect(el(".at-finance")).to_contain_text("不能据此判断上市状态")
    el("#atlas-company").select_option("boe")
    adjustment = el(".at-seg").filter(has_text="其他及抵销")
    expect(adjustment).to_contain_text("-6.15%")
    expect(adjustment.locator("progress")).to_have_count(0)
    el("#atlas-company").select_option("ledman")
    expect(el(".at-seg").filter(has_text="LED 显示屏")).to_contain_text("64.35%")
    expect(el(".at-breakdown a[href$='#page=26']").first).to_be_visible()
    el("#atlas-company").select_option("colorlight")
    el(".at-periods a[href*='report=colorH']").click()
    expect(el(".at-seg").filter(has_text="接收卡")).to_contain_text("19.41%")
    expect(el(".at-breakdown")).to_contain_text("35.68%")
    expect(el(".at-same tbody tr").filter(has_text="接收卡")).to_contain_text("+0.97")
    expect(el(".at-same tbody tr").filter(has_text="视频处理设备")).to_contain_text("-4.00")
    snap("finance")
    el(".at-periods a[href*='report=colorQ']").click()
    expect(el(".at-income")).to_contain_text("+5.23%")
    expect(el(".at-income")).to_contain_text("-16.54%")
    expect(el(".at-seg")).to_have_count(0)
    el("#atlas-company").select_option("unilumin")
    el(".at-periods a[href*='report=uniH']").click()
    expect(el(".at-alt")).to_contain_text("-3.54%")
    expect(el(".at-alt")).to_contain_text("-4.09%")
    el("#atlas-company").select_option("leyard")
    el(".at-periods a[href*='report=leyPH']").click()
    expect(el(".at-breakdown")).to_contain_text("306,979.86 万元")
    el(".at-periods a[href*='report=leyA']").click()
    expect(el(".at-seg").last).to_contain_text("-27.57%")
    el("#atlas-company").select_option("colorlight")
    el(".at-tabs a[href*='mode=overview']").click()
    expect(el(".at-profile")).to_contain_text("卡莱特")
    for brand in ["digibird","colorlight","novastar","kystar","huidu","unilumin","leyard","tricolor"]:
        el("#atlas-company").select_option(brand)
        assert el(".at-branch").count() >= 3
        fit()
    if width<=900:
        el(".mobile-search").click()
    el("#search input").fill("HCF10")
    page.keyboard.press("Enter")
    expect(el(".at-results")).to_contain_text("卡莱特")
    expect(el(".at-event[data-identity=hcf10]")).to_have_count(1)
    page.go_back()
    expect(el(".at-summary")).to_contain_text("淳中")
    fit()



def exercise_guides(page, width, shots):
    """Start at the Chinese edition. No outbound requests, submissions or real quotes."""
    el = page.locator

    def fit(name):
        # On a cold public URL, click() can finish as the new document starts
        # loading. Measure the destination, never the transitional document.
        page.wait_for_load_state("load")
        expect(el("main h1")).to_be_visible()
        assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll('.table-wrap')]
            .every(n=>n.scrollWidth <= n.clientWidth + 1)"""), (name, width)
        if shots:
            page.screenshot(path=shots/f"guide-{name}-{width}.png")

    el("header .english").click()
    expect(el("html")).to_have_attribute("lang", "en")
    expect(el(".feature")).to_be_visible()
    fit("home")
    for button in el('.segments button').all():
        button.click()
        kind = button.get_attribute("data-filter")
        assert el("[data-kind]:visible").count()
        assert kind == "all" or all(r.get_attribute("data-kind") == kind for r in el("[data-kind]:visible").all())
    el(".rfq-preview summary").click()
    expect(el(".rfq-preview pre")).to_contain_text("保修")
    assert el(".rfq-preview pre").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    el(".rfq-preview summary").click()
    rfq = el('a[href$="led-wall-rfq.txt"]')
    if rfq.get_attribute("download") is not None:
        with page.expect_download() as dl:
            rfq.click()
        checklist = dl.value.path().read_text(encoding="utf-8-sig")
    else:
        # Chromium opens a nearby file: link directly instead of downloading it.
        with page.expect_popup() as reader:
            rfq.click()
        checklist = reader.value.locator("body").inner_text()
        reader.value.close()
    assert "Warranty" in checklist and "保修" in checklist
    el(".feature").click()
    fit("quotes")
    expect(el("[data-print]")).to_be_disabled()
    for field in el(".fields input").all():
        expect(field).to_have_value("")
    el('[name="baseA"]').fill("20000")
    el('[name="baseB"]').fill("21000")
    el(".quote-notes summary").click()
    ref = el(".quote-notes textarea").first
    ref.fill("Project 11 / rev B")
    el(".quote-notes summary").click()
    expect(el("output")).to_contain_text("Comparison incomplete")
    expect(el("[data-print]")).to_be_disabled()
    page.get_by_role("button", name="Worked example").click()
    expect(el("output")).to_contain_text("B costs $399 less")
    expect(el("[data-notes-print]")).to_be_hidden()
    expect(el(".fields")).to_be_hidden()
    expect(el("[data-print]")).to_be_enabled()
    page.get_by_role("button", name="My quotes").click()
    el('[name="extraB"]').fill("0")
    expect(el("output")).to_contain_text("Offer A extras")
    expect(el("[data-print]")).to_be_disabled()
    el('[name="extraA"]').fill("0")
    expect(el("output")).to_contain_text("A costs $1,000 less")
    expect(el("[data-print]")).to_be_enabled()
    el('[name="extraA"]').fill("1000")
    expect(el("output")).to_contain_text("Equal totals")
    el('[name="extraA"]').fill("999.99")
    expect(el("output")).to_contain_text("A costs $0.01 less")
    page.emulate_media(media="print")
    expect(el("output")).to_be_visible()
    expect(el("[data-notes-print]")).to_be_visible()
    expect(el("[data-notes-print]")).to_contain_text("Project 11 / rev B")
    expect(el("#worked-example")).to_be_hidden()
    expect(el(".reader > .table-wrap")).to_be_hidden()
    page.emulate_media(media="screen")
    for value in ("-1", "1.001", "100000001", ""):
        el('[name="extraA"]').fill(value)
        expect(el("[data-print]")).to_be_disabled()
        expect(el("output")).not_to_contain_text("costs")
    el("[data-reset]").click()
    expect(ref).to_have_value("")
    for field in el(".fields input").all():
        expect(field).to_have_value("")
    for name, value in (("extraB", "440"), ("extraA", "2450"), ("baseB", "22000"), ("baseA", "20400")):
        expect(el("[data-print]")).to_be_disabled()
        el(f'[name="{name}"]').fill(value)
    expect(el("output")).to_contain_text("B costs $410 less")
    expect(el("output")).to_contain_text("A total $22,850")
    expect(el("output")).to_contain_text("B total $22,440")
    el('.related a[href*="vx400"]').click()
    fit("controllers")
    el('a[href*="example=p2"]').click()
    expect(el("output")).to_contain_text("3,750,000 pixels")
    expect(el("output")).to_contain_text("count · 6")
    expect(el("[data-example]")).to_contain_text("Replaces all inputs")
    el("[data-example]").click()
    expect(el("output")).to_contain_text("count · 2")
    expect(el("output")).to_contain_text("full rows · 3")
    expect(el("output")).to_contain_text("full columns · 3")
    fit("calculator")
    el('[name="budget"]').fill("100")
    expect(el("output")).to_contain_text("One cabinet exceeds")
    el('[name="budget"]').fill("-1")
    expect(el(".screen")).to_be_hidden()
    el("[data-reset]").click()
    expect(el(".screen")).to_be_visible()
    expect(el("output")).to_contain_text("3,750,000 pixels")
    expect(el("output")).to_contain_text("count · 6")
    el('[name="cols"]').fill("16")
    el('[name="rows"]').fill("9")
    expect(el("output")).to_contain_text("4,000 × 2,250 px")
    expect(el("output")).to_contain_text("count · 15")
    expect(el("output")).to_contain_text("full rows · Cannot fit")
    expect(el("output")).to_contain_text("full columns · 16")
    el(".uhd-fit summary").click()
    expect(el(".uhd-fit p")).to_contain_text("cannot match UHD exactly")
    with page.expect_popup() as comparison:
        el('.text-link[href*="vx400"]').click()
    comparison.value.wait_for_load_state()
    expect(comparison.value.locator("h1")).to_contain_text("VX400")
    comparison.value.close()
    expect(el("output")).to_contain_text("count · 15")
    el('[name="px"]').fill("240")
    el('[name="py"]').fill("240")
    expect(el(".uhd-fit p")).to_contain_text("matches UHD exactly")
    el('nav [aria-current="page"]').click()
    el("[data-example]").click()
    el("[data-reset]").click()
    expect(el("output")).to_contain_text("983,040 pixels")
    expect(el("output")).to_contain_text("15 m²")
    el('.related a[href*="novastar-h2"]').click()
    fit("h2")
    expect(el("output")).to_contain_text("7,177,600 pixels short")
    expect(el("output")).to_contain_text("Pixel minimum 7 · 20 cabinets/port · Whole-cabinet minimum 8")
    expect(el("output")).to_contain_text("Receiver unconfirmed")
    el('[name="width"]').fill("9600")
    el('[name="height"]').fill("4800")
    el('[name="receiver"]').select_option("specified")
    expect(el("output")).to_contain_text("7,680,000 pixels short")
    el('[name="bits"]').select_option("8")
    expect(el('[name="receiver"]')).to_be_hidden()
    expect(el("output")).to_contain_text("52,000,000")
    expect(el("output")).not_to_contain_text("10-bit")
    el("[data-reset]").click()
    expect(el('[name="receiver"]')).to_have_value("unknown")
    el('.utilities a[lang="zh-CN"]').click()
    fit("h2-zh")
    expect(el("output")).to_contain_text("按整箱至少 8 口")
    el('footer a[href*="led-maintenance-cost"]').click()
    fit("maintenance")
    expect(el("output")).to_contain_text("20,100")
    el('[name="recovery"]').fill("100")
    expect(el("output")).to_contain_text("预计总成本 ¥4,500")
    el('[name="recovery"]').fill("0")
    expect(el("output")).to_contain_text("预计总成本 ¥43,500")
    el('[name="recovery"]').fill("101")
    expect(el("[data-print]")).to_be_disabled()
    el(".brand").click()
    expect(el(".hero")).to_be_visible()
    if page.url.startswith("file:"):
        el('nav [data-view="atlas"]').click()
        expect(el(".at-lane-list")).to_be_visible()
        el('nav [data-view="control"]').click()
        expect(el(".hero")).to_be_visible()
        assert page.url.endswith("/index.html")
        expect(el('footer a[href^="column/"]')).to_have_attribute("href", "column/index.html")


def run(browser, url, width, shots, guides_only=False):
    page = browser.new_page(viewport={"width": width, "height": 918}, locale="zh-CN",
                            permissions=["clipboard-read","clipboard-write"])
    page.set_default_timeout(6500)
    page.set_default_navigation_timeout(45000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status>=400 else None)
    page.goto(url, wait_until="load", timeout=60000)
    el = page.locator
    for name in ("新品", "技术动向"):
        panel = el(".lead-news").filter(has=page.get_by_role("heading", name=name, exact=True))
        assert panel.locator("ol .shift").count() >= 3, name
        assert not any("资料索引" in text for text in panel.locator("a").all_inner_texts())
    expect(el("#earnings .money-row:not(.money-head)")).to_have_count(5)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    el(".lead-news h3 a").first.click()
    expect(el("dialog .shift")).to_be_visible()
    page.keyboard.press("Escape")
    if shots:
        shots.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=shots/f"lead-{width}.png")
    el('nav [data-view="control"]').click()
    expect(el(".hero")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("document.querySelector('.chips').scrollWidth <= document.querySelector('.chips').clientWidth + 1") or width>640
    count = el("article.event").count()
    assert count > 0
    if shots:
        shots.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=shots/f"home-{width}.png")
    exercise_guides(page, width, shots)
    assert not errors, errors
    print(f"OK {width}px: language links, sources, RFQ, calculators and guides", flush=True)
    if guides_only:
        page.close()
        return
    if width == 1440:
        expect(el(".companies .company-grid a")).to_have_count(8)
        el('nav [data-view="home"]').click()
        first = el(".trends .topic-name").first.inner_text()
        el("#period").select_option("30")
        assert "30" in el(".trends .select-label").inner_text()
        el(".trends .topic-name").first.click()
        expect(el(".applied")).to_be_visible()
        el('[data-action="clear"]').click()
        expect(el("#earnings")).to_be_visible()
        assert first
        el('nav [data-view="control"]').click()
    initial = el(".hero h2").inner_text()
    if el(".pager").count():
        el('[data-action="next"]').click()
        assert el(".hero h2").inner_text() != initial
        el('[data-action="prev"]').click()
        assert el(".hero h2").inner_text() == initial
    # Offline language links use an explicit index.html. Closing the overlay
    # must restore the address the reader was on, including that filename.
    before_story = page.url
    el(".hero-more").click()
    expect(el("dialog")).to_be_visible()
    expect(el(".report").first).to_have_attribute("target","_blank")
    story_url = page.url
    assert "story=" in story_url
    el("dialog [data-clip]").click()
    expect(el("dialog [data-clip]")).to_have_attribute("aria-pressed","true")
    el("dialog .bookmark").click()
    expect(el("dialog .bookmark")).to_have_attribute("aria-pressed","true")
    el('[data-action="copy-story"]').click()
    expect(el("#dialog-toast")).to_contain_text("复制")
    page.keyboard.press("Escape")
    page.wait_for_url(before_story)
    el('nav [data-view="saved"]').click()
    page.reload()
    expect(el(".event")).to_have_count(1)
    el(".event .bookmark").click()
    expect(el(".empty")).to_be_visible()
    el('nav [data-view="home"]').click()
    el('nav [data-view="saved"]').click()
    el('.mine-tabs a').nth(2).click()
    expect(el('.feed .event')).to_have_count(1)
    with page.expect_download() as packet:
        el("[data-packet]").click()
    assert "https://" in packet.value.path().read_text("utf8")
    el('nav [data-view="control"]').click()
    el('[data-lens="field"]').click()
    expect(el('.angle').first).to_be_visible()
    el('[data-lens=""]').click()
    el('[data-signal="经营动向"]').click()
    expect(el('.event').first).to_be_visible()
    el('[data-signal=""]').click()
    for brand in ["novastar","colorlight","kystar","digibird","huidu","tricolor","leyard","unilumin"]:
        el('#company').select_option(brand)
        expect(el(".intro")).to_be_visible()
        expect(el('.event').first).to_be_visible()
    el('.intro [data-follow]').click()
    el("#company").select_option("digibird")
    el('.peer-tabs a').nth(1).click()
    expect(el('.peer-hint')).to_contain_text('控制软件')
    assert el(".event").count() > 0
    el('[data-lens="business"]').click()
    expect(el('.peer-hint p b')).to_have_count(1)
    el('.scope-bar [data-follow]').click()
    expect(el('.scope-bar [data-follow]')).to_have_attribute("aria-pressed","true")
    el('nav [data-view="control"]').click()
    el('[data-lens="product"]').click()
    el('.scope-bar [data-follow]').click()
    el('nav [data-view="topics"]').click()
    expect(el(".desk-card")).to_have_count(8)
    el('.desk-card h3 a').first.click()
    expect(el('.fiber-tool')).to_be_visible()
    el('[data-example="640,480,12,60"]').click()
    expect(el('#capacity-result')).to_contain_text('宽 640 超过 620')
    el('[data-example="768,432,10,120"]').click()
    expect(el('#capacity-result')).to_contain_text("无法判断")
    el("#box-w").fill("0")
    expect(el("#capacity-result")).to_contain_text("请输入")
    el('.intro [data-follow]').click()
    page.reload()
    expect(el('.intro [data-follow]')).to_have_attribute("aria-pressed","true")
    el('nav [data-view="saved"]').click()
    el('.mine-tabs a').nth(1).click()
    el('#watch-form input').fill('HCF10')
    el('#watch-form button').click()
    expect(el('.feed .applied button')).to_have_count(5)
    with page.expect_download() as bundle:
        el('[data-opml]').click()
    opml = bundle.value.path().read_text("utf8")
    assert "fiber.xml" in opml and "unilumin.xml" in opml and "HCF10" not in opml
    assert "roles/product.xml" in opml and "digibird|" not in opml
    el('footer a[href="?view=catalog"]').click()
    assert el('.catalog-entry').count() >= 12
    el('nav [data-view="home"]').click()
    if el(".load").count():
        el(".load").click()
        assert el("article.event").count()>count
    extra = page.evaluate("""() => data.events.find(e=>!e.control && e.companies?.length)""")
    if extra:
        el(".filter-toggle").click()
        el("[data-filter=company]").select_option(extra["companies"][0])
        expect(el(".all-company a").first).to_contain_text("业务全景")
        expect(el(".event[data-article='"+extra["id"]+"']")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        el(".applied [data-action=clear]").click()
    el('[data-category="技术进展"]').click()
    assert all(t=="技术进展" for t in el(".event .category").all_inner_texts())
    el('.filter-toggle').click()
    el('select[data-filter="language"]').select_option("official")
    expect(el(".applied")).to_be_visible()
    el('.applied [data-action="clear"]').click()
    el('[data-sort="hot"]').click()
    expect(el(".feed h2")).to_have_text("本周热榜")
    if width<=900:
        el('.mobile-search').click()
    else:
        page.keyboard.press("/")
    expect(el('#search input')).to_be_focused()
    el('#search input').fill("no-such-item-qzw-123-<>")
    page.keyboard.press("Enter")
    expect(el(".empty")).to_be_visible()
    if width<=900:
        el('.mobile-search').click()
    el('#search input').fill("Micro LED")
    page.keyboard.press("Enter")
    expect(el(".event").first).to_be_visible()
    el('nav [data-view="daily"]').click()
    expect(el("#date")).to_be_visible()
    if el("#date option").count()>1:
        el('[data-action="previous-day"]').click()
        assert "day=" in page.url
        el('[data-action="next-day"]').click()
    el('[data-action="copy-day"]').click()
    expect(el('#toast')).to_contain_text("简报")
    el('nav [data-view="sources"]').click()
    expect(el(".source-card").first).to_be_visible()
    el('.directory > .section-bar a[data-go]').first.click()
    expect(el(".channel-box .source-card")).to_have_count(page.evaluate("data.control.primary.length"))
    el("#directory-company").select_option("absen")
    expect(el(".source-card")).to_have_count(1)
    expect(el(".source-card")).to_contain_text("艾比森")
    el(".source-card h3 a").click()
    expect(el(".at-branch").first).to_contain_text("KLCOB")
    el("nav [data-view=sources]").click()
    el("[data-source]").first.click()
    expect(el(".event").first).to_be_visible()
    el('.actions [data-action="rss"]').click()
    expect(el(".rss-dialog")).to_be_visible()
    el("#rss-select").select_option("feeds/novastar.xml")
    expect(el(".rss-custom")).to_contain_text("feeds/novastar.xml")
    el('[data-action="copy-feed"]').first.click()
    expect(el("#dialog-toast")).to_contain_text("复制")
    page.keyboard.press("Escape")
    el("#theme").click()
    page.reload()
    expect(el('html')).to_have_attribute("data-theme","dark")
    el("nav [data-view=control]").click()
    if shots:
        page.screenshot(path=shots/f"dark-{width}.png")
    page.goto(story_url)
    expect(el("dialog")).to_be_visible()
    el('[data-action="close"]').click()
    expect(el("dialog")).not_to_be_visible()
    assert "story=" not in page.url
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    exercise_atlas(page, width, shots)
    # Use a fresh URL to verify cross-page clipboard and article selection.
    page.goto(url+"column/",wait_until="load",timeout=50000)
    expect(el("#num")).to_contain_text("1")
    # Validate the local public-account clipping path without publishing a tip.
    el("[data-action=add-note]").click()
    el("#clip-publisher").fill("测试账号")
    el("#clip-title").fill("测试原文标题")
    el("#clip-day").fill("2026-01-01")
    el("#clip-url").fill("https://example.com/x?access_token=placeholder")
    el("[data-action=keep-note]").click()
    expect(el("#pop-toast")).to_contain_text("HTTPS")
    el("#clip-url").fill("https://mp.weixin.qq.com/s/editorial-demo?from=groupmessage")
    el("[data-action=keep-note]").click()
    page.reload()
    el('nav [data-tab=reports]').click()
    el('[data-action=only]').click()
    expect(el("#num")).to_contain_text("2")
    expect(el('.evidence a[href="https://mp.weixin.qq.com/s/editorial-demo"]')).to_have_count(1)
    el('[data-forget]').click()
    expect(el("#num")).to_contain_text("1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    el('[data-action="compose"]').click()
    expect(el("#markdown")).to_be_visible()
    assert "【待" in el("#markdown").input_value()
    el('[data-action="body"]').click()
    expect(el("#popup")).to_be_visible()
    el("[data-action=close]").click()
    el("#markdown").fill("# 临时样稿\n\n## 测试\n\n**核对依据**<img src=x>")
    assert el("#copybody img").count() == 0
    el('[data-action="body"]').click()
    expect(el("#message")).to_contain_text("已复制")
    page.reload()
    expect(el("#headline")).to_have_text("临时样稿")
    el('nav [data-tab="questions"]').click()
    assert el(".question").count() >= 12
    el("#role").select_option(label="经营决策")
    el("[data-q=Q17]").click()
    expect(el("#group")).to_have_value("business")
    el('nav [data-tab="learn"]').click()
    expect(el("#guide")).to_be_visible()
    # Dated financial evidence and an undated release note are both useful to a writer.
    page.goto(url+"column/?material=report-colorH", wait_until="load",timeout=50000)
    expect(el(".evidence .atlas-source").filter(has_text="316,609,605.71").first).to_have_count(1)
    el("[data-action=compose]").click()
    text = el("#markdown").input_value()
    assert "19.41%" in text and "#page=14" in text and "口径提醒" in text
    page.goto(url+"column/?material=novalct-594-fix", wait_until="load",timeout=50000)
    el("[data-action=compose]").click()
    text = el("#markdown").input_value()
    assert "DP3269S" in text and "日期未核实" in text and "#page=27" in text
    page.goto(url+"column/?question=Q20",wait_until="load",timeout=50000)
    expect(el(".selected h3").first).to_contain_text("项目交付")
    expect(el(".evidence").first).to_contain_text("160.47")
    expect(el(".evidence").nth(1)).to_contain_text("智算平台软件")
    assert not errors,errors
    page.close()
    print(f"OK {width}px: navigation, details, filters, bookmarks, RSS, comparison, clipboard, editor, digest, follow and theme",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--proxy")
    parser.add_argument("--screenshots",type=Path)
    parser.add_argument("--widths",nargs="+",type=int,default=[1440,390])
    parser.add_argument("--guides-only",action="store_true")
    args = parser.parse_args()
    local = not args.url
    if not args.url:
        handler=functools.partial(Quiet,directory="dist")
        server=ThreadingHTTPServer(("127.0.0.1",0), handler)
        Thread(target=server.serve_forever,daemon=True).start()
        args.url=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser=p.chromium.launch(proxy={"server": args.proxy} if args.proxy else None)
        for width in args.widths:
            run(browser,args.url,width,args.screenshots, args.guides_only)
        if local and json.loads(Path("dist/api/v1.json").read_bytes())["offline"]:
            run(browser, Path("dist/index.html").resolve().as_uri(), 390, None, guides_only=True)
            print("OK portable file navigation")
        browser.close()


if __name__=="__main__":
    main()
