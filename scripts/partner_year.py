#!/usr/bin/env python3
"""A year of WhataHotel! partner rates: one two-night stay a month for each hotel that has a year of ordinary prices.
Goes through our own whatahotel-rates function (read only, the key stays there). Saves every answer as it comes, so it can
be stopped and started again. Slows down when answers fail and stops by itself if they keep failing.
  python3 scripts/partner_year.py OUT.jsonl [threads] [SLUGS.txt]   SLUGS.txt: only these hotels, with or without a year of prices"""
import json, sys, threading, time, urllib.parse, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
FN = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/whatahotel-rates?"
out = Path(sys.argv[1]); threads = int(sys.argv[2]) if len(sys.argv) > 2 else 8
ids = json.loads((DATA / "whatahotel-ids.json").read_text())
names = json.loads((DATA / "whatahotel-names.json").read_text())  # what WhataHotel! calls a hotel, where our name finds nothing
year = json.loads((DATA / "price-year.json").read_text())["h"]
props = {p["id"]: p for p in json.loads((DATA / "app-tables.json").read_text())["properties"]}


def second_tuesday(y, m):
    d = date(y, m, 1)
    return d + timedelta((1 - d.weekday()) % 7 + 7)


today = date.today()
dates = [second_tuesday(today.year + (today.month + k - 1) // 12, (today.month + k - 1) % 12 + 1) for k in range(1, 13)]
done = {}
if out.exists():
    for line in out.read_text().splitlines():
        r = json.loads(line)
        done[(r["id"], r["d"])] = r
lock = threading.Lock(); last = deque(maxlen=60); stop = threading.Event(); n = {"ok": 0, "none": 0, "fail": 0}
fh = out.open("a")


def ask(slug, d, place):
    q = urllib.parse.urlencode({"id": ids[slug], "name": names.get(slug) or props[slug]["name"], "city": place, "checkin": d, "checkout": d + timedelta(2), "adults": 2})
    for wait in (0, 4, 15):
        if stop.is_set():
            return None
        time.sleep(wait)
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(FN + q, headers={"Accept": "application/json"}), timeout=30))
            with lock:
                last.append(1)
            return r.get("rates") or []
        except Exception:
            with lock:
                last.append(0)
                bad = len(last) == 60 and sum(last) < 30
            if bad:
                stop.set()
    return None


def hotel(slug):
    p = props[slug]
    places = list(dict.fromkeys(x for x in (p.get("city"), p.get("country")) if x))
    known = None
    for d in dates:
        if (slug, str(d)) in done:
            continue
        if stop.is_set():  # never give up early on empty months: a summer hotel has nothing until April (Belmond, 25 Dec 2026)
            return
        rates = None
        for pl in [known] if known else places:
            rates = ask(slug, d, pl)
            if rates:
                known = pl
                break
        k = "fail" if rates is None else "ok" if rates else "none"
        with lock:
            n[k] += 1
            if k != "fail":
                fh.write(json.dumps({"id": slug, "d": str(d), "r": [[x["total"], x["currency"], x["perks"], x["room"][:60]] for x in rates]}) + "\n"); fh.flush()
            if sum(n.values()) % 250 == 0:
                print(time.strftime("%H:%M:%S"), n, flush=True)


only = set(Path(sys.argv[3]).read_text().split()) if len(sys.argv) > 3 else None
todo = sorted(s for s in ids if s in props and (s in only if only is not None else s in year))
print(len(todo), "hotels", dates[0], "to", dates[-1], "already", len(done), flush=True)
with ThreadPoolExecutor(threads) as ex:
    list(ex.map(hotel, todo))
print("STOPPED: too many failures" if stop.is_set() else "done", n, flush=True)
