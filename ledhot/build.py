"""Build a static edition, retaining the last successful publication on failure."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import date, datetime, time, timedelta
from email.utils import format_datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from .collect import collect
from .editor import editorial, load_notes, read_history, select
from .sources import BJT, RETENTION, SOURCES, Report

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = "weichenhk/LEDHOT"
ASSETS = ROOT / "web"
API_VERSION = 1
ATOM = "http://www.w3.org/2005/Atom"
ET.register_namespace("atom", ATOM)


def site_config() -> tuple[str, str]:
    repo = os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO)
    owner, name = repo.split("/")
    path = "" if name.lower() == f"{owner.lower()}.github.io" else name + "/"
    base = os.environ.get("SITE_URL", f"https://{owner.lower()}.github.io/{path}").rstrip("/") + "/"
    url = urlsplit(base)
    if url.scheme != "https" or not url.netloc or url.query or url.fragment:
        raise ValueError("SITE_URL must be an absolute HTTPS site directory")
    return base, "https://github.com/" + repo


def snapshot(path: Path, rows: list[Report]) -> None:
    # Stable, line-oriented JSON keeps the data branch diffs small.
    path.parent.mkdir(exist_ok=True, parents=True)
    lines = [json.dumps(row.export(), ensure_ascii=False, sort_keys=True) for row in rows]
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def guard(fetched: list[Report], states: dict, rows: list[Report], now: datetime, previous: list[Report]):
    healthy = [key for key, state in states.items() if state["checked"]]
    if len(healthy) < (len(SOURCES) + 1) // 2 or not any(SOURCES[k].language == "zh" for k in healthy):
        raise RuntimeError("Not enough working sources, keeping the last edition")
    if not rows or not fetched:
        raise RuntimeError("No eligible stories")
    latest = (now.date() - timedelta(days=6)).isoformat()
    available = {r.url for r in rows if r.day >= latest}
    if not any(r.url in available for r in fetched):
        raise RuntimeError("No recent eligible articles in the current collection")
    if len(rows) < 8:
        raise RuntimeError("Abnormally small edition")
    if previous and len(rows) < .65 * len(previous):
        raise RuntimeError("Unexpected loss of indexed articles")


def model(rows, states, now, notes, *, offline=False):
    site, repo = site_config()
    result = editorial(rows, notes, now.date())
    sources = []
    for key, source in SOURCES.items():
        matching = [r for r in rows if r.source == key]
        info = source.info(key)
        info.update(states[key], count=len(matching), latest=max((r.day for r in matching), default=None))
        sources.append(info)
    return dict(version=API_VERSION, site=site, repo=repo, updated=now.isoformat(timespec="seconds"),
                offline=offline, retention=RETENTION, sources=sources, **result)


def rss(data: dict, *, daily: bool) -> bytes:
    base = data["site"]
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = "LEDHOT · " + ("每日简报" if daily else "LED 行业资讯")
    ET.SubElement(channel, "link").text = base + ("?view=daily" if daily else "")
    ET.SubElement(channel, "description").text = "LED 行业新品、技术、应用与市场动态，附报道来源。"
    ET.SubElement(channel, "language").text = "zh-CN"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.fromisoformat(data["updated"]))
    ET.SubElement(channel, f"{{{ATOM}}}link", href=base + ("daily.xml" if daily else "feed.xml"),
                  rel="self", type="application/rss+xml")
    events = {e["id"]: e for e in data["events"]}

    def item(title, link, identifier, content, day, clock):
        node = ET.SubElement(channel, "item")
        ET.SubElement(node, "title").text = title
        ET.SubElement(node, "link").text = link
        ET.SubElement(node, "guid", isPermaLink="false").text = identifier
        stamp = datetime.combine(date.fromisoformat(day), time.fromisoformat(clock or "00:00"), tzinfo=BJT)
        ET.SubElement(node, "pubDate").text = format_datetime(stamp)
        ET.SubElement(node, "description").text = content
        return node

    if daily:
        for day, ids in list(data["briefs"].items())[:30]:
            stories = [events[k] for k in ids]
            url = base + "?view=daily&day=" + day
            text = "\n".join(f"{i}. {e['title']}" for i, e in enumerate(stories, 1))
            item(f"{day} · {stories[0]['title']} 等 {len(ids)} 条" if len(ids) > 1 else f"{day} · {stories[0]['title']}",
                 url, url, text, day, "")
    else:
        for e in data["events"][:60]:
            url = base + "?story=" + e["id"]
            names = list(dict.fromkeys(SOURCES[r["source"]].name for r in e["reports"]))
            # A direct publisher link stays useful beyond our rolling index.
            node = item(e["title"], e["reports"][0]["url"], url, (e["summary"] + "\n" + " · ".join(names)).strip(),
                        e["day"], e["time"])
            ET.SubElement(node, "category").text = e["category"]
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def render(data: dict, out: Path) -> None:
    if not data["events"]:
        raise ValueError("An empty edition is not publishable")
    out.mkdir(parents=True, exist_ok=True)
    # Only copy explicit public assets. Never publish a checkout, logs or raw HTML.
    files = ["app.js", "style.css", "logo.svg", "matrix.webp", "matrix-2.webp", "matrix-3.webp", "social.png"]
    hashes = {}
    for name in files:
        src = ASSETS / name
        shutil.copyfile(src, out / name)
        hashes[name] = sha256(src.read_bytes()).hexdigest()[:12]
    template = Environment(loader=FileSystemLoader(ASSETS), autoescape=select_autoescape(),
                           undefined=StrictUndefined)
    template.policies["json.dumps_kwargs"] = dict(ensure_ascii=False, separators=(",", ":"))
    document = template.get_template("index.html").render(data=data, hashes=hashes)
    (out / "index.html").write_text(document, encoding="utf-8")
    (out / "feed.xml").write_bytes(rss(data, daily=False))
    (out / "daily.xml").write_bytes(rss(data, daily=True))
    (out / "api").mkdir(exist_ok=True)
    (out / "api" / "v1.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {data['site']}sitemap.xml\n", encoding="utf-8")
    base = data["site"]
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = base
    (out / "sitemap.xml").write_bytes(ET.tostring(sitemap, encoding="utf-8", xml_declaration=True))
    (out / ".nojekyll").touch()


def build(args) -> None:
    now = datetime.now(BJT).replace(microsecond=0)
    notes = load_notes()
    previous = read_history(args.history) if args.history.exists() else []
    if args.offline:
        if not previous:
            raise RuntimeError("Offline mode requires a nonempty --history")
        fetched = []
        states = {key: dict(status="offline", checked=0, total=len(src.pages)) for key, src in SOURCES.items()}
    else:
        fetched, states = collect(previous)
    rows = select(previous, fetched, now, notes)
    if not args.offline:
        guard(fetched, states, rows, now, select(previous, [], now, notes))
    data = model(rows, states, now, notes, offline=args.offline)
    render(data, args.output)
    if not args.offline:
        snapshot(args.snapshot, rows)
    print(f"{len(rows)} reports -> {len(data['events'])} events, {len(data['briefs'])} daily editions.")
    for src in data["sources"]:
        if src["status"] not in {"ok", "offline"}:
            print(f"::warning::{src['name']} ({src['checked']}/{src['total']})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="render from history without network access")
    parser.add_argument("--output", default=ROOT / "dist", type=Path)
    parser.add_argument("--history", default=ROOT / ".cache" / "reports.json", type=Path)
    parser.add_argument("--snapshot", default=ROOT / ".cache" / "reports.json", type=Path)
    build(parser.parse_args())


if __name__ == "__main__":
    main()
