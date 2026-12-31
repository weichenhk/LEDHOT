"""Render the draft page on ad-funded ("free") school scoreboards.

Like cases.build, this writes only to outputs/ and is not part of the public site.
Run: python -m cases.free_boards
"""

import base64
import json
from datetime import date

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cases.build import HERE

OUT = HERE.parent / "outputs" / "cases" / "free-boards" / "index.html"


def load() -> tuple[dict, dict]:
    return tuple(json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("free-boards.json", "site.json"))


def compare(ex: dict, sales: float | None = None) -> dict:
    """Net cost of a vendor-owned, ad-funded board and of buying one, over the deal's term.

    The page's script holds the same sums; the tests run both on the same inputs.
    `even` is the yearly ad sales at which the two cost the same, or None if no level does.
    """
    sales = ex["sales"] if sales is None else sales
    years = ex["years"]
    paid = max(years - ex["start"] + 1, 0) * ex["share"] / 100
    deal0 = ex["site"] + ex["software"] * years
    own0 = ex["price"] + ex["site"] + (ex["own_software"] + ex["own_running"]) * years
    gap, slope = own0 - deal0, years - paid
    return {"deal0": deal0, "own0": own0, "deal": deal0 - sales * paid, "own": own0 - sales * years,
            "even": gap / slope if slope > 0 and gap > 0 else None}


def render(data: dict, site: dict) -> str:
    env = Environment(loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["usd"] = lambda n: "${:,.0f}".format(n)
    env.filters["num"] = "{:,}".format
    env.filters["day"] = lambda s: "{0:%B} {0.day}, {0.year}".format(date.fromisoformat(s))
    return env.get_template("free-boards.html").render(
        d=data, ex=data["example"], r=compare(data["example"]), site=site, src=data["sources"],
        font=base64.b64encode((HERE / "barlow-condensed-600.woff2").read_bytes()).decode())


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(*load()), encoding="utf-8")
    print(OUT)
