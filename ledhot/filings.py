"""Read public issuer indexes and verify report evidence locally. Never update the public map here."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
import os
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .atlas import compact, filing_period
from .sources import SOURCES
from .publication import allowed_link

AGENT = "LEDHOT/1.0 (+https://github.com/ledhot/ledhot.github.io; public company research)"
A_INDEX = "https://np-anotice-stock.eastmoney.com/api/security/ann"
TEXT_LIMIT = 12 * 1024**2
PDF_LIMIT = 64 * 1024**2
ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = ROOT / ".cache" / "filings"
DOC_ID = re.compile(r"AN\d{18}")
SECTIONS = re.compile(r"主要业务|核心竞争力|营业收入构成|主营业务分产品|按产品|分产品|营业收入[（(]元|"
                      r"营业收入和营业成本|收入构成|产品分类|业务概要|分部信息|主要会计数据")
TECH = re.compile(r"接收卡|发送卡|发送器|控制系统|显示控制|影像处理|拼接|播控|配屏|校正|控制器|"
                  r"分布式|投影|光纤|视频处理|云联网|显控|[A-Z]{1,6}\d{2,5}\b|算力|核心装备|MLED|显示方案|IPMX|GPMI|云发布|专业芯片|综合管控")
ACTION = re.compile(r"推出|发布|新增|量产|升级|迭代|扩展|开始|认证|研发|批量|交付|落地|开发|布局|投产|探索|集成")
REVISION = re.compile(r"[（(]?(?:更新后|更新版|修订后|修订稿|修正版|更正后|修订版|更正版)[）)]?$")


def atomic(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + str(os.getpid()) + ".tmp")
    try:
        tmp.write_bytes(content)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, obj):
    atomic(path, (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode())


def read_json(path: Path, default):
    return json.loads(path.read_bytes()) if path.exists() else default


def fetch(url, limit=TEXT_LIMIT, robots=False):
    """Bounded public GET. Never use local account credentials, cookies or arbitrary redirects."""
    with requests.Session() as client:
        client.trust_env = False
        client.proxies.update(requests.utils.get_environ_proxies(url))
        client.headers["User-Agent"] = AGENT
        client.mount("https://", HTTPAdapter(max_retries=Retry(total=2, backoff_factor=1,
                                                              status_forcelist=[502, 503, 504])))
        with client.get(url, timeout=(9, 45), allow_redirects=False, stream=True) as r:
            if robots and r.status_code in (404, 410):
                return b""
            if r.status_code != 200:
                raise ValueError(f"HTTP {r.status_code}")
            buf = bytearray()
            for block in r.iter_content(128 * 1024):
                if len(buf) + len(block) > limit:
                    raise ValueError("response too large")
                buf.extend(block)
            return bytes(buf)


def issuer_indexes(atlas):
    """Use the NEEQ list separately. A-share providers silently omit NEEQ issuers."""
    stocks = [c["code"] for c in atlas["companies"].values() if c["code"] and
              (c.get("market") or "").startswith(("上交所", "深交所"))]
    if not all(re.fullmatch("[0-9]{6}", code) for code in stocks):
        raise ValueError("invalid issuer code")
    if stocks:
        yield "A", A_INDEX + "?sr=-1&page_size=100&page_index=1&ann_type=A&stock_list=" + ",".join(stocks)
    source = SOURCES["neeq"]
    for page, (_, path) in enumerate(source.pages, 1):
        yield "SB" + str(page), source.origin + path


def index_rows(raw, feed, atlas):
    """Return only exact issuer/type matches. Ignore unrelated hits, summaries and forecasts."""
    d = json.loads(raw)
    if not isinstance(d, dict):
        raise ValueError("unexpected index")
    if feed == "A":
        if d.get("success") != 1 or not isinstance(d.get("data"), dict):
            raise ValueError("unexpected A-share index")
        items = d["data"].get("list")
    else:
        if d.get("re") is not True:
            raise ValueError("unexpected NEEQ index")
        items = d.get("result")
    if not isinstance(items, list) or not items:
        raise ValueError("no announcement data")
    issuers = {v["code"]: k for k, v in atlas["companies"].items() if v["code"] and
               (feed == "A") == (not v["market"].startswith("全国股转"))}
    names = {firm["code"]: compact(firm.get("stockName", firm["name"]))
             for firm in atlas["companies"].values() if firm["code"] in issuers}
    matching, out = set(), []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("codes"), list):
            continue
        ids = {issuers[c["stock_code"]] for c in item["codes"] if isinstance(c, dict)
               and c.get("stock_code") in issuers and isinstance(c.get("short_name"), str)
               and compact(c["short_name"]) == names[c["stock_code"]]}
        if len(ids) != 1:
            continue
        co = ids.pop()
        matching.add(co)
        title, code = str(item.get("title", "")), str(item.get("art_code", ""))
        period = filing_period(REVISION.sub("", title))
        company = atlas["companies"][co]
        if not period or not DOC_ID.fullmatch(code) or names[company["code"]] not in compact(title):
            continue
        try:
            published = date.fromisoformat(item["notice_date"][:10]).isoformat()
        except (ValueError, KeyError, TypeError):
            continue
        if published < period:
            continue
        out.append(dict(code=code, company=co, title=title, periodEnd=period,
                        published=published, revision=bool(REVISION.search(title)),
                        url=f"https://pdf.dfcfw.com/pdf/H2_{code}_1.pdf"))
    if not matching:
        raise ValueError("no verified issuer matches")
    return out, sorted(matching)


def latest_filings(atlas, today, offline=False, cache=DOCUMENTS):
    """A short index is a lead source, not a guarantee of exhaustive historical coverage."""
    docs, status, rules = {}, [], {}
    for key, url in issuer_indexes(atlas):
        dest = cache / ("index-" + key + ".json")
        partial = ""
        try:
            if not allowed_link(url):
                raise OSError("local cache only")
            if offline:
                raise OSError("offline")
            host = urlsplit(url).netloc
            if host not in rules:
                raw = fetch(f"https://{host}/robots.txt", 200000, robots=True)
                rules[host] = RobotFileParser()
                rules[host].parse(raw.decode("utf-8", "replace").splitlines())
            if not rules[host].can_fetch(AGENT, url):
                raise ValueError("robots disallow")
            rows, matching = index_rows(fetch(url), key, atlas)
            write_json(dest, dict(checked=today, rows=rows, matching=matching))
        except (OSError, ValueError, requests.RequestException) as exc:
            partial = ("离线" if offline else "仅读本机公告缓存" if not allowed_link(url) else
                       "本次未取到公告索引（" + type(exc).__name__ + "）")
        data = read_json(dest, {})
        status.append(dict(feed=key, note=partial, checked=data.get("checked", ""),
                           companies=data.get("matching", []), count=len(data.get("rows", []))))
        for row in data.get("rows", []):
            if row["published"] <= today:
                docs[row["code"]] = row
    verified = {(r["company"], r["periodEnd"]): r for r in atlas["reports"]}
    # The opening baseline intentionally starts with the 2025 annual reporting period.
    first = min((r["periodEnd"] for r in atlas["reports"]), default="0001-01-01")
    pending = []
    for c in docs.values():
        known = verified.get((c["company"], c["periodEnd"]))
        if c["periodEnd"] < first or (known and c["published"] <= known["published"] and not c["revision"]):
            continue
        pending.append(c)
    return pending, status


def valid_pdf(url):
    return bool(re.fullmatch(r"https://(?:static\.cninfo\.com\.cn/finalpage/\d{4}-\d\d-\d\d/\d+\.pdf"
                             r"|pdf\.dfcfw\.com/pdf/H2_AN\d{18}_1\.pdf)", url, re.I))


def document(record, allow_fetch=False, cache=DOCUMENTS):
    """Pin reviewed PDF bytes. A replacement PDF is never silently adopted."""
    pinned = record.get("sha256")
    if pinned:
        if not re.fullmatch("[a-f0-9]{64}", pinned):
            raise ValueError("invalid report digest")
        key = pinned
    else:
        key = record["code"]
        if not DOC_ID.fullmatch(key):
            raise ValueError("invalid announcement")
    if not valid_pdf(record["url"]):
        raise ValueError("unrecognized PDF location")
    pdf = cache / (key + ".pdf")
    if not pdf.exists() and (not allow_fetch or not allowed_link(record["url"])):
        return None
    raw = pdf.read_bytes() if pdf.exists() else fetch(record["url"], PDF_LIMIT)
    if len(raw) > PDF_LIMIT or not raw.startswith(b"%PDF-"):
        raise ValueError("not a PDF or oversized")
    digest = hashlib.sha256(raw).hexdigest()
    if pinned and digest != pinned:
        raise ValueError("document checksum has changed")
    if not pdf.exists():
        atomic(pdf, raw)
    return pdf


@lru_cache(maxsize=1)
def text_mode():
    tool = shutil.which("pdftotext")
    if not tool:
        raise FileNotFoundError("pdftotext")
    out = subprocess.run([tool, "-h"], capture_output=True, timeout=10)
    return tool, "-table" if b"-table " in out.stdout + out.stderr else "-layout"


def pages(pdf, cache=DOCUMENTS):
    """Use the physical PDF sequence, including the cover. Never invoke a shell."""
    pdf = pdf.resolve()
    if not pdf.is_file() or pdf.stat().st_size > PDF_LIMIT:
        raise ValueError("missing PDF or oversized")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-"):
        raise ValueError("not a PDF")
    digest = hashlib.sha256(raw).hexdigest()
    tool, mode = text_mode()
    txt = cache / (digest + (".table.txt" if mode == "-table" else ".txt"))
    if not txt.exists():
        sub = subprocess.run([tool, mode, "-enc", "UTF-8", str(pdf), "-"],
                             capture_output=True, timeout=120, check=True)
        if len(sub.stdout) > 40 * 1024 ** 2:
            raise ValueError("text too large")
        atomic(txt, sub.stdout)
    content = txt.read_text(encoding="utf-8-sig").rstrip("\r\n")
    sheets = content.removesuffix("\f").split("\f")
    if not content.strip():
        raise ValueError("no searchable text")
    return digest, sheets


def matches_issuer(texts, company):
    # A product brand or a translated name is not evidence of an issuer.
    if not company.get("legal"):
        return False
    preface = compact("".join(texts[:8]))
    return compact(company["legal"]) in preface or (
        company["code"] and company["code"] in preface and compact(company["name"]) in preface)


def audit(r, digest, sheets, company):
    if digest != r["sha256"] or len(sheets) != r["pages"] or not matches_issuer(sheets, company):
        raise ValueError("PDF identity or pagination mismatch")
    checks = []

    def lookup(name, amount, candidates):
        target = f"{amount:.2f}"
        pattern = re.compile(r"(?<![0-9])" + re.escape(target) + r"(?![0-9])")
        # Space inside a numeric cell can be harmless. Joining digits from the following
        # row, or from a neighbouring column, is not. Never manufacture missing decimals.
        exact = [p for p in candidates if pattern.search(re.sub(r"[,，]", "", sheets[p-1]))]
        checks.append(dict(name=name, amount=target, pages=candidates, exact=exact))

    lookup("营业收入", r["total"], [r["totalPage"]])
    if r.get("quarter"):
        lookup("第三季度单季", r["quarter"]["total"], [r["totalPage"]])
    for s in r["segments"]:
        lookup(s["name"], s["amount"], [s["page"]] if "page" in s else r["segmentPages"])
    return checks


def looks_tabular(line):
    return bool(re.search(r"\S\s{3,}\S|\S\s{2,}\S+\s{2,}\S",line.strip()) or
                len(re.findall(r"(?:\d{1,3}(?:,\d{3})+|\d+\.\d+%?)",line)) >= 2)


def passages(sheets, limit=12):
    """Rank paragraphs independently of table cells. Never infer launch dates from filenames."""
    candidates = []
    for number, page in enumerate(sheets, 1):
        lines = [line.strip() for line in page.splitlines() if len(line.strip()) >= 3]
        best = {}
        for i, raw in enumerate(lines):
            line = " ".join(raw.split())
            if re.search(r"\.{4}|…{3}|在本报告|未来可能|通讯地址|注册地址|不能披露|不能及时",line):
                continue
            role = bool(TECH.search(line))
            section = bool(SECTIONS.search(line))
            action = bool(ACTION.search(line))
            if not (role or section):
                continue
            score = 4*section + min(len(TECH.findall(line)),3)*2 + 3*action
            if re.search(r"推出|首发|上市|认证|量产|交付|发布.{0,18}(?:产品|型号)|探索", line):
                score += 4
            if re.search(r"COEX|GPMI|IPMX|络书|发送卡|接收卡|分产品|主营业务分产品|收入构成|主要产品", line):
                score += 3
            # Specific product introductions outrank background language about sector growth.
            if re.search(r"(?:推出|发布|量产|新增|迭代).{0,36}(?:系列|接收卡|发送卡|一体机|拼接|坐席|控制器|主控|新品|播放|[A-Z][A-Za-z]+\d)",line):
                score += 6
            if re.search("集成|融合|一体",line) and re.search(r"坐席|LED\s*发送|接收卡|拼接|HUB|光纤接口",line):
                score += 3
            if re.search(r"公司类型|偿债能力|主要风险|可能面临|募集资金|风险因素|证券代码|本报告期|办公地址",line):
                score -= 3
            if score < 2:
                continue
            finance = section or looks_tabular(raw)
            label = "财务与口径" if section else "产品与业务"
            # Keep the visual layout for review but never send merged table rows as model claims.
            start, stop = max(0, i-1), min(i+4, len(lines))
            if not finance:
                if i and looks_tabular(lines[i-1]):
                    start = i
                stop = next((j for j in range(i+1,stop) if looks_tabular(lines[j])),stop)
            snippet = "\n".join(lines[start:stop])[:650]
            if not best or score>best["score"]:
                best=dict(page=number,score=score,label=label,text=snippet,manual=finance)
        if best:
            candidates.append(best)
    return sorted(candidates, key=lambda p: (-p["score"],p["page"]))[:limit]


def signal(text: str) -> str:
    """Conservative search buckets, not claims about launch dates, sales or compatibility."""
    t = re.sub(r"\s+", " ", text)
    if re.search(r"投资者关系|年度报告|年报|半年度报告|季度报告|季报|营业收入|上市辅导|进展公告|股权|投资建设", t):
        return "经营披露"
    if re.search(r"(?:修复|修正|已解决).{0,40}(?:失败|异常|失效|无法|黑屏|崩溃|卡死|错误|无窗口|不展示|无信号|不生效)|\bfixed .{0,36}issue", t, re.I):
        if not re.search("计划|拟修复|尚未|是否|仍未|预计",t):
            return "明确修复"
    if re.search(r"新增.{0,25}(?:支持|适配|功能)|增加.{0,24}(?:输入|输出|接口)|通过.{0,20}认证|added support", t, re.I):
        return "能力扩展"
    if re.search(r"(?:版本|下载|升级|软件|固件|[vV])[^。]{0,55}\d+\.\d+|版本更新", t):
        return "版本待核"
    if re.search("展出|(?<![不未])展示|亮相|展览|展会|exhibition|showcase", t, re.I):
        return "公开展示"
    if re.search(r"已(?:向.{0,20})?交付|完成.{0,16}(?:交付|部署|验收)|交付.{0,32}项目|顺利落地", t):
        return "项目交付"
    if re.search(r"探索|进军|布局|成立子公司|战略合作", t):
        return "业务探索"
    if re.search(r"(?:推出|发布).{0,36}(?:新品|新型号|新款)|推出.{0,22}系列|发布(?:了)?[ ]*[A-Za-z][\w-]*\d", t):
        return "型号发布"
    return "无法判断"
