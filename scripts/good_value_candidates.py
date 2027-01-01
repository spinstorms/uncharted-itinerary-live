#!/usr/bin/env python3
"""READ-ONLY: lovely hotels up to about £300 a night that StayOdds does not have yet, for Oliver to choose from (Jan 2027).
Free LiteAPI hotel lists and prices only. Writes nothing to Supabase or the site; every field is what LiteAPI returned.
  1. hotels named on other people's lists (NAMES_FILE, "name|town|country code|list"), looked up by name
  2. a sweep by country: 4 stars or more, guests 9.0+ from 500+ reviews, a price of £300 or less
Output: expansion/good-value.json (a workflow artifact). Env: NUITEE_API_KEY"""
from __future__ import annotations
import json, math, os, re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from expansion_candidates import NOT_HOTEL, compact, get, km, norm
from normalize_regions_and_prices import fetch_liteapi_batch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "expansion"
NAMES = ROOT / "data" / "good-value-names.txt"
SWEEP = ("US CA MX GT BZ CR PA CO EC PE BR BO CL AR UY DO JM BB LC GD AG CW AW BS PR ZA NA BW ZM ZW MZ KE TZ UG RW ET GH SN "
         "MA TN EG MU MG CV AU NZ FJ PF CK WS VU GB IE").split()
SWEEP = os.environ.get("COUNTRIES", "").split() or SWEEP  # e.g. COUNTRIES="JP KR TW" for one part of the world

# the big roadside, airport and business chains, flats and holiday homes: clean and fine, but nobody's special trip
# (Oliver, 1 Jan 2027: "It looks like a very nice, clean budget hotel, but that's not what we're going for")
PLAIN = re.compile(r"\b(holiday inn|hampton|ibis|premier inn|travelodge|best western|comfort|quality inn|sleep inn|la quinta|days inn|super 8|ramada|wyndham|"
                   r"hilton garden|doubletree|homewood|home2|tru by|embassy suites|courtyard|fairfield|residence inn|springhill|towneplace|staybridge|candlewood|"
                   r"avid|drury|hyatt place|hyatt house|mercure|novotel|adagio|aparthotel|apart|apartamentos|apartments?|suites? apart|hostel|motel|motor inn|motor lodge|"
                   r"holiday park|caravan|country inn|four points|aloft|element|crowne plaza|radisson|ac hotel|park inn|leonardo|jurys|maldron|village hotel|casino|"
                   r"extended stay|microtel|cottages|guest ?house|bed and breakfast|b b|airport|convention|conference|toyoko|apa hotel|dormy|route inn|super hotel)\b")
BIG = {"US": 70, "GB": 60, "AU": 45, "NZ": 30, "CA": 30, "MX": 45, "BR": 30, "ZA": 45, "MA": 45, "EG": 15, "IE": 20, "JP": 50, "TH": 50, "VN": 50, "ID": 50,
       "IN": 50, "CN": 20, "KR": 20, "TW": 20, "MY": 20, "PH": 20}


def best(rows: list, cc: str) -> list:
    """The best liked first: the score, with a small lift for many reviews; at most BIG (or 20) a country."""
    rows = [h for h in rows if not PLAIN.search(norm(f"{h.get('name')} {h.get('chain')}"))]
    rows.sort(key=lambda h: -(float(h["rating"]) + 0.15 * math.log10(h["reviewCount"])))
    return rows[:BIG.get(cc, 20)]


def keep(h: dict, have_ids: set, have_names: set, pts: list) -> bool:
    n, pt = norm(h.get("name") or ""), (h.get("latitude"), h.get("longitude"))
    if h.get("deletedAt") or str(h.get("id")) in have_ids or compact(h.get("name") or "") in have_names or NOT_HOTEL.search(n):
        return False
    return not any(km(pt, p) < 3 and (n in en or en in n or len(set(n.split()) & set(en.split())) >= 3) for en, p in pts)


def row(h: dict, why: str) -> dict:
    return {"liteapiId": h.get("id"), "name": h.get("name"), "address": h.get("address"), "city": h.get("city"), "country": h.get("country"),
            "latitude": h.get("latitude"), "longitude": h.get("longitude"), "stars": h.get("stars"), "guestRating": h.get("rating"),
            "reviewCount": h.get("reviewCount"), "chain": h.get("chain"), "photo": h.get("main_photo") or h.get("thumbnail"), "list": why}


def main() -> int:
    key = os.environ["NUITEE_API_KEY"]
    OUT.mkdir(exist_ok=True)
    ours = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    ids = {str(h["nuiteeHotelId"]) for h in ours if h.get("nuiteeHotelId")}
    names = {compact(h["name"]) for h in ours}
    pts = [(norm(h["name"]), (h.get("lat"), h.get("lng"))) for h in ours]
    found: dict[str, dict] = {}
    for line in NAMES.read_text(encoding="utf-8").splitlines():
        if line.count("|") != 3:
            continue
        name, town, cc, why = line.split("|")
        words = set(norm(name).split()) - {"the", "hotel", "and", "spa"}
        rows = (get("/data/hotels", {"hotelName": name, "countryCode": cc, "limit": 20}, key) or {}).get("data") or []
        # every word of the name must be there, in the right town
        ok = [h for h in rows if words <= set(norm(h.get("name") or "").split())
              and (norm(town) in norm(f"{h.get('city')} {h.get('address')} {h.get('name')}"))]
        ok.sort(key=lambda h: -(h.get("reviewCount") or 0))
        if not ok:
            print("not found:", line)
        elif not keep(ok[0], ids, names, pts):
            print("already ours:", line, "->", ok[0].get("name"))
        else:
            found[str(ok[0]["id"])] = row(ok[0], why)
    print("from lists:", len(found))
    def country(cc: str) -> list:
        data, off = [], 0
        while off < 20000:
            page = (get("/data/hotels", {"countryCode": cc, "minRating": 9, "minReviewsCount": 500, "limit": 1000, "offset": off}, key) or {}).get("data") or []
            data += page
            off += 1000
            if len(page) < 1000:
                break
        good = [h for h in data if float(h.get("stars") or 0) >= 4 and float(h.get("rating") or 0) >= 9 and (h.get("reviewCount") or 0) >= 500]
        new = [h for h in good if str(h["id"]) not in found and keep(h, ids, names, pts)]
        take = best(new, cc)
        print(cc, "listed", len(data), "good", len(good), "new", len(new), "taken", len(take), flush=True)
        return take

    with ThreadPoolExecutor(5) as pool:
        for rows in pool.map(country, SWEEP):
            found.update({str(h["id"]): row(h, "") for h in rows})
    todo, prices = list(found), {}
    jobs = [(todo[i:i + 50], (date.today() + timedelta(d))) for d in (40, 100, 165) for i in range(0, len(todo), 50)]
    with ThreadPoolExecutor(5) as pool:
        for (_, d), got in zip(jobs, pool.map(lambda j: fetch_liteapi_batch(j[0], j[1].isoformat(), (j[1] + timedelta(2)).isoformat(), key), jobs)):
            for k, v in got.items():
                prices.setdefault(k, {})[d.isoformat()] = v
    for k, h in found.items():
        h["prices"] = prices.get(k, {})
    (OUT / "good-value.json").write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    print("total", len(found), "with a price", len(prices))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
