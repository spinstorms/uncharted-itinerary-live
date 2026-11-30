#!/usr/bin/env python3
"""Find hotels whose LiteAPI link points at a different hotel, and fix them (all free).

A link is wrong when LiteAPI's own location for the linked hotel is more than 5 km from our
(now checked) map pin. For each wrong link:
  - try a fresh LiteAPI match near our pin (same rules as complete_hotels, but the match must be
    within 1 km and have a strong name match); else clear the link (no live prices beats wrong ones)
  - remove everything that came from the wrong record: the LiteAPI guest score, LiteAPI-written
    facts, a LiteAPI hero photo and thumbnail, its photo gallery and its price snapshot
Also sets pins given by Oliver and deletes hotels he asked to remove.

Usage: fix_links.py [--write]
Env: SUPABASE_URL, SUPABASE_SECRET_KEY, NUITEE_API_KEY
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb, sb_all  # noqa: E402
from complete_hotels import EXTRA_ISO, best_match, km, similarity, words  # noqa: E402
from enrich_missing_hotels import COUNTRY_TO_ISO2, strip_accents  # noqa: E402
from fix_pins import GENERIC, has, lite_point  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WRONG_KM = 5.0

# pins Oliver gave us (Google Maps plus code 5544+X53, Ungasan)
OWNER_PINS = {"heights-melasti-bali": (-8.8426125, 115.1554219)}
# hotels Oliver asked to remove
REMOVE = {"tourists"}


SOFT = GENERIC | {"relais", "chateaux", "chateau", "member", "design", "hotels", "unbound", "hyatt", "marriott",
                  "hilton", "in", "of", "all", "inclusive", "superior", "boutique", "palace", "by", "an", "slh"}


def extra_words(ours: dict, theirs: str) -> set[str]:
    """Words in their name that ours (with its town and country) doesn't have."""
    mine = words(ours["name"]) | words(ours.get("city") or "") | words(ours.get("country") or "")
    return {w for w in words(theirs) if w not in SOFT and not w.isdigit()} - mine


def same_hotel(ours: dict, theirs: str) -> bool:
    core = words(ours["name"]) - SOFT
    return bool(core & words(theirs)) and not extra_words(ours, theirs)


def q(pid: str) -> str:
    return urllib.parse.quote(pid)


def main() -> None:
    write = "--write" in sys.argv
    key = os.environ["NUITEE_API_KEY"]

    if write:
        for pid, (lat, lng) in OWNER_PINS.items():
            sb("PATCH", f"/rest/v1/properties?id=eq.{q(pid)}", {"lat": lat, "lng": lng}, {"Prefer": "return=minimal"})
            print(f"Pin set from Oliver: {pid} -> {lat}, {lng}")
        for pid in REMOVE:
            sb("DELETE", f"/rest/v1/properties?id=eq.{q(pid)}", None, {"Prefer": "return=minimal"})
            print(f"Removed hotel: {pid}")

    props = [p for p in sb_all("properties", "id,name,city,country,lat,lng,nuitee_hotel_id,hero_image_url,image_license_source") if p["id"] not in REMOVE]
    linked = [p for p in props if p.get("nuitee_hotel_id") and has(p)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        lite = dict(zip([p["id"] for p in linked], ex.map(lambda p: lite_point(p, key), linked)))

    bad = []
    for p in linked:
        lp = lite.get(p["id"])
        if not lp:
            continue
        d = km(p["lat"], p["lng"], lp["lat"], lp["lng"])
        # same name and within 80 km: the right hotel, LiteAPI's own location is just rough
        if d > WRONG_KM and not (d <= 80 and same_hotel(p, lp["name"])):
            bad.append((p, lp, d))
    print(f"{len(linked)} linked hotels checked; {len(bad)} linked to a hotel more than {WRONG_KM:.0f} km away")

    used = {str(p["nuitee_hotel_id"]) for p in props if p.get("nuitee_hotel_id")}
    gp_ = ROOT / "data" / "hotel-gallery.json"
    gallery = json.loads(gp_.read_text(encoding="utf-8")) if gp_.exists() else {}
    report = []
    for p, lp, d in sorted(bad, key=lambda x: -x[2]):
        cn = strip_accents(str(p.get("country") or "")).lower().strip()
        iso2 = COUNTRY_TO_ISO2.get(cn) or EXTRA_ISO.get(cn, "")
        m, why = best_match(p, iso2, key, used)
        new_id = None
        if m and isinstance(m.get("latitude"), (int, float)) and km(p["lat"], p["lng"], m["latitude"], m["longitude"]) <= 1.0 \
                and similarity(words(p["name"]), words(str(m.get("name") or ""))) >= 0.75 and len(extra_words(p, str(m.get("name") or ""))) <= 1:
            new_id = str(m["id"])
        else:
            # the photo gallery may already know the right LiteAPI record (matched by name)
            gid = next((sect[p["id"]].get("liteapiId") for sect in gallery.values()
                        if isinstance(sect, dict) and isinstance(sect.get(p["id"]), dict)), None)
            gp = lite_point({"nuitee_hotel_id": gid}, key) if gid and gid != p["nuitee_hotel_id"] and gid not in used else None
            if gp and km(p["lat"], p["lng"], gp["lat"], gp["lng"]) <= 1.0 and same_hotel(p, gp["name"]):
                m, new_id = {"name": gp["name"]}, str(gid)
        if new_id:
            used.add(new_id)
        report.append({"id": p["id"], "name": p["name"], "old_id": p["nuitee_hotel_id"], "old_name": lp["name"], "km": round(d),
                       "new_id": new_id, "new_name": (m or {}).get("name") if new_id else None})
        print(f"{'REMATCH' if new_id else 'CLEARED'} {p['name']} | was {lp['name']} ({d:.0f} km away)" + (f" | now {m.get('name')}" if new_id else ""))

    if write and report:
        snaps_p = ROOT / "data" / "price-snapshots.json"
        snaps = json.loads(snaps_p.read_text(encoding="utf-8")) if snaps_p.exists() else {}
        gal_p = ROOT / "data" / "hotel-gallery.json"
        gal = json.loads(gal_p.read_text(encoding="utf-8")) if gal_p.exists() else {}
        cov_p = ROOT / "data" / "live-rate-coverage.json"
        cov = json.loads(cov_p.read_text(encoding="utf-8")) if cov_p.exists() else {}
        byid = {p["id"]: p for p in props}
        for r in report:
            pid = r["id"]
            p = byid[pid]
            patch = {"nuitee_hotel_id": r["new_id"]}
            if (p.get("image_license_source") or "") == "nuitee_connect" or "cupid.travel" in (p.get("hero_image_url") or ""):
                patch.update({"hero_image_url": "", "image_license_source": None})
                for ext in ("webp", "jpg"):
                    t = ROOT / "assets" / "thumbs" / f"{pid}.{ext}"
                    if t.exists():
                        t.unlink()
            sb("PATCH", f"/rest/v1/properties?id=eq.{q(pid)}", patch, {"Prefer": "return=minimal"})
            sb("DELETE", f"/rest/v1/licensed_guest_scores?property_id=eq.{q(pid)}&partner_source=eq.nuitee_connect", None, {"Prefer": "return=minimal"})
            sb("DELETE", f"/rest/v1/property_facts?property_id=eq.{q(pid)}&source_note=like.*Nu*", None, {"Prefer": "return=minimal"})
            (snaps.get("prices") or {}).pop(pid, None)
            for sect in gal.values():
                if isinstance(sect, dict) and isinstance(sect.get(pid), dict) and sect[pid].get("liteapiId") == r["old_id"]:
                    sect.pop(pid)
            if not r["new_id"]:
                cov.setdefault("blockLiveRates", {})[pid] = f"LiteAPI link pointed at '{r['old_name']}' ({r['km']} km away); cleared"
            else:
                (cov.get("blockLiveRates") or {}).pop(pid, None)
        for pid in REMOVE:
            (snaps.get("prices") or {}).pop(pid, None)
            for sect in gal.values():
                if isinstance(sect, dict):
                    sect.pop(pid, None)
            for ext in ("webp", "jpg"):
                t = ROOT / "assets" / "thumbs" / f"{pid}.{ext}"
                if t.exists():
                    t.unlink()
        if snaps:
            snaps_p.write_text(json.dumps(snaps, ensure_ascii=False, indent=1), encoding="utf-8")
        if gal:
            gal_p.write_text(json.dumps(gal, ensure_ascii=False, indent=1), encoding="utf-8")
        if cov:
            cov_p.write_text(json.dumps(cov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "data" / "link-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Done: {sum(1 for r in report if r['new_id'])} re-matched, {sum(1 for r in report if not r['new_id'])} cleared")


if __name__ == "__main__":
    main()
