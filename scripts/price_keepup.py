#!/usr/bin/env python3
"""Every hotel's prices looked for every day, free (Oliver, 28 Dec 2026: "Keep doing this pricing search, using WhataHotel,
using the LiteAPI continuously. We don't want to have any gaps").

Two free sources:
  feed OUT.json      LiteAPI: 7 or 8 weeks of the year a day, all hotels that have an id there, so each week is fresh once a week
  gaps OUT.json [all] [part/parts]  LiteAPI again, only the weeks a hotel has no price for, fewest weeks first (see gaps)
  partner OUT.jsonl  WhataHotel!, through our own whatahotel-rates function: weeks a chart has no price for, and a few known
                     ones to compare the two price levels. Three at a time, never more than LIMIT questions a day
  save FOUND.json... PARTNER.jsonl   all kept (data/price-checks.json, data/price-partner-weeks.json), then data/price-year.json

LiteAPI does not wait for every one of its suppliers: of 105 hotels asked for the same two nights one way of asking found 31,
another 69, and together 70 (1 Jan 2027). It also remembers its answer, so the same question again gives the same gaps. That
is why a hotel that is missing is asked again in another WAY_OF_ASKING, in a group of its own, before we believe there is no room.
Reads hotels from data/app-tables.json, so no Supabase database reads or writes. Never prints the key."""
from __future__ import annotations
import concurrent.futures, json, os, sys, threading, time, urllib.error, urllib.request, zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LIMIT = 3000  # 3,200 in an hour went through without one failure (31 Dec 2026)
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


# hotels in one request, and what else is said with it. Each gets a fresh answer from the suppliers
WAYS_OF_ASKING = [(35, {"timeout": 25}), (100, {"timeout": 25, "maxRatesPerHotel": 5}), (35, {"timeout": 24, "maxRatesPerHotel": 1}), (12, {"timeout": 25})]
# (days after Monday, nights): the usual question, then a long weekend, three nights, five, a whole week, and one night. Many
# resorts only sell longer stays, so two nights from a Wednesday never got an answer
TWO = (2, 2)
OTHER = [(2, 3), (4, 3), (2, 5), (5, 7), (3, 1)]
FEW = 16  # under this many weeks a hotel is asked about first, and in every length of stay


def nightly(answer: dict, nights: int) -> dict[str, int]:
    """LiteAPI's answer -> the cheapest room, a night, to the nearest 5 pounds"""
    out = {}
    for row in answer.get("data") or []:
        totals = [float(a) for r in row.get("roomTypes") or [] if (a := (r.get("offerRetailRate") or {}).get("amount")) and float(a) > 40]
        if totals and row.get("hotelId"):
            out[str(row["hotelId"])] = max(50, round(min(totals) / nights / 5) * 5)
    return out


class Feed:
    """LiteAPI, a few requests at a time. Counts what went wrong, so an error is never mistaken for a full hotel"""

    def __init__(self, key: str, stop_at: float, threads: int = 3):
        self.key, self.stop_at, self.threads = key, stop_at, threads
        self.asked, self.failed, self.lock = 0, 0, threading.Lock()

    def post(self, body: dict) -> dict | None:
        req = urllib.request.Request("https://api.liteapi.travel/v3.0/hotels/rates", data=json.dumps(body).encode(), method="POST",
                                     headers={"X-API-Key": self.key, "Content-Type": "application/json", "Accept": "application/json"})
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504):
                    return None
            except Exception:  # noqa: BLE001
                pass
            time.sleep(3 * (attempt + 1))
        return None

    def once(self, nids: list[str], ci: date, nights: int, how: tuple[int, dict]) -> dict[str, int]:
        size, more = how

        def one(group: list[str]) -> dict[str, int]:
            if time.time() > self.stop_at:
                return {}
            r = self.post({"hotelIds": group, "checkin": str(ci), "checkout": str(ci + timedelta(nights)), "currency": "GBP",
                           "guestNationality": "GB", "occupancies": [{"adults": 2}], **more})
            with self.lock:
                self.asked += 1
                self.failed += r is None
            return nightly(r or {}, nights)

        found = {}
        with concurrent.futures.ThreadPoolExecutor(self.threads) as ex:
            for r in ex.map(one, [nids[i : i + size] for i in range(0, len(nids), size)]):
                found.update(r)
        return found

    def ask(self, nids: list[str], ci: date, nights: int, ways: int = len(WAYS_OF_ASKING)) -> dict[str, int]:
        """The same dates asked in up to `ways` ways, each time only the hotels still missing. Stops early when two ways
        running bring nothing"""
        found, empty = {}, 0
        for how in WAYS_OF_ASKING[:ways]:
            left = [n for n in nids if n not in found]
            if not left or empty == 2:
                break
            new = self.once(left, ci, nights, how)
            empty = 0 if new else empty + 1
            found.update({k: v for k, v in new.items() if k not in found})
        return found


def spread(weeks: list[date], shift: int) -> list[date]:
    """all the weeks, far apart first: every sixth one, then the ones between, so a stopped search still leaves a price in every season"""
    return [w for k in range(6) for w in weeks[(k + shift) % 6 :: 6]]


def priced(chart: str | None) -> int:
    return sum((chart or "")[i : i + 2] not in ("", "--") for i in range(0, 104, 2))


def gaps(out: Path, every: bool, part: int = 0, parts: int = 1) -> None:
    """The weeks with no price, in every way we know (Oliver, 1 Jan 2027: "It's better to have partial dates than leave hotels
    out ... fill it in later"). First the hotels with under FEW weeks, two nights in every week, then the lengths of stay
    they answer; then the empty weeks of all the others. `every`: all of them now. Daily: as far as the time goes, starting in
    another week each day, and a hotel that never answers takes its turn once a week."""
    today = date.today()
    feed = Feed(os.environ["NUITEE_API_KEY"], time.time() + (150 if every else 60) * 60)
    ids, charts, checks = feed_ids(), load("price-year.json")["h"], load("price-checks.json")["hotels"]
    old = json.loads(out.read_text(encoding="utf-8"))["hotels"] if out.exists() else {}
    weeks = spread(mondays(today), today.toordinal() % 6)[part::parts]
    has = {nid: {w for s in slugs for d in (checks, old) for w in d.get(s, {})} for nid, slugs in ids.items()}
    filled = {nid: min(priced(charts.get(s)) for s in slugs) for nid, slugs in ids.items()}
    order = sorted(ids, key=lambda n: (filled[n], len(has[n]), n))
    few = [n for n in order if filled[n] < FEW and (every or has[n] or zlib.crc32(n.encode()) % 7 == today.toordinal() % 7)]
    others = [n for n in order if filled[n] >= FEW]
    stays: dict[str, dict] = {n: {} for n in order}

    def ask(nids: list[str], w: date, way: tuple[int, int], ways: int = len(WAYS_OF_ASKING)) -> int:
        nids = [n for n in nids if str(w) not in has[n]]
        got = feed.ask(nids, w + timedelta(way[0]), way[1], ways) if nids and time.time() < feed.stop_at else {}
        for nid, price in got.items():
            if nid not in has:
                continue
            has[nid].add(str(w))
            stays[nid][way] = stays[nid].get(way, 0) + 1
            for slug in ids[nid]:
                old.setdefault(slug, {})[str(w)] = [price, str(today)]
        out.write_text(json.dumps({"hotels": old}, separators=(",", ":")), encoding="utf-8")
        return len(got)

    def tell(what: str, n: int) -> None:
        print(f"{time.strftime('%H:%M')} {what}: {n} prices ({feed.asked} requests, {feed.failed} failed)", flush=True)

    print(f"{len(few)} hotels with under {FEW} weeks, {sum(not has[n] for n in few)} of them with none at all; {len(others)} others", flush=True)
    tell("few weeks, two nights", sum(ask(few, w, TWO) for w in weeks))
    for way in OTHER:
        tell(f"few weeks, {way[1]} nights, six weeks tried", sum(ask(few, w, way, 2) for w in weeks[:6]))
    for way in OTHER:
        mine = [n for n in few if any(k != TWO for k in stays[n]) and way == max((k for k in OTHER if k in stays[n]), key=lambda k: stays[n][k])]
        tell(f"{len(mine)} hotels that sell {way[1]} nights", sum(ask(mine, w, way, 3) for w in weeks))
    tell("the others' empty weeks, two nights", sum(ask(others, w, TWO) for w in weeks))
    tell("the others' empty weeks, three nights", sum(ask(others, w, OTHER[0], 2) for w in weeks))
    print(f"done: {sum(1 for n in few if not has[n])} hotels have never answered", "(out of time)" if time.time() > feed.stop_at else "", flush=True)


def feed(out: Path) -> None:
    today = date.today()
    ids, f = feed_ids(), Feed(os.environ["NUITEE_API_KEY"], time.time() + 45 * 60)
    weeks = [w for n, w in enumerate(mondays(today)) if n % 7 == today.toordinal() % 7]
    found: dict[str, dict[str, list]] = {}
    for w in weeks:
        got = f.ask(sorted(ids), w + timedelta(TWO[0]), TWO[1], 2)
        for nid, price in got.items():
            for slug in ids.get(nid, []):
                found.setdefault(slug, {})[str(w)] = [price, str(today)]
        out.write_text(json.dumps({"hotels": found}, separators=(",", ":")), encoding="utf-8")  # a stopped job loses nothing
        print(f"week of {w}: {len(got)} of {len(ids)} hotels with a price ({f.asked} requests, {f.failed} failed)", flush=True)


def partner_jobs(today: date, every: bool = False) -> list[tuple[str, date]]:
    """`every`: all the empty weeks, hotels with under FEW weeks first. Otherwise today's seventh of the questions: hotels with under FEW weeks first, then the empty weeks, then the weeks we know"""
    year, ids = load("price-year.json"), {**load("whatahotel-ids.json"), **load("whatahotel-ask.json")}
    known = {p["id"] for p in load("app-tables.json")["properties"]}
    first, jobs, partner_has = date.fromisoformat(year["from"]), [], load("price-partner-weeks.json")["hotels"]
    for slug, one in ids.items():
        if slug not in known or (isinstance(one, dict) and not one["id"]):  # no id: the listing linked is another hotel
            continue
        s, few = year["h"].get(slug), priced(year["h"].get(slug)) < FEW
        for w in mondays(today):
            n = (w - first).days // 7
            empty = not s or n > 51 or s[n * 2 : n * 2 + 2] == "--"
            if every:
                if empty and str(w) not in partner_has.get(slug, {}):
                    jobs.append((0 if few else 1, zlib.crc32(f"{slug} {w}".encode()), slug, w + timedelta(2)))
                continue
            h = zlib.crc32(f"{slug} {w}".encode())
            if h % 7 != today.toordinal() % 7 or (not empty and h // 7 % 6):
                continue
            jobs.append((0 if few else 1 if empty else 2, h, slug, w + timedelta(2)))
    return [(slug, d) for _, _, slug, d in sorted(jobs)][: 2 * LIMIT if every else LIMIT]


def partner(out: Path, every: bool) -> None:
    from whatahotel_weeks import ask_jobs
    ask_jobs(out, partner_jobs(date.today(), every), 3, stop_at=time.time() + (150 if every else 80) * 60)


def save(found: list[Path], partner_file: Path) -> None:
    import price_year_build, whatahotel_weeks
    path, start = DATA / "price-checks.json", str(date.today() - timedelta(days=date.today().weekday() + 7))
    checks = json.loads(path.read_text(encoding="utf-8"))["hotels"]
    for f in found:
        for slug, weeks in (json.loads(f.read_text(encoding="utf-8"))["hotels"] if f.exists() else {}).items():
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
    what, more = sys.argv[1], sys.argv[3:]
    if what == "save":
        *files, last = map(Path, sys.argv[2:])
        save(files, last)
    elif what == "feed":
        feed(Path(sys.argv[2]))
    elif what == "gaps":
        part = next((x.split("/") for x in more if "/" in x), ("0", "1"))
        gaps(Path(sys.argv[2]), "all" in more, int(part[0]), int(part[1]))
    else:
        partner(Path(sys.argv[2]), "all" in more)
