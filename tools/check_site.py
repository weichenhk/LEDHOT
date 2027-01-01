"""Release checks against a built directory or a public, unauthenticated URL."""
import argparse
import sys
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

import requests
from lxml import html
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ledhot.publication import ACTIVE, NO_LINK, freshness


def verify_guides(read, site, public):
    """Check the advertised pages without running their JS or following external links."""
    sitemap = ET.fromstring(read("sitemap.xml"))
    locations = [node.text for node in sitemap.findall(".//{*}loc")]
    assert len(locations) == len(set(locations)), "Duplicate sitemap URL"
    assert site in locations
    paths = ["en/", "en/novastar-vx400-vx600-vx1000/", "en/led-wall-10g-fiber-hdmi/",
             "guides/led-maintenance-cost/"]
    pairs = [
        ("en/novalct-screen-configuration/", "guides/novalct-screen-configuration/"),
        ("en/led-wall-calculator/", "guides/led-display-calculator/"),
        ("en/compare-led-wall-quotes/", "guides/led-display-quote/"),
        ("en/absen-novastar-h2/", "guides/novastar-h2/"),
        ("en/led-controller-versions/", "guides/led-controller-versions/"),
        ("en/led-wall-receiving-card-handover/", "guides/led-wall-receiving-card-handover/"),
    ]
    paths += [p for pair in pairs for p in pair]
    assert set(locations) == {site, *(site + p for p in paths)}, "Unverified sitemap path"
    titles, images, descriptions = set(), set(), set()
    for path in paths:
        url = site + path
        assert url in locations, url
        guide = html.fromstring(read(path if public else path + "index.html").decode("utf-8"))
        assert guide.get("lang") == ("en" if path.startswith("en/") else "zh-CN"), path
        assert guide.xpath('//link[@rel="canonical"]/@href') == [url], path
        assert len(guide.xpath("//main//h1")) == 1 and guide.xpath("//main//h2"), path
        assert "noindex" not in guide.xpath('string(//meta[@name="robots"]/@content)').lower()
        title = guide.findtext("head/title")
        assert title and title not in titles, path
        titles.add(title)
        description, = guide.xpath('//meta[@name="description"]/@content')
        assert description.strip() and description not in descriptions, path
        descriptions.add(description)
        if path in ("en/compare-led-wall-quotes/", "guides/led-display-quote/"):
            href, = guide.xpath('//main//a[@download and contains(@href,".xlsx")]/@href')
            assert urljoin(url, href) == site + "led-wall-quote.xlsx", path
        image = guide.xpath('string(//meta[@property="og:image"]/@content)')
        assert image.startswith(site) and image.endswith(".png"), image
        images.add(image[len(site):])
        for english, chinese in pairs:
            if path in (english, chinese):
                languages = guide.xpath('//link[@rel="alternate" and @hreflang]')
                assert len(languages) == 2 and {a.get("hreflang"): a.get("href") for a in languages} == {
                    "en": site + english, "zh-CN": site + chinese}, path
                assert guide.xpath('//main//button[@data-copy-url]/@data-copy-url') == [url], path
    assert len(images) == 2 + 2 * len(pairs), "Missing share preview"
    for image in sorted(images):
        blob = read(image)
        assert blob.startswith(b"\x89PNG\r\n\x1a\n"), image
        assert (int.from_bytes(blob[16:20], "big"), int.from_bytes(blob[20:24], "big")) == (1200, 630), image
    for lang, file, prefix in (("en", "en/guides.xml", "en/"), ("zh-CN", "guides/feed.xml", "guides/")):
        field = ET.fromstring(read(file))
        assert field.findtext("channel/language") == lang
        articles = [i.findtext("link") for i in field.findall("channel/item")]
        assert len(articles) == len(set(articles)), file
        assert set(articles) == {site + path for path in paths if path.startswith(prefix) and path != "en/"}, file
    feed = ET.fromstring(read("en/feed.xml"))
    assert feed.findtext("channel/language") == "en"
    urls = {i.text for i in feed.findall("channel/item/link")}
    assert all(site + path in urls for path in paths if path.startswith("en/") and path != "en/")
    assert read("led-wall-quote.xlsx").startswith(b"PK\x03\x04"), "Missing quote workbook"
    for name in ("guides.js", "guides.css", "led-wall-rfq.txt"):
        content = read(name)
        assert len(content) > 300 and b"<!doctype" not in content[:50].lower(), name
    print("guides", len(titles), "English feed", len(urls))


def verify(read, public=False):
    raw = read("index.html")
    doc = html.fromstring(raw.decode("utf-8"))
    embedded = json.loads(doc.xpath("string(//script[@id='edition'])"))
    api = json.loads(read("api/v1.json"))
    assert api == embedded, "Public HTML and JSON are from different editions"
    assert api["version"] == 1 and api["events"] and api["sources"]
    if public:
        assert not api["offline"]
        state = freshness(api["updated"], datetime.now(timezone.utc))
        assert state == "current", f"Publication timestamp: {state}"
    complete = api["events"] + api.get("archive",[])
    ids = {e["id"] for e in complete}
    assert len(ids) == len(complete), "Duplicate story IDs"
    assert set(api["focus"] + api["hot"]) <= ids
    assert all(set(brief) <= ids for brief in api["briefs"].values())
    reports = [r for e in complete for r in e["reports"]]
    assert all(r["source"] in ACTIVE for r in reports), "Paused source in public output"
    assert not any(host.encode() in raw for host in NO_LINK), "Unexpected external link"
    assert len(set(r["url"] for r in reports)) == len(reports), "Duplicate URLs"
    assert all(r["url"].startswith("https://") and r["day"] <= api["updated"][:10] for r in reports)
    assert sum(s["count"] for s in api["sources"]) == len(reports)
    for name in ("feed.xml","daily.xml","products.xml","technology.xml","control.xml"):
        feed = ET.fromstring(read(name))
        links = [i.text for i in feed.findall("./channel/item/link")]
        assert links and all(link.startswith("https://") for link in links)
        print(name,len(links))
    for name in ("app.js","style.css","pro.js","pro.css","atlas.js","atlas.css","logo.svg","matrix.webp","matrix-2.webp","matrix-3.webp","social.png"):
        blob = read(name)
        assert len(blob)>300 and not blob.lstrip().startswith(b"<!doctype"),name
    atlas = json.loads(read("api/atlas.json"))
    assert atlas == api["atlas"]
    assert set(atlas["companies"]) == set(api["control"]["primary"])
    assert "reference" not in atlas
    assert set(atlas["companies"]) == set(api["control"]["directory"])
    assert set(api["control"]["specialists"]) == set(api["control"]["perspectives"]) <= atlas["companies"].keys()
    assert all(set(e["companies"]) <= atlas["companies"].keys() for e in complete)
    assert doc.xpath('//link[@rel="alternate" and @href="feeds/atlas.xml"]')
    assert all(l["story"] is None or l["story"] in ids for l in atlas["leads"])
    assert all(t.get("story") in ids for t in atlas["reports"] if t.get("story"))
    assert doc.xpath("//nav/a[@data-view='atlas']")
    assert set(api["control"]["ids"]) <= ids
    assert set(api["control"]["focus"]) <= set(api["control"]["ids"])
    assert all(set(d["ids"]) <= ids for d in api["desks"].values())
    checks = [*api["control"]["primary"],*api["desks"]] if not public else ["colorlight","novastar","fiber"]
    for name in [*checks, "atlas", "rivals"]:
        doc = ET.fromstring(read(f"feeds/{name}.xml"))
        assert doc.findtext("./channel/title"),name
    assert ET.fromstring(read("versions.xml")).find("./channel/title") is not None
    for role in api["control"]["roles"]:
        doc = ET.fromstring(read(f"feeds/roles/{role}.xml"))
        assert api["control"]["roles"][role] in doc.findtext("./channel/title")
    studio = html.fromstring(read("column/index.html").decode("utf-8"))
    config = json.loads(studio.xpath("string(//script[@id='payload'])"))
    assert not config["drafts"] and not config["private"] and not config["workbook"] and not config["figures"]
    assert config["edition"] == api["updated"] and config["questions"]
    verify_guides(read, api["site"], public)
    print(f"{api['updated']} · {len(reports)} reports, {len(ids)} stories, {len(api['briefs'])} editions")
    print("sources", {s["id"]: s["status"] for s in api["sources"]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    args = parser.parse_args()
    if args.url:
        session = requests.Session()
        session.mount("https://",HTTPAdapter(max_retries=Retry(total=3,backoff_factor=1,status_forcelist=[502,503,504])))

        def fetch(path):
            res=session.get(urljoin(args.url,"" if path=="index.html" else path),timeout=20)
            res.raise_for_status()
            assert res.url.startswith(args.url), "Unexpected redirect"
            return res.content
        verify(fetch,True)
    else:
        verify(lambda path:(Path("dist")/path).read_bytes())
