"""Source registry and small, testable adapters for public feeds and dated lists."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import etree, html

from .industry import listed_companies

BJT = timezone(timedelta(hours=8))
RETENTION = 45
CONTROL_DAYS = 365
MAX_REPORTS = 1600
ISSUERS = listed_companies()
STOCKS = tuple(ISSUERS)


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
                         ("inside", "/research/"), ("inside", "/knowledge/"), ("inside", "/qiye/"), ("inside", "/showreport/"),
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
    "kingcn": Source("晶台中文站", "https://www.kinglight.com", "厂商官网", "zh",
                     "户外显示器件、MiP 封装与产品案例。与晶台英文站按同一家计算。",
                     (("kingcn", "/category/news/"),), "kinglight"),
    "kinglight": Source("晶台英文站", "https://en.kinglight.com", "厂商官网", "en",
                        "封装器件、显示方案与行业案例。", (("rss", "/feed"),)),
    "nichia": Source("日亚化学", "https://www.nichia.co.jp", "厂商官网", "en",
                     "LED 光源、车用照明、紫外器件及新品公告。", (("rss", "/en/newsroom/rss.xml"),)),
    "cree": Source("Cree LED", "https://www.cree-led.com", "厂商官网", "en",
                   "照明与显示器件、产品规格和工程应用。", (("rss", "/feed/"),)),
    "unilumin": Source("洲明科技", "https://www.unilumin.com", "厂商官网", "en",
                       "LED 显示系统、商业显示和大型项目。", (("unilumin", "/news/"),)),
    "unilumincn": Source("洲明中文站", "https://cn.unilumin.com", "厂商官网", "zh",
                         "中文官网首页的公司动态与本地项目。", (("unilumincn", "/"),), "unilumin"),
    "mooncell": Source("摩西尔", "https://www.mooncell.com.cn", "厂商官网", "zh",
                       "异形屏、互动控制、收发卡与演艺方案。", (("mooncell", "/news/company/"),)),
    "brompton": Source("Brompton Technology", "https://www.bromptontech.com", "厂商官网", "en",
                       "Tessera 处理器、接收卡、虚拟拍摄与租赁演出。", (("brompton", "/latest/news/"),)),
    "aoto": Source("奥拓电子海外站", "https://en.aoto.com", "厂商官网", "en",
                   "虚拟制作、广播演播室和现场显示的产品与案例。", (("rss", "/feed/"),)),
    "ledman": Source("雷曼光电海外站", "https://www.ledman.com", "厂商官网", "en",
                     "COB 显示、LED 视频墙和工程应用。", (("rss", "/feed"),)),
    "dicolor": Source("Dicolor 海外站", "https://www.dicolorled.com", "厂商官网", "en",
                      "舞台租赁与商业显示。仅收录有日期且关联显示技术或应用的条目。", (("rss", "/feed/"),)),
    "dicolorcn": Source("深德彩中文站", "https://dicolorled.cn", "厂商官网", "zh",
                        "租赁屏、模组和节能技术。与海外站合并计算出版方。", (("rss", "/feed/"),), "dicolor"),
    "avicena": Source("Avicena", "https://avicena.tech", "厂商官网", "en",
                      "Micro LED 短距光互连、评估套件与产业合作。", (("rss", "/feed/"),)),
    "polar": Source("Polar Light Technologies", "https://www.polar-light-technologies.com", "厂商官网", "en",
                    "Micro LED 器件、开发套件与制造技术。", (("rss", "/feed.xml"),)),
    "novastar": Source("诺瓦星云", "https://www.novastar-led.cn", "厂商官网", "zh",
                       "LED 显示控制、视频处理及工程应用。", (("novastar", "/index/news/index.html"),)),
    "hynamic": Source("嗨动视觉", "https://www.hynamic.cn", "厂商官网", "zh",
                      "诺瓦星云全资子公司。公开新闻与灵石平台的带日期版本说明，包含坐席、拼接、会议与调度。",
                      (("hynamic", "/index.php/Index/index.html"), ("lingstone", "/index.php/Down/down/catid/23.html")),
                      "novastar"),
    "colorlight": Source("卡莱特国际站", "https://en.colorlightinside.com", "厂商官网", "en",
                         "处理器、光纤直连、接收卡及海外展会。", (
                             ("color", "/news/all/"), ("color", "/news/technology/"),
                             ("color", "/news/Exhibition/")), "colorlight"),
    "colorcn": Source("卡莱特中国站", "https://www.colorlightinside.com", "厂商官网", "zh",
                      "显控产品、案例和解决方案。", (("color", "/news/all/"),), "colorlight"),
    "digibird": Source("小鸟科技", "https://www.digibird.com.cn", "厂商官网", "zh",
                       "拼接处理器、LED 显控、分布式、坐席和行业方案。", (("bird", "/news"),)),
    "yukit": Source("羽控", "https://www.yukit.com.cn", "厂商官网", "zh",
                    "小鸟科技旗下品牌。接收卡、发送器、二合一控制器、播控、校正与分布式系统。",
                    (("yukit", "/news"), ("yukit", "/")), "digibird"),
    "kystar": Source("凯视达", "https://www.kystar.com.cn", "厂商官网", "zh",
                     "收发卡与控制系统、媒体服务器、演艺播控和软件版本。", (
                         ("kystar", "/Sketch/13.html"), ("kysoft", "/Down/82.html"))),
    "kommander": Source("Kommander 泊湾", "https://www.kommander.com.cn", "厂商官网", "zh",
                        "凯视达旗下播控品牌。记录 T 系列的版本分支与下载表日期，不连接安装包。",
                        (("kommander", "/news/downlist/pid/5/cid/15.html"),), "kystar"),
    "huidu": Source("灰度科技", "https://www.huidu.cn", "厂商官网", "zh",
                    "同异步控制、视频处理器、接收卡与云发布。", (("huidu", "/CnNews/"),)),
    "tricolor": Source("淳中科技", "https://www.chinargb.com.cn", "厂商官网", "zh",
                       "拼接、光纤坐席、分布式与专业芯片。详情有失效记录，指向发布列表。", (("tricolor", "/news/security.html"),)),
    "leyard": Source("利亚德欧洲站", "https://leyardeurope.eu", "厂商官网", "en",
                     "利亚德及 Planar 的屏体、租赁、广播和商业显示。", (("leyard", "/en/about/news"),)),
    "planar": Source("Planar", "https://www.planar.com", "厂商官网", "en",
                     "利亚德旗下显示产品与海外应用，和利亚德欧洲站合并计算出版方。", (("planar", "/news/"),), "leyard"),
    "macroblock": Source("聚积科技", "https://www.mblock.com.tw", "厂商官网", "zh",
                         "上游 LED 驱动芯片、验屏与相关技术方案。", (("macro", "/cn/news/"),)),
    "itav": Source("中国数字视听网", "https://www.itavcn.cn", "行业媒体", "zh",
                   "大屏拼接、发送控制与视听工程，可补充厂商新闻。", (("itav", "/bt/"),)),
    "inavate": Source("Inavate", "https://www.inavateonthenet.net", "行业媒体", "en",
                      "海外专业视听设备、AV over IP、媒体服务器及系统集成。", (("inavate", "/products"),)),
    "pma": Source("PMA Research", "https://pmaresearch.com", "行业媒体", "en",
                  "北美经销商与集成商的显示屏成交均价和销量。只收录 LED 屏的价格与销售数据，不转发原题。",
                  (("rss", "/feed/"),)),
    "fedreg": Source("美国联邦公报", "https://www.federalregister.gov", "公开披露", "en",
                     "美国贸易代表办公室涉及中国商品的 301 关税公告。税率以公告原文和商品税号为准。",
                     (("rss", "/api/v1/documents.rss?conditions%5Bagencies%5D%5B%5D="
                              "trade-representative-office-of-united-states&conditions%5Bterm%5D=%22Section+301%22+China"),)),
    "ofweek": Source("OFweek 显示网", "https://display.ofweek.com", "行业媒体", "zh",
                     "显示产业、芯片与屏厂动态，含转载和企业供稿。", (("ofweek", "/CAT-230001-LEDxianshi.html"),)),
    "neeq": Source("东方财富 · 新三板公告", "https://xinsanban.eastmoney.com", "公开披露", "zh",
                   "按证券代码 874660 核对小鸟科技的定期报告、经营公告与挂牌相关进展。以公告原文为准。",
                   tuple(("neeq", f"/api/gg/list?page_index={page}&type=&begin=&end=&securitycodes=874660&content=&sortRule=1")
                         for page in (1, 2)), "digibird"),
    "disclosures": Source("新浪财经 · 公司公告", "https://vip.stock.finance.sina.com.cn", "公开披露", "zh",
                          f"跟踪图谱中 {len(STOCKS)} 家 A 股公司的定期报告、调研、合同及投资项目。以发行人原文为准。",
                          tuple(("disclosures", f"/corp/go.php/vCB_AllBulletin/stockid/{code}.phtml") for code in STOCKS)),
}


def clean_text(raw: str) -> str:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", unescape(raw))
    return " ".join(text.split())


def source_url(source: str, href: str) -> str:
    """Keep HTTPS links on the publisher's host, plus strictly typed disclosure IDs."""
    if not isinstance(href, str) or re.search(r"[\s\\\x00-\x1f]", href):
        raise ValueError("unsafe URL")
    origin = SOURCES[source].origin
    parts = urlsplit(urljoin(origin + "/", href))
    if parts.scheme not in ("https", "http") or parts.netloc != urlsplit(origin).netloc:
        raise ValueError("unexpected site")
    if not parts.path.strip("/") or len(parts.path) > 450 or parts.path.startswith("//"):
        raise ValueError("invalid article")
    if source == "neeq":
        if parts.path != "/Article/NoticeContent" or not re.fullmatch(r"id=AN\d{18}&pageIndex=1", parts.query):
            raise ValueError("unrecognized NEEQ disclosure")
        return origin + parts.path + "?" + parts.query
    if source == "disclosures":
        match = re.fullmatch(r"stockid=(\d{6})&id=(\d{5,12})", parts.query)
        if parts.path != "/corp/view/vCB_AllBulletinDetail.php" or not match or match[1] not in STOCKS:
            raise ValueError("unrecognized disclosure")
        return origin + parts.path + "?" + parts.query
    if source in ("kystar", "tricolor", "kommander", "hynamic") and parts.fragment.startswith(":~:text="):
        if not re.fullmatch(r":~:text=[\w.%~-]{1,900}", parts.fragment, re.ASCII):
            raise ValueError("invalid text fragment")
        return origin + parts.path + "#" + parts.fragment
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
            # The Federal Register stamps every notice with midnight in Washington.
            clock = "" if key in ("nichia", "fedreg") or when.time().isoformat() == "00:00:00" else local.strftime("%H:%M")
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
                match = re.search(r"/(?:news|knowledge|products|research|qiye|showreport)/(\d{8})-\d+\.html$", href)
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
    if adapter == "rss":
        rows = read_rss(key, payload)
    elif adapter in ("inside", "hangjia", "ssl", "novastar", "unilumin"):
        rows = read_list(key, adapter, payload)
    else:
        from .pro_sources import parse_pro
        rows = parse_pro(key, adapter, payload)
    if not rows:
        raise ValueError("no dated entries")
    unique = {}
    for row in rows:
        if row.url not in unique or len(row.title) > len(unique[row.url].title):
            unique[row.url] = row
    return list(unique.values())
