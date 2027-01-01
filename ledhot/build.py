"""Build a static edition, retaining the last successful publication on failure."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import date, datetime, time, timedelta
from email.utils import format_datetime, parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET

import requests
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from .atlas import attach
from .earnings import earnings
from .industry import connect_directory, subjects
from .collect import collect
from .topics import desks
from .studio import render_studio
from .catalog import evolve, write_catalog
from .editor import editorial, load_notes, read_history, select
from .guides import PAGES, SHARE_IMAGES, page_links, render_guides
from .sources import BJT, RETENTION, SOURCES, Report
from .publication import (ACTIVE, INTERVAL_HOURS, LATE_HOURS, MISSED_HOURS, allowed_link,
                          public_references, public_rows)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = "weichenhk/LEDHOT"
ASSETS = ROOT / "web"
API_VERSION = 1
# Search Console ownership tags are public. Keyed by site so a fork never claims this owner.
SEARCH_TAGS = {"https://weichenhk.github.io/LEDHOT/": "gWk1bJU3UPvw2fURjrx9vH46ypeb4_ZxDfWvOzeuPdI"}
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


def publication(repo: str, offline: bool) -> dict:
    """Describe only the job that generated this edition, not a scheduling guarantee."""
    trigger = os.environ.get("GITHUB_EVENT_NAME","")
    run = os.environ.get("GITHUB_RUN_ID","")
    if offline:
        return {"trigger":"offline","run":""}
    if os.environ.get("GITHUB_ACTIONS")!="true":
        return {"trigger":"local","run":""}
    if trigger not in ("push","workflow_dispatch","schedule"):
        return {"trigger":"other","run":""}
    url = f"{repo}/actions/runs/{run}" if run.isascii() and run.isdigit() else ""
    return {"trigger":trigger,"run":url}


def snapshot(path: Path, rows: list[Report]) -> None:
    # Stable, line-oriented JSON keeps the data branch diffs small.
    path.parent.mkdir(exist_ok=True, parents=True)
    lines = [json.dumps(row.export(), ensure_ascii=False, sort_keys=True) for row in rows]
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def guard(fetched: list[Report], states: dict, rows: list[Report], now: datetime, previous: list[Report]):
    healthy = [key for key, state in states.items() if key in ACTIVE and state["checked"]]
    if (len(healthy) < (len(ACTIVE) + 1) // 2
            or {SOURCES[k].language for k in healthy} != {"zh", "en"}):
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


def previous_edition(site):
    """Read only a previous public timestamp. A broken site never blocks publication."""
    with requests.Session() as s:
        s.trust_env = False
        s.proxies.update(requests.utils.get_environ_proxies(site))
        try:
            with s.get(site + "api/v1.json", stream=True, allow_redirects=False, timeout=(4, 10)) as res:
                if res.status_code != 200:
                    return {}
                body = bytearray()
                for chunk in res.iter_content(32 * 1024):
                    if len(body) + len(chunk) > 6_000_000:
                        return {}
                    body.extend(chunk)
                prior = json.loads(body)
                return prior if isinstance(prior, dict) and prior.get("site") == site else {}
        except (ValueError, OSError, requests.RequestException):
            return {}


def last_read(status, key, now, previous):
    if status == "ok":
        return now.isoformat(timespec="seconds")
    if (not previous or previous.get("offline") is not False or
            not isinstance(previous.get("sources"), list)):
        return None
    prior = next((v for v in previous["sources"] if isinstance(v, dict) and v.get("id")==key), {})
    value = prior.get("lastFull") or (previous.get("updated") if prior.get("status")=="ok" else None)
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is not None and stamp <= now:
            return stamp.astimezone(BJT).isoformat(timespec="seconds")
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def label_stories(edition, notes):
    """Keep stable filter keys separate from what the evidence says happened."""
    by_story = {}
    for change in edition["atlas"]["changes"]:
        if change["story"]:
            by_story.setdefault(change["story"], []).append(change)
    for story in edition["events"] + edition["archive"]:
        changes = by_story.get(story["id"], [])
        stage = (story.get("control") or {}).get("stage")
        category = "产品动态" if story["category"] == "新品发布" else story["category"]
        # Multiple firm-specific interpretations stay in the detail view.
        change = changes[0] if len(changes) == 1 else None
        story["badge"] = change["kind"] if change else stage or category
        day = story["day"]
        primary = story["reports"][0]
        milestone = notes.get(primary["url"], {}).get("milestone")
        label, when = "报道日期", day
        if change and change["day"]:
            label, when = change["clock"], change["day"]
        elif milestone:
            label, when = milestone["label"], date.fromisoformat(milestone["day"]).isoformat()
        elif stage == "下载页更新":
            label, when = "下载页日期", primary["day"]
        elif primary["day"] != day:
            label, when = "主来源日期", primary["day"]
        story["dateline"] = f"{label} {when}"
        if when != day:
            story["dateline"] += " · 最近报道日 " + day


def model(rows, states, now, notes, *, offline=False, catalogs=None, previous=None):
    site, repo = site_config()
    result = editorial(rows, notes, now.date())
    result["control"]["catalogs"] = catalogs or []
    result["control"]["directory"] = json.loads((ROOT / "data" / "channels.json").read_text(encoding="utf-8"))
    result["control"]["perspectives"] = json.loads((ROOT / "data" / "perspectives.json").read_text(encoding="utf-8"))
    result["atlas"] = attach(result)
    connect_directory(result["control"], result["atlas"])
    result["earnings"] = earnings(result["atlas"])
    label_stories(result, notes)
    result["seat"] = json.loads((ROOT / "data" / "seat.json").read_text(encoding="utf-8"))
    result["desks"] = desks(result["events"] + result["archive"])
    if set(result["control"]["primary"]) & {"atlas", "rivals", *result["desks"]}:
        raise ValueError("Company ID collides with an RSS path")
    sources = []
    for key, source in SOURCES.items():
        matching = [r for r in rows if r.source == key]
        info = source.info(key)
        info.update(states[key], count=len(matching), latest=max((r.day for r in matching), default=None))
        if key not in ACTIVE:
            info.update(status="paused", checked=0, feeds=[])
            if not allowed_link(info["url"]):
                info["url"] = ""
        info["lastFull"] = last_read(info.get("status"), key, now, previous)
        sources.append(info)
    survey = os.environ.get("SURVEY_URL", "")
    if not survey and repo == "https://github.com/" + DEFAULT_REPO and site == "https://weichenhk.github.io/LEDHOT/":
        survey = "https://ledhot-readers.wavy-ball-6587.chatgpt.site/"
    if survey and (urlsplit(survey).scheme != "https" or not urlsplit(survey).netloc):
        raise ValueError("SURVEY_URL must be HTTPS")
    return dict(version=API_VERSION, site=site, repo=repo, survey=survey, updated=now.isoformat(timespec="seconds"),
                cadence=dict(hours=INTERVAL_HOURS, late=LATE_HOURS, missed=MISSED_HOURS),
                offline=offline, publication=publication(repo,offline), retention=RETENTION, sources=sources, **result)


def rss(data: dict, *, daily: bool = False, topic: str = "", company: str = "", desk: str = "", role: str = "") -> bytes:
    base = data["site"]
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    title, page, feed = "LED 行业资讯", "?view=home", "feed.xml"
    if daily:
        title, page, feed = "每日简报", "?view=daily", "daily.xml"
    elif role:
        title = "专业显控 · " + data["control"]["roles"][role]
        page, feed = "?lens=" + role, "feeds/roles/" + role + ".xml"
    elif desk:
        title = data["desks"][desk]["name"]
        page, feed = "?view=topics&desk=" + desk, "feeds/" + desk + ".xml"
    elif company:
        title = data["control"]["brands"][company]
        page, feed = "?view=home&company=" + company, "feeds/" + company + ".xml"
    elif topic == "rivals":
        title = "诺瓦、灰度、卡莱特与凯视达动态"
        page = "?view=atlas&mode=timeline&vs=" + ",".join(data["atlas"]["rivals"])
        feed = "feeds/rivals.xml"
    elif topic == "atlas":
        title = "公司图谱 · 全部动态"
        page, feed = "?view=atlas&mode=timeline", "feeds/atlas.xml"
    elif topic == "versions":
        title, page, feed = "产品与软件目录变化", "?view=catalog", "versions.xml"
    elif topic == "control":
        title, page, feed = "专业显控", "?view=control", "control.xml"
    elif topic:
        title = "产品动态" if topic == "新品发布" else topic
        page = "?view=home&category=" + quote(topic)
        feed = "products.xml" if topic == "新品发布" else "technology.xml"
    ET.SubElement(channel, "title").text = "LEDHOT · " + title
    ET.SubElement(channel, "link").text = base + page
    ET.SubElement(channel, "description").text = "LED 行业新品、技术、应用与市场动态，附报道来源。"
    ET.SubElement(channel, "language").text = "zh-CN"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.fromisoformat(data["updated"]))
    ET.SubElement(channel, f"{{{ATOM}}}link", href=base + feed,
                  rel="self", type="application/rss+xml")
    events = {e["id"]: e for e in data["events"] + data["archive"]}

    def item(title, link, identifier, content, day, clock):
        node = ET.SubElement(channel, "item")
        ET.SubElement(node, "title").text = title
        ET.SubElement(node, "link").text = link
        ET.SubElement(node, "guid", isPermaLink="false").text = identifier
        stamp = datetime.combine(date.fromisoformat(day), time.fromisoformat(clock or "00:00"), tzinfo=BJT)
        ET.SubElement(node, "pubDate").text = format_datetime(stamp)
        ET.SubElement(node, "description").text = content
        return node

    def observed_before(lead):
        return "".join(f" 另在 {e['day']} 的资料中见到相同产品线与版本号 {e['version']}。"
                       f"尚未核实是否为同一安装包。{e['url']}" for e in lead.get("priorVersions",[])[:3])

    if topic == "versions" or company or topic == "control":
        # Catalogue changes use the observation date and a distinct GUID.
        # An initial baseline must never generate "new release" notifications.
        changes = [(c, x) for c in data["control"]["catalogs"]
                   if not company or c["company"] == company for x in c["changes"]]
        for c, x in changes:
            names = "、".join(x["names"])
            key = sha256((c["id"] + x["day"] + names).encode()).hexdigest()[:16]
            group = data["control"]["brands"][c["company"]]
            label = f"{group} · {c['name']} · 目录新增记录"
            prior = next((lead for lead in data.get("atlas",{}).get("leads",[])
                          if lead["id"]=="list-"+key),{})
            node = item(label, c["url"], base + "catalog/" + key,
                        f"首次观察到以下名称，尚未确认发布日期。{names}"+observed_before(prior), x["day"], "")
            ET.SubElement(node, "category").text = "目录变化"
    if topic in ("atlas", "rivals"):
        atlas = data["atlas"]
        scope = set(atlas["companies"] if topic == "atlas" else atlas["rivals"])
        index = {r["id"]: r for r in atlas["reports"]}
        reviewed, pending = set(), set()
        for c in atlas["changes"] + atlas["leads"]:
            if c["company"] not in scope or not c["day"]:
                continue
            name = atlas["companies"][c["company"]]["name"]
            info = [c["clock"] + " " + c["day"]]
            if "delta" in c:
                info.extend([c["delta"], c["impact"], c["check"]])
                source = c["evidence"][0]
                if c["clock"] == "报告披露日":
                    reviewed.add(source["report"])
                if source.get("url"):
                    link = source["url"]
                else:
                    report = index[source["report"]]
                    link = report["url"] + ("" if report.get("lookup") else "#page=" + str(source["page"]))
            else:
                if c["story"] and c["story"] in pending:
                    continue
                if c["story"]:
                    pending.add(c["story"])
                    companies = subjects(events[c["story"]])
                    labels = [atlas["companies"][co]["name"] for co in companies if co in scope]
                    name = "、".join(labels) if len(labels) <= 4 else f"涉及 {len(labels)} 家公司与品牌"
                info.append("收录为线索，尚未确认变更内容或首发日期。"+observed_before(c))
                link = c["url"]
            entry = base + "?view=atlas&mode=timeline&pick=" + c["id"]
            info.append(entry)
            node = item(f"{name} · {c['kind']}｜{c['title']}", link, entry, "\n".join(info), c["day"], "")
            ET.SubElement(node, "category").text = c["kind"]
        for r in atlas["reports"]:
            if r["company"] in scope and r["id"] not in reviewed:
                name = atlas["companies"][r["company"]]["name"]
                entry = base + "?view=atlas&mode=reports&company=" + r["company"] + "&report=" + r["id"]
                item(f"{name} · {r['period']}", r["url"], entry,
                     r["reading"] + "\n" + r["caveat"] + "\n" + entry, r["published"], "")
    elif daily:
        for day, ids in list(data["briefs"].items())[:30]:
            stories = [events[k] for k in ids]
            url = base + "?view=daily&day=" + day
            text = "\n".join(f"{i}. 【{e['badge']}】{e['title']}（{e['dateline']}）"
                             for i, e in enumerate(stories, 1))
            item(f"{day} · {stories[0]['title']} 等 {len(ids)} 条" if len(ids) > 1 else f"{day} · {stories[0]['title']}",
                 url, url, text, day, "")
    elif topic != "versions":
        items = data["events"]
        if role:
            items = [events[i] for i in data["control"]["ids"] if role in events[i]["control"]["roles"]]
        elif desk:
            items = [events[i] for i in data["desks"][desk]["ids"]]
        elif company:
            items = [e for e in events.values() if company in subjects(e)]
        elif topic == "control":
            items = [events[i] for i in data["control"]["ids"]]
        elif topic:
            items = [e for e in items if e["category"] == topic]
        for e in items[:60]:
            url = base + "?story=" + e["id"]
            names = list(dict.fromkeys(SOURCES[r["source"]].name for r in e["reports"]))
            # A direct publisher link stays useful beyond our rolling index.
            content = [e["dateline"], e["summary"]]
            if role and role in e["control"]["angles"]:
                content.append("编辑建议　" + e["control"]["angles"][role])
            content.append(" · ".join(names))
            node = item(e["title"], e["reports"][0]["url"], url, "\n".join(content).strip(),
                        e["day"], e["time"])
            ET.SubElement(node, "category").text = e["badge"]
    nodes = channel.findall("item")
    for node in nodes:
        channel.remove(node)
    for node in sorted(nodes, key=lambda el: parsedate_to_datetime(el.findtext("pubDate")), reverse=True)[:60]:
        channel.append(node)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


INBOX_SITE = "https://weichenhk.github.io/LEDHOT/"
INBOX = "https://ledhot-notes.pages.dev/"


def render(data: dict, out: Path) -> None:
    if not data["events"]:
        raise ValueError("An empty edition is not publishable")
    out.mkdir(parents=True, exist_ok=True)
    # Only copy explicit public assets. Never publish a checkout, logs or raw HTML.
    shared_assets = ["picker.js", "picker.css"]
    files = [*shared_assets, "app.js", "style.css", "pro.js", "pro.css", "atlas.js", "atlas.css",
             "logo.svg", "matrix.webp", "matrix-2.webp", "matrix-3.webp", "social.png",
             "guides.css", "guides.js", "feedback.js", "led-wall-rfq.txt", "led-wall-quote.xlsx"]
    (out / "share").mkdir(exist_ok=True)
    for image in SHARE_IMAGES.values():
        shutil.copyfile(ASSETS / image, out / image)
    hashes = {}
    for name in files:
        src = ASSETS / name
        shutil.copyfile(src, out / name)
        hashes[name] = sha256(src.read_bytes()).hexdigest()[:12]
    template = Environment(loader=FileSystemLoader(ASSETS), autoescape=select_autoescape(),
                           undefined=StrictUndefined)
    template.policies["json.dumps_kwargs"] = dict(ensure_ascii=False, separators=(",", ":"))
<<<<<<< HEAD
    # Only the official site has a message box. Forks and offline copies keep the GitHub link.
    template.globals["inbox"] = INBOX if data["site"] == INBOX_SITE and not data["offline"] else ""
=======
    search_tag = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip() or SEARCH_TAGS.get(data["site"], "")
>>>>>>> origin/main
    document = template.get_template("index.html").render(
        google_verification="" if data["offline"] else search_tag,
        data=data, hashes=hashes, guides=page_links(data["offline"]), pages=PAGES)
    (out / "index.html").write_text(document, encoding="utf-8")
    render_guides(template, data, out, hashes)
    (out / "feed.xml").write_bytes(rss(data, daily=False))
    (out / "daily.xml").write_bytes(rss(data, daily=True))
    (out / "control.xml").write_bytes(rss(data, topic="control"))
    (out / "versions.xml").write_bytes(rss(data, topic="versions"))
    (out / "products.xml").write_bytes(rss(data, topic="新品发布"))
    (out / "technology.xml").write_bytes(rss(data, topic="技术进展"))
    (out / "feeds").mkdir(exist_ok=True)
    (out / "feeds" / "roles").mkdir(exist_ok=True)
    (out / "feeds" / "rivals.xml").write_bytes(rss(data, topic="rivals"))
    (out / "feeds" / "atlas.xml").write_bytes(rss(data, topic="atlas"))
    for role in data["control"]["roles"]:
        (out / "feeds" / "roles" / (role + ".xml")).write_bytes(rss(data, role=role))
    for key in data["control"]["primary"]:
        (out / "feeds" / (key + ".xml")).write_bytes(rss(data, company=key))
    for slug in data["desks"]:
        (out / "feeds" / (slug + ".xml")).write_bytes(rss(data, desk=slug))
    (out / "api").mkdir(exist_ok=True)
    (out / "api" / "atlas.json").write_text(json.dumps(data["atlas"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "api" / "v1.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {data['site']}sitemap.xml\n", encoding="utf-8")
    base = data["site"]
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = base
    for page in PAGES.values():
        node = ET.SubElement(sitemap, "url")
        ET.SubElement(node, "loc").text = base + page.path
        if page.reviewed:
            ET.SubElement(node, "lastmod").text = page.reviewed
    (out / "sitemap.xml").write_bytes(ET.tostring(sitemap, encoding="utf-8", xml_declaration=True))
    render_studio(data, out / "column" / "index.html")
    (out / ".nojekyll").touch()


def build(args) -> None:
    now = datetime.now(BJT).replace(microsecond=0)
    notes = load_notes()
    previous = read_history(args.history) if args.history.exists() else []
    prev_catalog = args.history.with_name("catalog.json")
    baseline = json.loads(prev_catalog.read_text(encoding="utf-8")) if prev_catalog.exists() else {}
    if args.offline:
        if not previous:
            raise RuntimeError("Offline mode requires a nonempty --history")
        fetched = []
        samples = {}
        states = {key: dict(status="offline", checked=0, total=len(src.pages)) for key, src in SOURCES.items()}
    else:
        fetched, states, samples = collect(previous)
    rows = public_rows(select(previous, fetched, now, notes), notes)
    if not args.offline:
        guard(fetched, states, rows, now, public_rows(select(previous, [], now, notes), notes))
    catalogs, history = evolve(samples, baseline, now.date())
    prior = None
    if not args.offline and any(s["status"]!="ok" for s in states.values()):
        prior = previous_edition(site_config()[0])
    data = model(rows, states, now, notes, offline=args.offline, catalogs=catalogs, previous=prior)
    public_references(data)
    render(data, args.output)
    if not args.offline:
        snapshot(args.snapshot, rows)
        write_catalog(args.snapshot.with_name("catalog.json"), history)
    print(f"{len(rows)} reports -> {len(data['events'])} recent events, {len(data['control']['ids'])} control stories, {len(data['briefs'])} daily editions.")
    for src in data["sources"]:
        if src["status"] not in {"ok", "offline", "paused"}:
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
