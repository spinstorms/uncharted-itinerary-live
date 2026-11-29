#!/usr/bin/env python3
"""READ-ONLY candidate list for the brand expansion (Nov 2026). Writes nothing to Supabase and calls no paid endpoint.

Free LiteAPI static-data endpoints only: /data/chains (brand ids) and /data/hotels (hotel list by brand + country).
For each target brand:
  * find the LiteAPI chain id(s) whose name matches the brand
  * list that brand's hotels in each country (limit 200 per call)
  * keep a hotel only if its own name carries the brand (e.g. "Park Hyatt"), it is not deleted, has a real
    review count from LiteAPI, and is not already in StayOdds (same LiteAPI id, or same name within 3 km)
  * rank by real review count (most-reviewed first) and take the quota for that brand
Every field in the output is exactly what LiteAPI returned; nothing is estimated. Missing values stay null.
Output: expansion/candidates.json and expansion/candidates.csv (uploaded as a workflow artifact, not committed).
Env: NUITEE_API_KEY
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "expansion"
BASE = "https://api.liteapi.travel/v3.0"

# brand -> (quota, chain-name pattern, name keywords the hotel's own name must contain (any))
BRANDS: list[tuple[str, int, str, list[str]]] = [
    ("Thompson", 12, r"thompson", ["thompson"]),
    ("Hyatt Zilara / Ziva", 8, r"zilara|ziva", ["zilara", "ziva"]),
    ("Andaz", 20, r"^andaz", ["andaz"]),
    ("EDITION", 12, r"edition", ["edition"]),
    ("Alila", 8, r"^alila", ["alila"]),
    ("Park Hyatt", 25, r"park hyatt", ["park hyatt"]),
    ("St. Regis", 33, r"st ?regis", ["st regis"]),
    ("Ritz-Carlton", 45, r"ritz[- ]carlton", ["ritz carlton"]),
    ("Four Seasons", 40, r"^four seasons", ["four seasons"]),
    ("Conrad", 15, r"^conrad", ["conrad"]),
    ("JW Marriott", 10, r"jw marriott", ["jw marriott"]),
    ("Waldorf Astoria", 12, r"waldorf", ["waldorf astoria"]),
    ("1 Hotels", 8, r"^1 hotels?", ["^1 hotel"]),
    ("Pendry", 6, r"pendry", ["pendry"]),
    ("Montage", 4, r"^montage", ["montage"]),
    ("Nobu", 6, r"nobu", ["nobu hotel", "nobu ryokan", "nobu"]),
    ("Langham", 6, r"langham", ["^the langham", "^langham"]),
    ("Rosewood", 5, r"rosewood", ["rosewood"]),
    ("Six Senses", 6, r"six senses", ["six senses"]),
    ("Mandarin Oriental", 12, r"mandarin oriental", ["mandarin oriental"]),
]

# where luxury brands operate; LiteAPI wants a country per call
COUNTRIES = (
    "AE AR AT AU BH BR BS BT CA CH CL CN CO CR CY CZ DE DK DO EG ES FI FJ FR GB GR HK HU ID IE IL IN IS IT JM JO JP KE KH KN KR "
    "KW KY LA LB LC LK MA MC ME MO MU MV MX MY NL NO NZ OM PA PE PH PL PR PT QA RU RW SA SC SE SG TC TH TR TW TZ US VG VI VN ZA"
).split()


def get(path: str, params: dict, key: str) -> dict | None:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"X-API-Key": key, "accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 + attempt * 3)
                continue
            return None
        except Exception:  # noqa: BLE001
            time.sleep(2)
    return None


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


NOT_HOTEL = re.compile(r"\b(residence|residences|apartment|apartments|condo|condominium|villa rental|vacation|private home|serviced|family suites|club by)\b")


def compact(s: str) -> str:
    s = re.sub(r"(?i)\b(the|hotel|resort|by hyatt|a hyatt brand)\b", "", s or "")
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def brand_ok(n: str, kws: list[str]) -> bool:
    for k in kws:
        if k.startswith("^"):
            if n.startswith(k[1:]):
                return True
        elif k in n:
            return True
    return False


def km(a: tuple, b: tuple) -> float:
    if None in a or None in b:
        return 1e9
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def main() -> int:
    key = os.environ.get("NUITEE_API_KEY", "")
    if not key:
        print("NUITEE_API_KEY missing")
        return 1
    OUT.mkdir(exist_ok=True)
    existing = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    have_ids = {str(h.get("nuiteeHotelId")) for h in existing if h.get("nuiteeHotelId")}
    have_compact = {compact(h["name"]) for h in existing}
    have_pts = [(norm(h["name"]), (h.get("lat"), h.get("lng"))) for h in existing]

    chains = (get("/data/chains", {}, key) or {}).get("data") or []
    print(f"LiteAPI chains: {len(chains)}")
    calls = 1
    picked, report = [], []
    seen_ids: set[str] = set()
    for brand, quota, pat, kws in BRANDS:
        ids = [str(c.get("chainId") or c.get("id")) for c in chains if re.search(pat, norm(c.get("name") or ""))]
        names = [c.get("name") for c in chains if re.search(pat, norm(c.get("name") or ""))]
        pool: dict[str, dict] = {}
        # with chain ids, try one worldwide call first; fall back to country by country if LiteAPI insists on a country
        world = None
        if ids:
            world = get("/data/hotels", {"chainIds": ",".join(ids[:20]), "limit": 5000}, key)
            calls += 1
        loop = COUNTRIES if not (world and world.get("data")) else []
        if world and world.get("data"):
            for h in world["data"]:
                n = norm(h.get("name") or "")
                if brand_ok(n, kws) and not h.get("deletedAt"):
                    pool[str(h.get("id"))] = h
        for cc in loop:
            params = {"countryCode": cc, "limit": 200}
            if ids:
                params["chainIds"] = ",".join(ids[:20])
            else:
                params["hotelName"] = kws[0].lstrip("^")
            res = get("/data/hotels", params, key)
            calls += 1
            for h in (res or {}).get("data") or []:
                n = norm(h.get("name") or "")
                if not brand_ok(n, kws):
                    continue  # the hotel's own name must carry the brand
                if h.get("deletedAt"):
                    continue
                pool[str(h.get("id"))] = h
        cands = []
        for hid, h in pool.items():
            if hid in have_ids or hid in seen_ids:
                continue
            n = norm(h.get("name"))
            pt = (h.get("latitude"), h.get("longitude"))
            if compact(h.get("name")) in have_compact:
                continue  # same hotel name already in StayOdds (any distance)
            if any(km(pt, p) < 3 and (n in en or en in n or len(set(n.split()) & set(en.split())) >= 3) for en, p in have_pts):
                continue  # already in StayOdds under another id
            if (h.get("reviewCount") or 0) < 30:
                continue  # too few real guest reviews to rank by
            if NOT_HOTEL.search(n) or re.search(r"vr_pm|property management", norm(h.get("chain") or "")):
                continue  # residences / holiday rentals, not the hotel
            if h.get("stars") is not None and float(h.get("stars") or 0) < 4.0:
                continue  # LiteAPI lists it below 4 stars
            cands.append(h)
        cands.sort(key=lambda h: -(h.get("reviewCount") or 0))
        take = cands[:quota]
        seen_ids.update(str(h["id"]) for h in take)
        report.append({"brand": brand, "liteapiChains": names, "found": len(pool), "newCandidates": len(cands), "picked": len(take)})
        print(f"{brand}: chains={names} found={len(pool)} new={len(cands)} picked={len(take)}")
        for h in take:
            picked.append({
                "brand": brand,
                "liteapiId": h.get("id"),
                "name": h.get("name"),
                "city": h.get("city"),
                "country": h.get("country"),
                "latitude": h.get("latitude"),
                "longitude": h.get("longitude"),
                "stars": h.get("stars"),
                "guestRating": h.get("rating"),
                "reviewCount": h.get("reviewCount"),
                "chain": h.get("chain"),
                "photo": h.get("main_photo") or h.get("thumbnail"),
            })
    (OUT / "candidates.json").write_text(json.dumps({"calls": calls, "brands": report, "hotels": picked}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT / "candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(picked[0].keys()) if picked else ["brand"])
        w.writeheader()
        w.writerows(picked)
    print(f"Done: {len(picked)} candidates from {calls} free LiteAPI calls")
    print("=====CSV=====")
    for r in picked:
        print("ROW\t" + "\t".join("" if r[k] is None else str(r[k]) for k in r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
