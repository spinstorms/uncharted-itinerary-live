#!/usr/bin/env python3
"""Fill the gaps in the awards lists (Oliver, 29 Dec 2026): hotels on the Forbes and LA LISTE lists StayOdds did not have.

  award_gap.py fill   LiteAPI only (free, no Supabase): match every new hotel, and re-match the ones whose record belonged
                      to another hotel of the same name. Writes data/award-gap-2026-12-fill.json to be checked by eye.
  award_gap.py send   One run of writes to Supabase, no reads. Dry run unless --live.
Input: data/award-gap-2026-12.json
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb  # noqa: E402
from complete_hotels import EXTRA_ISO, best_match, km  # noqa: E402
from enrich_missing_hotels import COUNTRY_TO_ISO2, strip_accents  # noqa: E402
from normalize_regions_and_prices import resolve_macro_region  # noqa: E402
from sync_250_hotels import extract_key_facts_from_nuitee, nuitee_get  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
SRC, FILL = DATA / "award-gap-2026-12.json", DATA / "award-gap-2026-12-fill.json"
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def fill() -> int:
    key = os.environ["NUITEE_API_KEY"]
    src = json.loads(SRC.read_text(encoding="utf-8"))
    directory = json.loads((DATA / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    repair = {h["id"] for h in src.get("repair", [])}
    used = {str(h["nuiteeHotelId"]) for h in directory if h.get("nuiteeHotelId") and h["id"] not in repair}
    probe = nuitee_get("/v3.0/data/hotel?hotelId=lp2b744", key)
    print("LiteAPI answers:", bool((probe or {}).get("data")))
    if not (probe or {}).get("data"):
        return 1

    old = json.loads(FILL.read_text(encoding="utf-8")) if FILL.exists() else {}
    reject = src.get("reject", {})
    keep = {k: v for k, v in old.items() if v.get("match") and k not in reject}
    used |= {v["match"] for v in keep.values()}

    def near(h):
        """What LiteAPI has around the pin and under the name, for choosing by hand."""
        seen = {}
        qs = [{"hotelName": re.split(r"[,(]| - ", h["name"])[0].strip(), "limit": 15}]
        if h.get("lat"):
            qs.append({"latitude": h["lat"], "longitude": h["lng"], "radius": 1500, "limit": 60})
        for q in qs:
            res = nuitee_get("/v3.0/data/hotels?" + urllib.parse.urlencode(q), key)
            if res is None:
                seen["error " + str(len(q))] = "no answer from LiteAPI"
            for c in (res or {}).get("data") or []:
                la, ln = c.get("latitude"), c.get("longitude")
                d = round(km(h["lat"], h["lng"], la, ln), 2) if h.get("lat") and la else None
                seen[str(c.get("id"))] = f"{c.get('name')} | {c.get('city')} | {d} km" + (" | already used" if str(c.get("id")) in used else "")
        return seen

    def one(h):
        if h["id"] in keep:
            return h["id"], keep[h["id"]]
        if h["id"] in reject:
            return h["id"], {"match": None, "why": "rejected by eye: " + reject[h["id"]], "iso": "", "near": near(h)}
        if h["id"] in src.get("chosen", {}):
            h = {**h, "chosen": src["chosen"][h["id"]]}
        cn = strip_accents(h["country"]).lower().strip()
        iso = COUNTRY_TO_ISO2.get(cn) or EXTRA_ISO.get(cn, "")
        m, why = ({"id": h["chosen"]}, "chosen by eye") if h.get("chosen") else best_match(h, iso, key, used)
        if not m:
            return h["id"], {"match": None, "why": why, "iso": iso, "near": near(h)}
        d = (nuitee_get(f"/v3.0/data/hotel?hotelId={urllib.parse.quote(str(m['id']))}", key) or {}).get("data") or {}
        loc = d.get("location") or {}
        la, ln = loc.get("latitude"), loc.get("longitude")
        kf = extract_key_facts_from_nuitee(d)
        photos = [str(d.get("main_photo") or "")] + [str(i.get("urlHd") or i.get("url") or "") for i in d.get("hotelImages") or [] if isinstance(i, dict)]
        return h["id"], {"match": str(m["id"]), "name": d.get("name"), "address": d.get("address"), "city": d.get("city"), "why": why,
                         "lat": la, "lng": ln, "km": round(km(h["lat"], h["lng"], la, ln), 2) if h.get("lat") and la else None,
                         "rating": d.get("rating"), "reviewCount": d.get("reviewCount"), "stars": d.get("starRating"),
                         "facts": kf, "photos": [p for p in dict.fromkeys(photos) if p.startswith("http")][:16]}

    todo = src["hotels"] + src.get("repair", [])
    with ThreadPoolExecutor(max_workers=3) as ex:
        out = dict(ex.map(one, todo))
    FILL.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    got = [v for v in out.values() if v["match"]]
    print(f"{len(got)} of {len(todo)} matched; {sum(1 for v in got if v['photos'])} with photos; {sum(1 for v in got if v['rating'])} with a score")
    for k, v in out.items():
        if k in keep:
            continue
        print(f"  {k}: " + (f"{v['name']} | {v['km']} km | {v['rating']} ({v['reviewCount']})" if v["match"] else "NO MATCH " + v["why"] + " " + v["iso"]))
        for i, n in (v.get("near") or {}).items():
            print(f"      ~ {i} {n}")
    return 0


def post(live, table, conflict, rows, mode="merge-duplicates"):
    shapes: dict[tuple, list] = {}
    for r in rows:
        shapes.setdefault(tuple(sorted(r)), []).append(r)
    for rs in shapes.values():
        for i in range(0, len(rs), 200):
            print(f"  POST {table}: {len(rs[i:i + 200])} rows ({mode})")
            if live:
                sb("POST", f"/rest/v1/{table}?on_conflict={urllib.parse.quote(conflict)}", rs[i:i + 200],
                   {"Prefer": f"resolution={mode},return=minimal"})


def send(live: bool) -> int:
    src = json.loads(SRC.read_text(encoding="utf-8"))
    props = [{"id": h["id"], "name": h["name"], "brand": h["brand"], "city": h["city"], "country": h["country"],
              "region": resolve_macro_region(h["country"], ""), "lat": h["lat"], "lng": h["lng"], "tier": "global_directory",
              "visited_by_founder": False, "price_tier": "", "nuitee_hotel_id": h.get("nuitee_hotel_id"),
              "hero_image_url": h.get("photo", ""), "image_license_source": h.get("photo_source") or ("nuitee_connect" if h.get("photo") else "")}
             for h in src["hotels"]]
    bad = [p["id"] for p in props if not re.fullmatch(r"[a-z0-9-]+", p["id"]) or not p["name"] or not p["country"]]
    assert not bad, bad
    print(f"{len(props)} hotels, {len(src['awards'])} awards{'' if live else ' (dry run, nothing sent)'}")
    post(live, "properties", "id", props, "ignore-duplicates")
    post(live, "official_awards", "property_id,award_body,label", [{**a, "verified_at": NOW} for a in src["awards"]])
    post(live, "licensed_guest_scores", "property_id,partner_source", [{**g, "verified_at": NOW} for g in src.get("guest", [])])
    post(live, "property_facts", "property_id", [{**f, "verified_at": NOW} for f in src.get("facts", [])])
    for p in src.get("patch", []):
        print(f"  PATCH properties {p['id']}: {', '.join(k for k in p if k != 'id')}")
        if live:
            sb("PATCH", f"/rest/v1/properties?id=eq.{p['id']}", {k: v for k, v in p.items() if k != "id"}, {"Prefer": "return=minimal"})
    for row in src.get("delete", []):
        q = "&".join(f"{k}=eq.{urllib.parse.quote(str(v), safe='')}" for k, v in row.items() if k not in ("table", "why"))
        assert "property_id=eq." in q and q.count("&") >= 1, row
        print(f"  DELETE {row['table']} {q}")
        if live:
            sb("DELETE", f"/rest/v1/{row['table']}?{q}", None, {"Prefer": "return=minimal"})
    return 0


if __name__ == "__main__":
    sys.exit(fill() if sys.argv[1] == "fill" else send("--live" in sys.argv))
