#!/usr/bin/env python3
"""Free, read only: how guests' own scores are spread for a few hotels (did everyone think it fine, or did half love it
and half hate it). Ids come from data/app-tables.json, never the database. Prints only; writes nothing.

Env: NUITEE_API_KEY, N (how many hotels)
"""
import collections, json, os, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_250_hotels import nuitee_get  # noqa: E402

key = os.environ["NUITEE_API_KEY"]
props = [p for p in json.loads((Path(__file__).resolve().parent.parent / "data/app-tables.json").read_text())["properties"] if p.get("nuitee_hotel_id")]
n = int(os.environ.get("N") or 60)
pick = props[:: max(1, len(props) // n)][:n]


def one(p):
    res = nuitee_get(f"/v3.0/data/reviews?hotelId={urllib.parse.quote(p['nuitee_hotel_id'])}&limit=1000&timeout=30", key) or {}
    return p["id"], [(str(r.get("source")), float(r["averageScore"])) for r in res.get("data") or []
                     if isinstance(r.get("averageScore"), (int, float)) and 0 < r["averageScore"] <= 10]


with ThreadPoolExecutor(4) as ex:
    for pid, rows in ex.map(one, pick):
        s = [x for _, x in rows]
        if not s:
            print("SPREAD", pid, 0)
            continue
        pc = lambda f: round(100 * sum(map(f, s)) / len(s))
        print("SPREAD", pid, len(s), f"avg={sum(s) / len(s):.1f}", f"loved9+={pc(lambda x: x >= 9)}%", f"mid={pc(lambda x: 5 < x < 9)}%",
              f"poor<=5={pc(lambda x: x <= 5)}%", dict(collections.Counter(a for a, _ in rows)))
