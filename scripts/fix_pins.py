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


GENERIC = {"the", "hotel", "hotels", "resort", "resorts", "spa", "and", "&", "villas", "villa", "clifftop", "lodge", "suites", "a", "by", "at", "de", "du", "la", "le", "private", "island", "luxury", "collection", "retreat", "residences"}


def variants(name: str) -> list[str]:
    import re
    out = [name, re.split(r"[,—–(]| - | \| ", name)[0].strip()]
    w = [x for x in re.split(r"\s+", out[1]) if x.lower().strip("&") not in GENERIC]
    if w:
        out.append(" ".join(w))
        if out[1].lower().startswith("the "):
            out.append("The " + " ".join(w))
    return [v for v in dict.fromkeys(out) if len(v) >= 3]


OSM_CATS = {"tourism", "leisure", "building", "amenity"}
OSM_TYPES = HOTEL_TYPES | {"beach_resort", "resort", "hotel", "yes"}


def osm_point(p: dict) -> dict | None:
    best = None
    for v in variants(p["name"]):
        q = f"{v}, {p.get('country') or ''}"
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 5})
        req = urllib.request.Request(url, headers={"User-Agent": "StayOdds pin check (stayodds.com)", "Accept-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                res = json.loads(r.read().decode("utf-8"))
        except Exception:
            res = []
        time.sleep(1.05)  # Nominatim policy: at most 1 request a second
        for c in res:
            if c.get("category") not in OSM_CATS or c.get("type") not in OSM_TYPES:
                continue
            nm = c.get("name") or str(c.get("display_name") or "").split(",")[0]
            extra = {w for w in words(nm) if w not in GENERIC} - words(p["name"]) - words(p.get("city") or "") - words(p.get("country") or "")
            if len(extra) > 1:
                continue  # their name has words ours doesn't: a different place
            sc = max(name_score(x, nm, p.get("city") or "") for x in variants(p["name"]))
            if sc >= 0.6 and (best is None or sc > best["score"]):
                best = {"lat": float(c["lat"]), "lng": float(c["lon"]), "name": nm, "score": round(sc, 2)}
        if best:
            break
    return best


def has(p: dict) -> bool:
    return isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lng"), (int, float)) and not (abs(p["lat"]) < 0.01 and abs(p["lng"]) < 0.01)


def apply_audit() -> None:
    a = json.loads((ROOT / "data" / "pin-audit.json").read_text(encoding="utf-8"))
    for f in a["moved"]:
        sb("PATCH", f"/rest/v1/properties?id=eq.{urllib.parse.quote(f['id'])}", {"lat": f["new"][0], "lng": f["new"][1]}, {"Prefer": "return=minimal"})
    print(f"Saved {len(a['moved'])} pins from data/pin-audit.json ({a['checkedAt']})")


def decide(p: dict, lp: dict | None, moves: list, unsure: list, wrong_lite: list, lite_min: float = 0.6) -> int:
    """Returns 1 when the pin is already right."""
    P = (p["lat"], p["lng"]) if has(p) else None
    L = (lp["lat"], lp["lng"]) if lp and name_score(p["name"], lp["name"], p.get("city") or "") >= lite_min else None
    op = osm_point(p)
    O = (op["lat"], op["lng"]) if op else None
    if O and P and km(*P, *O) > OSM_MAX_KM and not (L and km(*L, *O) <= 2):
        O = None  # a namesake far away
    ref = O or P
    if lp and ref and km(lp["lat"], lp["lng"], *ref) > 15:
        wrong_lite.append({"id": p["id"], "name": p["name"], "lite_id": p.get("nuitee_hotel_id"), "lite_name": lp["name"], "km": round(km(lp["lat"], lp["lng"], *ref))})
        L = None
    target, why = None, ""
    if O and L:
        if km(*O, *L) <= 2:
            target, why = O, "openstreetmap+liteapi agree"
        elif P and (km(*P, *O) <= 0.3 or km(*P, *L) <= 0.3):
            target, why = P, "keep"
        else:
            unsure.append({"id": p["id"], "name": p["name"], "why": f"OSM and LiteAPI {km(*O, *L):.1f} km apart", "pin": P, "osm": O, "lite": L})
            return 0
    elif O:
        target, why = O, f"openstreetmap ({op['name']})"
    elif L and (P is None or km(*P, *L) <= 15):
        target, why = L, f"liteapi ({lp['name']})"
    else:
        unsure.append({"id": p["id"], "name": p["name"], "why": "no confident source", "pin": P, "city": p.get("city"), "country": p.get("country")})
        return 0
    d = km(*P, *target) if P else None
    if d is None or d > MOVE_KM:
        moves.append({"id": p["id"], "name": p["name"], "source": why, "old": P, "new": target, "moved_km": None if d is None else round(d, 2)})
        return 0
    return 1


def main() -> None:
    if "--apply-audit" in sys.argv:
        return apply_audit()
    write = "--write" in sys.argv
    key = os.environ.get("NUITEE_API_KEY", "")
    props = sb_all("properties", "id,name,city,country,lat,lng,nuitee_hotel_id")
    print(f"{len(props)} hotels", flush=True)

    lite_ids = [p for p in props if p.get("nuitee_hotel_id") and key]
    with ThreadPoolExecutor(max_workers=6) as ex:
        lite = dict(zip([p["id"] for p in lite_ids], ex.map(lambda p: lite_point(p, key), lite_ids)))
    print(f"LiteAPI answered for {sum(1 for v in lite.values() if v)} hotels; now OpenStreetMap for every hotel (about 1 a second)", flush=True)

    moves, right, unsure, wrong_lite = [], 0, [], []
    old = None
    if "--recheck" in sys.argv:
        # recheck only the doubtful ones from the last audit, with a stricter LiteAPI name match
        old = json.loads((ROOT / "data" / "pin-audit.json").read_text(encoding="utf-8"))
        only = {f["id"] for f in old["moved"] if f["source"].startswith("liteapi")} | {u["id"] for u in old["unsure"]}
        props = [p for p in props if p["id"] in only]
        print(f"Rechecking {len(props)} doubtful hotels", flush=True)
    for n, p in enumerate(props, 1):
        if n % 100 == 0:
            print(f"  ...{n}/{len(props)}", flush=True)
        right += decide(p, lite.get(p["id"]), moves, unsure, wrong_lite, 0.7 if old else 0.6)
    if old:
        ids = {p["id"] for p in props}
        keep = lambda L: [x for x in L if x["id"] not in ids]  # noqa: E731
        moves, unsure = keep(old["moved"]) + moves, keep(old["unsure"]) + unsure
        wrong_lite = keep(old["wrongLiteapi"]) + wrong_lite
        right += old["right"]
    moves.sort(key=lambda f: -(f["moved_km"] or 999))
    for f in moves:
        print(f"MOVE {f['moved_km']} km | {f['name']} | {f['source']} | {f['old']} -> {f['new']}")
    for u in unsure:
        print(f"UNSURE {u['name']} | {u['why']}")
    for w in sorted(wrong_lite, key=lambda x: -x["km"]):
        print(f"WRONG-LITEAPI {w['name']} | {w['lite_id']} = {w['lite_name']} | {w['km']} km away")
    print(f"\nRight already: {right}; moved: {len(moves)}; left alone (no confident source): {len(unsure)}; LiteAPI linked to a different hotel: {len(wrong_lite)}")

    (ROOT / "data" / "pin-audit.json").write_text(json.dumps({
        "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "right": right, "moved": moves, "unsure": unsure, "wrongLiteapi": wrong_lite,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    if write:
        for f in moves:
            sb("PATCH", f"/rest/v1/properties?id=eq.{urllib.parse.quote(f['id'])}", {"lat": f["new"][0], "lng": f["new"][1]}, {"Prefer": "return=minimal"})
        print(f"Saved {len(moves)} pins to Supabase")

if __name__ == "__main__":
    main()
