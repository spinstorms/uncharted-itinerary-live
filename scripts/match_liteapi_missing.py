#!/usr/bin/env python3
"""Link hotels that have no LiteAPI id yet (Dec 2026), using only LiteAPI's free /data/hotels search.

Why: hotels without a LiteAPI id get no weekly price, so they drop out of the value-for-money charts and get no live
rates. complete_hotels.py matches new hotels once with strict rules and gives up; this pass looks again, wider, and
writes what it finds to data/property-corrections.json (properties.<id>.nuitee_hotel_id), which the site build, the
app data and the weekly price check all read. Nothing is written to Supabase (standing hold).

A link is accepted only when the LiteAPI record is clearly the same hotel:
  * the words that set it apart from its brand-mates match (e.g. "roma" in "Bulgari Hotel Roma"), and
  * its pin is within 1.5 km with a good name match, or within 5 km with a near-exact name (LiteAPI pins are rough).
Everything else goes to data/liteapi-match-review.json with the best candidate, for a person to check.
Hotels whose LiteAPI link was found to be wrong (set to null in the corrections, or in blockLiveRates) are skipped.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from complete_hotels import BRANDW, EXTRA_ISO, km, similarity, words  # noqa: E402
from enrich_missing_hotels import COUNTRY_TO_ISO2, strip_accents  # noqa: E402
from strict_names import different_hotel  # noqa: E402
from sync_250_hotels import nuitee_get  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORR = ROOT / "data" / "property-corrections.json"
REVIEW = ROOT / "data" / "liteapi-match-review.json"


# looked at by eye on 26 Dec 2026: the rule picks a neighbour or a private flat for these
NEVER = {"palazzo-portinari-salviati-residenza-depoca", "maia-resort-quy-nhon", "hotel-and-spa-du-castellet", "the-ritz-carlton-key-biscayne-miami", "encore-wynn-vegas"}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def candidates(h: dict, iso2: str, key: str) -> list[dict]:
    out: list[dict] = []
    lat, lng = _num(h.get("lat")), _num(h.get("lng"))
    if lat is not None and lng is not None and (lat or lng):
        qs = urllib.parse.urlencode({"latitude": lat, "longitude": lng, "radius": 6000, "limit": 300})
        out += (nuitee_get(f"/v3.0/data/hotels?{qs}", key) or {}).get("data") or []
    base = re.split(r"[,—–(]| - ", h["name"])[0].strip()
    for q in dict.fromkeys(n for n in (h["name"], base, base.replace("Bulgari", "Bvlgari")) if len(n) >= 4):
        params = {"hotelName": q, "limit": 30}
        if iso2:
            params["countryCode"] = iso2
        out += (nuitee_get(f"/v3.0/data/hotels?{urllib.parse.urlencode(params)}", key) or {}).get("data") or []
    seen, uniq = set(), []
    for c in out:
        cid = str(c.get("id") or "")
        if cid and cid not in seen:
            seen.add(cid)
            uniq.append(c)
    return uniq


NOT_HOTEL = re.compile(r"\b(tour|snorkel\w*|adventure|transfer|excursion|cruise|day trip|ticket)\b", re.I)
LOC_ALIAS = {"rome": {"roma"}, "roma": {"rome"}, "milan": {"milano"}, "milano": {"milan"}, "florence": {"firenze"},
             "venice": {"venezia"}, "naples": {"napoli"}, "lisbon": {"lisboa"}, "munich": {"munchen", "muenchen"},
             "vienna": {"wien"}, "prague": {"praha"}, "seville": {"sevilla"}, "bali": {"ubud", "seminyak"}}
# words a chain adds to a listing ("by IHG", "Autograph Collection") that don't change which hotel it is
CHAIN_EXTRA = {"by", "ihg", "marriott", "autograph", "collection", "preferred", "hotels", "resorts", "leading", "world",
               "small", "luxury", "lhw", "slh", "member", "design", "tribute", "portfolio", "curio", "mgallery", "relais",
               "chateaux", "boutique", "spa", "beach", "club", "resort", "hotel"}


def _loc(*parts: str) -> set[str]:
    out: set[str] = set()
    for p in parts:
        for w in words(p or ""):
            out.add(w)
            out |= LOC_ALIAS.get(w, set())
    return out


def judge(h: dict, iso2: str, key: str, used: set[str]) -> dict:
    ours = words(h["name"])
    lat, lng = _num(h.get("lat")), _num(h.get("lng"))
    best = None
    for c in candidates(h, iso2, key):
        cid = str(c.get("id"))
        cname = str(c.get("name") or "")
        if cid in used or NOT_HOTEL.search(cname):
            continue
        theirs = words(cname)
        loc = _loc(h.get("city") or "", h.get("country") or "", str(c.get("city") or ""), str(c.get("country") or ""))
        o_core, t_core = ours - BRANDW - loc - CHAIN_EXTRA, theirs - BRANDW - loc - CHAIN_EXTRA
        o_brand, t_brand = ours & BRANDW, theirs & BRANDW
        s = similarity(ours, theirs)
        d = None
        clat, clng = _num(c.get("latitude")), _num(c.get("longitude"))
        if lat is not None and lng is not None and clat is not None and clng is not None:
            d = km(lat, lng, clat, clng)
        # brand words must agree both ways (Four Seasons is not Four Points; Corinthia is not W)
        brand_ok = o_brand <= theirs and t_brand <= ours
        if o_core:
            need = max(1, -(-len(o_core) * 6 // 10))  # 60% of our distinctive words, rounded up
            core_ok = len(o_core & theirs) >= need and len(t_core - ours) <= max(1, len(o_core))
        else:  # e.g. "Bulgari Hotel Paris": only brand + place, so the listing may add nothing distinctive
            core_ok = bool(o_brand) and not (t_core - ours)
        clash = different_hotel(h["name"], cname, h.get("city") or h.get("location") or "", str(c.get("city") or ""), h.get("country") or "")
        ok = brand_ok and core_ok and not clash and d is not None and ((d <= 1.0 and s >= 0.5) or (d <= 3 and s >= 0.9))
        row = {"nuiteeId": cid, "name": cname, "km": round(d, 2) if d is not None else None, "score": round(s, 2), "ok": ok}
        rank = (ok, s, -(d if d is not None else 99))
        if best is None or rank > best[0]:
            best = (rank, row)
    return best[1] if best else {}


def main() -> int:
    key = os.environ["NUITEE_API_KEY"]
    hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    corr = json.loads(CORR.read_text(encoding="utf-8"))
    props = corr.setdefault("properties", {})
    blocked = set((json.loads((ROOT / "data" / "live-rate-coverage.json").read_text(encoding="utf-8")).get("blockLiveRates") or {}))
    wrong = {k for k, v in props.items() if "nuitee_hotel_id" in v and not v["nuitee_hotel_id"]}
    used = {str(h["nuiteeHotelId"]) for h in hotels if h.get("nuiteeHotelId")}
    used |= {str(v["nuitee_hotel_id"]) for v in props.values() if v.get("nuitee_hotel_id")}
    done = {k for k, v in props.items() if v.get("nuitee_hotel_id")}  # linked since the directory was last built
    todo = [h for h in hotels if not h.get("nuiteeHotelId") and h["id"] not in done and h["id"] not in blocked and h["id"] not in wrong]
    print(f"{len(todo)} hotels without a LiteAPI id")

    def job(h):
        cn = strip_accents(str(h.get("country") or "")).lower().strip()
        return h, judge(h, COUNTRY_TO_ISO2.get(cn) or EXTRA_ISO.get(cn, ""), key, used)

    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(job, todo))
    deny = (set(os.environ.get("DENY", "").split(",")) - {""}) | NEVER
    linked, review = 0, {}
    for h, m in results:
        if m.get("ok") and m["nuiteeId"] not in used and h["id"] not in deny:
            used.add(m["nuiteeId"])
            props.setdefault(h["id"], {})["nuitee_hotel_id"] = m["nuiteeId"]
            linked += 1
            print(f"  linked {h['id']} -> {m['name']} ({m['km']} km, {m['score']})")
        else:
            review[h["id"]] = {"name": h["name"], "city": h.get("city"), "country": h.get("country"), "best": m or None}
    CORR.write_text(json.dumps(corr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REVIEW.write_text(json.dumps({"note": "Hotels with no safe LiteAPI match: best candidate for a person to check",
                                  "hotels": review}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Linked {linked}; {len(review)} left for review")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
