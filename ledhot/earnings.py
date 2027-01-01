"""A few plain-language points about listed companies, tied to filed totals."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from .atlas import need, valid_link

PATH = Path(__file__).resolve().parent.parent / "data" / "earnings.json"


def growth(current, prior):
    """Percentage change as the filings print it, on the absolute prior value."""
    current, prior = Decimal(str(current)), Decimal(str(prior))
    return (current - prior) / abs(prior) * 100


def margin(revenue, cost):
    return round(float((1 - Decimal(str(cost)) / Decimal(str(revenue))) * 100), 1)


def earnings(atlas: dict, path: Path = PATH) -> dict:
    """Recompute every rate shown, so prose cannot drift away from the filing."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    reports = {r["id"]: r for r in atlas["reports"]}
    for trend in raw["trends"]:
        need(trend["title"] and trend["text"], "Empty earnings trend")
        need(trend["en"]["title"] and trend["en"]["text"] and
             bool(trend["en"].get("inference")) == bool(trend.get("inference")) and
             len(trend["en"].get("sources", [])) == len(trend.get("sources", [])), "English trend is incomplete")
        for label, url in trend.get("sources", []):
            need(label, "Unlabelled trend source")
            valid_link(url)
    rows = []
    for item in raw["companies"]:
        name = item["company"]
        report = reports.get(item["report"])
        need(report and report["company"] == name and report["periodEnd"] == raw["periodEnd"],
             f"Earnings note without its filing: {name}")
        need(0 < len(item["take"]) <= 24 and 0 < len(item["why"]) <= 90, f"Earnings note is too long: {name}")
        need(item["pages"] and all(1 <= p <= report["pages"] for p in item["pages"]), f"Bad filing page: {name}")
        english = item["en"]
        need(all(english.get(k) for k in ("name", "role", "take", "why")) and
             bool(english.get("inference")) == bool(item.get("inference")), f"English text is incomplete: {name}")
        for current, prior, rate in ((report["total"], item["revenuePrior"], report["yoy"]),
                                     (item["profit"], item["profitPrior"], item["profitYoy"])):
            need(abs(growth(current, prior) - Decimal(str(rate))) <= Decimal(".011"), f"Rate does not reconcile: {name}")
        rows.append({
            **{k: item[k] for k in ("company", "report", "role", "take", "why", "pages", "profit", "profitPrior",
                                    "profitYoy", "quarterProfit", "quarterYoy")},
            "inference": item.get("inference", ""), "en": english,
            "revenue": report["total"], "revenueYoy": report["yoy"], "url": report["url"],
            "published": report["published"],
            "margin": margin(report["total"], item["cost"]),
            "marginPrior": margin(item["revenuePrior"], item["costPrior"]),
        })
    need(len({r["company"] for r in rows}) == len(rows), "Duplicate earnings company")
    return {**{k: raw[k] for k in ("period", "periodEnd", "reviewed", "next", "next_en", "trends")}, "companies": rows}
