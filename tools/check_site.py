"""Release checks against a built directory or a public, unauthenticated URL."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

import requests
from lxml import html
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def verify(read, public=False):
    raw = read("index.html")
    doc = html.fromstring(raw.decode("utf-8"))
    embedded = json.loads(doc.xpath("string(//script[@id='edition'])"))
    api = json.loads(read("api/v1.json"))
    assert api == embedded, "Public HTML and JSON are from different editions"
    assert api["version"] == 1 and api["events"] and api["sources"]
    if public:
        assert not api["offline"]
        age = datetime.now(timezone.utc) - datetime.fromisoformat(api["updated"])
        assert -600 < age.total_seconds() < 21600, "Publication is more than 6 h old or in the future"
    complete = api["events"] + api.get("archive",[])
    ids = {e["id"] for e in complete}
    assert len(ids) == len(complete), "Duplicate story IDs"
    assert set(api["focus"] + api["hot"]) <= ids
    assert all(set(brief) <= ids for brief in api["briefs"].values())
    reports = [r for e in complete for r in e["reports"]]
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
    assert all(l["story"] is None or l["story"] in ids for l in atlas["leads"])
    assert all(t.get("story") in ids for t in atlas["reports"] if t.get("story"))
    assert doc.xpath("//nav/a[@data-view='atlas']")
    assert set(api["control"]["ids"]) <= ids
    assert set(api["control"]["focus"]) <= set(api["control"]["ids"])
    assert all(set(d["ids"]) <= ids for d in api["desks"].values())
    checks = [*api["control"]["primary"],*api["desks"]] if not public else ["colorlight","novastar","fiber"]
    for name in [*checks, "rivals"]:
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
    ET.fromstring(read("sitemap.xml"))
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
