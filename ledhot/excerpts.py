"""Optional local inspection of a few public HTML sources. Never included in a site build."""

from __future__ import annotations

import hashlib
import re
import time
from urllib.parse import unquote, urlsplit
from urllib.robotparser import RobotFileParser

from lxml import etree, html
import requests

from .filings import AGENT, fetch, read_json, write_json
from .sources import SOURCES, clean_text
from .publication import ACTIVE

# The article ID selects the URL. No custom redirects, executables, social profiles or login pages.
READERS = {
    "novastar":(r"/index/news/newsdetail/id/\d+\.html",'//div[@class="news-content"]'),
    "hynamic":(r"/index\.php/(?:content/detail/catid/1/cid/26/id/\d+|Down/down/catid/23)\.html",
               '//div[@class="news_group1" or @class="downloadContent"]'),
    "digibird":(r"/news/\d+",'//article//*[contains(@class,"rich-text__body")]'),
    "yukit":(r"/news/\d+",'//article//*[contains(@class,"rich-text__body")]'),
    "huidu":(r"/CnNews/\d+\.html",'//div[@class="w1000"]//div[@class="content"]'),
    "colorcn":(r"/news/[\w-]+/\d+\.html",'//*[contains(@class,"newsXQ")]//div[starts-with(@class,"con ")]'),
    "colorlight":(r"/news/[\w-]+/\d+\.html",'//*[contains(@class,"newsXQ")]//div[starts-with(@class,"con ")]'),
    "kystar":(r"/Sketch_desc/13/\d+\.html",'//div[@class="detail-1"]//div[starts-with(@class,"con ")]'),
    "itav":(r"/news/\d{6}/\d{8}/\d+\.shtml",'//*[@id="artibody"]'),
}
DATE = re.compile(r"20\d\d\.\d\d?\.\d\d?\s+V\d+(?:\.\d+){2,}\b")
KEY = re.compile(r"接收卡|发送卡|云发布|信发|坐席|拼接|显示控制|控制器|处理器|超融合|校正|播放器|服务器|"
                 r"光纤|光口|主控|固件|分布式|调度|键鼠|接管|codec|LED|HDR|[A-Z]{1,6}\d{1,5}",re.I)
VERB = re.compile(r"新增|发布|修复|适配|交付|推出|引入|搭配|升级|扩展|上线|供货|安装|部署|上市|"
                  r"配置|接入|解决|应用于|implemented|released|introduced|installed|improved|supports?",re.I)


def reader(url):
    parsed = urlsplit(url)
    if parsed.scheme!="https" or parsed.query or parsed.username or parsed.password:
        return None
    for key,(pattern,_) in READERS.items():
        if key in ACTIVE and SOURCES[key].origin == "https://"+parsed.netloc and re.fullmatch(pattern,parsed.path):
            if key=="hynamic" and "/Down/" in parsed.path and not DATE.fullmatch(
                    unquote(parsed.fragment.removeprefix(":~:text="))):
                return None
            return key
    return None


def release_text(text, fragment):
    """Do not leak notes from one version into another one on the same page."""
    expected=unquote(fragment.removeprefix(":~:text="))
    matches=list(DATE.finditer(text))
    for i,match in enumerate(matches):
        if match[0]!=expected:
            continue
        stop=matches[i+1].start() if i+1<len(matches) else len(text)
        content=text[match.end():stop]
        sections=re.split(r"【([^】]+)】",content)
        items=[]
        for n in range(1,len(sections)-1,2):
            header,txt=sections[n:n+2]
            if header in ("新增内容","修复内容","变更内容","优化内容") and txt.strip():
                items.append((header,txt.strip()))
        # Keep a source fragment contiguous, rather than assembling a synthetic sentence.
        action=next((name for name,body in items if name=="修复内容" and "修复" in body),None)
        if not action:
            action=next((name for name,_ in items if name=="新增内容"),None)
        if not action and items:
            action=items[0][0]
        if not action:
            return ""
        return next(body[:420] for name,body in items if name==action)
    return ""


def body(raw, url):
    key=reader(url)
    if not key:
        return ""
    encoding="gb18030" if key=="itav" and re.search(rb"charset\s*=\s*['\"]?gb",raw[:4096],re.I) else "utf-8"
    tree=html.fromstring(raw.decode(encoding,"replace"),parser=html.HTMLParser(no_network=True))
    blocks=tree.xpath(READERS[key][1])
    if not blocks:
        return ""
    block=max(blocks,key=lambda n:len(n.text_content()))
    for el in block.xpath(".//script|.//style|.//form|.//noscript|.//iframe|.//nav|.//footer"):
        el.drop_tree()
    for el in block.xpath(".//br|.//p|.//h2|.//h3|.//li"):
        el.tail="\n"+(el.tail or "")
    text=clean_text(block.text_content())
    if "\ufffd" in text or len(text)<40:
        return ""
    if key=="hynamic" and "/Down/" in url:
        return release_text(text,urlsplit(url).fragment)
    sentences=[s.strip() for s in re.split(r"(?<=[。！？])|(?<=\.)\s+",text[:24000]) if len(s.strip())>=16]
    def score(s):
        return (min(3,len(KEY.findall(s))) + 4*bool(VERB.search(s)) +
                2*bool(re.search(r"\b[A-Z]+[\d.]{1,6}|[A-Z]{2,}\d+|V\d+\.\d+",s)) -
                3*bool(re.search("版权|收藏|原文链接|免责声明|投稿|热线|相关推荐|下一篇",s)))
    best=max(sentences,key=score,default="")
    return best[:420] if score(best)>=2 else ""


def inspect(url, cache, offline=False):
    key=reader(url)
    if not key:
        return "", "该来源不做正文摘取，保留题名。"
    dest=cache/(hashlib.sha256(url.encode()).hexdigest()+".json")
    old=read_json(dest,{})
    if old.get("url")==url and old.get("text"):
        return old["text"],"本机片段"
    if offline:
        return "","尚未缓存原文片段。"
    try:
        origin=SOURCES[key].origin
        rules=RobotFileParser()
        rules.parse(fetch(origin+"/robots.txt",200000,robots=True).decode("utf-8-sig","replace").splitlines())
        plain=url.split("#",1)[0]
        delay=rules.crawl_delay(AGENT) or 1
        if delay>30 or not rules.can_fetch(AGENT,plain):
            return "","未获准读取此入口。"
        time.sleep(delay)
        text=body(fetch(plain,2_000_000),url)
        if text:
            write_json(dest,dict(url=url,text=text))
            return text,"官网片段" if key!="itav" else "行业媒体片段"
        return "","没有可靠的文字片段，请打开原文。"
    except (etree.LxmlError,OSError,ValueError,requests.RequestException):
        return "","原文暂不可读，保留标题。"
