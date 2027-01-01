"""Deterministic editorial rules. No calls to a paid translation or ranking service."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path

from .control import PRIMARY, company_ids, control_data, describe, named_companies, related
from .sources import CONTROL_DAYS, MAX_REPORTS, RETENTION, SOURCES, Report, report

NOTES_PATH = Path(__file__).resolve().parent.parent / "data" / "notes.json"
EXCLUDED = frozenset(json.loads(NOTES_PATH.with_name("exclusions.json").read_text(encoding="utf-8")))
HAN = re.compile(r"[\u3400-\u9fff]")
CATEGORIES = ("新品发布", "技术进展", "应用案例", "产业动态", "市场研究")
# Recognize actual LED families while avoiding false positives such as OLED,
# QLED, "unveiled", "led by" and English words containing "cob" or "mip".
LED = re.compile(
    r"(?<![a-z])(?:(?:micro|mini|smd|m|v|uv|ir|µ|μ|rgb|u)[\s\-–/]*)?leds?(?![a-z])"
    r"|(?<![a-z])(?:mip|cob|ledos|le[d]il|xlamp|µpls|μpls)(?![a-z])"
    r"|micro[\s-]*rgb|rgb[ac]?[\s-]*(?:背光|backlight)|(?<![a-z])led屏"
    r"|电影屏|透明屏|小间距|直显|显控卡|显示控制系统|接收卡|发送卡|灯珠|全彩光引擎"
    r"|照明|吸顶灯|投射灯|灯具|路灯|车灯|前照灯|大灯|警示灯|远光灯|发光二极管"
    r"|\blighting\b|\bheadlamps?\b|\bheadlights?\b|phosphor|光显|虚拟拍摄|裸眼3D", re.I,
)
NOISE = re.compile(
    r"邀请函|欢迎参加|报名|日程公布|嘉宾揭晓|大会邀|招聘|荣获|喜报|获评|荣膺|荣誉|奖项|中奖|抽奖|揽获.*奖|备受.*好评|"
    r"顺利召开|闭幕|胜利召开|盛大开幕|盛大启幕|成功举办|会务通知|早鸟|会员招募|论坛预告|"
    r"early bird|register now|audio brief|latest members|awards?\b|showroom opening|"
    r"led by |at the helm|– ES$|where to meet|are available$|seeks .*engineers|^new on microled-info", re.I,
)
TARIFF = re.compile(r"\bSection 301\b|\btariffs?\b|\bduties\b", re.I)
TOPICS = {
    "Micro LED": r"(?:micro|µ|μ)[\s\-‐–]*led|ledos|[μµ]pls|微型发光二极管",
    "Mini LED": r"mini[\s\-‐–]*(?:led|/micro)|micro[\s-]*rgb|四色背光",
    "大屏显示": r"直显|大屏|显示屏|影厅|影院|电影屏|影城|小间距|裸眼3D|超大屏|透明屏|户外|球幕|巨幕|显控|全景屏|COBALED|租赁屏|利亚德|洲明|艾比森|led displays?|LED dome|unilumin|absen|dooh|LED显示|虚拟拍摄|led video wall",
    "芯片封装": r"芯片|封装|晶圆|外延|巨量转移|倒装|晶粒|芯粒|光效|量子效率|良率|晶台|\bcob\b|COBALED|\bmip\b|氮化镓|InGaN|GaN\b|EQE|chip|packag|wafer|bonding|mass transfer|self-assembly|xlamp|phosphor",
    "照明": r"照明|光源|灯具|吸顶灯|投射灯|路灯|紫外|白光|红外|照度|lighting|spotlights?|bulbs?|LEDiL|Optisolis|xlamp|white led|uv[\s-]*led|illuminat",
    "车载": r"车载|车用|汽车|智能座舱|车规|车灯|大灯|远光灯|前照灯|辅助驾驶|像素光源|\badb\b|headlamp|headlight|automotive|vehicle|µpls|μpls|instrument cluster",
    "近眼显示": r"眼镜|近眼|微显示|光引擎|望远镜|光波导|穿戴|手表|microdisplay|smartwatch|glasses|binocular|\bar\b|light engine",
    "背光电视": r"背光|电视|电竞显示器|backlit|backlight|\btvs?\b|显示器面板",
    "显示控制": r"控制系统|接收卡|发送卡|视频处理|驱动芯片|显控|拼接|拼控|播控|灰度精修|全灰阶|供电|电源|逐点校正|校准|处理器|诺瓦星云|卡莱特|driver ic|video processor|controller|novastar|kystar|KVM|坐席|光纤直连|AV[- ]over[- ]IP|COEX|LEDSetting|NovaLCT|HCF10",
    "光通信": r"光通信|光互连|光互联|光连接|光链路|optical (?:link|wireless|interconnect)|Gbps|通信链路",
}
TOPIC_PATTERNS = {k: re.compile(v, re.I) for k, v in TOPICS.items()}


def relevant(row: Report) -> bool:
    t = row.title
    if t.startswith("资料索引 · "):
        return True
    # Two sources that can change an open quote. Their other notices and
    # projector news say nothing about the price of an LED wall.
    if row.source == "fedreg":
        return bool(TARIFF.search(t) and re.search(r"\bChin(?:a|ese)\b|\b(?:60|Various) Economies\b", t, re.I)
                    and not re.search(r"maritime|shipbuilding", t, re.I))
    if row.source == "pma":
        return bool(re.search(r"\b(?:DV)?LED\b", t, re.I) and re.search(r"\b(?:pric(?:e|es|ing)|sales|sell-through|revenue)\b", t, re.I))
    if NOISE.search(t):
        return False
    if row.source in ("itav", "inavate"):
        return related(row) or bool(LED.search(t))
    if row.source in {"colorcn","colorlight","digibird","tricolor","huidu",
                      "kystar","kommander","hynamic","yukit","neeq","disclosures","novastar","leyard","brompton","mooncell","unilumincn","planar",
                      "aoto","ledman","dicolor","dicolorcn"}:
        return related(row)
    if row.source == "nichia" and t.startswith("Newly Listed Products"):
        return True
    if row.source == "hangjia" and any(k in PRIMARY for k in company_ids(row)) and related(row):
        return True
    if row.source == "global" and re.search(r"absen.*display", t, re.I):
        return True
    if row.source == "unilumin" and re.search(r"APEC|visual experience|screen|[Ff]açade|[Dd]isplay", t):
        return True
    if row.source == "micro" and re.search(r"quantum dot color conversion|transfer speed", t, re.I):
        return True
    return bool(LED.search(re.sub(r"\bled (?:to|by|the)\b", "", t)))


def classify(text: str, link: str) -> str:
    # "发布三季报" and "亮相世界杯" have the same verbs as hardware launches.
    # Resolve the object of the verb first.
    if re.search(r"季报|年报|中报|年度报告|季度报告|业绩预告|投资者关系活动|上市辅导",text):
        return "产业动态"
    if re.search(r"世界杯|亚运会|奥运会|开幕式|护航|音乐节|\bcase stud(?:y|ies)\b",text,re.I):
        if not re.search(r"新品|发布.{0,10}(?:型号|控制器|接收卡|产品)",text):
            return "应用案例"
    if re.search(r"研讨会|论坛|交流会|产业峰会|全参数后训练",text) and not re.search(r"发布新品|新品发布|发布.{0,8}产品",text):
        return "技术进展"
    if "/research/" in link or re.search(
            r"采购指南|白皮书|市场|分析|出货|复盘|一周热点|展望|前瞻|观察|部署量|出口|访谈|对话|渗透率|回顾|趋势|market|forecast|ROI\b", text, re.I):
        return "市场研究"
    if re.search(r"融资|挂牌|产能|投产|产线|投建|募资|补流|动工|收购|上市公司|开工|合作|定增|合资|拟借款|涨价|投资|财报|专利|签约|标准发布|协议|IPO|扩产|上市申请|上市辅导|招股|"
                 r"partne[r]|license|lawsuit|patent|joint venture|acquir|invest|revenue|ramp|manufactur|production line|tender", text, re.I):
        return "产业动态"
    if re.search(r"开发套件|新品|产品发布|首发|发售|上市|揭幕|预售|推出|全新|导入新|亮相|introduces?|unveils?|debuts?|launch|newly listed|development kit", text, re.I):
        return "新品发布"
    if re.search(r"样品|样机|原型|研究|突破|测试|实测|论文|研发|首次点亮|验证|效率|良率|外延|标定|算法|原理|进展|解读|技术|工程账|"
                 r"efficien|technology|research|EQE|testing|demonstrat|specification|prototype|study|design|process|technical|achieve|how to|guide", text, re.I):
        return "技术进展"
    if re.search(r"落地|搭载|启幕|交付|应用|案例|采用|点亮|配备|进驻|安装|导入|建成|启用|进入|配Mini|支持|启航|"
                 r"installed|project|adopted|is used|uses? |deployed|lights up|powered|venue|in [A-Z][a-z]+$|completes", text, re.I):
        return "应用案例"
    if "/products/" in link or re.search(r"发布|新款| adds |announc|new | series|XLamp", text, re.I):
        return "新品发布"
    return "产业动态"


def load_notes(path: Path = NOTES_PATH) -> dict[str, dict]:
    notes, seen = {}, set()
    entries = json.loads(path.read_text(encoding="utf-8"))
    if path == NOTES_PATH:
        entries += json.loads(path.with_name("control.json").read_text(encoding="utf-8"))
    for note in entries:
        if note.get("category") and note["category"] not in CATEGORIES:
            raise ValueError("unknown category")
        if not note["links"] or not re.fullmatch(r"[a-z0-9-]+", note["id"]) or note["id"] in seen:
            raise ValueError("missing links or duplicate editorial id")
        seen.add(note["id"])
        for url in note["links"]:
            if url in notes or not any(url.startswith(s.origin + "/") for s in SOURCES.values()):
                raise ValueError(f"invalid or duplicate source in {note['id']}")
            notes[url] = note
        if "shift" in note and not 0 < len(note["shift"]) <= 80:
            raise ValueError(f"shift must be one short line: {note['id']}")
        if "en" in note:
            english = note["en"]
            if (set(english) != {"title", "shift"} or not note.get("shift") or
                    not 0 < len(english["title"]) <= 90 or not 0 < len(english["shift"]) <= 190 or
                    HAN.search(english["title"] + english["shift"])):
                raise ValueError(f"English line needs a short title and shift, in English: {note['id']}")
        for label, link in note.get("references", []):
            if not label or not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\s]+", link):
                raise ValueError("invalid reference")
    return notes


def read_history(path: Path) -> list[Report]:
    """Re-validate the previous snapshot as input, never as markup or code."""
    items = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for item in items:
        if item["source"] not in SOURCES:
            continue
        rows.append(report(item["source"], item["url"], item["title"], item["day"], item.get("time", "")))
    return rows


def select(history: list[Report], fetched: list[Report], now: datetime, notes: dict) -> list[Report]:
    start = (now.date() - timedelta(days=RETENTION - 1)).isoformat()
    pro_start = (now.date() - timedelta(days=CONTROL_DAYS - 1)).isoformat()
    end, clock = now.date().isoformat(), now.strftime("%H:%M")
    result = {}
    for row in history + fetched:
        if row.url in EXCLUDED:
            continue
        if not pro_start <= row.day <= end or (row.day == end and row.time > clock):
            continue
        if row.day < start and not (related(row) or notes.get(row.url, {}).get("control")):
            continue
        if not relevant(row) and row.url not in notes:
            continue
        old = result.get(row.url)
        # A dated list must not erase a more precise RSS time, nor turn a
        # changed headline into a freshly published article.
        if old and (old.day < row.day or (old.day == row.day and old.time and not row.time)):
            continue
        result[row.url] = row
    return sorted(result.values(), key=lambda r: (r.day, r.time, r.url), reverse=True)[:MAX_REPORTS]


def normalize(title: str) -> str:
    text = unicodedata.normalize("NFKC", title).casefold()
    text = re.sub(r"^【[^】]{1,10}】|^(\[news\]|新品发布|快讯|量产交付|最新消息)[ |丨｜:：]*", "", text)
    return re.sub(r"[^a-z0-9\u3400-\u9fff]+", "", text)


@dataclass(frozen=True)
class Fingerprint:
    title: str
    numbers: tuple[str, ...]
    grams: frozenset[str]

    @classmethod
    def of(cls, text: str) -> Fingerprint:
        title = normalize(text)
        nums = tuple(re.findall(r"\d+(?:\.\d+)?", unicodedata.normalize("NFKC", text)))
        return cls(title, nums, frozenset(title[i:i+2] for i in range(len(title)-1)))

    def matches(self, other: Fingerprint) -> bool:
        if self.numbers != other.numbers:
            return False
        a, b = self.title, other.title
        if a == b:
            return True
        small, big = sorted((a, b), key=len)
        if len(small) < 12 or len(small) < .72 * len(big):
            return False
        # A one-character change may be a different chip, colour or negation.
        for part in (r"[a-z]+\d+[a-z]*", r"红光|绿光|蓝光|紫外|红外|未|不再|取消|暂停|否认|否决|否定|终止|延期|拟|计划|预计|尚未|可能|传闻|辟谣"):
            if re.findall(part, a) != re.findall(part, b):
                return False
        overlap = len(self.grams & other.grams)
        if overlap < .76 * max(len(self.grams), len(other.grams)):
            return False
        return SequenceMatcher(None, a, b, autojunk=False).ratio() >= .91


def clusters(rows: list[Report], notes: dict) -> list[tuple[dict, list[Report]]]:
    # Compare only to the oldest anchor. A chain of pairwise matches should not
    # pull unrelated follow-ups into a single event. Explicit groups win.
    groups = []
    recent, overrides = [], {}
    for row in reversed(rows):
        note = notes.get(row.url)
        if note:
            if note["id"] not in overrides:
                overrides[note["id"]] = []
                groups.append((note, overrides[note["id"]]))
            overrides[note["id"]].append(row)
            continue
        day = date.fromisoformat(row.day).toordinal()
        if row.title.startswith("资料索引 · "):
            # A topic label can apply to multiple independent stories.
            groups.append(({}, [row]))
            continue
        fp = Fingerprint.of(row.title)
        recent = [g for g in recent if day - g[0] <= 7]
        match = next((g for _, anchor, g in reversed(recent) if anchor.matches(fp)), None)
        if match is not None:
            match.append(row)
        else:
            group = [row]
            groups.append(({}, group))
            recent.append((day, fp, group))
    return groups


def event(note: dict, reports: list[Report]) -> dict:
    first, latest = reports[0], reports[-1]
    # A manufacturer posting an industry story is a company source; this
    # alone does not establish it to be the originator of a claim.
    def order(r):
        src = SOURCES[r.source]
        return (src.language == "zh", src.kind == "厂商官网", r.day, r.time)

    ordered = sorted(reports, key=order, reverse=True)
    main = ordered[0]
    title = note.get("title") or main.title
    text = " ".join([title, *(row.title for row in ordered)])
    tags = [tag for tag, pattern in TOPIC_PATTERNS.items() if pattern.search(text)]
    category = note.get("category") or classify(main.title, main.url)
    publishers = {SOURCES[r.source].publisher or r.source for r in ordered}
    weight = (min(len(publishers) - 1, 3) * 3 + int(any(SOURCES[r.source].kind == "厂商官网" for r in ordered)) * 2
              + int(bool(re.search(r"\d+(?:\.\d+)?\s*(?:英寸|米|%|μm|µm|万|亿|K\b|nit|尼特|inch|Gbps|Hz)", text, re.I)))
              + int(category in ("新品发布", "技术进展")) * 2 + int(bool(note.get("summary"))))
    control = describe(ordered, note, category)
    tags_by_firm = control["companies"] if control else dict.fromkeys(
        [k for r in ordered for k in company_ids(r)] + (named_companies(title) if note.get("title") else []))
    return dict(id=note.get("id") or hashlib.sha256(first.url.encode()).hexdigest()[:16],
                control=control, companies=[k for k in tags_by_firm if k in PRIMARY],
                title=title, category=category, tags=tags, day=latest.day, time=latest.time,
                firstDay=first.day, summary=note.get("summary", ""),
                shift=note.get("shift", ""), en=note.get("en", {}), reports=[r.export() for r in ordered],
                references=note.get("references", []), publishers=len(publishers),
                weight=weight, feature=note.get("feature", 0))


# Paperwork around a fundraising is filed in batches. It is worth indexing, but
# several copies of it should not crowd products and technology out of the lead.
ROUTINE = re.compile(r"^资料索引 · |募集资金|募投项目|核查意见|保荐|闲置.{0,4}资金|补流")


def ranked(events: list[dict], today: date) -> list[dict]:
    def rank(item):
        days = max(0, (today - date.fromisoformat(item["day"])).days)
        boost = item["feature"] if days <= 3 else 0
        routine = 8 if ROUTINE.search(item["title"]) else 0
        return (item["weight"] + boost - days * 2.5 - routine, item["day"], item["id"])
    return sorted(events, key=rank, reverse=True)


def balanced(items: list[dict], limit: int) -> list[str]:
    """Prefer a mix of categories in the first few recommendations."""
    chosen, rest = [], []
    counts = Counter()
    for item in items:
        category = item["category"]
        if counts[category] < (1 if limit <= 3 else 2):
            chosen.append(item["id"])
            counts[category] += 1
        else:
            rest.append(item["id"])
    return (chosen + rest)[:limit]


def editorial(rows: list[Report], notes: dict, today: date) -> dict:
    events = [event(note, group) for note, group in clusters(rows, notes)]
    events.sort(key=lambda e: (e["day"], e["time"], e["weight"], e["id"]), reverse=True)
    control = control_data(events, today)
    cutoff = (today - timedelta(days=RETENTION - 1)).isoformat()
    archive = [e for e in events if e["day"] < cutoff]
    events = [e for e in events if e["day"] >= cutoff]
    last_week = (today - timedelta(days=6)).isoformat()
    hot = ranked([e for e in events if e["day"] >= last_week], today)
    recent = [e for e in hot if (today - date.fromisoformat(e["day"])).days <= 3]
    focus = balanced(recent or hot or events, 3)
    by_day = {}
    for item in events:
        by_day.setdefault(item["day"], []).append(item)
    briefs = {day: balanced(ranked(items, date.fromisoformat(day)), 8) for day, items in by_day.items()}
    return dict(events=events, archive=archive, control=control, focus=focus, hot=[e["id"] for e in hot],
                briefs=briefs, categories=CATEGORIES, topics=list(TOPICS))
