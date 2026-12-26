"""Decide whether this two-hour slot needs an update, using only public state."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SLOT_SECONDS = 2 * 60 * 60
BJT = timezone(timedelta(hours=8))


def due(now: datetime, last: dict | None) -> bool:
    """Never suppress a build because of a missing, broken or future edition."""
    if not last or not isinstance(last, dict) or last.get("offline") is not False:
        return True
    try:
        stamp = datetime.fromisoformat(last["updated"])
        if stamp.utcoffset() is None or stamp > now:
            return True
        return int(stamp.timestamp()) // SLOT_SECONDS != int(now.timestamp()) // SLOT_SECONDS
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
    refresh = event != "schedule" or due(now, last)
    result = str(refresh).lower()
    start = now.replace(hour=now.hour // 2 * 2,minute=0,second=0,microsecond=0)
    print(f"{event}: slot {start.isoformat()}, publish={result}")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as stream:
            stream.write(f"publish={result}\n")


if __name__ == "__main__":
    main()
