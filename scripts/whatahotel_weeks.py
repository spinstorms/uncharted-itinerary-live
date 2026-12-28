#!/usr/bin/env python3
"""Weeks the price index had nothing for, asked from our partner WhataHotel! (Oliver, 26 Dec 2026: "what a hotel should have
some Aman hotels on it"). One two-night stay (Wednesday) in each missing week; hotels that already have a chart are also asked
for eight weeks we know, so the two price levels can be compared. Read only, free, through our own whatahotel-rates function.
Saves every answer as it comes, so it can be stopped and started again.
  python3 scripts/whatahotel_weeks.py ask OUT.jsonl SLUGS.txt [threads]
  python3 scripts/whatahotel_weeks.py save RATES.json OUT.jsonl [OUT2.jsonl ...]   -> data/price-partner-weeks.json"""
import json, sys, threading, time, urllib.parse, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
FN = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/whatahotel-rates?"
load = lambda n: json.loads((DATA / n).read_text(encoding="utf-8"))


def ask_all(out: Path, slugs: list[str], threads: int) -> None:
    """every missing week of these hotels, and eight known ones each"""
    ids, year, props = load("whatahotel-ids.json"), load("price-year.json"), {p["id"] for p in load("app-tables.json")["properties"]}
    start, jobs = date.fromisoformat(year["from"]), []
    for s in slugs:
        if s not in ids or s not in props:
            continue
        w = year["h"].get(s) or "--" * 52
        weeks = [i for i in range(1, 52) if w[i * 2 : i * 2 + 2] == "--"]
        have = [i for i in range(1, 52) if i not in weeks]
        jobs += [(s, start + timedelta(7 * i + 2)) for i in sorted(weeks + have[:: max(1, len(have) // 8)][:8])]
    ask_jobs(out, jobs, threads)


def ask_jobs(out: Path, jobs: list[tuple[str, date]], threads: int, stop_at: float = float("inf")) -> None:
    ids, names = load("whatahotel-ids.json"), load("whatahotel-names.json")
    props = {p["id"]: p for p in load("app-tables.json")["properties"]}
    done = {(r["id"], r["d"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    lock, last, stop, n = threading.Lock(), deque(maxlen=60), threading.Event(), {"ok": 0, "none": 0, "fail": 0}
    known: dict[str, str] = {}
    fh = out.open("a")

    def ask(slug: str, d: date, place: str):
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
                    if len(last) == 60 and sum(last) < 30:
                        stop.set()
        return None

    def one(job: tuple[str, date]) -> None:
        slug, d = job
        if stop.is_set() or time.time() > stop_at or (slug, str(d)) in done:
            return
        p = props[slug]
        rates = None
        for pl in [known[slug]] if slug in known else list(dict.fromkeys(x for x in (p.get("city"), p.get("country")) if x)):
            rates = ask(slug, d, pl)
            if rates:
                known[slug] = pl
                break
        k = "fail" if rates is None else "ok" if rates else "none"
        with lock:
            n[k] += 1
            if k != "fail":
                fh.write(json.dumps({"id": slug, "d": str(d), "r": [[x["total"], x["currency"], x["room"][:60]] for x in rates]}) + "\n")
                fh.flush()
            if sum(n.values()) % 200 == 0:
                print(time.strftime("%H:%M:%S"), n, flush=True)

    print(len(jobs), "questions for", len({j[0] for j in jobs}), "hotels", flush=True)
    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(one, jobs))
    print("STOPPED: too many failures" if stop.is_set() else "done", n, flush=True)


def save(rates: dict[str, float], files: list[Path]) -> None:
    """the cheapest room, a night in pounds: {slug: {monday: price}}"""
    path = DATA / "price-partner-weeks.json"
    hotels = json.loads(path.read_text(encoding="utf-8"))["hotels"] if path.exists() else {}
    for r in (json.loads(x) for f in files for x in f.read_text().splitlines()):
        v = [t / rates[c] * rates["GBP"] / 2 for t, c, *_ in r["r"] if c in rates and t]
        if v:
            d = date.fromisoformat(r["d"])
            hotels.setdefault(r["id"], {})[str(d - timedelta(d.weekday()))] = round(min(v))
    body = ",\n".join(f"{json.dumps(k)}:{json.dumps(dict(sorted(v.items())), separators=(',', ':'))}" for k, v in sorted(hotels.items()))
    path.write_text('{"source":"WhataHotel! partner rates, cheapest room, a night for two in GBP","checked":"%s","hotels":{\n%s\n}}\n' % (date.today(), body), encoding="utf-8")
    print(len(hotels), "hotels ->", path.name)


if __name__ == "__main__":
    if sys.argv[1] == "ask":
        ask_all(Path(sys.argv[2]), Path(sys.argv[3]).read_text().split(), int(sys.argv[4]) if len(sys.argv) > 4 else 8)
    else:
        save(json.loads(Path(sys.argv[2]).read_text()), [Path(x) for x in sys.argv[3:]])
