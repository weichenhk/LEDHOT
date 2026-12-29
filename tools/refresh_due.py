"""Decide whether this eight-hour slot needs an update, using only public state."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ledhot.publication import INTERVAL_HOURS

SLOT_SECONDS = INTERVAL_HOURS * 3600
# Match 04:37, 12:37, 20:37 UTC in publish.yml.
OFFSET = 4 * 3600 + 37 * 60


def slot(stamp):
    return (int(stamp.timestamp()) - OFFSET) // SLOT_SECONDS

BJT = timezone(timedelta(hours=8))


def due(now: datetime, last: dict | None) -> bool:
    """Never suppress a build because of a missing, broken or future edition."""
    if not last or not isinstance(last, dict) or last.get("offline") is not False:
        return True
    try:
        stamp = datetime.fromisoformat(last["updated"])
        if stamp.utcoffset() is None or stamp > now:
            return True
        return slot(stamp) != slot(now)
    except (KeyError, TypeError, ValueError, OverflowError):
        return True


def latest(now: datetime) -> dict | None:
    owner, name = os.environ["GITHUB_REPOSITORY"].split("/")
    site = os.environ.get("SITE_URL") or (
        f"https://{owner.lower()}.github.io/" + ("" if name.lower() == owner.lower()+".github.io" else name+"/"))
    if urlsplit(site).scheme != "https":
        return None
    url = site.rstrip("/") + "/api/v1.json?edition=" + str(int(now.timestamp()))
    request = Request(url, headers={"User-Agent": "LEDHOT publication check", "Cache-Control": "no-cache"})
    try:
        with urlopen(request, timeout=15) as res:
            return json.loads(res.read(6_000_000))
    except (URLError, TimeoutError, OSError, ValueError, UnicodeError) as err:
        print(f"Public timestamp unavailable ({type(err).__name__}). Allowing a full refresh.")
        return None


def main():
    now = datetime.now(BJT)
    event = os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch")
    last = latest(now) if event == "schedule" else None
    refresh = event != "schedule" or os.environ.get("GITHUB_RUN_ATTEMPT","1") != "1" or due(now, last)
    result = str(refresh).lower()
    start = datetime.fromtimestamp(slot(now) * SLOT_SECONDS + OFFSET, BJT)
    print(f"{event}: slot {start.isoformat()}, publish={result}")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as stream:
            stream.write(f"publish={result}\n")


if __name__ == "__main__":
    main()
