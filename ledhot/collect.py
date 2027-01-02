"""Fetch only registered endpoints, at most one request at a time per host."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import partial
from urllib.robotparser import RobotFileParser

import requests
from lxml import etree

from .catalog import CHANNELS, read_values
from .editor import EXCLUDED, relevant
from .sources import BJT, RETENTION, SOURCES, Report, parse
from .pro_sources import brompton_reports
from .publication import ACTIVE

USER_AGENT = "LEDHOT/1.0 (+https://github.com/ledhot/ledhot.github.io; news index)"
MAX_BYTES = 2_000_000


def download(session: requests.Session, url: str, *, robots=False) -> bytes:
    # Do not forward requests to hosts selected by a redirect.
    for attempt in range(3):
        try:
            # A slow rules page should not lose every source on this host. Give the final
            # attempt a larger read window, never skip robots or follow a redirect.
            timeout = (12, 26) if robots and attempt == 2 else (6, 14)
            with session.get(url, timeout=timeout, stream=True, allow_redirects=False) as res:
                if robots and res.status_code in (404, 410):
                    return b""
                if res.status_code in (502, 503, 504) and attempt == 0 and not res.headers.get("Retry-After"):
                    time.sleep(3)
                    continue
                if res.status_code != 200:
                    raise ValueError(f"HTTP {res.status_code}")
                buf = bytearray()
                for part in res.iter_content(32768):
                    buf.extend(part)
                    if len(buf) > MAX_BYTES:
                        raise ValueError("size limit")
                return bytes(buf)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 2:
                raise
            time.sleep(2 + attempt * 4)
    raise RuntimeError("unreachable")


def failure(exc: Exception) -> str:
    if isinstance(exc, requests.RequestException):
        return type(exc).__name__
    if isinstance(exc, etree.LxmlError):
        return "invalid markup"
    # Only short, locally generated reason strings go into the build log.
    return str(exc)[:50]


def missing_page(head: bytes) -> bool:
    """Some sites return 200 with a local error template."""
    title = re.search(rb"<title[^>]*>(.*?)</title>", head, re.I | re.S)
    return bool(title and re.search(r"^\s*(?:404\b|not found\b|页面不存在|找不到页面)",
                                    title[1].decode("utf-8", "ignore"), re.I))


def verify_ssl_list(session, rows, known, rules, delay):
    # This publisher has returned HTTP 200 with a "404 Not Found" title.
    # Probe only new, eligible article paths, never a general feed-supplied URL.
    start = (datetime.now(BJT).date() - timedelta(days=RETENTION - 1)).isoformat()
    removed = set()
    budget = 8
    for row in rows:
        if not budget:
            break
        if row.url in known or row.url in EXCLUDED or row.day < start or not relevant(row):
            continue
        if not re.fullmatch(r"https://www\.china-led\.net/news/\d{6}/\d{2}/\d+\.html", row.url):
            continue
        if not rules.can_fetch(USER_AGENT, row.url):
            continue
        budget -= 1
        time.sleep(delay)
        try:
            with session.get(row.url, timeout=(4, 7), stream=True, allow_redirects=False) as res:
                if res.status_code in (403, 429):
                    break
                if res.status_code in (404, 410) or (res.status_code == 200 and
                        missing_page(next(res.iter_content(32768), b""))):
                    removed.add(row.url)
                    print(f"Skipped missing article {row.url}", flush=True)
        except requests.RequestException:
            break  # Missing evidence is not proof of a dead URL.
    return [r for r in rows if r.url not in removed]


def collect_source(key: str, *, known=None) -> tuple[list[Report], dict, dict]:
    known = known or {}
    source = SOURCES[key]
    rows, errors = [], []
    count = 0
    samples = {}
    paths = dict((path, adapter) for adapter, path in source.pages)
    watches = {k: c for k, c in CHANNELS.items() if c.source == key}
    for channel in watches.values():
        paths.setdefault(channel.path, None)
    if key not in ACTIVE:
        return [], dict(status="paused", checked=0, total=len(paths)), {}
    with requests.Session() as session:
        session.trust_env = False
        # The index needs no credentials. Honor standard proxy variables without
        # loading a machine's .netrc (which could send credentials to a host).
        session.proxies.update(requests.utils.get_environ_proxies(source.origin))
        session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/rss+xml,application/xml,text/html,*/*;q=0.4"})
        try:
            rules = RobotFileParser()
            raw = download(session, source.origin + "/robots.txt", robots=True).decode("utf-8-sig", "replace")
            if re.search(r"<(?:!doctype\s+html|html\b)", raw[:1024], re.I):
                raise ValueError("HTML instead of robots.txt")
            rules.parse(raw.splitlines())
            delay = rules.crawl_delay(USER_AGENT) or 1
            if delay > 30:
                raise ValueError("crawl delay exceeds budget")
            for path, adapter in paths.items():
                url = source.origin + path
                if not rules.can_fetch(USER_AGENT, url):
                    errors.append(f"{path} robots disallow")
                    continue
                time.sleep(delay)
                try:
                    payload = download(session, url)
                    for name, channel in watches.items():
                        if channel.path == path:
                            try:
                                samples[name] = read_values(name, payload)
                            except (ValueError, etree.LxmlError):
                                errors.append(f"{name} catalogue not available")
                    if adapter:
                        if adapter == "brompton":
                            def detail(url):
                                if not rules.can_fetch(USER_AGENT, url):
                                    return None
                                time.sleep(delay)
                                return download(session, url)
                            batch = brompton_reports(payload, known, detail)
                        else:
                            batch = parse(key, adapter, payload)
                        if key == "ssl":
                            batch = verify_ssl_list(session, batch, known, rules, delay)
                        rows.extend(batch)
                    count += 1
                except (ValueError, requests.RequestException, etree.LxmlError) as exc:
                    errors.append(f"{path} {failure(exc)}")
                    if str(exc) in {"HTTP 403", "HTTP 429"}:
                        break
        except (ValueError, requests.RequestException, etree.LxmlError) as exc:
            errors.append("robots " + failure(exc))

    state = "ok" if count == len(paths) and not errors else ("partial" if count else "error")
    print(f"{key}: {count}/{len(paths)} endpoints, {len(rows)} entries", flush=True)
    for message in errors:
        print(f"  {key}: {message}", flush=True)
    return rows, dict(status=state, checked=count, total=len(paths)), samples


def collect(previous=()) -> tuple[list[Report], dict, dict]:
    rows, states, samples = [], {}, {}
    read = partial(collect_source, known={r.url: r for r in previous})
    with ThreadPoolExecutor(max_workers=5) as pool:
        for key, (batch, state, entries) in zip(SOURCES, pool.map(read, SOURCES), strict=True):
            rows += batch
            states[key] = state
            samples.update(entries)
    return rows, states, samples
