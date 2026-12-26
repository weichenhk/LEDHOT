"""Source registry and small, testable adapters for public feeds and dated lists."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import etree, html

BJT = timezone(timedelta(hours=8))
RETENTION = 45
MAX_REPORTS = 1600


@dataclass(frozen=True)
class Source:
    name: str
    origin: str
    kind: str
    language: str
    about: str
    pages: tuple[tuple[str, str], ...]
    publisher: str = ""

    def info(self, key: str) -> dict:
        return dict(id=key, name=self.name, url=self.origin + "/", kind=self.kind,
                    language=self.language, about=self.about, publisher=self.publisher or key,
                    feeds=[self.origin + path for _, path in self.pages])


SOURCES = {
    "inside": Source("LED在线", "https://www.ledinside.cn", "行业媒体", "zh",
                     "集邦咨询旗下，覆盖产业链、技术、新品和市场研究。", (
                         ("rss", "/rss.xml"), ("inside", "/news/"), ("inside", "/products/"),
                         ("inside", "/research/"), ("inside", "/knowledge/"), ("inside", "/qiye/"),
                     ), "trendforce"),
    "hangjia": Source("行家说 Display", "https://www.hangjianet.com", "行业媒体", "zh",
                      "直显、封装、整机与供应链，也刊登企业来稿。", (("hangjia", "/news"),)),
    "ssl": Source("半导体照明网", "https://www.china-led.net", "行业媒体", "zh",
                  "半导体照明、行业标准、器件研发及产业动态。", (("ssl", "/news/"),)),
    "micro": Source("MicroLED-Info", "https://www.microled-info.com", "行业媒体", "en",
                    "跟踪 Micro LED 的论文、原型、产线与终端应用。", (("rss", "/rss.xml"),)),
    "professional": Source("LED professional", "https://led-professional.com", "行业媒体", "en",
                           "照明工程、光学、器件和控制技术。", (("rss", "/feed.xml"),)),
    "global": Source("LEDinside", "https://www.ledinside.com", "行业媒体", "en",
                     "集邦咨询英文站，侧重海外厂商和应用。", (("rss", "/rss.xml"),), "trendforce"),
    "kinglight": Source("晶台 Kinglight", "https://en.kinglight.com", "厂商官网", "en",
                        "封装器件、显示方案与行业案例。", (("rss", "/feed"),)),
    "nichia": Source("日亚化学", "https://www.nichia.co.jp", "厂商官网", "en",
                     "LED 光源、车用照明、紫外器件及新品公告。", (("rss", "/en/newsroom/rss.xml"),)),
    "cree": Source("Cree LED", "https://www.cree-led.com", "厂商官网", "en",
                   "照明与显示器件、产品规格和工程应用。", (("rss", "/feed/"),)),
    "unilumin": Source("洲明科技", "https://www.unilumin.com", "厂商官网", "en",
                       "LED 显示系统、商业显示和大型项目。", (("unilumin", "/news/"),)),
    "novastar": Source("诺瓦星云", "https://www.novastar-led.cn", "厂商官网", "zh",
                       "LED 显示控制、视频处理及工程应用。", (("novastar", "/index/news/index.html"),)),
}


def clean_text(raw: str) -> str:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", unescape(raw))
    return " ".join(text.split())


def source_url(source: str, href: str) -> str:
    """Keep only HTTPS article URLs on the configured host. No tracking/query data."""
    if not isinstance(href, str) or re.search(r"[\s\\\x00-\x1f]", href):
        raise ValueError("unsafe URL")
    origin = SOURCES[source].origin
    parts = urlsplit(urljoin(origin + "/", href))
    if parts.scheme not in ("https", "http") or parts.netloc != urlsplit(origin).netloc:
        raise ValueError("unexpected site")
    if not parts.path.strip("/") or len(parts.path) > 450 or parts.path.startswith("//"):
        raise ValueError("invalid article")
    return urlunsplit(("https", parts.netloc, parts.path, "", ""))


@dataclass(frozen=True)
class Report:
    source: str
    url: str
    title: str
    day: str
    time: str = ""

    def export(self) -> dict:
        return asdict(self)


def report(key: str, href: str, title: str, day: str, clock: str = "") -> Report:
    title = re.sub(r"^\[(?:News|Products?|Press|Press Release|产品)\]\s*", "", clean_text(title), flags=re.I)
    if not 6 <= len(title) <= 300 or "\ufffd" in title:
        raise ValueError("invalid title")
    if clock:
        clock = datetime.strptime(clock, "%H:%M").strftime("%H:%M")
    return Report(key, source_url(key, href.strip()), title, date.fromisoformat(day).isoformat(), clock)


def read_rss(key: str, payload: bytes) -> list[Report]:
    if b"<!DOCTYPE" in payload.upper():
        raise ValueError("unexpected DTD")
    root = etree.fromstring(payload, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    rows = []
    for item in root.iter("item"):
        try:
            when = parsedate_to_datetime(item.findtext("pubDate", "").strip())
            if when.tzinfo is None:
                continue
            local = when.astimezone(BJT)
            # Some manufacturer feeds supply midnight for every date.
            clock = "" if key == "nichia" or when.time().isoformat() == "00:00:00" else local.strftime("%H:%M")
            rows.append(report(key, item.findtext("link", ""), item.findtext("title", ""),
                               local.date().isoformat(), clock))
        except (ValueError, TypeError, OverflowError):
            continue
    return rows


def read_list(key: str, adapter: str, payload: bytes) -> list[Report]:
    root = html.fromstring(payload, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    rows = []
    for link in root.xpath("//a[@href]"):
        href = link.get("href")
        title = link.text_content().strip()
        try:
            if adapter == "inside":
                match = re.search(r"/(?:news|knowledge|products|research|qiye)/(\d{8})-\d+\.html$", href)
                if not match or link.get("class") not in ("bignews", "link3"):
                    continue
                title = link.get("title") or title
                day = match[1]
            elif adapter == "ssl":
                match = re.search(r"/news/(\d{6})/(\d{2})/\d+\.html$", href)
                if not match:
                    continue
                day = match[1] + match[2]
            elif adapter == "hangjia":
                if not re.fullmatch(r"/topic/\d+", href):
                    continue
                day = link.xpath("string(following-sibling::span[1])").strip()
            elif adapter == "novastar":
                if "/news/newsdetail/id/" not in href:
                    continue
                day = link.xpath("string(.//i[1])").strip()
                title = link.xpath("string(.//h3[1])")
            elif adapter == "unilumin":
                if "/news/" not in href or not href.endswith(".html"):
                    continue
                stamp = link.xpath('string(.//div[@class="date"])').strip()
                day = datetime.strptime(stamp, "%d %B, %Y").date().isoformat()
                title = link.xpath('string(.//div[@class="title"])')
            else:
                raise KeyError(adapter)
            rows.append(report(key, href, title, day))
        except (ValueError, TypeError, OverflowError):
            continue
    return rows


def parse(key: str, adapter: str, payload: bytes) -> list[Report]:
    rows = read_rss(key, payload) if adapter == "rss" else read_list(key, adapter, payload)
    if not rows:
        raise ValueError("no dated entries")
    return list({row.url: row for row in rows}.values())
