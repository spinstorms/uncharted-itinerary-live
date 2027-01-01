#!/usr/bin/env python3
"""Weeks the price index had nothing for, asked from our partner WhataHotel! (Oliver, 26 Dec 2026: "what a hotel should have
some Aman hotels on it"). One two-night stay (Wednesday) in each missing week; hotels that already have a chart are also asked
for eight weeks we know, so the two price levels can be compared. Read only, free, through our own whatahotel-rates function.
Saves every answer as it comes, so it can be stopped and started again.
It matches by name and town, exactly as WhataHotel! writes them: another spelling gets "No matching hotel found", which used to
count as "no room" (1 Jan 2027: 80 hotels). data/whatahotel-ask.json holds their own spelling {slug: {id, name, city}}; its ids
that are not in whatahotel-ids.json are for prices only, no booking button.
  python3 scripts/whatahotel_weeks.py ask OUT.jsonl SLUGS.txt [threads]
  python3 scripts/whatahotel_weeks.py save RATES.json OUT.jsonl [OUT2.jsonl ...]   -> data/price-partner-weeks.json"""
import json, re, sys, threading, time, urllib.parse, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
FN = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/whatahotel-rates?"
load = lambda n: json.loads((DATA / n).read_text(encoding="utf-8"))


def clean(s: str) -> str:
    """WhataHotel! refuses a question with ° ® – + / in it ("contains invalid characters")"""
    return " ".join(re.sub(r"[^\w\s&',.()-]", " ", s.replace("’", "'").replace("–", "-")).split())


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
    ids, names, own = load("whatahotel-ids.json"), load("whatahotel-names.json"), load("whatahotel-ask.json")
    props = {p["id"]: p for p in load("app-tables.json")["properties"]}
    done = {(r["id"], r["d"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    lock, last, stop, n = threading.Lock(), deque(maxlen=60), threading.Event(), {"ok": 0, "none": 0, "fail": 0, "name not known": 0}
    known: dict[str, str] = {}
    unknown: dict[str, int] = {}
    fh = out.open("a")

    def ask(slug: str, d: date, place: str, nights: int):
        """the rates and what WhataHotel! says when there are none; None when the question failed"""
        mine = own.get(slug) or {}
        name = clean(mine.get("name") or names.get(slug) or props[slug]["name"])
        q = urllib.parse.urlencode({"id": mine.get("id") or ids[slug], "name": name, "city": clean(place.replace("&", "and")), "checkin": d, "checkout": d + timedelta(nights), "adults": 2})
        for wait in (0, 4, 15):
            if stop.is_set():
                return None
            time.sleep(wait)
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(FN + q, headers={"Accept": "application/json"}), timeout=45))
                # our function answers an empty list with no reason when WhataHotel! itself failed
                good = bool(r.get("rates") or r.get("note"))
                with lock:
                    last.append(1)
                if good:
                    return r.get("rates") or [], r.get("note") or ""
            except Exception:
                with lock:
                    last.append(0)
                    if len(last) == 60 and sum(last) < 30:
                        stop.set()
        return None

    def one(job: tuple[str, date]) -> None:
        slug, d = job
        if stop.is_set() or time.time() > stop_at or (slug, str(d)) in done or unknown.get(slug, 0) >= 2:
            return
        p, answer, nights, heard = props[slug], None, 2, False
        places = [known[slug]] if slug in known else list(dict.fromkeys(x for x in ((own.get(slug) or {}).get("city"), p.get("city"), p.get("country")) if x))
        for pl, nights in [(pl, 2) for pl in places] + [(places[0], 3)] if places else []:  # many only sell three nights or more
            if nights == 3 and answer and answer[1].startswith("No matching"):
                break
            answer = ask(slug, d, pl, nights)
            if answer and not answer[1].startswith("No matching"):
                heard = True
            if answer and answer[0]:
                known[slug] = pl
                break
        k = "fail" if answer is None else "ok" if answer[0] else "none" if heard else "name not known"
        with lock:
            n[k] += 1
            if k == "name not known":
                unknown[slug] = unknown.get(slug, 0) + 1
            if k in ("ok", "none"):
                fh.write(json.dumps({"id": slug, "d": str(d), "n": nights, "r": [[x["total"], x["currency"], x["room"][:60]] for x in answer[0]]}) + "\n")
                fh.flush()
            if sum(n.values()) % 200 == 0:
                print(time.strftime("%H:%M:%S"), n, flush=True)

    print(len(jobs), "questions for", len({j[0] for j in jobs}), "hotels", flush=True)
    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(one, jobs))
    if unknown:
        print("WhataHotel! knows these by another name (see data/whatahotel-ask.json):", " ".join(sorted(unknown)))
    print("STOPPED: too many failures" if stop.is_set() else "done", n, flush=True)


def save(rates: dict[str, float], files: list[Path]) -> None:
    """the cheapest room, a night in pounds: {slug: {monday: price}}"""
    path = DATA / "price-partner-weeks.json"
    hotels = json.loads(path.read_text(encoding="utf-8"))["hotels"] if path.exists() else {}
    for r in (json.loads(x) for f in files for x in f.read_text().splitlines()):
        v = [t / rates[c] * rates["GBP"] / r.get("n", 2) for t, c, *_ in r["r"] if c in rates and t]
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
