#!/usr/bin/env python3
"""The app's "A year of prices" (stayodds.com/data/price-year.json), from these sources:

  data/price-year-base.json   weekly prices from the one paid price-index run (25 Dec 2026), kept as the pattern
  data/price-checks.json      prices the free Monday job has seen since, any date (normalize_regions_and_prices.py)
  data/price-partner-weeks.json   WhataHotel! rates, then data/price-own-site-weeks.json: the hotel's own website, then
                              data/price-booking-weeks.json: room prices on the hotel's Booking.com page (never its date
                              calendar, which leaves discounts out). Each only fills weeks the ones before it miss,
                              brought to the same level first

  python3 scripts/price_year_build.py base RAW.json USD_TO_GBP   raw index run -> data/price-year-base.json
  python3 scripts/price_year_build.py publish                    all of them -> data/price-year.json

A newer check moves its week: the index is the hotel's average price and a check is its cheapest room, so each check is
first put on the index's scale (the hotel's own usual gap between the two). A week nobody has a price for stays empty:
nothing is guessed. A hotel with even one real week is published, its other weeks empty. After the index's year runs out, the same week a year earlier stands in until a check replaces it.
"""
from __future__ import annotations
import json, math, statistics as st, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WEEKS = 52
FAR_OUT = 4.0  # a week this many times over or under the hotel's middle week is a wrong or last-suite price
# looked at by eye and wrong from this week on (another room, or a closed season): left out until a new check replaces it
WRONG_FROM = {"nixe-boutiquehotel-spa": "2027-11-01", "wedgewood": "2027-11-01", "the-bodrum-edition": "2027-10-25", "hacienda-pena-pobre": "2026-01-01"}
# priced under another hotel's ID, so the index and live prices belong to that other hotel (27 Dec 2026, see
# data/reports/price-check-2026-12-27.md). WhataHotel! has its own IDs and still counts. Once a hotel has the right ID and
# fresh prices, take it off this list.
WRONG_HOTEL: set[str] = {"hoshinoya-karuizawa"}  # £310 a night against £700+ stated, 1 Jan 2027. Biarritz, Mandarin Oriental Paris and W Santiago got their own IDs on 28 Dec 2026
# single index weeks that cannot be a price: £20 beside three weeks of £1
WRONG_WEEKS = {"gem-forest-hotel-nairobi-mgallery": {"2027-11-01"}}
HALF = 26  # with fewer weeks than this a source is too thin to set the year's level
FEW = 16  # about four months. Under this a hotel is still published (Oliver, 1 Jan 2027: "It's better to have partial dates than
# leave hotels out"), but its few prices are checked more strictly: see believable_few. Nobody may call a week the cheapest from so few
D36 = "0123456789abcdefghijklmnopqrstuvwxyz"
LO, HI = 20.0, 50000.0  # two base-36 characters, evenly spaced on a log scale: within 0.4% of the real price


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def enc(v: float | None) -> str:
    if not v:
        return "--"
    n = round(math.log(min(HI, max(LO, v)) / LO) / math.log(HI / LO) * 1295)
    return D36[n // 36] + D36[n % 36]


def dec(s: str) -> float | None:
    return None if s == "--" else LO * (HI / LO) ** ((D36.index(s[0]) * 36 + D36.index(s[1])) / 1295)


def drop_spikes(w: dict[str, tuple[float, int]]) -> dict[str, float]:
    """One odd week (often the last suite in a full hotel) far from the weeks around it is left out."""
    out = {}
    for k, (v, days) in w.items():
        d = date.fromisoformat(k)
        near = [w[n][0] for o in (-14, -7, 7, 14) if (n := (d + timedelta(days=o)).isoformat()) in w]
        if days <= 5 and len(near) >= 2 and (v > 1.7 * max(near) or v < 0.5 * min(near)):
            continue
        out[k] = v
    return out


def build_base(raw: dict[str, dict[str, float]], fx: float) -> dict:
    hotels = {}
    for slug, days in raw.items():
        by: dict[str, list[float]] = {}
        for day, usd in days.items():
            by.setdefault(monday(date.fromisoformat(day)).isoformat(), []).append(usd * fx)
        w = drop_spikes({k: (st.median(v), len(v)) for k, v in by.items() if len(v) >= 2})
        if not w:
            continue
        # how each weekday sits against its week (Friday and Saturday often cost more)
        rel: list[list[float]] = [[] for _ in range(7)]
        for day, usd in days.items():
            d = date.fromisoformat(day)
            k = monday(d).isoformat()
            if k in w and len(by[k]) >= 5:
                rel[d.weekday()].append(usd * fx / w[k])
        wd = [round(st.median(r), 3) for r in rel] if all(len(r) >= 6 for r in rel) else None
        hotels[slug] = {"w": {k: round(v) for k, v in sorted(w.items())}, **({"d": wd} if wd else {})}
    return {"source": "LiteAPI price index, average nightly price", "madeAt": date.today().isoformat(), "usdToGbp": fx, "hotels": hotels}


def merge(base: dict | None, checks: dict[str, list], start: date) -> list[float | None]:
    """52 weekly prices from `start` (a Monday). checks: {monday: [price, checked on]}"""
    b = (base or {}).get("w") or {}

    def index(k: date) -> float | None:
        return b.get(k.isoformat()) or b.get((k - timedelta(days=364)).isoformat())

    gaps = [c[0] / i for k, c in checks.items() if (i := index(date.fromisoformat(k)))]
    out: list[float | None]
    gap = min(2.0, max(0.5, st.median(gaps))) if len(gaps) >= 3 else None
    if sum(1 for n in range(WEEKS) if index(start + timedelta(days=7 * n))) < HALF:
        # the index had too little for a chart (The Sira: 7 weeks). The live prices make the year on their own, and the
        # index only fills weeks they miss, brought to the live level first (Oliver, 26 Dec 2026: a chart for every hotel)
        out = []
        for n in range(WEEKS):
            k = start + timedelta(days=7 * n)
            i, c = index(k), checks.get(k.isoformat())
            out.append(c[0] if c else i * gap if i and gap else i if not checks else None)
        return out
    out = []
    for n in range(WEEKS):
        k = start + timedelta(days=7 * n)
        i, c = index(k), checks.get(k.isoformat())
        if c and i and gap:
            # half way between the pattern and the new price, so one odd night can't redraw the chart
            out.append(math.sqrt(i * c[0] / gap))
        elif i:
            out.append(i)
        elif c and gap:
            out.append(c[0] / gap)
        else:
            out.append(c[0] if c and not b else None)
    return out


def fill_partner(w: list[float | None], partner: dict[str, float], start: date) -> list[float | None]:
    """WhataHotel!'s price in the weeks nothing else had one (Oliver, 26 Dec 2026: the Amans, Four Seasons Koh Samui). Where
    a hotel has both, the partner's is brought to the same level first; a hotel with too little of its own uses the partner's year."""
    p = [partner.get((start + timedelta(days=7 * n)).isoformat()) for n in range(WEEKS)]
    both = [a / b for a, b in zip(p, w) if a and b]
    gap = min(2.0, max(0.5, st.median(both))) if len(both) >= 3 else None
    if sum(1 for v in w if v) >= HALF:
        return [v or (a / gap if a and gap else None) for a, v in zip(p, w)]
    if sum(1 for a in p if a) >= 4 or weeks_in(p) > weeks_in(w):
        return [a or (v * gap if v and gap else None) for a, v in zip(p, w)]
    return w


def weeks_in(w: list[float | None] | None) -> int:
    return sum(1 for v in w or [] if v)


def agree(mid: float, sources: list[dict[str, float]]) -> bool:
    """Two of our sources (index, live checks, WhataHotel!) put the hotel within twice the price of each other, and the year
    is at that level. Each needs 8 weeks or more."""
    m = [st.median(s.values()) for s in sources if len(s) >= 8]
    return any(max(a, b) <= 2 * min(a, b) and all(0.4 <= mid / x <= 2.5 for x in (a, b)) for i, a in enumerate(m) for b in m[i + 1:])


def believable(w: list[float | None], known: float | None, sources: list[dict[str, float]] = []) -> list[float | None] | None:
    """Odd prices out (25 Dec 2026: the index had a £8,362 night in Indianapolis). None when the hotel can't be trusted:
    more than a few odd weeks (one in five), or a year nowhere near the price we already know for it. That known price is from a few
    dates in one month, so a summer or ski hotel can be far from it: two sources that agree count for more (26 Dec 2026:
    The Bodrum EDITION, St. Regis Aspen and about 40 others had no chart because of it)."""
    have = [v for v in w if v]
    if len(have) < FEW:
        return believable_few(w, known)
    mid = st.median(have)
    if known and not 0.4 <= mid / known <= 2.5 and not agree(mid, sources):
        return None
    out = [v if v and mid / FAR_OUT <= v <= mid * FAR_OUT else None for v in w]
    kept = sum(1 for v in out if v)
    if len(have) - kept > 4:  # a feed that makes up prices for shut weeks: anything over 3.5 times the middle goes too
        out = [v if v and mid / 3.5 <= v <= mid * 3.5 else None for v in out]
        kept = sum(1 for v in out if v)
    # four odd weeks, or about one in five of a long year: Banyan Tree Ringha is shut in winter and its feed gives the same
    # £1,305 for those five weeks, beside 39 good ones (28 Dec 2026)
    return out if kept and len(have) - kept <= max(4, len(have) * 0.2) else None


def believable_few(w: list[float | None], known: float | None) -> list[float | None] | None:
    """The same question for a hotel with under 16 weeks, where a middle week means little. With a known price every week is held
    against it; the whole hotel goes when the middle is nowhere near it, or when more than one in five weeks is far out (one
    odd week is allowed from three up). With no known price the weeks must at least agree with each other."""
    have = [v for v in w if v]
    if not have:
        return None
    mid = st.median(have)
    if known and not 0.4 <= mid / known <= 2.5:
        return None
    by = known or mid
    out = [v if v and by / FAR_OUT <= v <= by * FAR_OUT else None for v in w]
    kept = [v for v in out if v]
    if not kept or len(have) - len(kept) > (max(1, len(have) * 0.2) if len(have) >= 3 else 0):
        return None
    return out if known or max(kept) <= FAR_OUT * min(kept) else None


def publish(today: date | None = None) -> dict:
    today = today or date.today()
    start = monday(today)

    def load(n: str) -> dict:
        try:
            return json.loads((DATA / n).read_text(encoding="utf-8"))["hotels"]
        except FileNotFoundError:
            return {}

    base, checks, partner = load("price-year-base.json"), load("price-checks.json"), load("price-partner-weeks.json")
    booking = {k: v["w"] for k, v in load("price-booking-weeks.json").items()}
    site = {k: v["w"] for k, v in load("price-own-site-weeks.json").items()}
    from price_extra import no_placeholder
    for src, one in ((checks, lambda c: c), (booking, lambda c: [c])):  # a stand-in price typed in for weeks not on sale yet
        for slug, w in src.items():
            kept = no_placeholder({k: one(c) for k, c in w.items()})
            if len(kept) < len(w):
                top = min(one(c)[0] for k, c in w.items() if k not in kept)
                src[slug] = {k: c for k, c in w.items() if one(c)[0] < 0.95 * top}
    for slug in WRONG_HOTEL:
        base.pop(slug, None)
        checks.pop(slug, None)
    for slug, weeks in WRONG_WEEKS.items():
        for k in weeks:
            (base.get(slug) or {}).get("w", {}).pop(k, None)
    try:
        known = json.loads((DATA / "price-snapshots.json").read_text(encoding="utf-8"))["prices"]
    except FileNotFoundError:
        known = {}
    h = {}
    for slug in sorted(set(base) | set(checks) | set(partner) | set(site) | set(booking)):
        # new prices never cost a hotel its chart (five lost theirs on 26 Dec 2026): when the mix looks odd, the partner's
        # weeks are left out, then the live ones too
        usual, own = (known.get(slug) or {}).get("nightlyGbp"), merge(base.get(slug), checks.get(slug) or {}, start)
        src = [(base.get(slug) or {}).get("w") or {}, {k: c[0] for k, c in (checks.get(slug) or {}).items()}, partner.get(slug) or {}, site.get(slug) or {}, booking.get(slug) or {}]
        known_weeks = fill_partner(own, partner.get(slug) or {}, start)
        site_weeks = fill_partner(known_weeks, site.get(slug) or {}, start)
        ways = [believable(x, usual, src) for x in (fill_partner(site_weeks, booking.get(slug) or {}, start), site_weeks, known_weeks, own, merge(base.get(slug), {}, start), merge({}, checks.get(slug) or {}, start), fill_partner([None] * WEEKS, site.get(slug) or {}, start), fill_partner([None] * WEEKS, booking.get(slug) or {}, start))]  # last: the live prices alone, the hotel's own site alone, then Booking.com alone
        # the first with four months or more; when none has, the one that knows the most weeks
        w = next((x for x in ways if weeks_in(x) >= FEW), None) or max(ways, key=weeks_in)
        if w and slug in WRONG_FROM:
            w = [v if (start + timedelta(days=7 * n)).isoformat() < WRONG_FROM[slug] else None for n, v in enumerate(w)]
            w = w if weeks_in(w) else None
        if not w:
            continue
        s = "".join(enc(v) for v in w)
        d = (base.get(slug) or {}).get("d")
        if d:
            s += "".join(D36[min(35, max(0, round((f - 0.65) / 0.02)))] for f in d)
        h[slug] = s
    return {"v": 1, "from": start.isoformat(), "updatedAt": datetime.now(timezone.utc).isoformat()[:16] + "Z", "currency": "GBP", "h": h}


def build_partner(lines: list[str], raw: dict, fx: dict, checked: str) -> dict:
    """WhataHotel! rate against the ordinary price for the same two nights, a night in pounds: {slug: {date: [partner, ordinary]}}.
    More than twice or under half the ordinary price is another kind of room, so it is left out."""
    hotels: dict[str, dict] = {}
    for line in lines:
        r = json.loads(line)
        rates = [t / fx[c] for t, c, *_ in r["r"] if c in fx]
        d = date.fromisoformat(r["d"])
        ordinary = [raw.get(r["id"], {}).get((d + timedelta(i)).isoformat()) for i in (0, 1)]
        if not rates or not all(ordinary):
            continue
        a, b = min(rates) / 2, sum(ordinary) / 2
        if 0.5 <= a / b <= 2:
            hotels.setdefault(r["id"], {})[r["d"]] = [round(a * fx["GBP"]), round(b * fx["GBP"])]
    return {"checked": checked, "hotels": {k: v for k, v in sorted(hotels.items()) if len(v) >= 4}}


def add_partner(out: dict) -> None:
    """partner prices for the app: "pd" the dates, "p" 4 characters a date (partner, ordinary), "pc" the day they were checked"""
    try:
        src = json.loads((DATA / "partner-year.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    days = sorted({d for h in src["hotels"].values() for d in h if d > out["updatedAt"][:10]})
    p = {}
    for slug, h in src["hotels"].items():
        if slug in out["h"] and sum(1 for d in days if d in h) >= 4:
            p[slug] = "".join(enc(h[d][0]) + enc(h[d][1]) if d in h else "----" for d in days)
    out.update(pc=src["checked"], pd=days, p=p)


def write_publish() -> None:
    out = publish()
    add_partner(out)
    if len(out["h"]) < 500:
        print(f"Only {len(out['h'])} hotels have a year of prices: data/price-year.json left as it is")
        return
    (DATA / "price-year.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"A year of prices for {len(out['h'])} hotels -> data/price-year.json")


if __name__ == "__main__":
    if sys.argv[1] == "base":
        b = build_base(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), float(sys.argv[3]))
        head = {k: v for k, v in b.items() if k != "hotels"}
        # one hotel a line, so a later change shows as a small difference
        body = ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in sorted(b["hotels"].items()))
        (DATA / "price-year-base.json").write_text(json.dumps(head)[:-1] + ',"hotels":{\n' + body + "\n}}\n", encoding="utf-8")
        print(f"{len(b['hotels'])} hotels -> data/price-year-base.json")
    elif sys.argv[1] == "partner":  # partner ANSWERS.jsonl RAW.json RATES.json DAY
        b = build_partner(Path(sys.argv[2]).read_text(encoding="utf-8").splitlines(), *(json.loads(Path(x).read_text(encoding="utf-8")) for x in sys.argv[3:5]), sys.argv[5])
        body = ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in b["hotels"].items())
        (DATA / "partner-year.json").write_text('{"checked":' + json.dumps(b["checked"]) + ',"hotels":{\n' + body + "\n}}\n", encoding="utf-8")
        print(f"{len(b['hotels'])} hotels -> data/partner-year.json")
    else:
        write_publish()
