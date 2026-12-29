"""Monitor vendor product menus and release lists without downloading software.

Only differences from a successful earlier snapshot are reportable changes.
A difference establishes when we noticed something, never its release date.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote_plus

from lxml import html

from .sources import SOURCES, clean_text
from .publication import ACTIVE


@dataclass(frozen=True)
class Channel:
    source: str
    name: str
    path: str
    selector: str
    kind: str = "产品目录"

    @property
    def url(self):
        return SOURCES[self.source].origin + self.path

    @property
    def company(self):
        return SOURCES[self.source].publisher or self.source


def nova(idx, section, name):
    return f"/index/downloadcenter/downloaddatacontent/cateID/{idx}/type/{section}/catename/{quote_plus(name)}.html"


# Each selector names an explicitly registered public index, never a file URL.
CHANNELS = {
    "color-setting": Channel("colorcn", "LEDSetting 配屏软件", "/service/download/", '//h5[starts-with(normalize-space(.),"LEDSetting V")]', "软件版本"),
    "nova-lct": Channel("novastar", "NovaLCT 调屏软件", nova(15,"software","显示屏调试软件 NovaLCT"), '//p[@class="name"]', "软件版本"),
    "nova-vmp": Channel("novastar", "COEX VMP 视觉管理", nova(58,"software","VMP视觉管理平台"), '//p[@class="name"]', "软件版本"),
    "kystar-soft": Channel("kystar", "控制系统与播控软件", "/Down/82.html", "//tr[td]/td[1]//a", "软件版本"),
    "kommander-t": Channel("kommander", "Kommander 播控、云控与 Kapollo", "/news/downlist/pid/5/cid/15.html", "//a[p]/h5", "软件版本"),
    "huidu-set": Channel("huidu", "HDSet 调屏软件", "/CnDownload/index_100000010716522.html", '//a[@download]/div[@class="name"]', "软件版本"),
    "huidu-pro": Channel("huidu", "HDSetPro 视频控制", "/CnDownload/index_100000011584344.html", '//a[@download]/div[@class="name"]', "软件版本"),
    "huidu-player": Channel("huidu", "HDPlayer 异步播放", "/CnDownload/index.html", '//a[@download]/div[@class="name"]', "软件版本"),
    "nova-firmware": Channel("novastar", "接收卡固件", nova(1,"softpackage","接收卡"), '//p[@class="name"]', "固件目录"),
    "nova-card": Channel("novastar", "接收卡规格书", nova(27,"specification","接收卡"), '//a[@class="a"][contains(.,"规格书")]'),
    "nova-model": Channel("novastar", "主控与视频处理", "/index/news/index.html", '//a[starts-with(@href,"/index/products/index/id/")]'),
    "color-model": Channel("colorcn", "显控、接收卡与校正", "/service/download/", '//a[starts-with(@href,"/product/special/")]'),
    "bird-model": Channel("digibird","拼接、坐席与分布式", "/news", '//a[starts-with(@href,"/products/")]'),
    "hynamic-model": Channel("hynamic", "嗨动视觉 · 坐席、拼接与平台", "/index.php/Index/index.html",
                              '//a[starts-with(@href,"/index.php/Product/detail/")]'),
    "hynamic-soft": Channel("hynamic", "嗨动视觉 · 灵石可视化控制平台", "/index.php/Down/down/catid/23.html",
                             '//p[@class="downloadTitle-l"]', "软件版本"),
    "yukit-model": Channel("yukit", "羽控 · 收发、二合一、播控与校正", "/products",
                            '//header//a[starts-with(@href,"/products/")]'),
    "kystar-card": Channel("kystar", "LED 接收卡系列", "/Products/98.html", '//a[contains(@href,"/Products_desc/")]/div/div[@class="desc"]'),
    "huidu-model": Channel("huidu", "收发卡、主控与播放盒", "/CnNews/", '//a[starts-with(@href,"/CnProduct/index") and contains(.,"HD-")]'),
    "tri-model": Channel("tricolor", "信号处理与分布式", "/news/security.html", '//a[starts-with(@href,"/signal/")]'),
    "leyard-model": Channel("planar", "Planar LED 显示系列", "/products/led-video-walls/", '//a[starts-with(@href,"/products/led-video-walls/planar-")]'),
    "brompton-soft": Channel("brompton", "Tessera 处理器软件", "/support/downloads/", '//a[contains(@href,"/release/") and contains(.,"Tessera Processor Software")]', "软件版本"),
    "mooncell-card": Channel("mooncell", "LED 接收卡", "/news/company/", '//a[contains(@href,"/product/kongzhi/jieshouka/")]'),
    "unilumin-model": Channel("unilumin","显示屏与一体机", "/news/", '//a[contains(@href,"/products/") and contains(@href,".html")]'),
}


def read_values(key: str, payload: bytes) -> list[str]:
    channel = CHANNELS[key]
    doc = html.fromstring(payload, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    result = []
    for el in doc.xpath(channel.selector):
        name = clean_text(el.text_content())
        if not 2 <= len(name) <= 140 or "\ufffd" in name or re.search(r"^[查看详情]+$",name):
            continue
        if channel.kind != "产品目录" and (not re.search(r"\d+\.\d+",name) or re.search(r"手册|说明书", name)):
            continue
        if key == "kystar-soft" and not re.search("控制系统|Kystar|Kommander|LED|配屏|播控", name, re.I):
            continue
        if key == "nova-card":
            name = name.removesuffix("规格书").strip()
        if name not in result:
            result.append(name)
    if not 1 <= len(result) <= 220:
        raise ValueError("unexpected catalogue size")
    return result


def key_of(text: str) -> str:
    return re.sub(r"\s+|（最新版）|\(最新版\)", "", unicodedata.normalize("NFKC", text)).casefold()


def evolve(samples: dict, previous: dict, today: date):
    history, public = {}, []
    day = today.isoformat()
    cutoff = (today - timedelta(days=44)).isoformat()
    for key, channel in CHANNELS.items():
        if channel.source not in ACTIVE:
            continue
        old = previous.get(key, {})
        values = samples.get(key, [])
        baseline = old.get("values", [])
        if baseline and len(values) < len(baseline)*.55:
            values = []  # A layout change is not a mass withdrawal.
        known = set(old.get("known", [])) | {key_of(v) for v in baseline}
        new = [v for v in values if key_of(v) not in known] if baseline else []
        changes = [change for change in old.get("changes", []) if change["day"] >= cutoff]
        if new:
            changes.insert(0, dict(day=day, names=new))
        if values or baseline:
            history[key] = dict(since=old.get("since") or day, values=values or baseline,
                                known=sorted(known | {key_of(v) for v in values}), changes=changes)
        public.append(dict(id=key, company=channel.company, name=channel.name, url=channel.url,
                           kind=channel.kind, ok=bool(values), since=history.get(key,{}).get("since"),
                           values=values or baseline, changes=changes))
    return public, history


def write_catalog(path: Path, history: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
