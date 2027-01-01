#!/usr/bin/env python3
"""How guests' own scores are spread at each hotel, from the free hotel feed: a 7 because everyone found it fine is not
a 7 because half loved it and half hated it (a reader's question, 1 Jan 2027).

Only scores from guests who booked through the feed (source "nuitee"); Tripadvisor's reviews are left out. Hotels whose
feed link is known to be another hotel are skipped (data/live-rate-coverage.json). Ids come from data/app-tables.json,
never the database. Nothing about the guests is kept, only counts.

Writes data/guest-spread.json: {hotel id: [scores counted, gave 9 or 10, gave 6 to 8.9, gave under 6]}
Env: NUITEE_API_KEY
"""
import json, os, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_250_hotels import nuitee_get  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
LEAST = 30  # fewer than this says little


def spread(scores):
    top, low = sum(s >= 9 for s in scores), sum(s < 6 for s in scores)
    return [len(scores), top, len(scores) - top - low, low]


def main() -> int:
    key = os.environ["NUITEE_API_KEY"]
    blocked = set(json.loads((DATA / "live-rate-coverage.json").read_text())["blockLiveRates"])
    todo = [(p["id"], p["nuitee_hotel_id"]) for p in json.loads((DATA / "app-tables.json").read_text())["properties"]
            if p.get("nuitee_hotel_id") and p["id"] not in blocked]
    out = DATA / "guest-spread.json"
    had = json.loads(out.read_text()) if out.exists() else {}
    asked = {"answered": 0, "failed": 0}

    def work(t):
        res = nuitee_get(f"/v3.0/data/reviews?hotelId={urllib.parse.quote(t[1])}&limit=1000&timeout=15", key)
        if res is None:
            asked["failed"] += 1
            return t[0], had.get(t[0])  # no answer today: keep what we had
        asked["answered"] += 1
        s = [float(r["averageScore"]) for r in res.get("data") or []
             if r.get("source") == "nuitee" and isinstance(r.get("averageScore"), (int, float)) and 0 < r["averageScore"] <= 10]
        return t[0], spread(s) if len(s) >= LEAST else None

    with ThreadPoolExecutor(8) as ex:
        got = {i: v for i, v in ex.map(work, todo) if v}
    print(f"{len(todo)} hotels asked, {asked}, {len(got)} with {LEAST}+ scores")
    if asked["failed"] > len(todo) / 4:
        print("Too many gave no answer: nothing written")
        return 1
    out.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(got[k])}" for k in sorted(got)) + "\n}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
