"""Static public guides and an English digest of the existing edition.

All page templates are explicitly listed. Only the source links come from the
rolling news index. No local drafts, uploads, external APIs or model calls.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from email.utils import format_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from jinja2 import Environment

from .sources import BJT, SOURCES


@dataclass(frozen=True)
class Page:
    path: str
    title: str
    summary: str
    section: str
    reviewed: str = "2026-12-26"
    lang: str = "en"


PAGES = {
    "home": Page("en/", "LED wall buying guides, calculators and industry news",
                 "Compare LED wall quotes from China, size a cabinet grid and check NovaStar controllers. "
                 "Read original buying guides and follow English-language sources.", "Guides", ""),
    "quotes": Page("en/compare-led-wall-quotes/", "How to compare LED wall quotes from China",
                   "Compare four outdoor P3.91 quotes, test the $1,301 cost gap and download "
                   "an English and Chinese checklist for your suppliers.", "Buying guide"),
    "calculator": Page("en/led-wall-calculator/", "LED wall calculator for cabinets, resolution and ports",
                       "Calculate native pixels, screen size and cabinet count. Compare the minimum port count "
                       "with a layout that keeps complete rows or columns together.", "Calculator"),
    "vx": Page("en/novastar-vx400-vx600-vx1000/", "NovaStar VX400 vs VX600 vs VX1000",
               "Compare the Ethernet outputs and pixel limits of three NovaStar controllers. "
               "Check how a change in cabinet resolution affects the decision.", "Controller comparison"),
    "h2": Page("en/absen-novastar-h2/", "Absen LED walls and NovaStar H2 output cards",
               "See why two quotes for a NovaStar H2 can cover different walls. "
               "Use a Singapore installation to identify the panel, processor and service responsibilities.",
               "Project notes"),
    "maintenance": Page("guides/led-maintenance-cost/", "LED 屏维保报价怎么算备件成本？",
                        "从深圳一份三种模组各备 5 平方米的采购公告出发，试算首批占款、全年补货和期末库存归属对报价的影响。",
                        "工程报价", lang="zh-CN"),
}

# Use the existing source registry for language and type. Override Chinese
# display names only. A source's English title and date always travel together.
EN_NAMES = {"kinglight": "Kinglight", "nichia": "Nichia", "unilumin": "Unilumin",
            "colorlight": "Colorlight", "leyard": "Leyard Europe"}


def english_news(events: list[dict]) -> list[dict]:
    """One original English headline per recent display-control event."""
    news = []
    for event in events:
        if not event.get("control"):
            continue
        reports = [r for r in event["reports"] if SOURCES[r["source"]].language == "en"]
        if not reports:
            continue
        row = max(reports, key=lambda r: (r["day"], r.get("time") or ""))
        source = SOURCES[row["source"]]
        news.append(dict(title=row["title"], url=row["url"], day=row["day"],
                         publisher=EN_NAMES.get(row["source"], source.name),
                         kind="Manufacturer" if source.kind == "厂商官网" else "Trade press"))
    return sorted(news, key=lambda row: row["day"], reverse=True)[:24]


def english_feed(site: str, news: list[dict]) -> bytes:
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = "LEDHOT · LED wall guides and industry news"
    ET.SubElement(channel, "link").text = site + PAGES["home"].path
    ET.SubElement(channel, "description").text = "Original LEDHOT guides and links to English sources."
    ET.SubElement(channel, "language").text = "en"
    ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link", href=site + "en/feed.xml",
                  rel="self", type="application/rss+xml")
    items = [(p.reviewed, p.title, site + p.path, "LEDHOT", p.summary)
             for p in PAGES.values() if p.lang == "en" and p.reviewed]
    items.extend((n["day"], n["title"], n["url"], n["publisher"], n["kind"] + " · Original source")
                 for n in news)
    for day, title, link, publisher, summary in sorted(items, key=lambda item: item[0], reverse=True):
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"{publisher} · {title}"
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="true").text = link
        ET.SubElement(item, "description").text = summary
        stamp = datetime.combine(date.fromisoformat(day), time.min, tzinfo=BJT)
        ET.SubElement(item, "pubDate").text = format_datetime(stamp)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def page_links(offline: bool, root: str = "") -> dict[str, str]:
    """Keep directory URLs on the web and explicit filenames in portable builds."""
    suffix = "index.html" if offline else ""
    return {name: root + page.path + suffix for name, page in PAGES.items()}


def render_guides(env: Environment, data: dict, out: Path, hashes: dict) -> None:
    news = english_news(data["events"])
    rfq_text = (out / "led-wall-rfq.txt").read_text(encoding="utf-8-sig")
    for key, page in PAGES.items():
        folder = out / page.path
        folder.mkdir(parents=True, exist_ok=True)
        root = "../" * page.path.count("/")
        document = env.get_template(f"guides/{key}.html").render(
            page=page, key=key, pages=PAGES, links=page_links(data["offline"], root),
            root=root, cn=root + ("index.html" if data["offline"] else ""),
            canonical=data["site"] + page.path, repo=data["repo"], hashes=hashes,
            news=news, offline=data["offline"], edition=data["updated"][:10], rfq_text=rfq_text,
        )
        (folder / "index.html").write_text(document, encoding="utf-8")
    (out / "en" / "feed.xml").write_bytes(english_feed(data["site"], news))
