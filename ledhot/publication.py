"""Publication rules shared by the collector, site and rolling archive.

The registry describes how to parse a source. It is not an allow-list for
publishing. New sources require a separate decision here.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
import re
from urllib.parse import urlsplit

from .sources import SOURCES

INTERVAL_HOURS = 8
LATE_HOURS = 12
MISSED_HOURS = 18
CLOCK_SKEW = timedelta(minutes=10)

# Public directory and dated references to original research can remain even
# when the automated index is paused. Do not open a session for a paused source.
DIRECTORY_ONLY = frozenset({
    "inside", "global", "ofweek", "neeq",
    "unilumin", "unilumincn", "mooncell", "macroblock", "avicena", "planar", "cree", "dicolor", "itav",
})
# Generate index labels for secondary reports, never syndicate their headlines.
INDEX_ONLY = frozenset({"brompton", "leyard", "pma"})
# Trade press read by headline and link only. Checked 2027-01-01 for a free,
# non-commercial site: docs/sources.md records the terms and robots of each one.
HEADLINES = frozenset({"hangjia", "professional", "micro", "ssl", "inavate"})
PRIMARY = frozenset({
    "kingcn", "kinglight", "nichia", "aoto", "ledman", "dicolorcn",
    "polar", "novastar", "hynamic", "colorlight", "colorcn", "digibird", "yukit",
    "kystar", "kommander", "huidu", "tricolor", "disclosures", "fedreg",
})
ACTIVE = PRIMARY | HEADLINES | INDEX_ONLY
NO_LINK = ("eastmoney.com", "dfcfw.com", "unilumin.com", "chiponeic.com")
NEEQ_LOOKUP = "https://www.neeq.com.cn/disclosure/announcement.html"
CNINFO_LOOKUP = "https://www.cninfo.com.cn/new/snapshot/companyDetailCn?code="


def freshness(updated: str, now: datetime) -> str:
    try:
        stamp = datetime.fromisoformat(updated)
        if stamp.utcoffset() is None:
            return "invalid"
        age = now - stamp
    except (TypeError, ValueError, OverflowError):
        return "invalid"
    if age < -CLOCK_SKEW:
        return "future"
    if age > timedelta(hours=MISSED_HOURS):
        return "missed"
    return "late" if age > timedelta(hours=LATE_HOURS) else "current"


def allowed_link(url):
    host = urlsplit(url).hostname or ""
    return not any(host == suffix or host.endswith("." + suffix) for suffix in NO_LINK)


def public_rows(rows, notes):
    """Apply the same field policy to new input and to pre-policy history."""
    from .editor import TOPIC_PATTERNS, classify
    from .control import company_ids

    result = []
    for row in rows:
        if row.source not in ACTIVE or not allowed_link(row.url):
            continue
        note = notes.get(row.url, {})
        if row.source in INDEX_ONLY or note.get("indexOnly"):
            title = note.get("title", "")
            if not title:
                if row.title.startswith("资料索引 · "):
                    result.append(row)
                    continue
                tags = [k for k, pattern in TOPIC_PATTERNS.items() if pattern.search(row.title)]
                companies = [SOURCES[k].name for k in company_ids(row) if k in SOURCES]
                models = re.findall(r"\b(?:[A-Za-z]{1,8}-?\d{1,5}[a-zA-Z]{0,4}|COEX|KVM|HDR|AVoIP)\b", row.title)
                labels = dict.fromkeys([*companies[:2], *tags[:3], *models[:3], classify(row.title, row.url)])
                title = "资料索引 · " + " / ".join(labels)
            row = replace(row, title=title)
        result.append(row)
    return result


def public_references(edition):
    """Keep the issuer, period and page when only an issuer lookup is available."""
    atlas = edition["atlas"]
    for report in atlas["reports"]:
        if not allowed_link(report["url"]):
            code = report["code"]
            report.update(lookup=True, url=NEEQ_LOOKUP if code == "874660" else CNINFO_LOOKUP + code)
    for item in edition["events"] + edition["archive"]:
        item["references"] = [ref for ref in item["references"] if allowed_link(ref[1])]
    stories = {e["id"] for e in edition["events"] + edition["archive"]}
    for change in atlas["changes"]:
        if change["story"] and change["story"] not in stories:
            change["story"] = None
    for firm, rec in edition["control"]["directory"].items():
        if firm == "unilumin":
            for key in ("home", "news", "products", "label"):
                rec.pop(key, None)
        if firm == "digibird":
            rec["ir"] = NEEQ_LOOKUP

    def cite(record):
        if isinstance(record, list):
            for value in record:
                cite(value)
        elif isinstance(record, dict):
            url = record.get("url")
            if url and not allowed_link(url):
                if "unilumin.com" in url:
                    record.update(url=CNINFO_LOOKUP + "300232", label="洲明科技 · 发行人资料检索（300232）")
                elif urlsplit(url).hostname == "xinsanban.eastmoney.com":
                    record.update(url=NEEQ_LOOKUP, label="全国股转系统 · 按 874660 和披露日期检索")
                else:
                    raise ValueError("Unexpected restricted citation")
            for value in record.values():
                cite(value)
    cite(atlas)
