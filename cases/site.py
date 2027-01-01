"""Build the Video Wall Scout site into outputs/site/.

Kept apart from ledhot/ and web/ on purpose: the LEDHOT build does not read this folder,
so merging it puts nothing online. Publishing is a separate step, see README.md.

python -m cases.site            draft: noindex, draft banner, links end in .html
python -m cases.site --public   the version to publish
"""

import base64
import hashlib
import json
import shutil
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cases.free_boards import compare

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs" / "site"
BRAND = HERE / "brand"  # logo-light.svg, favicon.svg and share.png are picked up when present
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
         ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".xml": "application/xml"}
COST, FREE, TARIFF = "high-school-video-scoreboard-cost", "free-school-scoreboards", "video-board-tariffs"

PAGES = [
    {"slug": "index", "template": "home.html", "nav": "", "title": "Video Wall Scout: what school video scoreboards cost, and what the price leaves out",
     "description": "What U.S. school districts paid for video scoreboards, taken from bids, board minutes and check registers, with questions to ask before you sign."},
    {"slug": COST, "template": "champaign.html",
     "toc": {"breakdown": "Price breakdown", "budget": "Budget checklist", "bids": "Two bids", "payments": "Payments", "others": "Other districts", "questions": "Vendor questions", "sources": "Sources"}, "nav": "Cost",
     "title": "High school video scoreboard cost: a $231,925 award, item by item",
     "description": "What one Illinois school district paid for a football video scoreboard system: both bids, what the price covered, what it left out, and what to ask your vendors.",
     "question": "What does a video scoreboard cost?",
     "card": "One Illinois district’s $231,925 award, line by line, and the costs it left out."},
    {"slug": FREE, "template": "free-boards.html",
     "toc": {"offers": "Seven offers", "contracts": "Two contracts", "compare": "Calculator", "table": "Comparison table", "ads": "Ad money", "questions": "Vendor questions", "sources": "Sources"}, "nav": "“Free” boards",
     "title": "Free digital scoreboards for schools: what districts still pay",
     "description": "What a “free” ad-funded scoreboard costs a school district: seven real offers, two contracts compared, a calculator for buying versus signing, and nine questions for the vendor.",
     "question": "Is a “free” scoreboard really free?",
     "card": "Seven districts’ offers, two contracts, and a calculator for signing versus buying."},
    {"slug": TARIFF, "template": "tariffs.html",
     "toc": {"court": "The ruling", "terms": "Seller’s terms", "records": "Records email", "arena": "One arena’s refund", "orders": "School orders", "before": "Before you sign", "sources": "Sources"}, "nav": "Tariffs",
     "title": "Tariff charge on a school video board: what to check first",
     "description": "For school business offices charged for tariffs on a video board: which tariffs were ruled unlawful, who gets refunds, contract deadlines, and a records request to copy.",
     "question": "Were you charged for tariffs?",
     "card": "Four things to check before you write to the seller, and an email that asks for records.",
     "disclaimer": "This is general information, not legal or customs advice."},
    {"slug": "about", "template": "about.html", "nav": "How we check", "title": "How Video Wall Scout checks school scoreboard prices",
     "description": "Where the numbers on Video Wall Scout come from, what the price labels mean, and what the site counts about visits."},
    {"slug": "404", "template": "404.html", "nav": "", "title": "Page not found",
     "description": "This page does not exist on Video Wall Scout."},
]


def read(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def brand() -> set[str]:
    return {path.name for path in BRAND.glob("*")} if BRAND.is_dir() else set()


def champaign() -> dict:
    case = read("champaign.json")
    names = ("activity", "capital", "tort")
    paid = [sum(Decimal(row[name]) for name in names) for row in case["payments"]]
    funds = {name: sum(Decimal(row[name]) for row in case["payments"]) for name in names}
    return {"case": case, "src": case["sources"], "paid": paid, "paid_total": sum(paid), "funds": funds}


def free_boards() -> dict:
    data = read("free-boards.json")
    return {"d": data, "ex": data["example"], "r": compare(data["example"]), "src": data["sources"]}


DATA = {"index": champaign, COST: champaign, FREE: free_boards}


def render(slug: str, site: dict) -> str:
    env = Environment(loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["usd"] = lambda n: f"${n:,}" if isinstance(n, int) or n != int(n) else f"${n:,.0f}"
    env.filters["num"] = "{:,}".format
    env.filters["day"] = lambda s: "{0:%B} {0.day}, {0.year}".format(date.fromisoformat(s))

    def href(target: str) -> str:
        if site["public"]:
            return "/" if target == "index" else f"/{target}"
        return f"{target}.html"

    page = {"question": "", "card": "", "toc": {}, "disclaimer": ""} | next(p for p in PAGES if p["slug"] == slug)
    return env.get_template(page["template"]).render(
        site=site, page=page, pages=[{"card": ""} | p for p in PAGES], href=href, root="/" if site["public"] else "", brand=brand(),
        links={"cost": href(COST), "free": href(FREE), "tariff": href(TARIFF)}, **DATA.get(slug, dict)())


def build(site: dict, out: Path = OUT) -> None:
    if site["public"] and not site["email"]:
        raise SystemExit("Add a working contact email to site.json before building the public site.")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for page in PAGES:
        (out / f"{page['slug']}.html").write_text(render(page["slug"], site), encoding="utf-8")
    for path in [HERE / "style.css", HERE / "libre-franklin.woff2", HERE / "source-serif-4.woff2", *BRAND.glob("*")]:
        shutil.copy(path, out / path.name)
    if site["public"]:
        urls = [site["url"] + ("/" if p["slug"] == "index" else f"/{p['slug']}") for p in PAGES if p["slug"] != "404"]
        (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                         + "".join(f"<url><loc>{url}</loc></url>\n" for url in urls) + "</urlset>\n", encoding="utf-8")
        (out / "robots.txt").write_text(f"User-agent: *\nDisallow: /api/\n\nSitemap: {site['url']}/sitemap.xml\n", encoding="utf-8")
    else:
        (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")


def bundle(out: Path, target: Path) -> None:
    """Write every file of a public build into one module, so the Worker needs no separate upload."""
    files = {}
    for path in sorted(out.iterdir()):
        name = path.stem if path.suffix == ".html" else path.name
        data = path.read_bytes()
        files["404" if name == "404" else "/" if name == "index" else f"/{name}"] = {
            "type": TYPES[path.suffix], "tag": hashlib.sha256(data).hexdigest()[:16], "body": base64.b64encode(data).decode()}
    target.write_text("export default " + json.dumps(files) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    public = "--public" in sys.argv[1:]
    build(read("site.json") | ({"public": True} if public else {}))
    if public:
        bundle(OUT, HERE / "worker" / "files.js")
    print(OUT)
