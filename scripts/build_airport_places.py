#!/usr/bin/env python3
"""Turn the saved OpenStreetMap answers (scripts/fetch_airport_places.py) into data/airports/<IATA>.json for the apps and
the website: [name, kind, terminal, nearest gate, lat, lng, opening hours, website]. Kinds: lounge, coffee, food, bar,
shop, pharmacy, money, bags, shower, prayer, water, hotel.
Usage: python3 scripts/build_airport_places.py <cache folder>
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOOD = {"restaurant", "fast_food", "food_court", "ice_cream"}
KIND = {"cafe": "coffee", "bar": "bar", "pub": "bar", "pharmacy": "pharmacy", "bureau_de_change": "money", "atm": "money",
        "left_luggage": "bags", "luggage_locker": "bags", "shower": "shower", "place_of_worship": "prayer", "prayer_room": "prayer",
        "drinking_water": "water"}
DEFAULT = {"money": None, "bags": "Left luggage", "shower": "Showers", "prayer": "Prayer room", "water": "Drinking water"}
# not for passengers, or no longer there
SKIP_TERMINAL = {("MAN", "1"), ("LHR", "1")}
NOT_PAX = re.compile(r"cargo|freight|aviation|private|vip terminal|royal suite|fbo|executive jet|general aviation|crew|staff", re.I)
NOT_LOUNGE = re.compile(r"departure|arrival|waiting|transit lounge|tram|smoking|gate lounge|boarding|baggage|check-?in|shisha|nail|cocktail|lounge \d+$|^gate", re.I)


def metres(a, b):
    k = math.cos(math.radians(a[0]))
    return math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * k)


def rings(e):
    if e["type"] == "way":
        return [[(p["lat"], p["lon"]) for p in e.get("geometry") or []]]
    return [[(p["lat"], p["lon"]) for p in m.get("geometry") or [] if p] for m in e.get("members") or [] if m.get("role") in ("outer", "")]


def inside(pt, ring):
    y, x = pt
    hit = False
    for i in range(len(ring)):
        (y1, x1), (y2, x2) = ring[i - 1], ring[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def term_name(t):
    """'Heathrow Terminal 5B' -> '5', 'South Terminal' -> 'South', 'T3IB' -> '3'."""
    ref, name = (t.get("ref") or "").strip(), (t.get("name:en") or t.get("name") or "").strip()
    m = re.search(r"\bterminal\s*([0-9]{1,2})(?![0-9])", name, re.I) or re.search(r"\bT\s?([0-9]{1,2})(?![0-9])", name) \
        or re.search(r"\bterminal\s+([A-H])\b", name, re.I) or re.search(r"\b([A-H])\s+terminal\b", name)
    if m:
        return m.group(1).upper()
    m = re.search(r"\b(north|south|east|west|international|domestic|main|midfield|satellite)\b.*\bterminal\b", name, re.I)
    if m:
        return m.group(1).capitalize()
    m = re.fullmatch(r"(?:T(?:erminal)?\s*)?([0-9]{1,2}|[A-H])", ref, re.I)
    return m.group(1).upper() if m else ""


CHECKED = json.loads((ROOT / "data" / "airport-lounges.json").read_text(encoding="utf-8"))


def kind_of(t):
    a, shop, name = t.get("amenity", ""), t.get("shop", ""), t.get("name:en") or t.get("name") or ""
    is_l = a == "lounge" or "lounge" in t.get("aeroway", "") or "lounge" in t or re.search(r"lounge|\bclub aspire\b|\bclubrooms\b", name, re.I)
    if is_l and name and not NOT_LOUNGE.search(name) and not shop and (a in ("", "lounge") or a in ("cafe", "restaurant") and re.search(r"airline|airways|emirates|qantas|skyteam|star alliance|oneworld|plaza premium|no\.? ?1|aspire", name, re.I)):
        return "lounge"
    if a in FOOD:
        # Starbucks and friends are coffee whatever the map calls them
        return "coffee" if re.search(r"starbucks|costa|coffee|caf[eé]\b|nero|pret a", name, re.I) else "food"
    if a in KIND:
        return KIND[a]
    if t.get("tourism") == "hotel":
        return "hotel"
    if shop == "chemist":
        return "pharmacy"
    if shop == "coffee":
        return "coffee"
    if shop and shop not in ("vacant", "yes;vacant", "car", "car_repair", "travel_agency", "wholesale", "trade"):
        return "shop"
    return None


def build(code, els):
    terms, gates = [], []
    for e in els:
        t = e.get("tags") or {}
        if t.get("aeroway") == "terminal":
            nm = t.get("name") or ""
            if NOT_PAX.search(nm):
                terms.append(("!", rings(e)))
                continue
            terms.append((term_name(t), rings(e)))
        elif t.get("aeroway") == "gate" and re.fullmatch(r"[A-Z]{0,2}\s?[0-9]{1,3}[A-Z]?", t.get("ref") or ""):
            gates.append((t["ref"], (e["lat"], e["lon"])))
    real = {n for n, _ in terms if n and n != "!"}
    rows, seen = [], []
    for e in els:
        t = e.get("tags") or {}
        if t.get("aeroway") in ("terminal", "gate"):
            continue
        k = kind_of(t)
        if not k or t.get("disused") == "yes" or t.get("access") in ("private", "no"):
            continue
        c = e.get("center") or e
        if "lat" not in c:
            continue
        pt = (c["lat"], c["lon"])
        term, in_any = "", False
        # the smallest building that holds it and has a number wins; else the closest numbered one
        for n, rs in terms:
            if any(len(r) > 2 and inside(pt, r) for r in rs):
                in_any = True
                term = n if n else term
                if n:
                    break
        near = min(((min(metres(pt, q) for r in rs for q in r), n) for n, rs in terms if any(rs)), default=(1e9, ""))
        if term == "!" or (near[1] == "!" and not in_any and near[0] < 60):
            continue
        if not in_any and near[0] > (400 if k == "hotel" else 60):
            continue  # a petrol station or an office on the airport's land, not in the terminal
        if not term:
            d, n = min(((min(metres(pt, q) for r in rs for q in r), n) for n, rs in terms if n and n != "!" and any(rs)), default=(1e9, ""))
            term = n if d < 250 else ""
        if (code, term) in SKIP_TERMINAL:
            continue
        g = min(((metres(pt, gp), r) for r, gp in gates), default=(1e9, ""))
        gate = g[1].replace(" ", "") if g[0] < 90 and k != "hotel" else ""
        name = re.sub(r"\s+", " ", (t.get("name:en") or t.get("brand") if not re.search(r"[A-Za-z]", t.get("name") or "") else t.get("name")) or t.get("name") or "").strip()
        if k == "money":
            if not name and t.get("amenity") == "atm":
                name = t.get("operator") or "Cash machine"
        name = name or DEFAULT.get(k) or ""
        if not name:
            continue
        name = name.replace("Prenium", "Premium")
        if len(name) > 40 and "," in name:
            name = name.split(",")[0].strip()  # three banks sharing one machine
        key = name.lower()
        if any(key == o and term == ot and metres(pt, op) < 45 for o, ot, op in seen):
            continue  # drawn twice on the map
        seen.append((key, term, pt))
        web = t.get("website") or t.get("contact:website") or ""
        rows.append([name, k, term, gate, round(pt[0], 5), round(pt[1], 5), (t.get("opening_hours") or "")[:80], web if k == "lounge" and web.startswith("http") else ""])
    order = ["lounge", "coffee", "food", "bar", "shop", "pharmacy", "money", "bags", "shower", "prayer", "water", "hotel"]
    rows.sort(key=lambda r: (order.index(r[1]), r[2] or "~", r[0].lower()))
    return rows, sorted(real - {n for c, n in SKIP_TERMINAL if c == code})


def with_checked(code: str, rows: list) -> list:
    """the lounges read on the airport's own page (data/airport-lounges.json), with the map's place and gate where it has them"""
    c = CHECKED.get(code)
    if not c:
        return rows
    def words(x: str) -> set:
        return set(re.findall(r"[a-z0-9]+", x.lower().replace("british airways", "ba"))) - {"lounge", "lounges", "the", "airlines", "by"}
    mine, used = [], set()
    for name, term, _src in c["lounges"]:
        hit = next((i for i, r in enumerate(rows) if r[1] == "lounge" and i not in used and (not term or not r[2] or r[2] == term) and words(r[0]) and (words(r[0]) <= words(name) or words(name) <= words(r[0]))), None)
        if hit is not None:
            used.add(hit)
        r = rows[hit] if hit is not None else None
        mine.append([name, "lounge", term, r[3] if r else "", r[4] if r else None, r[5] if r else None, r[6] if r else "", r[7] if r else ""])
    rest = [r for i, r in enumerate(rows) if i not in used and not (r[1] == "lounge" and c["full"])]
    return sorted(mine + [r for r in rest if r[1] == "lounge"], key=lambda r: (r[2] or "~", r[0].lower())) + [r for r in rest if r[1] != "lounge"]


def main() -> int:
    out = ROOT / "data" / "airports"
    out.mkdir(exist_ok=True)
    index = {}
    for f in sorted(Path(sys.argv[1]).glob("???.json")):
        rows, terms = build(f.stem, json.loads(f.read_text(encoding="utf-8")))
        rows = with_checked(f.stem, rows)
        lounges = {r[0].lower() for r in rows if r[1] == "lounge"}
        rows = [r for r in rows if r[1] == "lounge" or r[0].lower() not in lounges]  # a lounge drawn as a bar too
        named = [r for r in rows if r[1] in ("lounge", "coffee", "food", "bar", "shop")]
        if len(named) < 6:
            continue  # too thin to be useful: the app keeps the plain map there
        (out / f"{f.stem}.json").write_text(json.dumps({"code": f.stem, "at": date.today().isoformat(), "source": "© OpenStreetMap contributors", "terminals": terms, "places": rows}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index[f.stem] = len(rows)
    (out / "index.json").write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
    print(len(index), "airports", sum(index.values()), "places")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
