"""Seal an LEDHOT release, then check that exact release before advancing history.

Only uses the standard library. Never executes downloaded files. The secondary
host serves the same public files and has its own noindex response header.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tarfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_SIZE = 25 * 1024**2
MARKERS = ("api/v1.json", "api/atlas.json", "index.html", "en/index.html",
           "guides/novalct-screen-configuration/index.html", "led-wall-quote.xlsx",
           "sitemap.xml", "feed.xml", "app.js", "guides.js", "picker.js", "picker.css")
MIRROR_HOST = re.compile(r"ledhot-static\.[a-z0-9-]+\.workers\.dev")
HEADERS = "/*\n  X-Robots-Tag: noindex, nofollow\n  X-Content-Type-Options: nosniff\n"
ALLOWED = re.compile(
    r"(?:\.nojekyll|robots\.txt|sitemap\.xml|led-wall-(?:quote\.xlsx|rfq\.txt)|"
    r"api/(?:v1|atlas)\.json|(?:[a-z0-9_-]+/)*[a-z0-9_-]+\.xml|"
    r"(?:(?:column|en|guides)(?:/[a-z0-9-]+)?/)?index\.html|"
    r"(?:app|pro|atlas|picker|guides|style)\.(?:js|css)|logo\.svg|matrix(?:-[23])?\.webp|"
    r"social\.png|share/[a-z0-9_-]+\.png)")


def digest(buf):
    return sha256(buf).hexdigest()


def required(test, msg):
    if not test:
        raise ValueError(msg)


def base_url(url, mirror=False):
    parts = urlsplit(url)
    required(parts.scheme == "https" and parts.hostname == parts.netloc and
             not parts.query and not parts.fragment and ".." not in parts.path,
             "Invalid site address")
    if mirror:
        required(MIRROR_HOST.fullmatch(parts.hostname) and parts.path in ("", "/"),
                 "Wrong secondary Worker")
    return url.rstrip("/") + "/"


def manifest(folder):
    files = {}
    for p in sorted(folder.rglob("*")):
        name = p.relative_to(folder).as_posix()
        required(not p.is_symlink(), f"Symlink in release: {name}")
        if p.is_dir():
            continue
        required(p.is_file() and ALLOWED.fullmatch(name), f"Unexpected file: {name}")
        required(p.stat().st_size <= MAX_SIZE, f"Asset too large: {name}")
        if name != ".nojekyll":
            files[name] = digest(p.read_bytes())
    required(set(MARKERS) <= files.keys() and len(files) <= 19_998, "Incomplete or oversized site")
    return files


def seal(folder, cache):
    data = json.loads((folder/"api/v1.json").read_bytes())
    run = os.environ["GITHUB_RUN_ID"]
    expected = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run}"
    required(not data["offline"] and data["publication"]["run"] == expected, "Wrong release")
    history = {p: digest((cache/p).read_bytes()) for p in ("reports.json", "catalog.json")}
    rows = json.loads((cache/"reports.json").read_bytes())
    public = [r for e in data["events"]+data["archive"] for r in e["reports"]]
    by_url = lambda entries: {r["url"]: r for r in entries}
    required(len(rows) == len(public) and by_url(rows) == by_url(public), "History differs from site")
    catalog = json.loads((cache/"catalog.json").read_bytes())
    required(all(c["values"] == catalog.get(c["id"], {}).get("values", [])
                 for c in data["control"]["catalogs"]), "Catalog mismatch")
    entry = dict(site=base_url(data["site"]), run=run, updated=data["updated"], history=history,
                 files=manifest(folder), base=(cache/"base").read_text().strip())
    (cache/"release.json").write_text(json.dumps(entry, sort_keys=True), encoding="utf8")
    print(f"Sealed {len(entry['files'])} files, {len(rows)} records, run {run}, {entry['updated']}")


def read_seal(cache):
    entry = json.loads((cache/"release.json").read_bytes())
    required(entry["run"] == os.environ["GITHUB_RUN_ID"], "Run mismatch")
    for name in ("reports.json", "catalog.json"):
        required(digest((cache/name).read_bytes()) == entry["history"][name], "History digest mismatch")
    return entry


def unpack(archive, folder, entry):
    """Only materialize regular files from the trusted build's allow-list."""
    folder.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, mode="r:*") as package:
        for member in package:
            if member.isdir():
                continue
            name = member.name.removeprefix("./")
            if name == ".nojekyll":
                continue
            required(member.isfile() and member.size <= MAX_SIZE and ALLOWED.fullmatch(name)
                     and name in entry["files"], "Unexpected page artifact entry")
            dest = folder/name
            dest.parent.mkdir(exist_ok=True, parents=True)
            with dest.open("xb") as out:
                out.write(package.extractfile(member).read())
    required(manifest(folder) == entry["files"], "Artifact content differs from release")
    (folder/"_headers").write_text(HEADERS, encoding="utf8", newline="\n")


def check_output(entry, output=Path(".cloudflare/output/v1")):
    """Verify the generated definition before exposing any deployment credential."""
    config = json.loads((output/"config.json").read_bytes())
    required(config.get("producer", {}).get("name") == "cf" and
             config.get("buildContext") == {"isPreview": False}, "Unexpected build context")
    required({p.name for p in (output/"workers").iterdir()} == {"default"}, "Unexpected Worker")
    worker = output/"workers/default"
    definition = json.loads((worker/"worker.config.json").read_bytes())
    required(definition == dict(name="ledhot-static",compatibilityDate="2026-12-01",
                                 assets=dict(htmlHandling="auto-trailing-slash",notFoundHandling="none"),
                                 workersDev=True,previewUrls=False), "Not the approved asset-only Worker")
    assets = worker/"assets"
    expected = {**entry["files"], "_headers":digest(HEADERS.encode())}
    actual = {p.relative_to(assets).as_posix():digest(p.read_bytes()) for p in assets.rglob("*")
              if p.is_file() and p.name != ".nojekyll"}
    required(actual == expected, "Wrong site or missing secondary noindex header")
    print("Verified one static Worker, no script, bindings, schedules, custom routes or extra assets.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def check(entry, mirror="", retries=6):
    base = base_url(mirror, True) if mirror else base_url(entry["site"])
    required(not mirror or base != entry["site"], "Duplicate destination")

    def verify(name):
        path = name.removesuffix("index.html") if name.endswith("/index.html") or name == "index.html" else name
        address = base + path + "?edition=" + entry["run"]
        request = Request(address, headers={"User-Agent":"LEDHOT/1.0 publication check",
                                             "Cache-Control":"no-cache","Accept-Encoding":"identity"})
        with build_opener(NoRedirect).open(request, timeout=12) as resp:
            required(resp.status == 200 and digest(resp.read(MAX_SIZE + 1)) == entry["files"][name],
                     f"Content mismatch: {name}")
            noindex = "noindex" in resp.headers.get("X-Robots-Tag", "").lower()
            required(noindex == bool(mirror), f"Wrong indexing policy: {name}")
    pending = set(MARKERS)
    failures = {}
    for attempt in range(retries):
        with ThreadPoolExecutor(max_workers=4) as pool:
            for name, job in [(n, pool.submit(verify,n)) for n in sorted(pending)]:
                try:
                    job.result()
                    pending.remove(name)
                except (OSError, URLError, ValueError) as exc:
                    failures[name] = str(exc)[:140]
        if not pending:
            print(f"Verified {base} run {entry['run']} at {entry['updated']}: {len(MARKERS)} matching assets")
            return
        if attempt + 1 < retries:
            time.sleep(min(5 * (attempt+1), 20))
    raise RuntimeError("Release not verified: " + str({n:failures[n] for n in pending}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["seal", "verify", "unpack", "check-output", "verify-mirror"])
    p.add_argument("--cache", default=Path(".cache"), type=Path)
    p.add_argument("--dist", default=Path("dist"), type=Path)
    p.add_argument("--tar", default=Path("artifact.tar"), type=Path)
    args = p.parse_args()
    if args.action == "seal":
        seal(args.dist, args.cache)
    else:
        release = read_seal(args.cache)
        if args.action == "unpack":
            unpack(args.tar, args.dist, release)
        elif args.action == "check-output":
            check_output(release)
        elif args.action == "verify-mirror":
            url = base_url(os.environ["LEDHOT_CF_URL"], True)
            check(release, url)
        else:
            check(release)
