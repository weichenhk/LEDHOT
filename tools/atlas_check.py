"""Check every company's page, change, lead and cited report on a local edition, at three widths."""

from contextlib import contextmanager
import json
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright

BUILD = Path(__file__).resolve().parents[1] / "dist"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def website():
    handler = functools.partial(Quiet, directory=str(BUILD))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def test_paths(atlas):
    def route(mode, selector, snippet="", **params):
        return ["?" + urlencode(dict(view="atlas", mode=mode, **params)), selector, snippet]

    for co, profile in atlas["companies"].items():
        yield route("overview", ".at-profile", profile["name"], company=co)
        yield route("history", ".at-milestone", company=co)
        yield route("links", ".at-relationship", company=co)
        yield route("timeline", ".at-stream", profile["name"], company=co)
        for branch in profile["branches"]:
            yield route("overview", ".at-detail", branch["title"], company=co, line=branch["id"])
    for r in atlas["reports"]:
        yield route("reports", ".at-finance", r["period"], company=r["company"], report=r["id"])
    for rel in atlas["relationships"]:
        yield route("links", ".at-relationship", rel["entity"], entity=rel["id"])
    for item in atlas["changes"] + atlas["leads"]:
        yield route("timeline", ".at-large", item["title"][:15], pick=item["id"])
    for mode in ("compare", "timeline", "history", "overview", "reports", "links"):
        yield route(mode, ".atlas")
    for query in ("HCF10", "COEX", "星网", "empty-test", "</script><marquee>", "光纤坐席", "泰山", "股份", "武汉利亚德羽控"):
        yield route("compare", ".at-stream", query, q=query)
    yield route("compare", ".at-grid", anchor="novastar", vs=",".join(atlas["companies"]))
    for line in atlas["lanes"]:
        yield route("timeline", ".at-stream", group="all", line=line)


def main():
    atlas = json.loads((BUILD / "api/atlas.json").read_bytes())
    paths = list(test_paths(atlas))
    with website() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (1440, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 900}, locale="zh-CN")
            errors = []
            page.on("pageerror", lambda x: errors.append(str(x)))
            page.goto(base)
            # Route within one page to avoid repeating the entire HTTP fetch for each slice.
            issues = page.evaluate("""paths => {
                const out = [];
                for (const [search, selector, text] of paths) {
                    history.replaceState({}, "", search);
                    dispatchEvent(new PopStateEvent("popstate"));
                    const target = document.querySelector(selector), problems = [];
                    if (!target || !target.textContent.includes(text)) problems.push("content");
                    if (document.querySelector("marquee")) problems.push("unsafe HTML");
                    if (document.documentElement.scrollWidth > innerWidth) problems.push("width");
                    const bad = [...document.querySelectorAll(".atlas a")].filter(
                        e => e.getAttribute("href") === "#" || !e.textContent.trim());
                    if (bad.length) problems.push("invalid link");
                    if (document.querySelectorAll(".atlas").length !== 1) problems.push("component");
                    if (problems.length) out.push([search, problems]);
                }
                return out;
            }""", paths)
            page.close()
            if issues or errors:
                raise AssertionError((width, issues[:10], errors[:10]))
            print(f"OK {width}px · {len(paths)} views")
        browser.close()


if __name__ == "__main__":
    main()
