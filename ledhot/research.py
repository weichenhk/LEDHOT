"""Prepare a private, repeatable company-research queue and an evidence notebook."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from webbrowser import open as browse

import requests
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from . import excerpts, filings, local_model, vendor_check
from .atlas import load_atlas, locate, valid_link
from .filings import atomic, read_json, write_json
from .sources import BJT

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://weichenhk.github.io/LEDHOT/"
CACHE = ROOT / ".cache" / "research"
OUT = ROOT / "research-work"


def read_edition(args, atlas, warnings):
    """Local profiles remain the reference when the remote edition was built from another revision."""
    def extract(raw):
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("version") != 1 or not data.get("events") or not data.get("control"):
            raise ValueError("not an edition")
        when = datetime.fromisoformat(data["updated"])
        if not when.tzinfo:
            raise ValueError("missing publication timezone")
        if not data.get("atlas", {}).get("leads") and not data.get("atlas", {}).get("changes"):
            raise ValueError("edition has no map")
        return data

    last = CACHE / "edition.json"
    if args.edition:
        return extract(args.edition.read_bytes()), "指定文件"
    if not args.offline:
        try:
            raw = filings.fetch(SITE + "api/v1.json")
            live = extract(raw)
            if live["offline"]:
                raise ValueError("offline edition")
            atomic(last, raw)
            return live, "网站"
        except (OSError, ValueError, TypeError, KeyError, requests.RequestException) as exc:
            warnings.append(f"主站读取失败（{type(exc).__name__}），改读本机快照。未确认是否有更新。")
    for source in (last, ROOT / "dist" / "api" / "v1.json"):
        try:
            if source.is_file():
                return extract(source.read_bytes()), "本机快照"
        except (ValueError, OSError, TypeError, KeyError):
            continue
    # Still allow analysis of an explicit local PDF and the bundled reference profiles.
    warnings.append("没有可读的站点快照。本轮只加载仓库内已有的报告、图谱及指定文件。")
    return dict(offline=True, updated="", events=[], archive=[], sources=[], control={"catalogs":[]},
                atlas={**atlas, "leads":[]}), "仓库基线"


def readable_failure(exc):
    if isinstance(exc, FileNotFoundError):
        return "未找到文档或 pdftotext，未读取正文。"
    if isinstance(exc, subprocess.TimeoutExpired):
        return "文档转文字超时，本次未读。"
    if isinstance(exc, subprocess.CalledProcessError):
        return "文档无法正常转成可搜索文字。"
    if isinstance(exc, requests.RequestException):
        return "下载失败（" + type(exc).__name__ + "），请查看原始链接。"
    return {
        "document checksum has changed":"原件摘要与已核版本不同，没有使用替换文件。",
        "PDF identity or pagination mismatch":"文件身份或页数与已核记录不符。",
        "no searchable text":"未读到可搜索文本，可能需要 OCR 或人工看原件。",
        "not a PDF":"输入不是可识别的 PDF。",
    }.get(str(exc), "未能核实原文（" + type(exc).__name__ + "）。")


def review_pdf(record, file, atlas, allow_fetch=False, cache=filings.DOCUMENTS, selected_pages=None):
    """A matching amount is only a hit on the cited page, not proof of row/column alignment."""
    pinned = bool(record.get("sha256"))
    out = dict(id=record.get("id") or record.get("code"), company=record.get("company",""),
               title=record.get("title") or record.get("period"), url=record.get("url",""),
               period=record.get("periodEnd",""), published=record.get("published",""),
               checks=[], passages=[], verified=False, pending=not pinned)
    try:
        pdf = file or filings.document(record, allow_fetch=allow_fetch, cache=cache)
        if pdf is None:
            out["error"] = "未缓存原件。可联网加 --fetch-reports 补齐已核报告。"
            return out
        digest, texts = filings.pages(pdf, cache=cache)
        candidates = [co for co, company in atlas["companies"].items() if filings.matches_issuer(texts, company)]
        if not out["company"] and len(candidates) == 1:
            out["company"] = candidates[0]
        out.update(local=pdf.resolve().as_uri(), sha256=digest, pages=len(texts))
        if not out["company"] or out["company"] not in candidates:
            out["error"] = "公司身份不唯一或与指定公司不符，未做归属判断。"
            return out
        company = atlas["companies"][out["company"]]
        if pinned:
            out["checks"] = filings.audit(record,digest,texts,company)
            out["verified"] = True
            out["unit"] = record.get("segmentUnit","元")
            out["reading"] = record["reading"]
            out["caveat"] = record["caveat"]
        if selected_pages:
            out["passages"] = []
            for pos in dict.fromkeys(selected_pages):
                if pos < 1 or pos > len(texts):
                    out["error"] = f"第 {pos} 页超出原件页数，请核对 PDF 文件页序。"
                    continue
                best = filings.passages([texts[pos-1]],limit=1)
                if best:
                    out["passages"].append({**best[0],"page":pos})
        else:
            out["passages"] = filings.passages(texts)
        for item in out["passages"]:
            item["lines"] = locate(company, item["text"])
        if not out["passages"]:
            out["error"] = "能打开原件，未自动定位产品或业务段落。"
    except (ValueError, OSError, UnicodeError, subprocess.SubprocessError, requests.RequestException) as exc:
        out["error"] = readable_failure(exc)
    return out


def company_notes(atlas, co, lines, as_of=""):
    company = atlas["companies"][co]
    branches = [b for b in company["branches"] if b["id"] in lines]
    past = [m for m in company["history"] if set(m["lines"]) & set(lines)
            and (not as_of or m["period"] < as_of[:len(m["period"])])]
    return dict(lines=[b["title"] for b in branches], question=branches[0]["check"] if branches else
                "核对原始来源、公司身份、具体产品与变化依据，再决定是否归类。",
                previous=[m["period"]+" · "+m["title"] for m in past[-2:]])


def leads(data, atlas):
    """Keep one source per company for analysis, even when several firms share an article."""
    stories = {e["id"]: e for e in data["events"] + data["archive"]}
    seen = set()
    for c in data["atlas"].get("leads",[]):
        co = c.get("company")
        if co not in atlas["companies"] or not isinstance(c.get("title"), str):
            continue
        key = str(c.get("id",""))
        if key in seen or not re.fullmatch("[a-z0-9-]{1,100}", key):
            continue
        valid_link(c["url"])
        seen.add(key)
        event = stories.get(c.get("story"), {})
        title = c["title"][:480]
        # Only words from the public headline(s), not the editor's verdict, enter model inputs.
        feed_titles = list(dict.fromkeys(q["title"] for q in event.get("reports",[]) if q.get("title")))
        raw = "\n".join(feed_titles) or title
        context = company_notes(atlas, co, locate(atlas["companies"][co], title),c["day"])
        for match in c.get("priorVersions", []):
            context["previous"].append(match["day"]+" · 同一产品线曾出现 "+match["version"]+"，需核实安装包和适配范围。")
        yield dict(id=key, company=co, title=title, day=c["day"], clock=c["clock"], kind=c["kind"],
                   url=c["url"], read=SITE+"?view=atlas&mode=timeline&pick="+key, text=raw[:1100],
                   filing=bool(c.get("periodEnd")), **context)


def filing_leads(reports, atlas):
    for report in reports:
        if not report.get("company") or not report["pending"]:
            continue
        co = report["company"]
        doc_id = report.get("sha256",report["id"])
        if report.get("error"):
            yield dict(id="pdf-"+doc_id,company=co,title=report["title"],day=report["published"],clock="报告待核",
                       kind="原件待核",url=report["url"],read="",text="",lines=[],question=report["error"],
                       filing=True, previous=[])
            continue
        for part in report["passages"][:6]:
            label = "#page="+str(part["page"])
            yield dict(id=f"pdf-{doc_id}-{part['page']}",company=co,
                       title=f"{report['title']} · 第 {part['page']} 页", day=report["published"],
                       clock="文件日期待核" if not report["published"] else "公告标注日",
                       kind="报告段落", manual=part["manual"], url=(report.get("local") or report["url"])+label,
                       read=report["url"]+label if report["url"] else "", text=part["text"],
                       filing=True, **company_notes(atlas,co,part["lines"],report["period"]))


def private_inputs(args,atlas):
    if args.text and len(args.company or [])!=1:
        raise ValueError("本机文本请用 --company 指定唯一公司。")
    for path in args.text or []:
        if path.suffix.lower() not in (".txt",".md") or path.stat().st_size > 128*1024:
            raise ValueError("每份本机材料须为 128 KiB 以内的 UTF-8 TXT 或 Markdown。")
        text=path.read_text(encoding="utf-8-sig").strip()
        if len(text)<6:
            raise ValueError("本机材料为空或太短。")
        co=args.company[0]
        title=text.splitlines()[0].lstrip("# ").strip()[:180] or path.stem
        ident=hashlib.sha256((co+text).encode()).hexdigest()[:20]
        yield dict(id="input-"+ident,company=co,title=title,day="",clock="本机摘录，日期待核",
                   kind="手工材料",url="",read="",text=text[:1100],filing=False,
                   private=True,**company_notes(atlas,co,locate(atlas["companies"][co],text[:1100])))


def focus_story(queue, data, atlas, scope, wanted):
    if not wanted:
        return queue
    index={r["id"]:r for r in data["events"]+data["archive"]}
    out=[]
    for story in dict.fromkeys(wanted):
        event=index.get(story)
        if not event:
            raise ValueError("在站点快照里未找到这条报道，检查 ?story= 后的编号。")
        cos=[c for c in (event["control"] or {}).get("companies",[]) if c in scope]
        if not cos:
            raise ValueError("报道未归入所选公司，请检查筛选范围。")
        for co in cos:
            r=next((r for r in event["reports"] if excerpts.reader(r["url"])),event["reports"][0])
            valid_link(r["url"])
            entity="inspect-"+co+"-"+story
            out.append(dict(id=entity,company=co,title=event["title"],day=r["day"],clock="来源标注日",
                 kind="指定原文",url=r["url"],text=r["title"],read=SITE+"?story="+story,filing=False,
                 **company_notes(atlas,co,locate(atlas["companies"][co],event["title"]),r["day"])))
    return out


def add_excerpts(queue, atlas, budget, offline):
    for row in queue:
        if row.get("filing") or not row["url"] or not excerpts.reader(row["url"]):
            continue
        body,how=excerpts.inspect(row["url"],CACHE/"excerpts",offline=offline or budget<=0)
        if how not in ("本机片段","尚未缓存原文片段。"):
            budget-=1
        if body:
            row["excerpt"]=how
            row["text"]=body
            co=row["company"]
            row.update(company_notes(atlas,co,locate(atlas["companies"][co],row["title"]+" "+body),row["day"]))
        elif row["kind"]=="指定原文" or how!="尚未缓存原文片段。":
            row["excerptNote"]=how


def reviewed_cases(data, scope):
    """Keep the public editor's context separate from automatic observations and local notes."""
    catalog = data["atlas"]
    reports={r["id"]: r for r in catalog["reports"]}
    for case in catalog["changes"]:
        co=case["company"]
        if co not in scope or not re.fullmatch(r"[a-z0-9-]+",case["id"]):
            continue
        firm=catalog["companies"][co]
        branches={b["id"]:b["title"] for b in firm["branches"]}
        proofs=[]
        for src in case["evidence"]:
            if "report" in src:
                r=reports[src["report"]]
                url=r["url"]+"#page="+str(src["page"])
                name=f"{r['period']} · 第 {src['page']} 页"
            else:
                url,name=src["url"],src["label"]
            valid_link(url)
            proofs.append(dict(label=name,url=url))
        yield dict(id="case-"+case["id"],company=co,reviewed=True,kind=case["kind"],title=case["title"],
                   url=proofs[0]["url"],sources=proofs,read=SITE+"?view=atlas&mode=timeline&pick="+case["id"],
                   editor=SITE+"column/?material="+case["id"],text=case["delta"],question=case["check"],
                   clock=case["clock"],day=case["day"] or "",lines=[branches[k] for k in case["lines"]],
                   previous=[case["prior"]],impact=case["impact"],filing=False,facets=case.get("facets",[]))


def briefings(queue, reviewed):
    return sorted([*queue,*reviewed],key=lambda row:(bool(row.get("private")),
                  row["diff"] in ("本次新增","资料变化"),bool(row["day"]),row["day"]),reverse=True)


def new_state(queue, prev, stamp):
    """Record changes since the last successful *local* execution. This date is never a release date."""
    state = dict(prev)
    for item in queue:
        fp = hashlib.sha256(json.dumps([item["url"], item["text"], item["title"], item["day"]],
                                      ensure_ascii=False).encode()).hexdigest()
        prior = state.get(item["id"])
        item["first"] = prior["first"] if prior else stamp
        item["diff"] = "首次建档" if not prev else "本次新增" if not prior else (
            "资料变化" if prior["hash"] != fp else "此前已见")
        state[item["id"]] = dict(first=item["first"], last=stamp, hash=fp)
    return state


def run_model(atlas, tasks, args, warnings, cache=CACHE):
    results = read_json(cache / "suggestions.json", {})
    pending = {}
    for task in tasks:
        if task.get("manual") or not task.get("text") or not task.get("company"):
            continue
        name = atlas["companies"][task["company"]]["name"]
        key = local_model.cache_key(name, task["text"])
        if key in results:
            task["suggestion"] = results[key]
        elif args.model and (key in pending or len(pending)<args.limit):
            pending.setdefault(key,[]).append(task)
    count = 0
    if pending:
        try:
            with local_model.server() as infer:
                for key, items in pending.items():
                    item = items[0]
                    name = atlas["companies"][item["company"]]["name"]
                    suggestion = infer(name, item["text"])
                    results[key] = suggestion
                    count += 1
                    write_json(cache / "suggestions.json", results)
                    for row in items:
                        row["suggestion"] = suggestion
                    print(f"本机模型 {count}/{len(pending)} · {name} · {suggestion['status']}",flush=True)
        except (RuntimeError, OSError, ValueError, requests.RequestException) as exc:
            warnings.append(("本机模型未完成，保留规则结果。"+str(exc)) if isinstance(exc, (RuntimeError, FileNotFoundError))
                            else "本机模型未完成，保留规则结果。")
    return count


def md_pack(payload):
    text = ["# LEDHOT 本机研究素材", "", f"生成于 {payload['stamp']}。按北京时间记录。", "",
            "下列内容为待核线索和原始链接。业务判断、交付及发布时间应核对原文。", ""]
    for item in payload["queue"]:
        name=payload["firms"][item["company"]]
        text.extend(["## "+name+" · "+item["title"],"",
                     f"{item['clock']} {item['day']}　{'、'.join(item['lines']) or '业务待核'}", "",
                     item["text"],"",item["url"],""])
        if item["previous"]:
            text.extend(["### 已知背景",*["- "+m for m in item["previous"]],""])
        if item.get("suggestion",{}).get("status")=="候选":
            candidate=item["suggestion"]
            text.extend(["本机模型候选　"+candidate["kind"]+(" · "+candidate["product"] if candidate.get("product") else ""),
                         "待核片段　"+candidate["evidence"],""])
        text.extend(["需要回答　"+item["question"],""])
    return "\n".join(text)


def render(payload, out):
    env = Environment(loader=FileSystemLoader(ROOT / "research"),autoescape=True,undefined=StrictUndefined)
    env.policies["json.dumps_kwargs"] = dict(ensure_ascii=False, separators=(",",":"))
    script = (ROOT/"research"/"desk.js").read_text(encoding="utf8")
    stamp = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    page = env.get_template("desk.html").render(d=payload,js=script,js_hash=stamp)
    write_json(out/"queue.json", payload)
    atomic(out/"待核材料.md", md_pack(payload).encode("utf-8-sig"))
    atomic(out/"index.html", page.encode("utf-8"))


def process(args):
    atlas = load_atlas()
    now = datetime.now(BJT).replace(microsecond=0)
    stamp = now.isoformat()
    problems = []
    if args.text:
        args.offline=True
    scope = set(args.company or atlas["companies"])
    if scope-atlas["companies"].keys():
        raise ValueError("未知公司标识，请使用 --help 中的名称。")
    if sum(bool(a) for a in (args.story,args.text,args.report))>1:
        raise ValueError("请分次聚焦报道、本机摘录或一份指定报告。")
    if args.page and not args.report:
        raise ValueError("请先用 --report 指定报告，再选择 --page。")
    if args.report and not any(r["id"] == args.report and r["company"] in scope for r in atlas["reports"]):
        raise ValueError("没有此报告，或它不在所选公司范围内。")
    data, method = read_edition(args, atlas, problems)
    from .publication import LATE_HOURS, freshness
    age = freshness(data["updated"], now)
    if age in ("invalid", "future"):
        problems.append("网站更新时间无效或超前，请核对时钟与来源。")
    elif age != "current":
        problems.append(f"网站快照已超过 {LATE_HOURS} 小时，不能把未见新增解读成没有新动态。")
    failures=[s["name"] for s in data.get("sources",[]) if s.get("status") not in ("ok","offline","paused")]
    if failures:
        problems.append("网站上轮未完全读取的来源　"+"、".join(failures))
    if args.offline:
        problems.append("离线模式只读本地文件。本轮没有查询网站或公告。")
    updates, statuses = filings.latest_filings(atlas, now.date().isoformat(), args.offline)
    reports = []
    for row in [*updates, *atlas["reports"]]:
        if row["company"] not in scope or (args.report and row.get("id")!=args.report):
            continue
        report = review_pdf(row,None,atlas,allow_fetch=not args.offline and args.fetch_reports,selected_pages=args.page)
        reports.append(report)
    for file in args.pdf or []:
        item = dict(id="input-"+hashlib.sha256(str(file.resolve()).encode()).hexdigest()[:12],
                    company=next(iter(scope)) if len(scope)==1 else "", title=file.name)
        reports.insert(0,review_pdf(item,file,atlas))
    queue = [*filing_leads(reports,atlas), *[row for row in leads(data,atlas) if row["company"] in scope]]
    desk_offline = args.offline or args.report is not None or (args.edition is not None and not args.direct)
    extra, recent = vendor_check.supplement(data, scope, now, CACHE/"vendors", offline=desk_offline,
                                           direct=args.direct)
    for row in extra:
        co = row["company"]
        context = company_notes(atlas, co, locate(atlas["companies"][co],row["title"]),row["day"])
        queue.append(dict(**row, **context, read="", filing=False))
    failed = [s["name"] for s in recent if s["active"] and s["status"]!="ok"]
    if failed:
        problems.append("本机未完整读取　"+"、".join(failed)+"。已保留历史记录。")
    queue = list(private_inputs(args,atlas)) if args.text else focus_story(queue,data,atlas,scope,args.story)
    state_file = CACHE/"seen.json"
    editorial = [] if args.text or args.story or args.report or args.pdf else list(reviewed_cases(data, scope))
    state = new_state([*queue,*editorial],read_json(state_file,{}),stamp)
    queue.sort(key=lambda row: (row["diff"] in ("本次新增","资料变化"),row["filing"],
                                row["day"]), reverse=True)
    add_excerpts(queue,atlas,max(args.excerpts,min(len(args.story or []),6)),args.offline)
    for row in queue:
        row["signal"]=filings.signal(row["text"]) if not row.get("manual") and row["text"] else "无法判断"
    # Choose report passages explicitly for a focused run, otherwise triage fresh leads first.
    parts = []
    for i in range(5):
        for report in reports:
            eligible = [p for p in report.get("passages",[]) if not p.get("manual")]
            if len(eligible)>i:
                p = eligible[i]
                p["company"]=report["company"]
                parts.append(p)
    # A title or menu entry is rarely evidence of what actually changed. Leave those
    # to the rules and reserve the CPU budget for attributable excerpts.
    evidence = [row for row in queue if (row.get("excerpt") or row.get("private") or
                row["kind"]=="报告段落") and not row.get("manual")]
    if args.report:
        tasks=parts
    elif args.story or args.text:
        tasks=evidence
    else:
        first=min(3,max(1,args.limit//2))
        tasks=[*evidence[:first],*parts[:args.limit-first],*evidence[first:],*parts[args.limit-first:]]
    if args.model and not tasks:
        problems.append("没有可供抽取的原文段落。仅有标题时保留规则结果，不运行模型。")
    modeled = run_model(atlas,tasks,args,problems)
    firms = {k:v["name"] for k,v in atlas["companies"].items()}
    checks = [c for r in reports for c in r.get("checks",[])]
    displayed=briefings(queue,editorial)
    payload=dict(stamp=stamp, vendorChecks=recent, briefings=displayed, curated=len(editorial), source=data["updated"], method=method, warnings=problems, queue=queue,
                 first=not state_file.exists(), added=sum(c["diff"] in ("本次新增","资料变化") for c in displayed),
                 site=SITE, firms=firms, rivals=atlas["rivals"], reports=reports, statuses=statuses,
                 models=modeled, hits=sum(bool(c["exact"]) for c in checks), total=len(checks),
                 reviewed=sum(r["verified"] for r in reports), version=1, focus=args.report or "")
    render(payload,OUT)
    atomic(OUT/"last-run.txt",(stamp+"\n").encode())
    write_json(state_file,state)
    print(f"资料来源 {method}  {data['updated']}")
    print(f"解读 {len(editorial)} 项，待核 {len(queue)} 项，新增或变化 {payload['added']} 项。本机模型新处理 {modeled} 项。")
    print(f"原件校验 {payload['reviewed']} 份，指定页匹配 {payload['hits']}/{len(checks)} 个金额。")
    for msg in problems:
        print(msg)
    for status in statuses:
        if status["note"] and not args.offline:
            print(status["feed"],status["note"])
    print(OUT/"index.html")
    if args.open:
        browse((OUT/"index.html").as_uri())
    return payload


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--edition",type=Path,help="read a local LEDHOT api/v1.json file")
    p.add_argument("--offline",action="store_true",help="no external requests, including announcements")
    p.add_argument("--story",action="append",help="inspect a public LEDHOT story ID, repeat to compare")
    p.add_argument("--text",action="append",type=Path,help="read a local UTF-8 excerpt, implies offline and requires one issuer")
    p.add_argument("--excerpts",type=int,choices=range(0,7),default=0,help="maximum uncached public article snippets")
    p.add_argument("--direct",action="store_true",help="also check selected vendor sources from this computer")
    p.add_argument("--fetch-reports",action="store_true",help="download missing public report PDFs from the allowlist")
    p.add_argument("--company", action="append", help="repeat to combine company IDs from api/atlas.json")
    p.add_argument("--report",help="focus inference on one reviewed report, e.g. colorH")
    p.add_argument("--page",type=int,action="append",help="focus --report on a PDF page number, repeatable")
    p.add_argument("--pdf",action="append",type=Path,help="additional local report, never sent to any service")
    p.add_argument("--model",action="store_true",help="run optional local llama.cpp, no cloud fallback")
    p.add_argument("--limit",type=int,default=6,choices=range(1,31),metavar="1..30",help="maximum new model requests")
    p.add_argument("--open",action=argparse.BooleanOptionalAction,help="open the local page once ready")
    return p


if __name__ == "__main__":
    try:
        process(parser().parse_args())
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"研究台未完成，保留上次输出。{e}")
