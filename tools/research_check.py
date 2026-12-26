"""Exercise a generated, private research desk with all external traffic disabled."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def check(browser, path, width, screenshots):
    page = browser.new_page(viewport={"width":width,"height":930},locale="zh-CN",offline=True)
    page.set_default_timeout(4500)
    errors, remote = [], []
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    page.on("request",lambda r:remote.append(r.url) if r.url.startswith(("https:", "http:")) else None)
    page.goto(path.resolve().as_uri())
    el=page.locator
    if errors:
        raise AssertionError(errors)

    def shot(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if screenshots:
            screenshots.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=screenshots/f"{name}-{width}.png")

    expect(el("#detail h2")).to_be_visible()
    shot("queue")
    if el("#firm option[value=rivals]").count():
        el("#firm").select_option("rivals")
        el("#firm").select_option("")
    el("#memo").fill("保留原件页码，待核现场条件 <script>1</script>")
    el("[data-mark=picked]").click()
    page.reload()
    el("[data-tab=picked]").click()
    expect(el("#memo")).to_have_value("保留原件页码，待核现场条件 <script>1</script>")
    with page.expect_download() as picked:
        el("#export").click()
    export=picked.value.path().read_text(encoding="utf-8-sig")
    assert "待核现场条件" in export
    assert "file:///" not in export
    el("[data-tab=reports]").click()
    expect(el("#detail h2")).to_be_visible()
    shot("reports")
    if el(".row").count() >= 17:
        el("#status").select_option("miss")
        expect(el(".row").first).to_contain_text("洲明科技")
        expect(el("#detail .warning")).to_contain_text("智慧显示")
        expect(el(".sheet .issue")).to_contain_text("智慧显示")
        expect(el(".sheet a[href$='#page=27']").first).to_be_visible()
        shot("alignment")
        el("#status").select_option("")
        el("#filter").fill("卡莱特")
        expect(el(".row").first).to_contain_text("卡莱特")
    el("[data-tab=help]").click()
    expect(el("#panels")).not_to_be_visible()
    expect(el("#help")).to_be_visible()
    shot("help")
    assert not errors, errors
    assert not remote, remote
    page.close()
    print(f"OK {width}px: file origin, no requests, local note, Markdown export, PDF pages, missing cell and responsive layout")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--file",type=Path,default=Path("research-work/index.html"))
    args.add_argument("--screenshots",type=Path)
    opts=args.parse_args()
    with sync_playwright() as app:
        browser=app.chromium.launch()
        for width in (1440,390):
            check(browser,opts.file,width,opts.screenshots)
        browser.close()
