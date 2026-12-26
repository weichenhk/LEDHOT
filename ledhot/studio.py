"""Build the editorial workbench. Main-site builds pass no private material."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "column"


def read_questions(path: Path = TEMPLATE / "questions.json") -> list[dict]:
    records = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for item in records:
        if item["id"] in seen or urlsplit(item["url"]).scheme != "https":
            raise ValueError("Duplicate question or invalid evidence URL")
        if any(not item.get(k) for k in ("question", "role", "kind", "evidence", "limit", "tool", "source", "checked")):
            raise ValueError("Incomplete evidence")
        seen.add(item["id"])
    return records


def render_studio(data: dict, output: Path, *, private=False, drafts=(), workbook="") -> None:
    if (drafts or workbook) and not private:
        raise ValueError("Public build must not include author material")
    if private and (ROOT / "dist") in [output.resolve(), *output.resolve().parents]:
        raise ValueError("Private drafts cannot go into the publication tree")
    js = (TEMPLATE / "studio.js").read_text(encoding="utf-8")
    css = (TEMPLATE / "studio.css").read_text(encoding="utf-8")
    questions = read_questions()
    valid_desks = set(data["desks"])
    if any(item["desk"] not in valid_desks for item in questions):
        raise ValueError("A reader problem points to an unknown desk")
    figures = {}
    for draft in drafts:
        name = draft.get("image")
        if not name:
            continue
        image = (output.parent / name).resolve()
        if image.parent != output.parent.resolve() or image.suffix.lower() != ".png":
            raise ValueError("Only companion PNGs in the output folder are supported")
        raw = image.read_bytes()
        if not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) > 3_000_000:
            raise ValueError("Expected a PNG under 3 MB")
        figures[name] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    payload = dict(atlas=data.get("atlas"), figures=figures, site=data["site"], survey=data.get("survey",""), private=private, workbook=workbook,
                   edition=data["updated"], questions=questions, drafts=list(drafts),
                   topics=data["desks"], brands=data["control"]["brands"],
                   sources={s["id"]:s["name"] for s in data["sources"]},
                   articles=data["events"] + data["archive"])
    embedded = json.dumps(payload, ensure_ascii=False, separators=(",",":")).replace("<", "\\u003c")
    digest = base64.b64encode(hashlib.sha256(js.encode("utf8")).digest()).decode()
    origins = " ".join("https://" + urlsplit(address).hostname for address in [data["site"], data.get("survey")] if address)
    if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.:-/ " for c in origins):
        raise ValueError("Unexpected connection target")
    page = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    page = page.replace("__CSP_HASH__",digest).replace("__ORIGINS__",origins)
    page = page.replace("/*CSS*/", css).replace("/*APP*/",js).replace("/*DATA*/",embedded)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(page, encoding="utf-8",newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition",type=Path,default=ROOT/"dist"/"api"/"v1.json")
    parser.add_argument("--drafts",type=Path,default=ROOT/"editorial-private"/"drafts")
    parser.add_argument("--output",type=Path,default=ROOT/"column-work"/"LEDHOT-专栏工作台.html")
    parser.add_argument("--workbook",type=Path)
    args=parser.parse_args()
    data=json.loads(args.edition.read_text(encoding="utf8"))
    index=args.drafts/"index.json"
    manifest=json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
    items=[]
    for path in sorted(args.drafts.glob("*.md")):
        text=path.read_text(encoding="utf-8-sig")
        if not text.startswith("# "):
            raise ValueError(f"{path.name}: start with a Markdown title")
        meta=manifest.get(path.name,{})
        items.append(dict(name=path.name, markdown=text, **meta))
    workbook=""
    if args.workbook:
        if args.workbook.resolve().parent != args.output.resolve().parent or not args.workbook.is_file():
            raise ValueError("Place the companion workbook next to the workbench")
        workbook=args.workbook.name
    render_studio(data,args.output,private=True,drafts=items,workbook=workbook)
    print(f"Local editorial desk generated with {len(items)} articles and {len(read_questions())} evidence cards.")


if __name__=="__main__":
    main()
