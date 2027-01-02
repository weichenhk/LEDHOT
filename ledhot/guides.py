"""Static public guides and an English digest of the existing edition.

All page templates are explicitly listed. Only the source links come from the
rolling news index. No local drafts, uploads, external APIs or model calls.
"""

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, time
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit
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
    "home": Page("en/", "LED display news from China: products, technology and earnings",
                 "New LED display products and technology, with one line on what changed, and plain notes on "
                 "five Chinese makers’ results. Plus LED wall price checks and a calculator.", "News and guides", ""),
    "novalct": Page("en/novalct-screen-configuration/", "NovaLCT screen configuration: No Hardware or No Screen?",
                    "Find NovaStar’s official download, check the USB or Ethernet control connection "
                    "and read an existing screen map before sending any settings.", "Troubleshooting", "2026-12-27"),
    "novalct_cn": Page("guides/novalct-screen-configuration/", "NovaLCT 未检测到发送卡，还是读不到屏？",
                       "诺瓦配屏软件官方下载入口。按设备列表、USB 或网口控制连接和显示屏配置，区分 No Hardware 与 No Screen，核对已有连屏图。",
                       "配屏排查", "2026-12-27", "zh-CN"),
    "quotes": Page("en/compare-led-wall-quotes/", "LED video wall price: four quotes for a 5 × 3 m wall",
                   "Compare four reported P3.91 packages from China by cost per square foot and m². "
                   "Find your break-even cost for extras and download a bilingual Excel quote template.",
                   "Buying guide", "2026-12-29"),
    "quotes_cn": Page("guides/led-display-quote/", "LED 显示屏报价明细表与 5 米 × 3 米算例",
                      "下载中英双语 Excel 报价表格模板。用四份户外 P3.91 历史报价核对每平方米成本，填入两份报价和另计费用，比较同一交付范围的总价。",
                      "采购询价", "2026-12-27", "zh-CN"),
    "calculator": Page("en/led-wall-calculator/", "LED wall calculator for size, resolution and ports",
                       "Start with wall dimensions or a cabinet grid. Calculate native resolution, aspect ratio, "
                       "area and port counts. Prepare a supplier brief.", "Calculator", "2026-12-29"),
    "calculator_cn": Page("guides/led-display-calculator/", "LED 显示屏分辨率计算器，可按尺寸或箱体数试算",
                          "输入屏幕尺寸或箱体行列数，计算实际长宽、面积、分辨率、画面比例与网口数。用 5 米 × 3 米算例核对公式，检查整行走线和 4K 点对点。",
                          "尺寸试算", "2026-12-27", "zh-CN"),
    "vx": Page("en/novastar-vx400-vx600-vx1000/", "NovaStar VX400 vs VX600 vs VX1000",
               "Compare the Ethernet outputs and pixel limits of three NovaStar controllers. "
               "Check how a change in cabinet resolution affects the decision.", "Controller comparison"),
    "signal": Page("en/led-wall-10g-fiber-hdmi/", "10G fiber and direct HDMI for LED walls: what can you leave out?",
                   "Compare 1G, 5G and 10G data outputs for your LED wall, check the native resolution "
                   "of direct HDMI displays, and see what to request before approving a quote.",
                   "Signal path", "2026-12-31"),
    "h2": Page("en/absen-novastar-h2/", "Can one NovaStar H2 drive an 8K wall at 10-bit?",
               "Check H2 sending cards, receiving cards and whole cabinets per optical port. "
               "Compare the 41.6 M and 52 M ratings and ask for a port map.", "Quote check", "2026-12-27"),
    "h2_cn": Page("guides/novastar-h2/", "一台诺瓦 H2 能带 8K、10 bit 的 LED 屏吗？",
                  "对照两代光纤发送卡，按接收卡和输出位深计算主用光口。用 144 个箱体核对 7 口和 8 口的差别。",
                  "报价核对", "2026-12-27", "zh-CN"),
    "versions": Page("en/led-controller-versions/", "Which LED controller version belongs on your project?",
                     "Compare KYSTAR downloads, NovaStar H release notes, Colorlight LEDSetting support "
                     "and Huidu R8s wiring before changing a working system.", "Version notes", "2026-12-27"),
    "versions_cn": Page("guides/led-controller-versions/", "凯视达、诺瓦、卡莱特、灰度的更新，哪些影响旧项目？",
                        "核对控制软件的中英文版本、H 系列矩阵模式、HCF10 适配和 R8s 接口。附原厂出处与询问清单。",
                        "版本核对", "2026-12-27", "zh-CN"),
    "handover": Page("en/led-wall-receiving-card-handover/", "Replacing an LED receiving card? Check the handover files first",
                     "Separate cabinet settings, screen mapping and calibration records. Print a recovery "
                     "checklist before replacing a receiver on a NovaStar LED wall.", "Handover", "2026-12-27"),
    "handover_cn": Page("guides/led-wall-receiving-card-handover/", "换接收卡前，除了箱体参数还要留什么？",
                        "区分箱体参数、整屏映射和校正数据。用可打印的交接单核对版本、备件、恢复记录和验收条件。",
                        "维保交接", "2026-12-27", "zh-CN"),
    "maintenance": Page("guides/led-maintenance-cost/", "LED 屏维保报价怎么算备件成本？",
                        "从深圳一份三种模组各备 5 平方米的采购公告出发，试算首批占款、全年补货和期末库存归属对报价的影响。",
                        "工程报价", lang="zh-CN"),
}

# These are reviewed translations of the same editorial work. Never pair
# unrelated articles, or pass a Chinese source title off as an English one.
PAIRS = {"novalct": "novalct_cn", "calculator": "calculator_cn", "quotes": "quotes_cn",
         "h2": "h2_cn", "versions": "versions_cn", "handover": "handover_cn"}
MATE = {**PAIRS, **{zh: en for en, zh in PAIRS.items()}}
GUIDE_FEEDS = {"en": "en/guides.xml", "zh-CN": "guides/feed.xml"}
SHARE_IMAGES = {name: f"share/{name}.png" for name in ("home", *MATE)}


# Use the existing source registry for language and type. Override Chinese
# display names only. Topic labels point to the selected English-language report.
EN_TOPICS = json.loads((Path(__file__).resolve().parents[1] / 'data/english-topics.json').read_bytes())
EN_NAMES = {"kinglight": "Kinglight", "nichia": "Nichia", "unilumin": "Unilumin",
            "hangjia": "Hangjia Display", "ssl": "China SSL Net", "aoto": "AOTO", "ledman": "Ledman", "dicolor": "Dicolor",
            "colorlight": "Colorlight", "leyard": "Leyard Europe", "fedreg": "Federal Register"}
EN_KINDS = {"厂商官网": "Manufacturer", "公开披露": "Official notice"}


def english_news(events: list[dict]) -> list[dict]:
    """One English source per event. Do not label a topic as a publisher headline."""
    from .publication import INDEX_ONLY
    news = []
    for event in events:
        if not event.get("control"):
            continue
        topic = EN_TOPICS.get(event.get("id"))
        reports = [r for r in event["reports"] if SOURCES[r["source"]].language == "en"
                   and (topic or r["source"] not in INDEX_ONLY)]
        if not reports:
            continue
        row = max(reports, key=lambda r: (r["day"], r.get("time") or ""))
        source = SOURCES[row["source"]]
        news.append(dict(title=topic or row["title"], url=row["url"], day=row["day"],
                         publisher=EN_NAMES.get(row["source"], source.name),
                         kind=EN_KINDS.get(source.kind, "Trade press")))
    return sorted(news, key=lambda row: row["day"], reverse=True)[:24]


def english_lead(events: list[dict], category: str, limit: int = 6) -> list[dict]:
    """Edited English lines only. An untranslated item never appears half in Chinese."""
    rows = []
    for event in events:
        english = event.get("en")
        if event["category"] != category or not english:
            continue
        # Prefer a page the reader can read. Say so when only a Chinese one exists.
        row = max(event["reports"], key=lambda r: (SOURCES[r["source"]].language == "en", r["day"]))
        source = SOURCES[row["source"]]
        rows.append(dict(english, day=event["day"], url=row["url"], chinese=source.language != "en",
                         publisher=EN_NAMES.get(row["source"], source.name)))
    return sorted(rows, key=lambda row: row["day"], reverse=True)[:limit]


def english_money(value: float) -> str:
    amount = abs(value)
    text = f"{amount / 1e9:.2f} bn" if amount >= 1e9 else f"{amount / 1e6:.{0 if amount >= 1e7 else 1}f} m"
    return ("RMB " + text).replace(" ", "\u00a0")


# Identities already delivered by the original publisher. Keep these even if
# the hostname or slugs change. Forks and future articles use their own URLs.
ORIGINAL_GUIDS = {
    "novalct": "https://weichenhk.github.io/LEDHOT/en/novalct-screen-configuration/",
    "novalct_cn": "https://weichenhk.github.io/LEDHOT/guides/novalct-screen-configuration/",
    "quotes": "https://weichenhk.github.io/LEDHOT/en/compare-led-wall-quotes/",
    "quotes_cn": "https://weichenhk.github.io/LEDHOT/guides/led-display-quote/",
    "calculator": "https://weichenhk.github.io/LEDHOT/en/led-wall-calculator/",
    "calculator_cn": "https://weichenhk.github.io/LEDHOT/guides/led-display-calculator/",
    "vx": "https://weichenhk.github.io/LEDHOT/en/novastar-vx400-vx600-vx1000/",
    "h2": "https://weichenhk.github.io/LEDHOT/en/absen-novastar-h2/",
    "h2_cn": "https://weichenhk.github.io/LEDHOT/guides/novastar-h2/",
    "versions": "https://weichenhk.github.io/LEDHOT/en/led-controller-versions/",
    "versions_cn": "https://weichenhk.github.io/LEDHOT/guides/led-controller-versions/",
    "handover": "https://weichenhk.github.io/LEDHOT/en/led-wall-receiving-card-handover/",
    "handover_cn": "https://weichenhk.github.io/LEDHOT/guides/led-wall-receiving-card-handover/",
    "maintenance": "https://weichenhk.github.io/LEDHOT/guides/led-maintenance-cost/"
}


def guide_feed(site: str, lang: str, news: list[dict] | None = None, *, repo: str = "") -> bytes:
    """A separate, low-volume feed for original work in each language."""
    english = lang == "en"
    if news is not None:
        title = "LEDHOT · LED wall guides and industry news"
        description = "Original LEDHOT guides and links to English sources."
        path = "en/feed.xml"
    else:
        title = "LEDHOT · LED wall field guides" if english else "LEDHOT · 显控实务"
        description = ("Original LED wall checks and worked examples." if english else
                       "只收录有出处的显控核对、试算与交接实务。")
        path = GUIDE_FEEDS[lang]
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = site + (PAGES["home"].path if english else "") + "#field-guides"
    ET.SubElement(channel, "description").text = description
    ET.SubElement(channel, "language").text = lang
    ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link", href=site + path,
                  rel="self", type="application/rss+xml")
    ids = ORIGINAL_GUIDS if repo == "https://github.com/ledhot/ledhot.github.io" else {}
    items = [(p.reviewed, p.title, site + p.path, "LEDHOT", p.summary, ids.get(key, site + p.path))
             for key, p in PAGES.items() if p.lang == lang and p.reviewed]
    if news:
        items.extend((n["day"], n["title"], n["url"], n["publisher"], n["kind"] + " · Original source", n["url"])
                     for n in news)
    for day, title, link, publisher, summary, guid in sorted(items, key=lambda item: item[0], reverse=True):
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"{publisher} · {title}"
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="true" if guid == link else "false").text = guid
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
    # This is a fixed local asset. It never interpolates source or visitor data.
    section_script = (Path(__file__).resolve().parents[1] / "web/guides/section.js").read_text(encoding="utf8")
    section_hash = base64.b64encode(hashlib.sha256(section_script.encode()).digest()).decode("ascii")
    # Only enable the separate, same-origin signup page after live acceptance.
    newsletter = ""
    if not data["offline"] and os.environ.get("LEDHOT_NEWSLETTER") == "enabled":
        site = urlsplit(data["site"])
        if site.scheme != "https" or site.path != "/" or not site.hostname or site.hostname.endswith(
                (".github.io", ".workers.dev")):
            raise ValueError("Newsletter needs a verified custom HTTPS root domain")
        newsletter = data["site"] + "field-notes/"
    rfq_text = (out / "led-wall-rfq.txt").read_text(encoding="utf-8-sig")
    for key, page in PAGES.items():
        folder = out / page.path
        folder.mkdir(parents=True, exist_ok=True)
        root = "../" * page.path.count("/")
        template = MATE[key] if key in PAIRS.values() else key
        mate = MATE.get(key)
        document = env.get_template(f"guides/{template}.html").render(
            section_script=section_script, section_hash=section_hash,
            mate=mate, site=data["site"], guide_feed=GUIDE_FEEDS[page.lang],
            preview=SHARE_IMAGES.get(key, SHARE_IMAGES["home"] if page.lang == "en" else "social.png"),
            pairs=PAIRS, survey=data.get("survey", ""),
            page=page, key=key, pages=PAGES, links=page_links(data["offline"], root),
            root=root, cn=root + ("index.html" if data["offline"] else ""),
            canonical=data["site"] + page.path, repo=data["repo"], hashes=hashes,
            products=english_lead(data["events"], "新品发布"), technology=english_lead(data["events"], "技术进展"),
            earnings=data.get("earnings"), money=english_money,
            newsletter=newsletter, news=news, offline=data["offline"], edition=data["updated"][:10], rfq_text=rfq_text,
        )
        (folder / "index.html").write_text(document, encoding="utf-8")
    (out / "en" / "feed.xml").write_bytes(guide_feed(data["site"], "en", news, repo=data["repo"]))
    for lang, path in GUIDE_FEEDS.items():
        (out / path).write_bytes(guide_feed(data["site"], lang, repo=data["repo"]))
