#!/usr/bin/env python3
"""Add every 2026 MICHELIN Key hotel and every LA LISTE Top 1000 (2026) hotel that StayOdds doesn't have yet,
and tag all MICHELIN Key hotels with their 2026 Key level.

Sources (collected 30 Nov 2026 from the public listing pages, in the browser):
  data/michelin-keys-2026-full.json  [michelin path, keys, name, town, country code, lat, lng] x 2,829
                                     (155 three-Key, 657 two-Key, 2,017 one-Key: the full 2026 selection)
  data/laliste-2026.json             [position, name, laliste slug] x 1,477
Only published facts are stored: name, town, country, and (MICHELIN) the map position MICHELIN publishes.
No photos, scores or descriptions are taken. Everything else is filled later by complete_hotels.py (free LiteAPI).
LA LISTE scores are tagged afterwards by laliste_awards.py from the live pages.

  --dry-run   report only
Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""

from __future__ import annotations

import json
import sys
import urllib.parse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb, sb_all, upsert  # noqa: E402
from add_expansion_batch import slugify  # noqa: E402
from complete_hotels import BRANDW, km, similarity, words  # noqa: E402
from enrich_missing_hotels import COUNTRY_TO_ISO2  # noqa: E402
from normalize_regions_and_prices import resolve_macro_region  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MICHELIN_BASE = "https://guide.michelin.com/en/hotels-stays/"
LABEL = {3: "3 MICHELIN Keys", 2: "2 MICHELIN Keys", 1: "1 MICHELIN Key"}
NORM = {3: 98, 2: 92, 1: 86}
EXTRA_COUNTRIES = {
    "MF": "Saint Martin", "HN": "Honduras", "RO": "Romania", "NP": "Nepal", "AZ": "Azerbaijan", "GT": "Guatemala",
    "GE": "Georgia", "BG": "Bulgaria", "AM": "Armenia", "MM": "Myanmar", "LI": "Liechtenstein", "RS": "Serbia",
    "LV": "Latvia", "LU": "Luxembourg", "AD": "Andorra", "EE": "Estonia", "SI": "Slovenia", "UZ": "Uzbekistan",
    "LT": "Lithuania", "TN": "Tunisia", "BQ": "Bonaire", "BJ": "Benin", "SK": "Slovakia", "KZ": "Kazakhstan",
    "MN": "Mongolia", "RU": "Russia", "JE": "Jersey", "CU": "Cuba",
}
TOWN_COUNTRY = {"singapore": "Singapore", "macau": "Macau", "norway": "Norway", "cris": "Romania"}
SOFT = BRANDW | {"the", "hotel", "hotels", "resort", "spa", "and", "&", "a", "by", "at", "de", "du", "la", "le", "les",
                 "relais", "chateaux", "collection", "luxury", "member", "design", "of", "in"}


def country_names(props: list[dict]) -> dict[str, str]:
    used = Counter(p.get("country") or "" for p in props)
    inv: dict[str, str] = {}
    for name, iso in COUNTRY_TO_ISO2.items():
        t = name.title()
        if iso not in inv or used.get(t, 0) > used.get(inv[iso], 0):
            inv[iso] = t
    for k, v in EXTRA_COUNTRIES.items():
        inv.setdefault(k, v)
    return inv


def name_ok(ours: str, theirs: str, town: str, strong: bool) -> bool:
    a, b = words(ours), words(theirs)
    ca, cb = a - SOFT - words(town), b - SOFT - words(town)
    if ca and cb and not (ca & cb):
        return False
    s = similarity(a, b)
    return s >= (0.75 if strong else 0.5)


def main() -> int:
    dry = "--dry-run" in sys.argv
    props = sb_all("properties", "id,name,city,country,lat,lng")
    ids = {p["id"] for p in props}
    inv = country_names(props)
    pinned = [p for p in props if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lng"), (int, float))]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # ------------------------------------------------------------------ MICHELIN Keys
    rows = json.loads((ROOT / "data" / "michelin-keys-2026-full.json").read_text(encoding="utf-8"))
    claimed: dict[str, str] = {}
    new_props, tags, matched, unsure = [], [], 0, []
    for path, keys, name, town, cc, lat, lng in rows:
        hit, best_d = None, 9e9
        for p in pinned:
            d = km(lat, lng, p["lat"], p["lng"])
            if d <= 1.0 and name_ok(p["name"], name, town, False) and d < best_d:
                hit, best_d = p, d
        if not hit:
            for p in pinned:
                d = km(lat, lng, p["lat"], p["lng"])
                if d <= 25 and name_ok(p["name"], name, town, True) and d < best_d:
                    hit, best_d = p, d
        if hit and hit["id"] in claimed:
            unsure.append(f"{name} ({town}) and {claimed[hit['id']]} both look like {hit['id']} - added as its own hotel")
            hit = None
        if hit:
            pid = hit["id"]
            claimed[pid] = name
            matched += 1
        else:
            country = inv.get((cc or "").upper()) or TOWN_COUNTRY.get(town.lower())
            if not country:
                near = min(pinned, key=lambda p: km(lat, lng, p["lat"], p["lng"]))
                country = near.get("country") if km(lat, lng, near["lat"], near["lng"]) < 150 else ""
            pid = slugify(name)
            if pid in ids:
                pid = slugify(f"{name} {town}")
            n = 2
            while pid in ids:
                pid = f"{slugify(name)}-{n}"
                n += 1
            ids.add(pid)
            new_props.append({
                "id": pid, "name": name, "brand": "", "city": town, "country": country,
                "region": resolve_macro_region(country, ""), "lat": lat, "lng": lng,
                "tier": "global_directory", "visited_by_founder": False, "price_tier": "",
                "hero_image_url": "", "image_license_source": "",
            })
            pinned.append({"id": pid, "name": name, "city": town, "country": country, "lat": lat, "lng": lng})
        tags.append({"property_id": pid, "award_body": "MICHELIN Guide", "label": LABEL[int(keys)], "award_year": "2026",
                     "normalized_100": NORM[int(keys)], "source_url": MICHELIN_BASE + path, "verified_at": now})
    print(f"MICHELIN Keys: {len(rows)} hotels; {matched} already in StayOdds, {len(new_props)} to add")
    print("  by Keys:", dict(Counter(LABEL[int(r[1])] for r in rows)))
    for u in unsure:
        print("  note:", u)

    # ------------------------------------------------------------------ LA LISTE
    ll = json.loads((ROOT / "data" / "laliste-2026.json").read_text(encoding="utf-8"))
    everyone = props + new_props
    ll_new, ll_matched = [], 0
    for pos, name, slug in ll:
        cc = slug.rsplit("-", 1)[1].upper()
        country = inv.get(cc, "")
        rest = slug[len("hotel-"):].rsplit("-", 1)[0]
        nslug = slugify(name)
        town = rest[len(nslug) + 1:].replace("-", " ").title() if rest.startswith(nslug + "-") else ""
        hits = [p for p in everyone if (p.get("country") or "").lower() == country.lower() and name_ok(p["name"], name, town, True)]
        if len(hits) > 1 and town:
            hits = [p for p in hits if words(town) & (words(p.get("city") or "") | words(p["name"]))] or hits
        if hits:
            ll_matched += 1
            continue
        pid = slugify(name)
        if pid in ids:
            pid = slugify(f"{name} {town}") if town else f"{pid}-{cc.lower()}"
        if pid in ids:
            continue
        ids.add(pid)
        row = {"id": pid, "name": name, "brand": "", "city": town, "country": country,
               "region": resolve_macro_region(country, ""), "tier": "global_directory", "visited_by_founder": False,
               "price_tier": "", "hero_image_url": "", "image_license_source": ""}
        ll_new.append(row)
        everyone.append(row)
    print(f"LA LISTE: {len(ll)} hotels; {ll_matched} already in StayOdds, {len(ll_new)} to add (pins filled later)")

    report = {"michelin_new": new_props, "laliste_new": ll_new, "notes": unsure}
    (ROOT / "data" / "awards-additions-2026-11.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    if dry:
        for r in (new_props[:15] + ll_new[:15]):
            print("  +", r["id"], "|", r["name"], "|", r["city"], r["country"], r["region"])
        return 0

    for i in range(0, len(new_props + ll_new), 200):
        upsert("properties", (new_props + ll_new)[i:i + 200], "id")
    # a hotel holds one Key level: replace any older MICHELIN Key tag with the 2026 one
    have: dict[str, set[str]] = {}
    for r in sb_all("official_awards", "property_id,award_body,label"):
        if r["award_body"] == "MICHELIN Guide" and "Key" in (r["label"] or ""):
            have.setdefault(r["property_id"], set()).add(r["label"])
    for t in tags:
        old = have.get(t["property_id"], set()) - {t["label"]}
        for lab in old:
            sb("DELETE", f"/rest/v1/official_awards?property_id=eq.{urllib.parse.quote(t['property_id'])}"
                         f"&award_body=eq.{urllib.parse.quote('MICHELIN Guide')}&label=eq.{urllib.parse.quote(lab)}",
               None, {"Prefer": "return=minimal"})
    for i in range(0, len(tags), 300):
        upsert("official_awards", tags[i:i + 300], "property_id,award_body,label")
    print(f"Saved: {len(new_props)} MICHELIN hotels, {len(ll_new)} LA LISTE hotels, {len(tags)} Key tags")
    return 0


if __name__ == "__main__":
    sys.exit(main())
