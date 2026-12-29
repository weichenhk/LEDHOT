"""Turn concise product citations into the same profiles used by the full dossiers."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

ATLAS = Path(__file__).resolve().parent.parent / "data" / "atlas"
WIDER_LANES = ("lighting", "automotive", "backlight", "near", "optical")


def subjects(event):
    """Older saved stories had names only inside the specialist channel."""
    return event.get("companies", (event.get("control") or {}).get("companies", []))


def directory_records(directory=ATLAS):
    return json.loads((directory / "industry.json").read_text(encoding="utf-8"))


def listed_companies():
    """Sina exposes one public bulletin list per A-share code. NEEQ uses its own index."""
    profiles = json.loads((ATLAS / "profiles.json").read_text(encoding="utf-8"))["companies"]
    issuers = {}
    for key, firm in {**profiles, **directory_records()}.items():
        if not (firm.get("market") or "").startswith(("上交所", "深交所")):
            continue
        code = firm["code"]
        if not (code.isascii() and code.isdecimal() and len(code) == 6) or code in issuers:
            raise ValueError(f"Invalid or duplicate issuer: {key}")
        issuers[code] = (key, firm.get("stockName", firm["name"]))
    return issuers


def product_profile(entry):
    """Keep reported issuer fields separate from product-page information."""
    branches, sources = [], {}
    for b in entry["branches"]:
        product = {"label": b.get("label", b["title"] + " · 原始资料")}
        if "locator" in b:
            product["locator"] = b["locator"]
        else:
            product["url"] = b["url"]
        proof = [product, *b.get("more", [])]
        for item in proof:
            key = item.get("url") or item.get("locator") or (item["report"], item["page"])
            sources.setdefault(key, item)
        branches.append(dict(id=b["id"], title=b["title"], role=b["role"], check=b["check"],
                             groups=[dict(family=b["title"], models=b["models"])],
                             evidence=proof, segments=b.get("segments", []), integrated=b.get("integrated", False),
                             patterns=[*b["models"], *b.get("keywords", [])]))
    return dict(name=entry["name"], aliases=entry["aliases"], branches=branches,
                sources=[*sources.values(), *entry.get("more", [])], history=entry.get("history", []),
                legal=entry.get("legal"), code=entry.get("code"), market=entry.get("market"),
                stockName=entry.get("stockName", entry["name"]),
                disclosure=entry.get("disclosure", "本页依据产品资料整理，暂未摘录可核对的分项收入。"))


# Shared project questions let readers compare products against the same requirements.
# They describe the use case, not a manufacturer's strategy or a new product claim.
QUESTIONS = {
    "card": (["cards", "fiber"], "换卡后，走线、模组参数和校正系数分别从哪里恢复？",
             "改造报价是否包含接收卡、转接板、配屏和驻场支持？"),
    "video": (["av", "playout"], "多路信号同时开窗时如何验证输出、预监与备份？",
              "机框、输入输出板和控制软件分别怎样计价？"),
    "network": (["av", "projects"], "从坐席切到大屏，画面、声音与键鼠能否按权限切换？",
                "按端点核算编解码、网络设备、许可与后续扩容的费用。"),
    "media": (["playout", "projects"], "断开外网或切换备机，节目能否在指定时间点继续播放？",
              "素材制作、播放节点、软件授权与内容更新分别由谁承担？"),
    "platform": (["av", "playout"], "断开控制平台后，现场哪些操作仍可使用？",
                 "设备接入、接口授权和持续运维分别怎样计费？"),
    "display": (["walls", "projects"], "按整箱复核像素与走线，现场如何替换模组并恢复校正？",
                "同样的屏幕面积，结构、安装、备件和服务期限是否相同？"),
    "parts": (["walls", "image"], "用同一物料批次和工艺条件复核良率与返修记录。",
              "样品、客户验证、产线投产和对外出货各有哪项证据？"),
    "driver": (["image", "cards"], "按实际扫描、刷新和相机快门检查低灰及条纹。",
               "替换驱动后，板卡改版、接收端适配和验证由谁承担？"),
    "package": (["image", "walls"], "同一面屏上混用不同批次时，色差和亮度怎样验收？",
                "采购按哪一档亮度、色度和良率交付？补单能否匹配原批次？"),
    "power": (["projects", "walls"], "在现场环境温度下，满载时最远端的电压和温升是多少？",
              "配电、散热和备用电源是否计入整屏成本？"),
    "image": (["image", "projects"], "复测能否保持相同的探头位置、画面、亮度和预热时间？",
              "测量设备、校正软件与周期检定分别需要多少投入？"),
}


def connect_directory(control, atlas):
    """Use one source of truth for company filters, channels, peer questions and the atlas."""
    for key, firm in atlas["companies"].items():
        if key in control["directory"]:
            continue
        first = firm["branches"][0]
        source = first["evidence"][0]
        control["directory"][key] = dict(name=firm["name"], focus="、".join(
            b["title"] for b in firm["branches"]), products=source.get("url", ""),
            label="官网首页" if urlsplit(source.get("url", "")).path == "/" else "产品依据")
        if firm["code"]:
            control["directory"][key].update(irCode=firm["code"], ir=(
                "https://www.cninfo.com.cn/new/snapshot/companyDetailCn?code=" + firm["code"]))
        branches = [b for b in firm["branches"] if b["id"] not in WIDER_LANES]
        if branches:
            _, field, business = QUESTIONS[branches[0]["id"]]
            topics = dict.fromkeys(desk for b in branches for desk in QUESTIONS[b["id"]][0])
            control["perspectives"][key] = dict(desks=list(topics), product=branches[0]["check"],
                                                field=field, business=business)
    roster = set(control["primary"])
    if any(set(table) != roster for table in (atlas["companies"], control["directory"])):
        raise ValueError("Inconsistent company coverage")
    control["specialists"] = [k for k in control["primary"] if k in control["perspectives"]]
    for key in roster:
        if not control["brands"][key] == control["directory"][key]["name"] == atlas["companies"][key]["name"]:
            raise ValueError(f"Inconsistent company name: {key}")
