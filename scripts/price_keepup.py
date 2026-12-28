#!/usr/bin/env python3
"""Every hotel's prices looked for every day, free (Oliver, 28 Dec 2026: "Keep doing this pricing search, using WhataHotel,
using the LiteAPI continuously. We don't want to have any gaps").

Two free sources, a seventh of the work a day, so every hotel and every week of the year is asked again each week:
  feed OUT.json      LiteAPI: 7 or 8 weeks of the year a day, all hotels that have an id there (35 hotels a request)
  partner OUT.jsonl  WhataHotel!, through our own whatahotel-rates function: weeks a chart has no price for, and a few known
                     ones to compare the two price levels. Three at a time, never more than LIMIT questions a day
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


def feed(out: Path) -> None:
    from live_rate_policy import blocked_ids
    from normalize_regions_and_prices import fetch_liteapi_batch
    key, today = os.environ["NUITEE_API_KEY"], date.today()
    skip, fixes = blocked_ids(), load("property-corrections.json")["properties"]
    ids: dict[str, list[str]] = {}
    for p in load("app-tables.json")["properties"]:
        nid = str(fixes.get(p["id"], {}).get("nuitee_hotel_id", p.get("nuitee_hotel_id")) or "").strip()
        if nid and p["id"] not in skip:
            ids.setdefault(nid, []).append(p["id"])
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


def partner_jobs(today: date) -> list[tuple[str, date]]:
    """today's seventh of the questions: hotels with no chart first, then the empty weeks, then the weeks we know"""
    year, ids = load("price-year.json"), load("whatahotel-ids.json")
    known = {p["id"] for p in load("app-tables.json")["properties"]}
    first, jobs = date.fromisoformat(year["from"]), []
    for slug in ids:
        if slug not in known:
            continue
        s = year["h"].get(slug)
        for w in mondays(today):
            n = (w - first).days // 7
            empty = not s or n > 51 or s[n * 2 : n * 2 + 2] == "--"
            h = zlib.crc32(f"{slug} {w}".encode())
            if h % 7 != today.toordinal() % 7 or (not empty and h // 7 % 6):
                continue
            jobs.append((0 if not s else 1 if empty else 2, h, slug, w + timedelta(2)))
    return [(slug, d) for _, _, slug, d in sorted(jobs)][:LIMIT]


def partner(out: Path) -> None:
    from whatahotel_weeks import ask_jobs
    ask_jobs(out, partner_jobs(date.today()), 3, stop_at=time.time() + 50 * 60)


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
    what = sys.argv[1]
    save(Path(sys.argv[2]), Path(sys.argv[3])) if what == "save" else (feed if what == "feed" else partner)(Path(sys.argv[2]))
