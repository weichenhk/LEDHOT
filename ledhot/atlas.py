"""Connect reported events with an evidence-backed, company-specific product map."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from decimal import Decimal
from hashlib import sha256
from urllib.parse import urlsplit

from .industry import ATLAS, WIDER_LANES, directory_records, product_profile, subjects
# A public observation is not a launch. Editorial changes have their own evidence.
KINDS = {
    "product": ["型号扩展", "多线发布", "能力扩展", "明确修复", "版本待核"],
    "direction": ["新方向探索", "业务延伸", "经营动向", "财报口径", "定期报告"],
    "context": ["项目交付", "技术介绍", "公开展示"],
    "lead": ["报道待核", "目录变化"],
}


def need(value, message):
    if not value:
        raise ValueError(message)


def valid_link(url):
    parsed = urlsplit(url)
    need(parsed.scheme == "https" and parsed.hostname and not parsed.username and
         not re.search(r'[\s\\<>"\x00-\x1f]', url), f"Invalid source: {url}")


def check_reports(companies, reports, as_of):
    unique, periods = {}, {}
    for r in reports:
        co, key = companies[r["company"]], r["id"]
        end = date.fromisoformat(r["periodEnd"])
        need(end <= date.fromisoformat(r["published"]) <= as_of, f"Report date: {key}")
        need(key not in unique and (r["company"], end) not in periods, f"Duplicate report: {key}")
        need(all(r[x] == co[x] for x in ("market", "legal", "code")), f"Issuer mismatch: {key}")
        need(re.fullmatch("[a-f0-9]{64}", r["sha256"]), f"Document hash: {key}")
        valid_link(r["url"])
        need(r["total"] > 0, f"Revenue: {key}")
        rows = r["segments"]
        pages = [r["totalPage"], *r["segmentPages"], *r["businessPages"]]
        need(all(1 <= p <= r["pages"] for p in pages), f"Invalid PDF page: {key}")
        need(all(s.get("page") in [None, *r["segmentPages"]] for s in rows), f"Segment pages: {key}")
        need(len({s["name"] for s in rows}) == len(rows), f"Duplicate segment: {key}")
        need(bool(rows) == bool(r["segmentPages"]), f"Missing segment citation: {key}")
        if rows:
            scale = {"元": 1, "万元": 10_000, "亿元": 100_000_000}[r.get("segmentUnit", "元")]
            amount = sum(Decimal(str(s["amount"])) for s in rows) * scale
            # Each independently rounded two-decimal value can differ by at most half a unit
            # of its last digit. Do not force rounded figures to add up to 100% of revenue.
            tolerance = Decimal(".005") * scale * len(rows) if scale > 1 else Decimal(".01")
            need(abs(amount - Decimal(str(r["total"]))) <= tolerance, f"Unreconciled revenue: {key}")
        periods[r["company"], end] = r
        unique[key] = r
    for (co, end), r in periods.items():
        if r.get("quarter") and end.month == 9:
            half = periods.get((co, date(end.year, 6, 30)))
            if half:
                diff = Decimal(str(half["total"])) + Decimal(str(r["quarter"]["total"])) - Decimal(str(r["total"]))
                need(abs(diff) <= Decimal(".01"), f"Q3 revenue does not reconcile: {co}")
    validate_comparisons(periods)
    return unique


def validate(atlas):
    companies, lanes = atlas["companies"], atlas["lanes"]
    as_of = date.fromisoformat(atlas["asOf"])
    # Existing subscribers to rivals.xml keep their original opt-in scope.
    need("reference" not in atlas, "A company cannot be the default reference")
    need(set(atlas["rivals"]) <= companies.keys() and
         len(set(atlas["rivals"])) == len(atlas["rivals"]), "Legacy subscription group")
    reports = check_reports(companies, atlas["reports"], as_of)

    def evidence(items, co):
        owners = [co] if isinstance(co, str) else co
        need(items, f"No evidence: {co}")
        for item in items:
            if "report" in item:
                r = reports[item["report"]]
                need(r["company"] in owners and 0 < item["page"] <= r["pages"], f"Report evidence: {co}")
            elif "locator" in item:
                need(not item.get("url") and item.get("label") and
                     isinstance(item["locator"], str) and len(item["locator"].strip()) >= 8
                     and "://" not in item["locator"], f"Source locator: {co}")
            else:
                valid_link(item["url"])
                need(item["label"], f"Source name: {co}")

    evidence(atlas["selection"], [])
    available, names = {}, {}
    for co, company in companies.items():
        need(re.fullmatch("[a-z][a-z0-9-]{1,39}", co), f"Company ID: {co}")
        for name in [company["name"], *company.get("aliases", [])]:
            key = compact(name)
            need(key and names.setdefault(key, co) == co, f"Ambiguous alias: {name}")
        evidence(company["sources"], co)
        branches = company["branches"]
        available[co] = {b["id"] for b in branches}
        segments = {s["name"] for r in reports.values() if r["company"] == co for s in r["segments"]}
        need(branches and len(available[co]) == len(branches) and available[co] <= lanes.keys(), f"Branch IDs: {co}")
        previous = ""
        for h in company["history"]:
            period = h["period"]
            need(re.fullmatch(r"\d{4}(?:-(?:0[1-9]|1[0-2]))?", period) and
                 previous <= period <= as_of.isoformat() and set(h["lines"]) <= available[co],
                 f"Invalid milestone: {co} {period}")
            evidence(h["evidence"], co)
            previous = period
        for b in branches:
            need(all(b.get(k) for k in ("title", "check", "role")), f"Missing product description: {co}")
            need(b["groups"] and all(g["family"] and g["models"] for g in b["groups"]), f"Empty line: {co}")
            need(set(b["segments"]) <= segments, f"Unknown reporting label: {co} {b['title']}")
            evidence(b["evidence"], co)
    seen = set()
    for c in atlas["changes"]:
        key = c["id"]
        need(key not in seen and re.fullmatch("[a-z0-9-]+", key), f"Change ID: {key}")
        seen.add(key)
        need(any(c["kind"] in KINDS[k] for k in ("product", "direction", "context")), f"Change type: {key}")
        need(set(c["lines"]) <= available[c["company"]], f"Invalid attribution: {key}")
        need(all(c[k] for k in ("clock", "prior", "delta", "impact", "check")), f"Incomplete change: {key}")
        if c["day"]:
            need(date.fromisoformat(c["day"]) <= as_of, f"Future: {key}")
        else:
            need(c["clock"] == "日期未核实", f"Uncertain date: {key}")
        for item in c.get("facets", []):
            need(item["line"] in c["lines"] and all(item[k] for k in ("name", "level", "fact", "verify")),
                 f"Missing product context: {key}")
        evidence(c["evidence"], c["company"])
        need(all("locator" not in item for item in c["evidence"]), f"Changes need a source link: {key}")
        if c["clock"] == "报告披露日":
            need(c["day"] == reports[c["evidence"][0]["report"]]["published"], f"Disclosure date: {key}")


    links = set()
    for rel in atlas["relationships"]:
        key, owners = rel["id"], rel["companies"]
        need(key not in links and owners and set(owners)==rel["lines"].keys(), f"Invalid company link: {key}")
        links.add(key)
        need(set(rel.get("changes",[])) <= seen, f"Unknown related story: {key}")
        evidence(rel["evidence"], owners)
        for co in owners:
            need(set(rel["lines"][co]) <= available[co], f"Invalid related business: {co}")
        for deal in rel.get("transactions",[]):
            need(deal["seller"] != deal["buyer"] and deal["amount"] > 0, f"Invalid transaction: {key}")
            evidence([deal], owners)


def load_atlas(directory=ATLAS):
    def read(name):
        return json.loads((directory / (name + ".json")).read_text(encoding="utf-8"))

    atlas = {**read("profiles"), "reports": read("reports"), "changes": read("changes"),
             "relationships": read("relationships"), "kinds": KINDS}
    for key, record in directory_records(directory).items():
        need(key not in atlas["companies"], f"Duplicate company: {key}")
        atlas["companies"][key] = product_profile(record)
    atlas["companies"] = dict(sorted(atlas["companies"].items()))
    validate(atlas)
    return atlas


def compact(s):
    return re.sub(r"[\s._—/-]", "", unicodedata.normalize("NFKC", s).casefold())


def locate(company, title):
    """Use only a company's own vocabulary. Matches are candidates, never a verdict."""
    text = compact(title)
    return [b["id"] for b in company["branches"] if any(compact(p) in text for p in b["patterns"] if p)]


def filing_period(title):
    """Document type and its accounting period. Exclude previews, summaries and amendments."""
    match = re.search(r"(20\d{2})年(年度|半年度|中期|第一季度?|一季度?|第三季度?|三季度?)报告(全文)?$", compact(title))
    if not match:
        return ""
    period = match[2]
    end = "12-31" if period == "年度" else "06-30" if period in ("半年度", "中期") else (
        "09-30" if "三" in period else "03-31")
    return f"{match[1]}-{end}"


# Require a recognizable product family as well as a version. "1.2.3" alone
# can refer to hundreds of incompatible packages, including on the same site.
FAMILY_VERSION = re.compile(
    r"(kommander(?:云控(?:助手)?|t\d+|z\d+|360)|kystarpe|凯视达控制系统软件|ledsetting|"
    r"novalct|vmp|hdsetpro|hdset|hdplayer|灵石可视化控制平台)"
    r"(?:播控软件|软件|版本)?[（(]?v?(\d+(?:\.\d+){1,5})(?![.\d])",re.I)


def version_keys(text):
    value = unicodedata.normalize("NFKC", text).lower()
    value = re.sub(r"[\s_—-]", "", value)
    return {(family.removesuffix("助手"),version) for family,version in FAMILY_VERSION.findall(value)}


def earlier_versions(edition, co, snapshot):
    """Point to earlier references without asserting equal binaries, branches or compatibility."""
    match = []
    evidence = sorted(edition["events"]+edition["archive"], key=lambda e:e["day"])
    for name in snapshot["names"]:
        keys=version_keys(name)
        if not keys:
            continue
        for event in evidence:
            if co not in (event.get("control") or {}).get("companies",[]):
                continue
            for item in event["reports"]:
                if item.get("day",event["day"]) >= snapshot["day"]:
                    continue
                overlap = version_keys(item["title"]) & keys
                if overlap:
                    _, number = sorted(overlap)[0]
                    match.append(dict(name=name,version=number,title=event["title"],
                                      story=event["id"],day=item.get("day",event["day"]),url=item["url"]))
                    break
            else:
                continue
            break
    return match



def attach(edition):
    atlas = load_atlas()
    companies = atlas["companies"]
    reports = {(r["company"], r["periodEnd"]): r for r in atlas["reports"]}
    changes = atlas["changes"]
    known = {(c["company"], c["story"]) for c in changes if c["story"]}
    annotated = {(c["company"], e["url"]): c for c in changes if c["story"]
                 for e in c["evidence"] if "url" in e and e["label"].startswith(("资料", "原始"))}
    leads = []
    for event in edition["events"] + edition["archive"]:
        for co in subjects(event):
            if co not in companies or (co, event["id"]) in known:
                continue
            matches = [annotated[co, r["url"]] for r in event["reports"] if (co, r["url"]) in annotated]
            if matches:
                for c in matches:
                    c["story"] = event["id"]
                continue
            period = filing_period(event["title"])
            report = reports.get((co, period))
            if report and event["day"] == report["published"]:
                report["story"] = event["id"]
                continue
            control = event.get("control") or {}
            bucket = {"新品与升级":"product","经营动向":"direction","项目交付":"context"}.get(control.get("signal"))
            if control.get("stage") in ("展会展示","技术交流") or re.search("展位演示|展会预告",event["title"]):
                bucket="context"
            if re.search(r"新品|版本|发布.{1,15}(接收卡|控制器)|固件|更新说明|升级|[vV]\d+\.\d+",event["title"]):
                bucket="product"
            if control.get("stage") in ("财报报道", "公司公告", "投资者问答"):
                bucket="direction"
            if control.get("stage")=="技术交流" and "新品" not in event["title"]:
                bucket="context"
            lines = control.get("lines", {}).get(co)
            if lines is not None:
                need(set(lines) <= {b["id"] for b in companies[co]["branches"]}, f"Unknown business: {co}")
            else:
                lines = locate(companies[co], event["title"])
                if not control:
                    lines = [k for k in lines if k in WIDER_LANES or k in ("package", "image", "parts")]
            leads.append(dict(company=co, bucket=bucket, story=event["id"], id="story-" + co + "-" + event["id"],
                              title=event["title"], day=event["day"], kind="报道待核",
                              clock={"下载页更新":"下载页日期", "版本说明":"版本说明日", "公司公告":"公告标注日",
                                     "投资者问答":"记录披露日"}.get(control.get("stage"),"报道日期"),
                              lines=lines, periodEnd=period,
                              url=event["reports"][0]["url"]))
    for c in edition["control"]["catalogs"]:
        co = c["company"]
        if co not in companies:
            continue
        for change in c["changes"]:
            names = "、".join(change["names"])
            key = sha256((c["id"] + change["day"] + names).encode()).hexdigest()[:16]
            leads.append(dict(company=co, bucket="product", story=None, id="list-" + key, title=f"{c['name']} · {names}",
                              day=change["day"], kind="目录变化", clock="首次观察日",
                              lines=locate(companies[co], names), url=c["url"],
                              priorVersions=earlier_versions(edition,co,change)))
    for company in companies.values():
        for b in company["branches"]:
            b.pop("patterns")
    atlas["comparisons"] = comparisons(atlas["reports"])
    atlas["leads"] = sorted(leads, key=lambda x: x["day"], reverse=True)
    return atlas


def _growth(current, old):
    return (Decimal(str(current)) / Decimal(str(old)) - 1) * 100


def _verify_rate(current, old, rate, label):
    if old > 0:
        need(abs(_growth(current,old)-Decimal(str(rate))) <= Decimal(".011"),
             f"Published YoY does not reconcile with prior period: {label}")


def _share(report, row):
    if row.get("share") is not None:
        return Decimal(str(row["share"]))
    units = {"元":1, "万元":10_000, "亿元":100_000_000}
    return Decimal(str(row["amount"])) * units[report.get("segmentUnit","元")] * 100 / Decimal(str(report["total"]))


def validate_comparisons(periods):
    """Pair the same issuer and period one year earlier. Check whole reports and exact yuan rows."""
    for (co, end), current in periods.items():
        previous = periods.get((co,end.replace(year=end.year-1)))
        if not previous:
            continue
        label = current["id"]
        for section in ("total","quarter"):
            if section=="quarter" and not (current.get("quarter") and previous.get("quarter")):
                continue
            a,b = (current,previous) if section=="total" else (current["quarter"],previous["quarter"])
            _verify_rate(a["total"], b["total"], a["yoy"], label+" "+section)
        if not current["segments"]:
            continue
        older = {s["name"]:s for s in previous["segments"]}
        used = set()
        exact = all(r.get("segmentUnit","元")=="元" for r in (previous,current))
        for row in current["segments"]:
            keys = row.get("priorRows",[row["name"]])
            need(keys and len(set(keys))==len(keys) and not used.intersection(keys),
                 f"Duplicate comparison: {label}")
            if "priorRows" in row:
                need(all(k in older for k in keys) and current.get("compareNote"),
                     f"No comparable base: {label}")
            if any(k not in older for k in keys):
                continue
            used.update(keys)
            old = [older[k] for k in keys]
            base = sum(Decimal(str(s["amount"])) for s in old)
            alt = row.get("alternative")
            if alt:
                need(alt["page"] in current["segmentPages"] and current.get("compareNote") and
                     "yoy" in row and alt["yoy"] != row["yoy"], "Unexplained rate difference")
            rate = alt["yoy"] if alt else row.get("yoy")
            if exact and rate is not None:
                _verify_rate(row["amount"],base,rate,label+" "+row["name"])


def comparisons(reports):
    """Keep published values unchanged. Calculate share changes using unrounded amounts where possible."""
    old = {(r["company"],r["periodEnd"]):r for r in reports}
    paired = {}
    for now in reports:
        end = date.fromisoformat(now["periodEnd"])
        before = old.get((now["company"],end.replace(year=end.year-1).isoformat()))
        if not before:
            continue
        groups = {s["name"]:s for s in before["segments"]}
        rows = []
        for seg in now["segments"]:
            labels = seg.get("priorRows",[seg["name"]])
            if any(name not in groups for name in labels):
                continue
            prior_share = sum(_share(before,groups[name]) for name in labels)
            share = _share(now,seg)
            old_value = sum(Decimal(str(groups[n]["amount"])) for n in labels)
            row = dict(name=seg["name"], previous=float(old_value),
                       then=round(float(prior_share),2), now=round(float(share),2),
                       points=round(float(share-prior_share),2))
            if "priorRows" in seg:
                row["base"] = labels
            rows.append(row)
        paired[now["id"]] = dict(previous=before["id"],segments=rows)
    return paired
