"""The Prices and Weather parts of /insights/ (Oliver, 26 Dec 2026: "add weather insights and price insights").

Only from what we hold for the whole year:
  data/price-year.json    52 weekly prices a hotel, and how each weekday sits against its week (about 2,900 hotels)
  data/climate-year.json  usual afternoon high and rain for each month (almost every hotel)
A place is a town, island or country with MIN_PLACE hotels or more that have the figures. Everything about a place is its
middle hotel, so one odd price cannot move it. Months are 0 (January) to 11.
"""
from __future__ import annotations

import json
import re
import statistics as st
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
D36 = "0123456789abcdefghijklmnopqrstuvwxyz"
WEEKS = 52
MIN_PLACE = 6
# the same grouping as the app's "Where is cheap" (placeOf in lib/priceYearMath.ts), for the names people search by
WHOLE = {"Maldives", "Macau", "Hong Kong", "Singapore", "Mauritius", "Seychelles"}
CITY = re.compile(r"\b(Kyoto|Tokyo|Osaka|London|Paris|Dubai|Bangkok|Rome|Milan|Florence|Venice|Barcelona|Madrid|Marrakech|Istanbul|"
                  r"Las Vegas|Miami Beach|Cape Town|Chiang Mai|Hanoi|Seoul|Shanghai|Beijing|Lisbon|Vienna|Prague|Budapest|Berlin|Munich|"
                  r"Amsterdam|Copenhagen|Stockholm|Reykjavik|Edinburgh|Dublin|Athens|Sydney|Melbourne|Los Angeles|San Francisco|Chicago|"
                  r"Boston|Washington|Miami|Mexico City|Los Cabos|Riviera Maya|Cancun|Doha|Abu Dhabi|Riyadh|Jaipur|Udaipur|New Delhi|Mumbai)\b")
ISLE = re.compile(r"\b(Tenerife|Lanzarote|Gran Canaria|Fuerteventura|Mallorca|Menorca|Ibiza|Crete|Rhodes|Corfu|Santorini|Mykonos|Sardinia|"
                  r"Sicily|Maui|Oahu|Kauai|Phuket|Koh Samui|Phu Quoc|Bora Bora|Amalfi Coast|Lake Como|Tuscany|Krabi|Langkawi|Lombok|Zanzibar)\b")
LA = re.compile(r"\b(Beverly Hills|West Hollywood)\b")
ALIAS = {"USA": "United States", "UAE": "United Arab Emirates"}


def place_of(h: dict[str, Any]) -> tuple[str, str]:
    """(place, country)"""
    loc, c = str(h.get("location") or "").strip(), str(h.get("country") or "").strip()
    c = ALIAS.get(c, c)
    if c in WHOLE:
        return c, c
    if c == "Indonesia" and re.search(r"bali|ubud|seminyak|canggu|uluwatu|jimbaran|nusa dua|payangan", loc, re.I):
        return "Bali", c
    if c == "United States" and re.search(r"new york|manhattan|brooklyn", loc, re.I) and not re.search(r"hudson|hamptons|upstate", loc, re.I):
        return "New York", c
    if LA.search(loc):
        return "Los Angeles", c
    m = CITY.search(loc) or ISLE.search(loc)
    return (m.group(1) if m else loc.split(",")[0].strip()), c


@lru_cache(maxsize=1)
def _files() -> tuple[dict[str, Any], dict[str, Any]]:
    def read(name: str) -> dict[str, Any]:
        p = ROOT / "data" / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return read("price-year.json"), read("climate-year.json").get("h", {})


def _dec(c: str) -> float | None:
    return None if len(c) < 2 or c == "--" else 20 * 2500 ** ((D36.index(c[0]) * 36 + D36.index(c[1])) / 1295)


@lru_cache(maxsize=None)
def year_of(hid: str) -> dict[str, Any] | None:
    """usual price, each month against it (None where fewer than 2 weeks), and each weekday against its week"""
    f = _files()[0]
    s = (f.get("h") or {}).get(hid) or ""
    if len(s) < WEEKS * 2:
        return None
    start = date.fromisoformat(f["from"])
    weeks = [(start + timedelta(days=7 * i + 3), _dec(s[i * 2:i * 2 + 2])) for i in range(WEEKS)]
    have = [g for _, g in weeks if g]
    if len(have) < 26:
        return None
    usual = st.median(have)
    by: dict[int, list[float]] = defaultdict(list)
    for d, g in weeks:
        if g:
            by[d.month - 1].append(g / usual)
    days = [0.65 + D36.index(c) * 0.02 for c in s[WEEKS * 2:WEEKS * 2 + 7]] if len(s) >= WEEKS * 2 + 7 else None
    ny = next((g for d, g in weeks if d.month == 12 and d.day >= 28 or d.month == 1 and d.day <= 3), None)
    return {"usual": usual, "m": [st.median(by[m]) if len(by[m]) >= 2 else None for m in range(12)], "days": days, "ny": ny and ny / usual}


def usual_price(hid: str) -> int | None:
    """the middle week of the year, to the nearest £5 (£10 from £1,000)"""
    y = year_of(hid)
    if not y:
        return None
    step = 50 if y["usual"] >= 5000 else 10 if y["usual"] >= 1000 else 5 if y["usual"] >= 100 else 1
    return int(round(y["usual"] / step) * step)


def _mid(rows: list[list[float | None]], n: int) -> list[float | None]:
    out = []
    for m in range(12):
        v = [r[m] for r in rows if r[m] is not None]
        out.append(st.median(v) if len(v) >= n else None)
    return out


# the hotel whose photo stands for the place, where the best rated one's photo shows little of it
PLACE_PHOTO = {"San Miguel de Allende": "rosewood-san-miguel-de-allende"}  # was mostly a curtain


def year_insights(hotels: list[dict[str, Any]], guest) -> dict[str, Any]:
    """guest(h) -> (score, reviews) as in build_insights"""
    climate = _files()[1]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    priced = []
    for h in hotels:
        y, w = year_of(h["id"]), climate.get(h["id"])
        g, rc = guest(h)
        r = {"id": h["id"], "name": h["name"], "g": g, "rc": rc or 0, "y": y, "w": w, "h": h}
        r["place"], r["country"] = place_of(h)
        if r["place"]:
            groups[(r["place"], r["country"])].append(r)
        if y:
            priced.append(r)
    places = []
    for (p, c), rs in groups.items():
        ys, ws = [r for r in rs if r["y"]], [r for r in rs if r["w"]]
        if len(ws) < MIN_PLACE:
            continue
        top = max(rs, key=lambda r: ((r["g"] or 0) if r["rc"] >= 200 else 0, r["rc"]))
        top = next((r for r in rs if r["id"] == PLACE_PHOTO.get(p)), top)
        places.append({"place": p, "country": c, "id": top["id"], "name": top["name"], "n": len(ys),
                       "price": _mid([r["y"]["m"] for r in ys], 5) if len(ys) >= MIN_PLACE else None,
                       "gbp": round(st.median(r["y"]["usual"] for r in ys)) if len(ys) >= MIN_PLACE else None,
                       "days": [st.median(d) for d in zip(*[r["y"]["days"] for r in ys if r["y"]["days"]])] if sum(1 for r in ys if r["y"]["days"]) >= MIN_PLACE else None,
                       "ny": st.median(v) if len(v := [r["y"]["ny"] for r in ys if r["y"]["ny"]]) >= MIN_PLACE else None,
                       "high": [round(st.median(r["w"][0][m] for r in ws)) for m in range(12)],
                       "rain": [round(st.median(r["w"][1][m] for r in ws)) for m in range(12)]})
    return {"places": places, "priced": priced}


MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Ramadan, by the months it falls in: quieter and cheaper in the Gulf, but daytime meals are limited, so it is said
RAMADAN = {2027: (1, 2), 2028: (0, 1), 2029: (0, 1)}
GULF = {"Saudi Arabia", "Qatar", "United Arab Emirates", "Oman", "Bahrain", "Kuwait"}


def _pick(rows: list[dict[str, Any]], n: int, per_country: int) -> list[dict[str, Any]]:
    """the first n, with no country taking more than its share"""
    out, seen = [], defaultdict(int)
    for r in rows:
        if seen[r["country"]] < per_country:
            seen[r["country"]] += 1
            out.append(r)
        if len(out) == n:
            break
    return out


# two places in one country whose rain comes at different times; the month with the biggest difference is worked out
SWAPS = [("Phuket", "Koh Samui"), ("Koh Samui", "Bangkok"), ("Puerto Vallarta", "Los Cabos"), ("Riviera Maya", "Los Cabos"), ("Sydney", "Melbourne")]


def weather_lists(places: list[dict[str, Any]], ref, pct) -> dict[str, Any]:
    """The rest of the Weather tab (Oliver, 27 Dec 2026: "can we get even more weather data into there")"""
    by = {p["place"]: p for p in places}
    # every place, for "look up any place": highs, rain, price against its usual price
    wx = [{**ref(p), "h": p["high"], "r": p["rain"], "p": [None if v is None else pct(v) for v in p["price"]] if p["price"] else None}
          for p in sorted(places, key=lambda p: p["place"])]
    hot = _pick(sorted(({**ref(p), "t": max(p["high"]), "m": p["high"].index(max(p["high"]))} for p in places), key=lambda x: -x["t"]), 8, 2)
    cool = []
    for p in places:
        if p["price"] and p["price"][7] is not None and all(19 <= p["high"][m] <= 26 and p["rain"][m] <= 75 for m in (6, 7)):
            cool.append({**ref(p), "t": p["high"][7], "r": p["rain"][7], "p": pct(p["price"][7])})
    cool = _pick(sorted(cool, key=lambda x: (x["p"], x["r"])), 6, 1)
    # warm all year, so the price difference is about the rain and not the cold
    save = []
    for p in places:
        if not p["price"] or None in p["price"] or min(p["high"]) < 22:
            continue
        o = sorted(range(12), key=lambda m: p["rain"][m])
        if sum(p["rain"][m] for m in o[9:]) < 450:
            continue
        save.append({**ref(p), "p": pct(st.mean(p["price"][m] for m in o[9:]) / st.mean(p["price"][m] for m in o[:3])), "m": sorted(o[9:]),
                     "mm": round(st.mean(p["rain"][m] for m in o[9:]))})
    save = _pick(sorted((x for x in save if x["p"] <= -10), key=lambda x: x["p"]), 6, 1)
    swaps = []
    for a, b in SWAPS:
        if a in by and b in by:
            m = max(range(12), key=lambda i: by[a]["rain"][i] - by[b]["rain"][i])
            swaps.append({**ref(by[a]), "m": m, "mm": by[a]["rain"][m], "to": {**ref(by[b]), "mm": by[b]["rain"][m], "t": by[b]["high"][m]}})
    span = sorted(({**ref(p), "lo": min(p["high"]), "hi": max(p["high"])} for p in places), key=lambda x: x["hi"] - x["lo"])
    return {"wx": wx, "hot": hot, "cool": cool, "save": save, "swaps": swaps, "steady": _pick(span, 4, 1), "changes": _pick(span[::-1], 4, 1)}


def page_data(hotels: list[dict[str, Any]], guest) -> dict[str, Any] | None:
    """What the Prices and Weather tabs show, on the website and in the apps (D.year)"""
    f = _files()[0]
    if not f.get("h") or not _files()[1]:
        return None
    y = year_insights(hotels, guest)
    places, first = y["places"], date.fromisoformat(f["from"])
    ref = lambda p: {"place": p["place"], "country": p["country"], "id": p["id"], "hotel": p["name"]}  # noqa: E731
    pct = lambda r: round((r - 1) * 100)  # noqa: E731

    swing = []
    for p in places:
        if p["price"] and sum(v is not None for v in p["price"]) >= 11:
            v = [(r, m) for m, r in enumerate(p["price"]) if r is not None]
            (lo, lm), (hi, hm) = min(v), max(v)
            swing.append({**ref(p), "n": p["n"], "gbp": p["gbp"], "lo": lm, "loP": pct(lo), "hi": hm, "hiP": pct(hi), "k": lo / hi})
    swing = _pick(sorted(swing, key=lambda x: x["k"]), 10, 2)
    for x in swing:
        x.pop("k")
    ny = _pick([{**ref(p), "x": round(p["ny"], 1)} for p in sorted(places, key=lambda p: -(p["ny"] or 0)) if p["ny"]], 8, 2)
    # Friday and Saturday nights against Sunday to Thursday
    we = sorted(((((p["days"][4] + p["days"][5]) / 2) / ((sum(p["days"][:4]) + p["days"][6]) / 5), p) for p in places if p["days"]), key=lambda x: -x[0])
    more = _pick([{**ref(p), "p": pct(r)} for r, p in we if pct(r) >= 3], 6, 2)
    less = _pick([{**ref(p), "p": pct(r)} for r, p in reversed(we) if pct(r) <= -1], 4, 2)

    months = []
    for m in range(12):
        year = first.year if first.month - 1 <= m and first.month < 12 else first.year + 1
        good = []
        for p in places:
            r = p["price"][m] if p["price"] else None
            if r is None or not 21 <= p["high"][m] <= 31 or p["rain"][m] > 60:
                continue
            row = {**ref(p), "t": p["high"][m], "r": p["rain"][m], "p": pct(r)}
            if p["country"] in GULF and m in RAMADAN.get(year, ()):
                row["ramadan"] = 1
            good.append(row)
        good.sort(key=lambda x: (x["p"], x["r"]))
        low = _pick([g for g in good if g["p"] <= 0], 4, 1)
        months.append(low if len(low) >= 3 else (low + [g for g in _pick(good, 6, 1) if g not in low])[:3])

    sun = [{**ref(p), "n": sum(1 for m in range(12) if 21 <= p["high"][m] <= 32 and p["rain"][m] <= 60), "high": p["high"], "rain": p["rain"]} for p in places]
    sun = _pick(sorted(sun, key=lambda x: (-x["n"], sum(x["rain"]))), 8, 2)
    wet = []
    for p in places:
        w, d = max(range(12), key=lambda m: p["rain"][m]), min(range(12), key=lambda m: p["rain"][m])
        wet.append({**ref(p), "m": w, "mm": p["rain"][w], "dry": d, "dmm": p["rain"][d]})
    wet = _pick(sorted(wet, key=lambda x: -x["mm"]), 8, 1)
    more_weather = weather_lists(places, ref, pct)
    return {**more_weather, "nPriced": len(y["priced"]), "nWeather": sum(1 for h in hotels if h["id"] in _files()[1]), "nPlaces": len(places),
            "updated": f.get("updatedAt", "")[:10], "swing": swing, "ny": ny, "more": more, "less": less, "months": months, "sun": sun, "wet": wet}


def best_value(hotels: list[dict[str, Any]], guest, n: int = 10) -> list[dict[str, Any]]:
    """guests 95+ from 300+ reviews, by the usual price over the whole year; one hotel a place, so it is a list of ideas"""
    rows = []
    for h in hotels:
        g, rc = guest(h)
        y = year_of(h["id"])
        if not y or not g or g < 95 or (rc or 0) < 300:
            continue
        have = [(r, m) for m, r in enumerate(y["m"]) if r is not None]
        lo, lm = min(have)
        gbp = usual_price(h["id"])
        low = int(round(y["usual"] * lo / 5) * 5)
        rows.append({"id": h["id"], "name": h["name"], "g": g, "rc": rc, "gbp": gbp, "where": place_of(h)[0], "country": place_of(h)[1],
                     "low": {"m": lm, "gbp": low}, "dates": [f"every week for a year from {_files()[0]['from']}"]})
    rows.sort(key=lambda x: (x["gbp"], -x["g"]))
    seen, out = set(), []
    for r in rows:
        if r["where"] not in seen:
            seen.add(r["where"])
            out.append(r)
    return _pick(out, n, 2)
