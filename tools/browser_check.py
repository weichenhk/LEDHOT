"""Exercise the static site in Chromium, locally or at the public URL."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run(browser, url, width, shots):
    page = browser.new_page(viewport={"width": width, "height": 918}, locale="zh-CN",
                            permissions=["clipboard-read","clipboard-write"])
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status>=400 else None)
    page.goto(url, wait_until="load", timeout=60000)
    el = page.locator
    expect(el(".hero")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("document.querySelector('.chips').scrollWidth <= document.querySelector('.chips').clientWidth + 1") or width>640
    count = el("article.event").count()
    assert count > 0
    if shots:
        shots.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=shots/f"home-{width}.png")
    if width == 1440:
        expect(el(".companies .company-grid a")).to_have_count(8)
        el('nav [data-view="home"]').click()
        first = el(".trends .topic-name").first.inner_text()
        el("#period").select_option("30")
        assert "30" in el(".trends .select-label").inner_text()
        el(".trends .topic-name").first.click()
        expect(el(".applied")).to_be_visible()
        el('[data-action="clear"]').click()
        expect(el(".hero")).to_be_visible()
        assert first
        el('nav [data-view="control"]').click()
    initial = el(".hero h2").inner_text()
    if el(".pager").count():
        el('[data-action="next"]').click()
        assert el(".hero h2").inner_text() != initial
        el('[data-action="prev"]').click()
        assert el(".hero h2").inner_text() == initial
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
    page.wait_for_url(url)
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
    expect(el(".channel-box .source-card")).to_have_count(8)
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
    assert not errors,errors
    page.close()
    print(f"OK {width}px: navigation, details, filters, bookmarks, RSS, comparison, clipboard, editor, digest, follow and theme",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--proxy")
    parser.add_argument("--screenshots",type=Path)
    parser.add_argument("--widths",nargs="+",type=int,default=[1440,390])
    args = parser.parse_args()
    if not args.url:
        handler=functools.partial(Quiet,directory="dist")
        server=ThreadingHTTPServer(("127.0.0.1",0), handler)
        Thread(target=server.serve_forever,daemon=True).start()
        args.url=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser=p.chromium.launch(proxy={"server": args.proxy} if args.proxy else None)
        for width in args.widths:
            run(browser,args.url,width,args.screenshots)
        browser.close()


if __name__=="__main__":
    main()
