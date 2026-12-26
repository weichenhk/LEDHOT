"""Relevance and reader perspectives for professional display control.

The rules put decisions about a whole signal chain ahead of brand frequency.
The company a story is about and the reader who may care are separate fields.
"""

import re
from datetime import date, timedelta

from .sources import CONTROL_DAYS, SOURCES, Report

# Keys are also public URL parameters. Brand matching intentionally does not
# treat the common Chinese word for grayscale as the name of Huidu.
BRANDS = {
    "novastar": ("诺瓦星云", r"嗨动视觉|北京嗨动|Hynamic|诺瓦(?:星云|自研|云|显控|控制)|Nova×BOE|\bNovaStar\b|COEX[-\s]|NovaLCT|COEX系列|诺瓦(?:$|[ ·｜，：、]|等\d+家)"),
    "colorlight": ("卡莱特", r"卡莱特|络书智算|Colorlight|LEDSetting|LEDVISION|\bHCF10\b"),
    "kystar": ("凯视达", r"凯视达|湖南泊湾|Kystar|Kommander"),
    "digibird": ("小鸟科技", r"小鸟科技|羽控|YuKit|DigiBird|VWC[23]-"),
    "huidu": ("灰度科技", r"灰度科技|Huidu|小灰云|HDPlayer|HDSet(?:Pro)?\b"),
    "tricolor": ("淳中科技", r"淳中科技|安徽淳芯|Tricolor淳中|\bCronos\s?Max\b|KLOUD-MV"),
    "leyard": ("利亚德", r"利亚德|\bLeyard\b|\bPlanar (?:Mantis|UltraRes|Simplicity|DirectLight)"),
    "unilumin": ("洲明科技", r"洲明|雷迪奥|ROE Visual|\bUnilumin\b|USphere\b"),
    "brompton": ("Brompton", r"Brompton|Tessera|SQ200"),
    "mooncell": ("摩西尔", r"摩西尔|Mooncell"),
    "absen": ("艾比森", r"艾比森|\bAbsen\b"),
    "boe": ("京东方", r"京东方|\bBOE\b"),
    "kinglight": ("晶台", r"晶台|\bKinglight\b"),
    "driver": ("驱动与器件", r"聚积科技?|集创北方|明微电子|富满微|安路科技|驱动IC|驱动芯片|译码芯片|Macroblock|Chipone|ICND\d+|聚灿"),
    "av": ("其他专业视听", r"WyreStorm|INFOBIT|Modulo Pi|\bNDI\b|Crestron|Kramer|HDBaseT|7thSense|ROE Visual"),
}
BRAND_PATTERNS = {k: re.compile(pattern, re.I) for k, (_, pattern) in BRANDS.items()}
CORE = tuple(BRANDS)[:6]
PRIMARY = tuple(BRANDS)[:8]
SIGNALS = ("新品与升级", "技术方案", "项目交付", "经营动向")
ROLES = {"product": "产品研发", "field": "工程交付", "business": "经营决策"}
PRO = re.compile(
    r"接收卡|发送卡|发送器|二合一控制器|控制卡|显控|异步播放器|播控|拼接处理|视频处理器|多媒体服务器|光纤直连|"
    r"灰度精修|逐点校正|全灰阶校正|校正系数|屏幕校准|光纤坐席|分布式音视频|LED驱动芯片|"
    r"\bKVM\b|AV[ -]?over[ -]?IP|\bAVoIP\b|ST[- ]?2110|\bIPMX\b|receiving card|LED controller|"
    r"video processor|media server|10G.{0,8}(?:optical|fiber|光纤)|视频拼接|视频矩阵", re.I)
SUPPLY = re.compile(
    r"户外LED供电|透明屏|直显|大屏|小间距|显示屏|LED\s*显示|LED\s*影厅|LED\s*影城|电影屏|终端屏|透声屏|投影播控|"
    r"球幕|巨幕|虚拟拍摄|虚拟制作|裸眼3D|会议一体机|MiP|灯珠|COB.{0,6}(?:户外|模组)|显示模组|箱体|"
    r"LED (?:display|video|dome|walls?)|videowall|video wall|LED sports floor|DOOH|LED Cave|Aether Max",
    re.I)
IR = re.compile(
    r"投资者关系活动记录|(?:季度|半年度|年度)报告$|投资建设|生产基地|产能|中标|重大合同|销售合同|"
    r"上市辅导工作进展|股权暨|收购|合资|战略合作|业绩预告|业绩快报|签订.*?协议|研发中心|募集资金投资项目")
IGNORED = re.compile(
    r"股票回购|账户注销|股东会|质押|股东大会|业绩说明会的公告|减持|回购|董事会决议|"
    r"算力集群|具身智能|智算|384超节点|参访|授牌|销售培训|邀您|培训报名|荣誉|奖项|"
    r"award|annual party|trained \d|DeepSeek|Ascend|holiday|global footprint|recruit", re.I)


def company_ids(row: Report) -> list[str]:
    publisher = SOURCES[row.source].publisher or row.source
    own = [publisher] if publisher in PRIMARY else []
    return list(dict.fromkeys(own + [k for k, p in BRAND_PATTERNS.items() if p.search(row.title)]))


def related(row: Report) -> bool:
    t, key = row.title, row.source
    # A new adjacent business is worth tracking, but a visit or ceremony is not.
    if (key in ("colorcn", "colorlight", "disclosures") and
            re.search(r"算力|智算|MaaS", t, re.I) and re.search(r"合同|中标|交付|投产|首发|推出|签约|收购|合资|量产|发布", t) and
            not re.search("参访|培训|授牌|荣誉|研讨会|参观", t) and company_ids(row)):
        return True
    if IGNORED.search(t):
        return False
    if key == "kingcn":
        return bool(SUPPLY.search(t) or PRO.search(t) or re.search("器件|封装|显示技术|灯驱|显示一致性", t))
    if key == "brompton":
        return True
    if key == "mooncell":
        return not re.search("推介会|交流会|表彰|盛典暨|巡展|贺岁|中秋", t) and bool(re.search("LED|显控|方案|云控|接收卡|ISLE|ISE |播控|处理器", t, re.I))
    if key == "unilumincn":
        return bool(re.search("机场大屏|显控|显示|光显|球幕|影院|技术|发布|产品|交付|签约|投产",t))
    if key in ("disclosures", "neeq"):
        return bool(company_ids(row) and IR.search(t))
    if key in ("novastar", "colorcn", "colorlight"):
        return bool(PRO.search(t) or re.search(
            r"LED|显控|显示|世界杯|影像|拼控|视频|拼接|系统|会议|一体机|画质|显示屏|"
            r"InfoComm|concert|Universe Series|video|display|controller|receiving|meeting|ISE 20|LEDSetting", t, re.I))
    if key in ("hynamic", "yukit"):
        return (not re.search("奖|来访|参访|感谢信|声明|走进",t)
                and bool(re.search("坐席|拼接|信发|发布|新品|KVM|项目|展|论坛|控制|平台|超高清|视听|矩阵|调度|升级|灯光|招标|入围|分布式|LED|InfoComm|ISE\\s", t, re.I)))
    if key in ("kystar", "kommander", "huidu", "digibird", "tricolor"):
        return not re.search(r"揭牌|祝贺|喜报|圆满召开|节日|新春|节快乐", t)
    if key == "inavate":
        return bool(PRO.search(t) or SUPPLY.search(t) or re.search(r"NetworkHD|HDBaseT|\bNDI\b|Leyard", t, re.I))
    if key == "itav":
        return bool(PRO.search(t) or re.search(r"诺瓦|COEX|凯视达|卡莱特|小鸟科技|淳中|灰度科技|7thSense", t, re.I))
    if key in ("leyard", "planar"):
        return bool(SUPPLY.search(t) or re.search("MicroLED|UltraRes|DACH|broadcast|LED Series", t, re.I))
    if key == "unilumin":
        return bool(SUPPLY.search(t) or re.search(r"APEC|interim report|visual experiences", t, re.I)) and "Sponsor" not in t
    if PRO.search(t):
        return True
    companies = company_ids(row)
    if set(companies) & set(PRIMARY):
        return bool(SUPPLY.search(t) or re.search("最新披露|ISE 20|显示|标杆|官网|MLED|屏幕|一体机|供屏|影院|LED", t, re.I))
    if "absen" in companies and re.search("项目|display|采购指南|ISE", t, re.I):
        return True
    if "driver" in companies and re.search(r"LED|显示|控制|驱动", t, re.I):
        return True
    return bool(SUPPLY.search(t)) and not re.search(r"背光|电视|AR眼镜|手机|手表|微显示|近眼|OLED显示屏|头戴|小尺寸|smartwatch|backlight", t, re.I)


def phase(row: Report, category: str) -> tuple[str, str]:
    text = row.title
    if row.source in ("disclosures", "neeq"):
        return ("经营动向", "投资者问答" if "活动记录" in text else "公司公告")
    if row.source == "brompton" and re.search(r"studio|tour|keynote|events|sessions|inventory|live|hybrid", text, re.I):
        return "项目交付", "厂商案例"
    if row.source == "hynamic" and "/Down/" in row.url:
        return "新品与升级", "版本说明"
    if re.search(r"季报|年报|中报|年度报告|季度报告|业绩预告",text):
        return "经营动向", "财报报道"
    if re.search(r"研讨会|论坛|交流会|产业峰会|全参数后训练",text) and category=="技术进展":
        return "技术方案", "技术交流"
    if category=="应用案例" and re.search(r"世界杯|亚运会|奥运会|开幕式|护航|音乐节|case stud(?:y|ies)",text,re.I):
        return "项目交付", "应用案例"
    if "入围" in text:
        return "经营动向", "入围信息"
    if row.source == "kommander" or "/Down/" in row.url:
        return "新品与升级", "下载页更新"
    if "/news/security.html" in row.url:
        return "新品与升级", "产品列表"
    if re.search(r"InfoComm|\bISE\b|展会|参展|ISLE|showcase|展出", text, re.I):
        return "新品与升级", "展会展示"
    if re.search(r"升级|更新|固件|version|refresh|upgrade", text, re.I):
        return "新品与升级", "版本升级"
    if category == "新品发布" or re.search(r"新品|发布|推出|上新|新增|launch|introduc|debut|announc", text, re.I):
        return "新品与升级", "产品动态"
    if category == "应用案例" or re.search(r"交付|项目|助力|保障|案例|会场|护航|工程|concert|APEC|case study", text, re.I):
        return "项目交付", "应用案例"
    if category == "市场研究" or re.search(r"营收|合作|产能|披露|布局|合资|订单|半年|市场|融资|投资|增长|投产|partners?|report", text, re.I):
        return "经营动向", "行业观察"
    return "技术方案", "技术资料"


def describe(reports: list[Report], note: dict, category: str) -> dict | None:
    custom = note.get("control", {})
    if not custom and not any(related(r) for r in reports):
        return None
    ids = list(dict.fromkeys([k for r in reports for k in company_ids(r)] + custom.get("companies", [])))
    signal, stage = phase(reports[0], category)
    signal = custom.get("signal", signal)
    roles = {
        "新品与升级": ["product", "field"], "技术方案": ["product", "field"],
        "项目交付": ["field", "business"], "经营动向": ["business"],
    }[signal].copy()
    angles = custom.get("angles", {})
    if any(k not in BRANDS for k in ids) or any(role not in ROLES for role in angles):
        raise ValueError(f"Unknown control metadata: {note.get('id')}")
    return dict(companies=ids, signal=signal, stage=custom.get("stage", stage),
                roles=list(dict.fromkeys(roles + list(angles))), angles=angles,
                priority=custom.get("priority", 0))


def pro_focus(items: list[dict], today: date) -> list[str]:
    cutoff = (today - timedelta(days=20)).isoformat()
    recent = [e for e in items if e["day"] >= cutoff]
    def score(e):
        pro = e["control"]
        age = (today - date.fromisoformat(e["day"])).days
        return (pro["priority"] + 3*bool(set(pro["companies"]) & set(CORE)) +
                2*(pro["signal"] == "新品与升级") + bool(e["summary"]) - age * 1.4, e["day"])
    pool = sorted(recent or items[:15], key=score, reverse=True)
    first, rest, used = [], [], set()
    for item in pool:
        label = next(iter(item["control"]["companies"]), "other")
        (rest if label in used else first).append(item["id"])
        used.add(label)
    return (first+rest)[:3]


def control_data(events, today):
    items = [e for e in events if e["control"]]
    return dict(days=CONTROL_DAYS, brands={k:v[0] for k,v in BRANDS.items()}, primary=PRIMARY,
                signals=SIGNALS, roles=ROLES, focus=pro_focus(items, today),
                ids=[e["id"] for e in items])
