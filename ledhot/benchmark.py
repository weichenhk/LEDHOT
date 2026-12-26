"""Offline smoke examples. No publication or grading by another model."""

import argparse
import json
from time import perf_counter

from . import local_model
from .filings import signal, write_json, atomic
from .atlas import load_atlas
from .research import ROOT, OUT


def benchmark(use_model, headlines=False):
    dataset="headlines" if headlines else "examples"
    rows = json.loads((ROOT/"research"/(dataset+".json")).read_text(encoding="utf8"))
    a = load_atlas()
    result = [{"id":row["id"],"input":row["input"],"url":row["url"],"label":row["kind"],
               "source":row["source"],"rule":signal(row["input"])} for row in rows]
    if use_model:
        start = perf_counter()
        with local_model.server() as infer:
            for n, (item,row) in enumerate(zip(result,rows,strict=True),1):
                # No expected labels or rule output go into the request.
                before = perf_counter()
                guess = infer(a["companies"][row["company"]]["name"], row["input"])
                item.update(seconds=round(perf_counter()-before,2),candidate=guess)
                print(f"{n:02d} {row['id']} · {guess.get('kind','退回人工')} · {item['seconds']}s",flush=True)
        elapsed = round(perf_counter()-start,2)
    else:
        elapsed = None
    counts = dict(size=len(rows),rule=sum(t["rule"]==t["label"] for t in result))
    if use_model:
        counts.update(local=sum(t["candidate"].get("kind")==t["label"] for t in result),
                      rejected=sum(t["candidate"]["status"]!="候选" for t in result),elapsed=elapsed)
    name=("model-" if use_model else "rule-")+dataset
    write_json(OUT/(name+".json"),dict(counts=counts,rows=result,version=local_model.PROMPT_VERSION))
    title = "# 本机分类小样 · " + ("Qwen3-4B 与规则" if use_model else "规则")
    md=[title, "",f"共 {counts['size']} 个开发样例，规则分类与预设标签相同的有 {counts['rule']} 个。"]
    if use_model:
        md.append(f"模型经文本检查后有 {counts['local']} 个相同，退回人工 {counts['rejected']} 个。总耗时 {elapsed} 秒，含本机加载与校验。")
    scope = "样本为公开报道标题，未读正文。" if headlines else "样本含厂商标题和根据公开材料整理的短句。"
    md.extend(["",scope+"只核对变化类型，不能据此推断全行业准确率、型号提取或财务判断的可靠性。","",
               "| 材料 | 预设类别 | 规则 | 模型经检查后 |","|---|---|---|---|"])
    for row in result:
        name_label = row["input"].replace("|","｜").replace("\n"," ")
        classified = row["candidate"].get("kind","退回人工") if use_model else "未运行"
        md.append(f"| [{name_label}]({row['url']}) | {row['label']} | {row['rule']} | {classified} |")
    atomic(OUT/(name+".md"),("\n".join(md)+"\n").encode("utf-8-sig"))
    print(counts)
    return counts


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",action="store_true",help="run the downloaded local model")
    p.add_argument("--headlines",action="store_true",help="use the separate set of real, title-only leads")
    args=p.parse_args()
    benchmark(args.model,args.headlines)
