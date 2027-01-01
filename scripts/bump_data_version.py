#!/usr/bin/env python3
"""Tell the apps the hotel list has changed. They download it again only when data/data-version.json has a new value.

The full build writes that value itself. Anything that changes the built files by hand (a hotel added without a rebuild, new
prices) must run this, or phones keep the list they have (found on 1 Jan 2027: the value was from 30 December)."""
import datetime
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def bump() -> str:
    h = hashlib.sha1()
    for name in ("app-tables.json", "stayodds-directory.json", "app-photos.json"):
        h.update((DATA / name).read_bytes())
    v, p = h.hexdigest()[:16], DATA / "data-version.json"
    if json.loads(p.read_text())["v"] != v:
        p.write_text(json.dumps({"v": v, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}), encoding="utf-8")
    return v


if __name__ == "__main__":
    print(bump())
