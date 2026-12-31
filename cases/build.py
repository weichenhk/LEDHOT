"""Render the school case page to one self-contained HTML file.

Kept apart from ledhot/ and web/ on purpose: nothing here is copied into dist/,
so merging it does not put the page online. The site name lives in site.json.
"""

import base64
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs" / "cases" / "champaign" / "index.html"


def load() -> tuple[dict, dict]:
    return tuple(json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("champaign.json", "site.json"))


def render(case: dict, site: dict) -> str:
    paid = [sum(Decimal(row[fund]) for fund in ("activity", "capital", "tort")) for row in case["payments"]]
    funds = {fund: sum(Decimal(row[fund]) for row in case["payments"]) for fund in ("activity", "capital", "tort")}
    env = Environment(loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["usd"] = lambda n: "${:,}".format(n)
    env.filters["day"] = lambda s: "{0:%B} {0.day}, {0.year}".format(date.fromisoformat(s))
    font = base64.b64encode((HERE / "barlow-condensed-600.woff2").read_bytes()).decode()
    return env.get_template("page.html").render(
        case=case, site=site, src=case["sources"], paid=paid, paid_total=sum(paid), funds=funds, font=font)


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(*load()), encoding="utf-8")
    print(OUT)
