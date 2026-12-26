"""Adapters for controller vendors, AV trade media and public disclosures."""

from __future__ import annotations

import json
import re
from datetime import datetime
from urllib.parse import quote, urlsplit

from lxml import html

from .sources import Report, clean_text, report


def neeq_entries(payload: bytes) -> list[Report]:
    data = json.loads(payload)
    if not isinstance(data, dict) or data.get("re") is not True or not isinstance(data.get("result"), list):
        raise ValueError("no NEEQ index")
    rows = []
    for item in data["result"]:
        if not isinstance(item, dict) or not isinstance(item.get("codes"), list):
            continue
        # Reject a generic news index, or a code belonging to a different company.
        if not any(isinstance(c, dict) and c.get("stock_code") == "874660"
                   and c.get("short_name") == "小鸟科技" for c in item["codes"]):
            continue
        code = str(item.get("art_code", ""))
        title = str(item.get("title", ""))
        if not re.fullmatch(r"AN\d{18}", code) or "小鸟科技" not in title:
            continue
        try:
            rows.append(report("neeq", "/Article/NoticeContent?id=" + code + "&pageIndex=1",
                               title, str(item.get("notice_date", ""))[:10]))
        except ValueError:
            continue
    return rows


def parse_pro(key: str, adapter: str, payload: bytes) -> list[Report]:
    if adapter == "neeq":
        return neeq_entries(payload)
    encoding = "utf-8"
    if adapter in {"itav", "disclosures", "ofweek"} and re.search(rb"charset\s*=\s*['\"]?gb", payload[:4096], re.I):
        encoding = "gb18030"
    raw = payload.decode(encoding, "replace")
    doc = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    rows = []

    def add(href, text, day, clock=""):
        try:
            rows.append(report(key, href, text, day, clock))
        except (TypeError, ValueError):
            pass  # Missing fields must not turn a list or banner into today's news.

    if adapter == "color":
        for a in doc.xpath('//a[.//h5 and .//div[@class="data"]]'):
            if re.fullmatch(r"/news/[\w-]+/\d+\.html", a.get("href", "")):
                add(a.get("href"), a.xpath("string(.//h5)"), a.xpath('string(.//div[@class="data"])').strip().replace(".", "-"))
    elif adapter == "bird":
        # The server-rendered cards have titles but the dates are in the same
        # page's serialized list. Join on ID, never by order or image filename.
        fields = raw.replace('\\"', '"')
        dates = {number: (day, clock) for number, day, clock in re.findall(
            r'"id":(\d+),"title":"[^"]{1,240}","desc":[^{}]{0,1600}?"date":"(\d{4}-\d\d-\d\d) (\d\d:\d\d):\d\d"',
            fields)}
        for a in doc.xpath('//a[starts-with(@href, "/news/") and .//h3]'):
            number = a.get("href").rsplit("/", 1)[-1]
            if number in dates:
                add(a.get("href"), a.xpath("string(.//h3)"), *dates[number])
    elif adapter == "yukit":
        # Featured news and the full list have different card layouts. Both expose
        # complete news records with an ID and date in the initial page data.
        fields = raw.replace('\\"', '"')
        for number, title, day, clock in re.findall(
                r'"id":"?(\d{1,8})"?,"title":"([^"]{1,170})","desc":[^{}]{0,1600}?"date":"(\d{4}-\d\d-\d\d) (\d\d:\d\d):\d\d"',
                fields):
            add("/news/" + number,title,day,clock)
    elif adapter == "hynamic":
        # The separate activity list has undated cards. Only the homepage carries
        # labeled timestamps. Ignore dates embedded in image and upload paths.
        for a in doc.xpath('//a[contains(@href,"/content/detail/")]'):
            if not re.fullmatch(r"/index\.php/content/detail/catid/1/cid/26/id/\d+\.html", a.get("href","")):
                continue
            title = a.xpath('string(.//*[@class="index_news_text61" or @class="index_news_text65"])')
            stamp = a.xpath('string(.//*[@class="index_news_text63" or @class="index_news_text66"])')
            add(a.get("href"), title, stamp.strip())
    elif adapter == "lingstone":
        for block in doc.xpath('//div[@class="downloadTitle"][contains(./p,"灵石可视化控制平台")]'):
            text = block.xpath('string(.//div[@class="downloadContent"])')
            for stamp, version in re.findall(r"((?:20\d\d)\.\d{1,2}\.\d{1,2})\s+(V\d+\.\d+\.\d+)\b", text):
                try:
                    day = datetime.strptime(stamp,"%Y.%m.%d").date().isoformat()
                except ValueError:
                    continue
                add("/index.php/Down/down/catid/23.html#:~:text=" + quote(stamp+" "+version,safe=""),
                    "嗨动视觉 · 灵石可视化控制平台 " + version + " 更新说明",day)
    elif adapter == "kystar":
        for box in doc.xpath('//div[@class="con"][.//h4/a]'):
            a = box.xpath('.//h4/a')[0]
            y = box.xpath('string(./div[@class="date"]/span[@class="year"])').strip()
            md = box.xpath('string(./div[@class="date"]/span[@class="day"])').strip()
            add(a.get("href", ""), a.text_content(), y + "-" + md)
    elif adapter == "kysoft":
        for tr in doc.xpath("//tr[td]"):
            title = clean_text(tr.xpath("string(./td[1])"))
            day = tr.xpath("string(./td[2])").strip()
            if title and re.search(r"控制系统|Kommander|Kystar PE|播控|配屏|校正|接收卡|发送卡|视频处理", title, re.I):
                # Send people to the marked entry, never to an executable.
                add("/Down/82.html#:~:text=" + quote(title, safe=""), "凯视达下载中心 · " + title, day)
    elif adapter == "kommander":
        for a in doc.xpath("//a[h5 and p]"):
            title = clean_text(a.xpath("string(h5)"))
            stamp = re.search(r"(20\d\d)年(\d{1,2})月(\d{1,2})日", a.xpath("string(p)"))
            if stamp and re.match(r"^(?:Kommander|Kapollo)", title, re.I) and re.search(r"\d+\.\d+", title):
                day = "-".join(part.zfill(2) for part in stamp.groups())
                # The href is an installer. Never follow or publish it.
                add("/news/downlist/pid/5/cid/15.html#:~:text=" + quote(title, safe=""),
                    "凯视达 · " + title + " 下载条目", day)
    elif adapter == "huidu":
        for a in doc.xpath('//a[starts-with(@href,"/CnNews/") and ./div[@class="time"]]'):
            add(a.get("href"), a.xpath('string(./div[@class="name"])'),
                a.xpath('string(./div[@class="time"])').strip().replace(".", "-"))
    elif adapter == "tricolor":
        for box in doc.xpath('//div[@class="trow"][.//a[@class="t"]]'):
            title = clean_text(box.xpath('string(.//a[@class="t"])'))
            year = box.xpath('string(.//div[@class="year"])').strip()
            month = box.xpath('string(.//div[@class="day"]/strong)').strip()
            day = box.xpath('string(.//div[@class="day"]/span)').strip()
            # The public list works, whereas the site's original detail URLs
            # currently return "article does not exist". Link to the list item.
            add("/news/security.html#:~:text=" + quote(title, safe=""), title, f"{year}-{month}-{day}")
    elif adapter == "leyard":
        for box in doc.xpath('//div[./p/time and .//h2/a]'):
            a = box.xpath(".//h2/a")[0]
            add(a.get("href", ""), a.text_content(), box.xpath("string(./p/time/@datetime)")[:10])
    elif adapter == "kingcn":
        for a in doc.xpath('//a[h2 and p[contains(@class,"time")]]'):
            add(a.get("href", ""), a.xpath("string(./h2)"),
                a.xpath('string(./p[contains(@class,"time")])').strip())
    elif adapter == "mooncell":
        for a in doc.xpath('//a[starts-with(@href,"/news/company/")][.//div[@class="time"]]'):
            day = a.xpath('string(.//div[@class="time"]/span)').strip().replace("/", "-")
            add(a.get("href"), a.xpath('string(.//div[@class="title"])'), day)
    elif adapter == "unilumincn":
        for a in doc.xpath('//a[starts-with(@href,"/news/company_")][time and h3]'):
            add(a.get("href"), a.xpath('string(./h3)'), a.xpath('string(./time)').strip())
    elif adapter == "planar":
        for a in doc.xpath('//h3//a[starts-with(@href,"/news/")]'):
            box = a.xpath('ancestor::div[contains(@class,"PRD-tile")][1]')
            if not box:
                continue
            stamp = re.search(r"([A-Za-z]+ \d{1,2}, 20\d\d)", clean_text(box[0].text_content()))
            if stamp:
                try:
                    add(a.get("href"), a.text_content(), datetime.strptime(stamp[1], "%B %d, %Y").date().isoformat())
                except ValueError:
                    continue
    elif adapter == "macro":
        for section in doc.xpath('//*[contains(@class,"news_list newsrelease")]'):
            year = re.search(r"\b(20\d\d)-", section.get("class",""))
            if not year:
                continue
            for box in section.xpath('.//div[@class="news_box"]'):
                md = box.xpath('string(./div[@class="mmdd"]/h4)') + " " + box.xpath('string(./div[@class="mmdd"]/h5)')
                try:
                    day = datetime.strptime(md + " " + year[1], "%d %B %Y").date().isoformat()
                    add(box.xpath("string(.//a/@href)").replace(" ", "%20"),
                        box.xpath('string(./div[@class="txt"]/p)'), day)
                except ValueError:
                    continue
    elif adapter == "itav":
        for a in doc.xpath('//a[contains(@href,"/news/")]'):
            parts = urlsplit(a.get("href"))
            if parts.netloc not in ("www.itavcn.cn", "www.itavcn.com", ""):
                continue
            match = re.fullmatch(r"/news/(\d{6})/(\d{8})/\d+\.shtml", parts.path)
            if match and match[2].startswith(match[1]) and len(a.text_content().strip()) > 6:
                # The .cn edition's links also use the publisher's .com domain.
                # Its original .cn permalink is verified for this article format.
                add(parts.path, a.get("title") or a.text_content(), match[2])
    elif adapter == "inavate":
        for box in doc.xpath('//div[@class="article-body"][.//h4/a]'):
            a = box.xpath('.//h4/a')[0]
            stamp = box.xpath('string(.//li[i[contains(@class,"clock")]])').strip()
            try:
                add(a.get("href", ""), a.text_content(), datetime.strptime(stamp, "%d/%m/%Y").date().isoformat())
            except ValueError:
                continue
    elif adapter == "ofweek":
        for a in doc.xpath('//h3/a[contains(@href,"/ART-")]'):
            stamp = a.xpath('string(../../div[@class="tag"]/span[@class="date"])')
            m = re.search(r"(\d{4}-\d\d-\d\d)\s+(\d\d:\d\d)", stamp)
            if m:
                add(a.get("href"), a.text_content(), m[1], m[2])
    elif adapter == "disclosures":
        for a in doc.xpath('//a[contains(@href,"/vCB_AllBulletinDetail.php?")]'):
            stamp = a.xpath('string(preceding-sibling::text()[1])').strip()
            add(a.get("href"), a.text_content(), stamp)
    else:
        raise ValueError(f"unknown adapter {adapter}")
    return rows


def brompton_reports(payload, known, fetch_article):
    """These cards have no dates. Read only unseen same-site news permalinks."""
    doc = html.fromstring(payload, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    rows, budget = [], 4
    for block in doc.xpath('//div[@class="archive-item-content"][.//h2]'):
        title = block.xpath("string(.//h2)")
        url = block.xpath("string(.//a/@href)")
        if not re.fullmatch(r"https://www\.bromptontech\.com/news/[a-z0-9-]{3,180}/", url):
            continue
        if url in known:
            rows.append(report("brompton", url, title, known[url].day))
            continue
        if not budget:
            continue
        budget -= 1
        page = fetch_article(url)
        if not page:
            continue
        detail = html.fromstring(page, parser=html.HTMLParser(encoding="utf-8", no_network=True))
        text = detail.xpath('string(//*[contains(@class,"block-subtitle")])').strip()
        stamp = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", text)
        try:
            day = datetime.strptime(stamp, "%d %B, %Y").date().isoformat()
            rows.append(report("brompton", url, title, day))
        except ValueError:
            continue
    if not rows:
        raise ValueError("no dated news")
    return rows
