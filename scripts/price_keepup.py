#!/usr/bin/env python3
"""Every hotel's prices looked for every day, free (Oliver, 28 Dec 2026: "Keep doing this pricing search, using WhataHotel,
using the LiteAPI continuously. We don't want to have any gaps").

Two free sources, a seventh of the work a day, so every hotel and every week of the year is asked again each week:
  feed OUT.json      LiteAPI: 7 or 8 weeks of the year a day, all hotels that have an id there (35 hotels a request)
  partner OUT.jsonl  WhataHotel!, through our own whatahotel-rates function: weeks a chart has no price for, and a few known
                     ones to compare the two price levels. Three at a time, never more than LIMIT questions a day
  gaps OUT.json [all]  LiteAPI again, only hotels with no chart, asked in other ways (see gaps)
  save FEED.json PARTNER.jsonl   both kept (data/price-checks.json, data/price-partner-weeks.json), then data/price-year.json
Reads hotels from data/app-tables.json, so no Supabase database reads or writes. Never prints the key."""
from __future__ import annotations
import concurrent.futures, json, os, sys, time, urllib.request, zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LIMIT = 1800
load = lambda n: json.loads((DATA / n).read_text(encoding="utf-8"))


def mondays(today: date) -> list[date]:
    start = today - timedelta(days=today.weekday())
    return [start + timedelta(days=7 * n) for n in range(1, 52)]


def feed_ids() -> dict[str, list[str]]:
    from live_rate_policy import blocked_ids
    skip, fixes, ids = blocked_ids(), load("property-corrections.json")["properties"], {}
    for p in load("app-tables.json")["properties"]:
        nid = str(fixes.get(p["id"], {}).get("nuitee_hotel_id", p.get("nuitee_hotel_id")) or "").strip()
        if nid and p["id"] not in skip:
            ids.setdefault(nid, []).append(p["id"])
    return ids


# (days after Monday, nights): what `feed` asks, then a long weekend, three nights, five and a whole week. Many resorts only
# sell longer stays, so two nights from a Wednesday never got an answer
TWO = (2, 2)
OTHER = [(2, 3), (4, 3), (2, 5), (5, 7)]


def gaps(out: Path, every: bool) -> None:
    """Hotels with no chart, asked in other ways (Oliver, 1 Jan 2027: "Why don't we speed up the pric checks"). Six weeks
    spread over the year show which length of stay a hotel answers; the rest of its year is asked that way, after the usual
    two nights. A hotel that never answers is tried again once a week, `every` = all of them now."""
    from normalize_regions_and_prices import fetch_liteapi_batch
    key, today, stop_at = os.environ["NUITEE_API_KEY"], date.today(), time.time() + 65 * 60
    ids, charts, checks = feed_ids(), load("price-year.json")["h"], load("price-checks.json")["hotels"]
    old = json.loads(out.read_text(encoding="utf-8"))["hotels"] if out.exists() else {}
    has: dict[str, set[str]] = {}
    for nid, slugs in ids.items():
        if any(s not in charts for s in slugs):
            has[nid] = {w for s in slugs for d in (checks, old) for w in d.get(s, {})}
    todo = sorted(n for n in has if every or has[n] or zlib.crc32(n.encode()) % 7 == today.toordinal() % 7)
    weeks, asked, best = mondays(today), 0, {n: {} for n in todo}

    def ask(nids: list[str], w: date, way: tuple[int, int]) -> int:
        nonlocal asked
        nids = [n for n in nids if str(w) not in has[n]]
        if not nids or time.time() > stop_at:
            return 0
        ci, got = w + timedelta(way[0]), 0
        batches = [nids[i : i + 35] for i in range(0, len(nids), 35)]
        asked += len(batches)
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            for r in ex.map(lambda b: fetch_liteapi_batch(b, str(ci), str(ci + timedelta(way[1])), key, way[1]), batches):
                for nid, price in r.items():
                    if nid not in has:
                        continue
                    has[nid].add(str(w))
                    best[nid][way] = best[nid].get(way, 0) + 1
                    got += 1
                    for slug in ids[nid]:
                        old.setdefault(slug, {})[str(w)] = [price, str(today)]
        out.write_text(json.dumps({"hotels": old}, separators=(",", ":")), encoding="utf-8")
        return got

    print(f"{len(has)} linked hotels with no chart, {len(todo)} asked now", flush=True)
    # the usual question first, in the weeks nobody has asked since the daily search began
    recent = {}
    for h in checks.values():
        for w, (_, d) in h.items():
            recent[w, d] = recent.get((w, d), 0) + 1
    fresh = {w for (w, d), n in recent.items() if n > 1500 and d >= str(today - timedelta(7))}
    print("two nights:", sum(ask(todo, w, TWO) for w in weeks if str(w) not in fresh), "prices", flush=True)
    shift = 0 if every else today.toordinal() // 7
    probe = [weeks[(k * 8 + 3 + shift) % len(weeks)] for k in range(6)]
    for way in OTHER:
        # only the weeks still empty are asked, so a hotel goes to the shortest stay it answers
        print(way, "tried:", sum(ask(todo, w, way) for w in probe), "prices", flush=True)
    for way in OTHER:
        mine = [n for n in todo if any(k != TWO for k in best[n]) and way == max((k for k in OTHER if k in best[n]), key=lambda k: best[n][k])]
        print(way, "suits", len(mine), "hotels:", sum(ask(mine, w, way) for w in weeks), "prices", flush=True)
    print(f"{asked} requests, {sum(1 for n in todo if best[n])} hotels answered", flush=True)


def feed(out: Path) -> None:
    from normalize_regions_and_prices import fetch_liteapi_batch
    key, today = os.environ["NUITEE_API_KEY"], date.today()
    ids = feed_ids()
    nids = sorted(ids)
    batches = [nids[i : i + 35] for i in range(0, len(nids), 35)]
    weeks = [w for n, w in enumerate(mondays(today)) if n % 7 == today.toordinal() % 7]
    print(f"{len(nids)} hotels, {len(weeks)} weeks, {len(batches) * len(weeks)} requests", flush=True)
    found: dict[str, dict[str, list]] = {}
    for w in weeks:
        ci, co, got = str(w + timedelta(2)), str(w + timedelta(4)), 0
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            for r in ex.map(lambda b: fetch_liteapi_batch(b, ci, co, key), batches):
                for nid, price in r.items():
                    for slug in ids.get(nid, []):
                        found.setdefault(slug, {})[str(w)] = [price, str(today)]
                        got += 1
        out.write_text(json.dumps({"hotels": found}, separators=(",", ":")), encoding="utf-8")  # a stopped job loses nothing
        print(f"week of {w}: {got} hotels with a price", flush=True)


def partner_jobs(today: date, every: bool = False) -> list[tuple[str, date]]:
    """`every`: all the weeks of the hotels with no chart. Otherwise today's seventh of the questions: hotels with no chart first, then the empty weeks, then the weeks we know"""
    year, ids = load("price-year.json"), load("whatahotel-ids.json")
    known = {p["id"] for p in load("app-tables.json")["properties"]}
    first, jobs, partner_has = date.fromisoformat(year["from"]), [], load("price-partner-weeks.json")["hotels"]
    for slug in ids:
        if slug not in known:
            continue
        s = year["h"].get(slug)
        for w in mondays(today):
            n = (w - first).days // 7
            empty = not s or n > 51 or s[n * 2 : n * 2 + 2] == "--"
            if every:
                if not s and str(w) not in partner_has.get(slug, {}):
                    jobs.append((0, zlib.crc32(f"{slug} {w}".encode()), slug, w + timedelta(2)))
                continue
            h = zlib.crc32(f"{slug} {w}".encode())
            if h % 7 != today.toordinal() % 7 or (not empty and h // 7 % 6):
                continue
            jobs.append((0 if not s else 1 if empty else 2, h, slug, w + timedelta(2)))
    return [(slug, d) for _, _, slug, d in sorted(jobs)][: 2 * LIMIT if every else LIMIT]


def partner(out: Path, every: bool) -> None:
    from whatahotel_weeks import ask_jobs
    ask_jobs(out, partner_jobs(date.today(), every), 3, stop_at=time.time() + 50 * 60)


def save(feed_file: Path, partner_file: Path) -> None:
    import price_year_build, whatahotel_weeks
    path, start = DATA / "price-checks.json", str(date.today() - timedelta(days=date.today().weekday() + 7))
    checks = json.loads(path.read_text(encoding="utf-8"))["hotels"]
    if feed_file.exists():
        for slug, weeks in json.loads(feed_file.read_text(encoding="utf-8"))["hotels"].items():
            checks.setdefault(slug, {}).update(weeks)
    # weeks that are over go; one hotel a line, so git keeps only what changed
    checks = {k: v for k, v in ((k, {d: p for d, p in sorted(v.items()) if d >= start}) for k, v in sorted(checks.items())) if v}
    path.write_text('{"hotels":{\n' + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in checks.items()) + "\n}}\n", encoding="utf-8")
    if partner_file.exists() and partner_file.stat().st_size:
        rates = json.load(urllib.request.urlopen("https://open.er-api.com/v6/latest/USD", timeout=30))["rates"]
        whatahotel_weeks.save(rates, [partner_file])
    before = load("price-year.json")
    price_year_build.write_publish()
    after = load("price-year.json")
    gaps = lambda y: sum(s[: 104][i : i + 2] == "--" for s in y["h"].values() for i in range(0, 104, 2))
    lost = sorted(set(before["h"]) - set(after["h"]))
    print(f"charts {len(before['h'])} -> {len(after['h'])}, empty weeks {gaps(before)} -> {gaps(after)}, lost {lost[:12]}")
    if len(after["h"]) < len(before["h"]) * 0.97:
        sys.exit("too many charts lost: nothing is saved")


if __name__ == "__main__":
    what, every = sys.argv[1], sys.argv[3:] == ["all"]
    if what == "save":
        save(Path(sys.argv[2]), Path(sys.argv[3]))
    elif what == "feed":
        feed(Path(sys.argv[2]))
    else:
        (gaps if what == "gaps" else partner)(Path(sys.argv[2]), every)
