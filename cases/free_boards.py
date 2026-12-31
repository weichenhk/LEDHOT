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


def break_even(price: float, years: float, share: float) -> float:
    """Yearly ad sales at which buying a board costs the same as the vendor-owned deal.

    Site work and software are paid either way, so they cancel out. Assumes the same
    sponsors in both cases, with the vendor paying `share` percent on them.
    """
    return price / years / (1 - share / 100)


def render(data: dict, site: dict) -> str:
    env = Environment(loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["usd"] = lambda n: "${:,.0f}".format(n)
    env.filters["day"] = lambda s: "{0:%B} {0.day}, {0.year}".format(date.fromisoformat(s))
    ex = data["example"]
    return env.get_template("free-boards.html").render(
        d=data, ex=ex, site=site, src=data["sources"],
        district=ex["site"] + ex["software"] * ex["years"],
        even=break_even(ex["price"], ex["years"], ex["share"]),
        font=base64.b64encode((HERE / "barlow-condensed-600.woff2").read_bytes()).decode())


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(*load()), encoding="utf-8")
    print(OUT)
