#!/usr/bin/env python3
"""Check every hotel's map pin against free sources and fix the wrong ones.

Sources (both free):
  1. LiteAPI /v3.0/data/hotel (hotels with a nuitee_hotel_id): the supplier's own coordinates,
     used only when LiteAPI's hotel name still matches ours.
  2. OpenStreetMap Nominatim (hotels without one, or whose LiteAPI name doesn't match):
     used only for a hotel/resort result whose name matches ours, within 40 km of the old pin.

Nothing is guessed: if neither source gives a confident match the pin is left alone and listed
in data/pin-audit.json for a human to check.

Usage: fix_pins.py            (report only)
       fix_pins.py --write    (also save the corrected pins to Supabase)
Env: SUPABASE_URL, SUPABASE_SECRET_KEY, NUITEE_API_KEY
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb, sb_all  # noqa: E402
from complete_hotels import BRANDW, km, similarity, words  # noqa: E402
from sync_250_hotels import nuitee_get  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MOVE_KM = 0.12  # smaller differences are the same building
OSM_MAX_KM = 40.0
HOTEL_TYPES = {"hotel", "resort", "guest_house", "motel", "chalet", "apartment", "hostel", "villa", "camp_site", "lodge"}


def name_score(ours: str, theirs: str, city: str = "") -> float:
    a, b = words(ours), words(theirs)
    core = a - BRANDW - words(city)
    if core and not (core & b):
        return 0.0
    return similarity(a, b)


def lite_point(p: dict, key: str) -> dict | None:
    d = (nuitee_get(f"/v3.0/data/hotel?hotelId={urllib.parse.quote(str(p['nuitee_hotel_id']))}", key) or {}).get("data") or {}
    loc = d.get("location") or {}
    lat, lng = loc.get("latitude"), loc.get("longitude")
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or (abs(lat) < 0.01 and abs(lng) < 0.01):
        return None
    return {"lat": float(lat), "lng": float(lng), "name": str(d.get("name") or ""), "address": str(d.get("address") or "")}


def osm_point(p: dict) -> dict | None:
    best = None
    for q in (f"{p['name']}, {p.get('city') or ''}, {p.get('country') or ''}", f"{p['name']}, {p.get('country') or ''}"):
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 5, "addressdetails": 0})
        req = urllib.request.Request(url, headers={"User-Agent": "StayOdds pin check (stayodds.com; oliver)", "Accept-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                res = json.loads(r.read().decode("utf-8"))
        except Exception:
            res = []
        time.sleep(1.1)  # Nominatim policy: at most 1 request a second
        for c in res:
            if c.get("category") not in ("tourism", "building", "leisure", "amenity") or (c.get("category") == "tourism" and c.get("type") not in HOTEL_TYPES):
                continue
            nm = c.get("name") or str(c.get("display_name") or "").split(",")[0]
            s = name_score(p["name"], nm, p.get("city") or "")
            if s >= 0.6 and (best is None or s > best["score"]):
                best = {"lat": float(c["lat"]), "lng": float(c["lon"]), "name": nm, "score": round(s, 2)}
        if best:
            break
    return best


def has(p: dict) -> bool:
    return isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lng"), (int, float)) and not (abs(p["lat"]) < 0.01 and abs(p["lng"]) < 0.01)


def main() -> None:
    write = "--write" in sys.argv
    key = os.environ.get("NUITEE_API_KEY", "")
    props = sb_all("properties", "id,name,city,country,lat,lng,nuitee_hotel_id")
    print(f"{len(props)} hotels")

    lite_ids = [p for p in props if p.get("nuitee_hotel_id") and key]
    with ThreadPoolExecutor(max_workers=6) as ex:
        lite = dict(zip([p["id"] for p in lite_ids], ex.map(lambda p: lite_point(p, key), lite_ids)))

    fixes, kept, unsure = [], 0, []
    need_osm = []
    for p in props:
        lp = lite.get(p["id"])
        if lp and name_score(p["name"], lp["name"], p.get("city") or "") >= 0.5:
            d = km(p["lat"], p["lng"], lp["lat"], lp["lng"]) if has(p) else None
            if d is None or d > MOVE_KM:
                fixes.append({"id": p["id"], "name": p["name"], "source": "liteapi", "matched": lp["name"], "old": [p.get("lat"), p.get("lng")], "new": [lp["lat"], lp["lng"]], "moved_km": None if d is None else round(d, 2)})
            else:
                kept += 1
        else:
            need_osm.append(p)

    print(f"LiteAPI: {kept} pins already right, {len(fixes)} to move; checking {len(need_osm)} on OpenStreetMap")
    for p in need_osm:
        op = osm_point(p)
        if not op:
            unsure.append({"id": p["id"], "name": p["name"], "city": p.get("city"), "country": p.get("country"), "pin": [p.get("lat"), p.get("lng")]})
            continue
        d = km(p["lat"], p["lng"], op["lat"], op["lng"]) if has(p) else None
        if d is not None and d > OSM_MAX_KM:
            unsure.append({"id": p["id"], "name": p["name"], "city": p.get("city"), "country": p.get("country"), "pin": [p.get("lat"), p.get("lng")], "osm": op, "osm_km": round(d, 1)})
        elif d is None or d > MOVE_KM:
            fixes.append({"id": p["id"], "name": p["name"], "source": "openstreetmap", "matched": op["name"], "old": [p.get("lat"), p.get("lng")], "new": [op["lat"], op["lng"]], "moved_km": None if d is None else round(d, 2)})
        else:
            kept += 1

    fixes.sort(key=lambda f: -(f["moved_km"] or 999))
    for f in fixes[:80]:
        print(f"MOVE {f['moved_km']} km  {f['name']}  ({f['source']}: {f['matched']})")
    print(f"\nRight already: {kept}; moved: {len(fixes)}; not confident (left alone): {len(unsure)}")
    for u in unsure:
        print(f"UNSURE {u['name']} | {u.get('city')} {u.get('country')} | {u.get('osm_km', '')}")

    (ROOT / "data" / "pin-audit.json").write_text(json.dumps({
        "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "right": kept, "moved": fixes, "unsure": unsure,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    if write:
        for f in fixes:
            sb("PATCH", f"/rest/v1/properties?id=eq.{urllib.parse.quote(f['id'])}", {"lat": f["new"][0], "lng": f["new"][1]}, {"Prefer": "return=minimal"})
        print(f"Saved {len(fixes)} pins to Supabase")


if __name__ == "__main__":
    main()
