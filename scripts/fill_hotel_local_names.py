#!/usr/bin/env python3
"""Hotel names and street addresses in the local language, for the app's taxi card (Oliver, 11 Dec 2026).

One-off (re-runnable) job. For every hotel in data/app-tables.json (properties: id, name, city, country, lat, lng) in a
country whose language isn't English, it asks OpenStreetMap Nominatim (free) two things:

  1. search for the hotel near its own coordinates (a 0.03 degree box) with namedetails, to find the hotel's own
     name in the local language, and
  2. reverse geocode the coordinates with accept-language=<lang>, for the street and district in the local language.

Writes data/hotel-local-names.json: {"hotels": {hotelId: {"lang", "name"?, "address"?}}}. scripts/build_stayodds_site.py
merges it into data/app-tables.json as hotel_local_names; the app reads the file itself first (lib/travelExtras.ts).

Rules:
  * A name is kept ONLY when OpenStreetMap really has a local-language name for this hotel (name:<lang>, or the plain
    name written in the local script, or for Latin-script languages the plain name when the map also lists a different
    English name). Never invented, never machine-translated. A brand name like "The Retreat" stays as it is.
  * At most one request a second, with a proper User-Agent (Nominatim usage policy). Every answer is cached
    (--cache, a JSON-lines file), so a rerun only asks about what's new and partial results can be committed.
  * Data (c) OpenStreetMap contributors, ODbL.

Usage: python3 scripts/fill_hotel_local_names.py [--hotels data/app-tables.json] [--limit N] [--country Iceland]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "StayOdds/1.3 (travel app)"
OUT = ROOT / "data" / "hotel-local-names.json"

# Same map as the app (stayscore-app lib/localLanguage.ts). English-speaking countries are left out on purpose.
LANG = {
    "japan": "ja", "china": "zh", "hong kong": "zh", "macau": "zh", "macao": "zh", "taiwan": "zh", "south korea": "ko",
    "korea": "ko", "thailand": "th", "vietnam": "vi", "cambodia": "km", "laos": "lo", "malaysia": "ms",
    "indonesia": "id", "philippines": "tl", "mongolia": "mn",
    "india": "hi", "sri lanka": "si", "nepal": "ne", "pakistan": "ur", "bangladesh": "bn",
    "united arab emirates": "ar", "uae": "ar", "qatar": "ar", "oman": "ar", "saudi arabia": "ar", "bahrain": "ar",
    "kuwait": "ar", "jordan": "ar", "egypt": "ar", "morocco": "ar", "tunisia": "ar", "israel": "he",
    "türkiye": "tr", "turkey": "tr",
    "georgia": "ka", "armenia": "hy", "azerbaijan": "az", "kazakhstan": "ru", "uzbekistan": "uz", "russia": "ru",
    "ukraine": "uk",
    "france": "fr", "monaco": "fr", "belgium": "fr", "luxembourg": "fr", "switzerland": "de", "germany": "de",
    "austria": "de", "liechtenstein": "de", "spain": "es", "andorra": "ca", "italy": "it", "portugal": "pt",
    "netherlands": "nl", "greece": "el", "cyprus": "el", "poland": "pl", "czech republic": "cs", "czechia": "cs",
    "slovakia": "sk", "hungary": "hu", "romania": "ro", "bulgaria": "bg", "serbia": "sr", "montenegro": "sr",
    "croatia": "hr", "slovenia": "sl", "estonia": "et", "latvia": "lv", "lithuania": "lt", "finland": "fi",
    "sweden": "sv", "norway": "no", "denmark": "da", "iceland": "is",
    "mexico": "es", "argentina": "es", "chile": "es", "peru": "es", "colombia": "es", "ecuador": "es", "uruguay": "es",
    "costa rica": "es", "panama": "es", "guatemala": "es", "honduras": "es", "nicaragua": "es", "cuba": "es",
    "dominican republic": "es", "puerto rico": "es", "brazil": "pt",
    "french polynesia": "fr", "guadeloupe": "fr", "martinique": "fr", "saint barthélemy": "fr", "st. barths": "fr",
    "st barths": "fr", "saint martin": "fr", "aruba": "nl", "curaçao": "nl", "curacao": "nl", "bonaire": "nl",
    "mauritius": "fr", "senegal": "fr", "benin": "fr", "ivory coast": "fr", "côte d'ivoire": "fr", "mozambique": "pt",
    "tanzania": "sw",
}
BY_CITY = {
    "switzerland": [
        (re.compile(r"gen[eè]v|lausanne|montreux|vevey|neuch[aâ]tel|fribourg|sion|crans|verbier|villars|nyon|la chaux|martigny|les diablerets|champ[eé]ry|zinal|grimentz", re.I), "fr"),
        (re.compile(r"lugano|locarno|ascona|bellinzona|ticino|morcote|brissago", re.I), "it"),
    ],
    "belgium": [(re.compile(r"antwerp|antwerpen|bruges|brugge|ghent|gent|leuven|knokke|ostend|oostende|mechelen|hasselt", re.I), "nl")],
    "canada": [(re.compile(r"montr[eé]al|qu[eé]bec|mont[- ]tremblant|gatineau|charlevoix|la malbaie|sherbrooke", re.I), "fr")],
}
LATIN = {"fr", "de", "es", "ca", "it", "pt", "nl", "pl", "cs", "sk", "hu", "ro", "hr", "sl", "et", "lv", "lt", "fi",
         "sv", "no", "da", "is", "tr", "az", "uz", "vi", "ms", "id", "tl", "sw"}
NUMBER_FIRST = {"fr", "en", "ar", "he", "th", "vi", "ms", "id", "tl", "hi", "ja", "zh", "ko", "km", "lo"}
TRADITIONAL = {"hong kong", "macau", "macao", "taiwan"}
NON_LATIN = re.compile(r"[^\u0000-ɏ]")
SKIP_WORDS = {"the", "hotel", "hotels", "resort", "resorts", "spa", "and", "by", "at", "of", "suites", "villas",
              "collection", "residences", "lodge", "boutique"}


def lang_for(country: str, city: str) -> str | None:
    c = (country or "").strip().lower()
    for rx, lang in BY_CITY.get(c, []):
        if city and rx.search(city):
            return lang
    return LANG.get(c)


def fold(s: str) -> str:
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))
    return re.sub(r"[^0-9a-zÀ-￿]+", " ", s.lower()).strip()


# ---------- Nominatim with a 1 request/second limit and a cache ----------

class Osm:
    def __init__(self, cache_path: Path):
        self.cache_path = cache_path
        self.cache: dict[str, object] = {}
        self.next_at = 0.0
        self.asked = 0
        if cache_path.exists():
            for line in cache_path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    self.cache[row["url"]] = row["data"]
                except Exception:
                    pass
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = cache_path.open("a", encoding="utf-8")

    def get(self, url: str):
        if url in self.cache:
            return self.cache[url]
        for attempt in range(5):
            wait = self.next_at - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.next_at = time.monotonic() + 1.1
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(10 * (attempt + 1))
                    continue
                data = None
                break
            except Exception:
                time.sleep(5 * (attempt + 1))
                data = None
        else:
            return None  # not cached: try again next run
        self.asked += 1
        self.cache[url] = data
        self.fh.write(json.dumps({"url": url, "data": data}, ensure_ascii=False) + "\n")
        self.fh.flush()
        return data


HOTEL_TYPES = {"hotel", "resort", "guest_house", "motel", "chalet", "apartment", "hostel"}


def dist_m(p, h) -> float:
    try:
        lat, lon = float(p["lat"]), float(p["lon"])
    except Exception:
        return float("inf")
    dy = (lat - h["lat"]) * 111_000
    dx = (lon - h["lng"]) * 111_000 * math.cos(math.radians(h["lat"]))
    return math.hypot(dx, dy)


def is_the_hotel(p, h) -> bool:
    """Is this OpenStreetMap place really the hotel? It must be mapped as a hotel (not the lagoon, spa, restaurant or
    car park next to it), and either share at least half of the name's real words or sit within 300 m."""
    if not isinstance(p, dict) or p.get("error"):
        return False
    cat = p.get("category") or p.get("class")
    if not ((cat == "tourism" and p.get("type") in HOTEL_TYPES) or (cat == "building" and p.get("type") == "hotel")):
        return False
    words = [w for w in fold(h["name"]).split() if len(w) >= 3 and w not in SKIP_WORDS]
    names = " | ".join(fold(str(v)) for k, v in (p.get("namedetails") or {}).items() if k.startswith("name") or k == "int_name")
    if words and sum(1 for w in words if w in names) * 2 >= len(words):
        return True
    return dist_m(p, h) < 300


def name_share(p, h) -> float:
    """How much of our name the map's name for this place has, 0 to 1."""
    words = [w for w in fold(h["name"]).split() if len(w) >= 3 and w not in SKIP_WORDS]
    names = " | ".join(fold(str(v)) for k, v in ((p or {}).get("namedetails") or {}).items() if k.startswith("name") or k == "int_name")
    return sum(1 for w in words if w in names) / len(words) if words else 0.0


def same_name(p, h) -> bool:
    """One of the map's names has exactly our name's real words, so it is this hotel even when our pin is a few hundred
    metres out. Both ways, or Four Seasons Bogotá became its sister hotel Casa Medina (29 Dec 2026)."""
    def words(t: str) -> list:
        return sorted(w for w in fold(t).split() if len(w) >= 2 and w not in SKIP_WORDS)  # The Venice Venice Hotel
    ours = words(h["name"])
    return bool(ours) and any(words(str(v)) == ours for k, v in ((p or {}).get("namedetails") or {}).items() if k.startswith("name") or k == "int_name")


def local_name_from(nd: dict | None, lang: str, english: str, traditional: bool) -> str | None:
    if not nd:
        return None
    if lang == "zh":
        keys = ["name:zh-Hant", "name:zh_Hant", "name:zh-HK", "name:zh-TW", "name:zh"] if traditional else ["name:zh-Hans", "name:zh_Hans", "name:zh"]
    elif lang == "no":
        keys = ["name:no", "name:nb"]
    else:
        keys = [f"name:{lang}"]
    cand = next((nd[k] for k in keys if nd.get(k)), None)
    base = nd.get("name")
    if not cand and base:
        if lang not in LATIN:
            cand = base if NON_LATIN.search(base) else None
        elif nd.get("name:en") and nd["name:en"].strip().lower() != base.strip().lower():
            cand = base
        elif fold(base) == fold(english) and base.strip() != english.strip():
            cand = base  # the same name with its local letters (Hotel Ranga -> Hotel Rangá)
    if not cand:
        return None
    cand = cand.strip()
    if cand.lower() == english.strip().lower():
        return None
    # a script check for non-Latin languages: the "local" name must actually be in that script
    if lang not in LATIN and not NON_LATIN.search(cand):
        return None
    return cand


def address_from(ad: dict | None, lang: str) -> str | None:
    if not ad:
        return None
    hn, road = ad.get("house_number"), ad.get("road")
    street = (f"{hn} {road}" if lang in NUMBER_FIRST else f"{road} {hn}") if road and hn else road
    parts = [street, ad.get("suburb") or ad.get("quarter") or ad.get("neighbourhood"),
             ad.get("city_district") or ad.get("district"),
             ad.get("city") or ad.get("town") or ad.get("village") or ad.get("municipality") or ad.get("county") or ad.get("state")]
    out: list[str] = []
    for p in parts:
        if p and p not in out:
            out.append(p)
    return ", ".join(out) or None


def lookup(osm: Osm, h: dict, lang: str) -> dict | None:
    traditional = (h.get("country") or "").strip().lower() in TRADITIONAL
    al = "zh-Hant,zh" if lang == "zh" and traditional else lang
    lat, lng = h["lat"], h["lng"]
    box = f"{lng - 0.03},{lat + 0.03},{lng + 0.03},{lat - 0.03}"
    q = urllib.parse.quote(re.sub(r"^The\s+", "", h["name"], flags=re.I))
    j = osm.get(f"https://nominatim.openstreetmap.org/search?q={q}&format=jsonv2&namedetails=1&addressdetails=1"
                f"&limit=3&bounded=1&viewbox={box}&accept-language={al}")
    p = next((x for x in j if is_the_hotel(x, h)), None) if isinstance(j, list) else None
    name = local_name_from((p or {}).get("namedetails"), lang, h["name"], traditional)
    # The street only ever comes from the hotel's own entry on the map. The road nearest to our pin is a guess, and this is
    # shown to a taxi driver: The St. Regis Bali said "Mayaloka Residence III", the houses next door (29 Dec 2026). A hotel
    # that isn't on the map gets its district and town.
    ad = p.get("address") if p and (same_name(p, h) or (dist_m(p, h) < 300 and name_share(p, h) >= 0.5)) else None
    if not (ad or {}).get("road"):
        rj = osm.get(f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lng}&format=jsonv2&zoom=18"
                     f"&addressdetails=1&namedetails=1&accept-language={al}")
        rj = rj if isinstance(rj, dict) else {}
        same = is_the_hotel(rj, h) and name_share(rj, h) >= 0.5  # not the hotel next door
        if not name and same:
            name = local_name_from(rj.get("namedetails"), lang, h["name"], traditional)
        if same and not ad:
            ad = rj.get("address")
        if not ad:
            ad = {k: v for k, v in (rj.get("address") or (p or {}).get("address") or {}).items() if k not in ("road", "house_number")}
    address = address_from(ad, lang)
    if not name and not address:
        return None
    row = {"lang": lang}
    if name:
        row["name"] = name
    if address:
        row["address"] = address
    return row


OVERRIDES = ROOT / "data" / "hotel-local-names-overrides.json"


def overrides() -> dict:
    """Hand-checked rows (official names, the hotel's own address) that beat the map, e.g. OpenStreetMap gave Aman Nai Lert
    Bangkok the Thai name of the Mövenpick next door (12 Dec 2026). Field by field; null removes the map's value."""
    try:
        hs = json.loads(OVERRIDES.read_text(encoding="utf-8")).get("hotels") or {}
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in hs.items() if isinstance(v, dict)}


def apply_overrides(rows: dict, ov: dict) -> dict:
    out = dict(rows)
    for k, v in ov.items():
        row = dict(out.get(k) or {})
        for f in ("lang", "name", "address"):
            if f in v:
                if v[f]:
                    row[f] = v[f]
                else:
                    row.pop(f, None)
        if row.get("name") or row.get("address"):
            out[k] = row
        else:
            out.pop(k, None)
    return out


def write(rows: dict) -> None:
    ov = overrides()
    # a "local name" several hotels share is a bare brand ("The Ritz-Carlton", "Four Seasons") or a neighbour's name:
    # never show it unless a hand-checked row says so (12 Dec 2026)
    seen: dict = {}
    for k, r in rows.items():
        if r.get("name"):
            seen.setdefault(r["name"], []).append(k)
    rows = {k: ({x: y for x, y in r.items() if x != "name"} if len(seen.get(r.get("name"), [])) > 1 else r) for k, r in rows.items()}
    rows = apply_overrides(rows, ov)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "OpenStreetMap contributors (ODbL), via Nominatim. Names only where the map has a local-language name.",
        "hotels": dict(sorted(rows.items())),
    }, ensure_ascii=False, indent=0, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hotels", default=str(ROOT / "data" / "app-tables.json"))
    ap.add_argument("--cache", default=os.path.expanduser("~/.cache/stayodds/nominatim-local-names.jsonl"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--country", default="")
    a = ap.parse_args()

    src = json.loads(Path(a.hotels).read_text(encoding="utf-8"))
    props = src.get("properties") if isinstance(src, dict) and "properties" in src else src.get("hotels", [])
    hotels = []
    for r in props:
        try:
            lat, lng = float(r.get("lat")), float(r.get("lng"))
        except (TypeError, ValueError):
            continue
        if not r.get("id") or not r.get("name") or (lat == 0 and lng == 0):
            continue
        city = r.get("city") or r.get("location") or ""
        lang = lang_for(r.get("country") or "", city)
        if not lang or (a.country and (r.get("country") or "").lower() != a.country.lower()):
            continue
        hotels.append(({"id": r["id"], "name": r["name"].strip(), "country": r.get("country"), "lat": lat, "lng": lng}, lang))
    if a.limit:
        hotels = hotels[: a.limit]

    rows: dict = {}
    if OUT.exists():
        try:
            rows = json.loads(OUT.read_text(encoding="utf-8")).get("hotels", {})
        except Exception:
            rows = {}
    osm = Osm(Path(a.cache))
    print(f"{len(hotels)} hotels to check ({len(osm.cache)} cached answers)", flush=True)
    for i, (h, lang) in enumerate(hotels, 1):
        row = lookup(osm, h, lang)
        if row:
            rows[h["id"]] = row
        else:
            rows.pop(h["id"], None)
        if i % 50 == 0:
            write(rows)
            print(f"{i}/{len(hotels)} done, {sum(1 for r in rows.values() if r.get('name'))} names, "
                  f"{sum(1 for r in rows.values() if r.get('address'))} addresses, {osm.asked} asked", flush=True)
    write(rows)
    print(f"finished: {len(rows)} hotels, {sum(1 for r in rows.values() if r.get('name'))} with a local name, "
          f"{sum(1 for r in rows.values() if r.get('address'))} with a local address", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
