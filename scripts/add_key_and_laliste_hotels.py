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
from complete_hotels import BRANDW, km  # noqa: E402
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


GEN = {"the", "hotel", "hotels", "resort", "resorts", "spa", "and", "a", "an", "by", "at", "de", "di", "du", "des", "la", "le",
       "les", "el", "il", "of", "in", "on", "relais", "chateaux", "collection", "luxury", "member", "design", "villas", "suites",
       "lodge", "retreat", "house", "boutique", "experiences", "evok", "slh", "small", "leading"}
GEN_CORE = GEN | {
    "golf", "wellness", "mountain", "wildlife", "residences", "residence",
    "private", "game", "reserve", "beach", "island", "hideaway", "cultural",
    "guest", "houses", "restaurants", "restaurant", "cellars", "alpine", "life",
    "aktiv", "wellnesshotel", "como", "maison", "palazzo", "castello",
    "chateau", "superior", "alsace", "provence", "sylt", "var", "surrey",
    "city", "dreams", "sanctuary", "estate",
}
COUNTRY_ALIAS = {
    "usa": "US", "united states of america": "US", "uk": "GB", "england": "GB", "scotland": "GB",
    "st. barths": "BL", "st barths": "BL", "saint barthelemy": "BL", "saint barthélemy": "BL", "uae": "AE",
    "turks & caicos": "TC", "turks and caicos": "TC", "the bahamas": "BS", "bvi": "VG", "british virgin islands": "VG",
    "guadeloupe": "GP", "martinique": "MQ", "trinidad and tobago": "TT",
    "virgin islands (us)": "VI", "u.s. virgin islands": "VI", "us virgin islands": "VI",
    "macau": "MO", "macao": "MO", "hong kong": "HK", "taiwan": "TW",
    "curacao": "CW", "curaçao": "CW", "aruba": "AW", "cayman islands": "KY", "bermuda": "BM", "puerto rico": "PR",
    "french polynesia": "PF", "reunion": "RE", "réunion": "RE",
    "montenegro": "ME", "croatia": "HR", "iceland": "IS", "malta": "MT", "cyprus": "CY",
}
for _iso, _cname in EXTRA_COUNTRIES.items():
    COUNTRY_ALIAS.setdefault(_cname.lower(), _iso)

import re as _re
import unicodedata as _ud

_STRIP_PAREN = _re.compile(r"\(formerly[^)]*\)", _re.I)
_STRIP_SUFFIX = _re.compile(
    r"(?:,\s*|\s+-\s+|\s*:\s*|\s+)(?:"
    r"(?:a\s+|an\s+)?rocco\s+forte\s+hotel"
    r"|dorchester\s+collection"
    r"|auberge\s+resorts?\s+collection"
    r"|(?:a\s+)?belmond\s+hotel"
    r"|fontenille\s+collection"
    r"|lungarno\s+collection"
    r"|ein\s+mitglied\s+der\s+hommage[^\n,]*"
    r"|hommage\s+luxury\s+hotels?\s+collection"
    r"|(?:a\s+)?small\s+luxury\s+hotels?(?:\s+of\s+the\s+world|\s+and\s+dining\s+room)?"
    r"|(?:an?\s+)?slh\s+hotel"
    r"|by\s+hyatt|by\s+pearl\s+resorts|by\s+hilton|by\s+marriott|by\s+ihg"
    r"|(?:an?\s+)?all[- ]inclusive(?:\s+wellness)?\s+(?:experience|resort)"
    r"|adults?\s+only"
    r"|(?:a\s+)?luxury\s+collection\s+(?:hotel|resort)(?:\s*(?:&|and)\s*spa)?"
    r"|un\s+h[oô]tel\s*(?:&|and)\s*spa\s+l['’]?occitane(?:\s+en\s+provence)?"
    r"|(?:a\s+)?francis\s+ford\s+coppola\s+hideaway"
    r"|d\.d\.|hotel\s+tower\s+\d+"
    r"|luxury\s+spa\s+retreat\s*(?:&|and)\s*cultural\s+hideaway"
    r"|gesundheitsresort\s+schwarzwald"
    r"|award\s+winning\s+queenstown\s+luxury\s+boutique\s+lodge"
    r"|at\s+kingdom\s+center|salzburg\s+mountain\s+resort|deer\s+valley|valle\s+sagrado"
    r"|norwood\s+bungalow|burel\s+panorama\s+hotel"
    r")",
    _re.I,
)


def tok(s: str) -> set[str]:
    s = _STRIP_PAREN.sub(" ", s or "")
    s = _STRIP_SUFFIX.sub(" ", s)
    s = s.replace("ı", "i").replace("İ", "I").replace("ß", "ss")
    s = _ud.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = s.replace("bvlgari", "bulgari").replace("riverlodge", "river lodge")
    s = s.replace("&", " and ").replace(".", " ").replace("'", "").replace("’", "")
    s = _re.sub(r"\bst\b", "saint", s)
    return {t for t in _re.split(r"[^a-z0-9]+", s) if t}


def iso_of(country: str) -> str:
    c = (country or "").strip().lower()
    return COUNTRY_ALIAS.get(c) or COUNTRY_TO_ISO2.get(c, "") or c


def name_score(ours: str, theirs: str, place: str) -> float:
    """Overlap of the words that make each name distinctive (brand words kept; town, country and filler dropped)."""
    drop = GEN | tok(place)
    ca, cb = tok(ours) - drop, tok(theirs) - drop
    if not ca or not cb:
        ca2, cb2 = tok(ours) - GEN, tok(theirs) - GEN
        return 1.0 if ca2 and ca2 == cb2 else 0.0
    return len(ca & cb) / len(ca | cb)


def core_equal(ours: str, theirs: str, place: str) -> bool:
    """True when distinctive hotel-name words match exactly after stripping non-brand collection/amenity tags."""
    drop = GEN_CORE | tok(place)
    ca, cb = tok(ours) - drop, tok(theirs) - drop
    if not ca or not cb:
        ca, cb = tok(ours) - GEN_CORE, tok(theirs) - GEN_CORE
    return bool(ca) and ca == cb


def main() -> int:
    dry = "--dry-run" in sys.argv
    props = sb_all("properties", "id,name,city,country,lat,lng")
    ids = {p["id"] for p in props}
    props_by_id = {p["id"]: p for p in props}
    inv = country_names(props)
    pinned = [p for p in props if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lng"), (int, float))]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # ------------------------------------------------------------------ MICHELIN Keys
    rows = json.loads((ROOT / "data" / "michelin-keys-2026-full.json").read_text(encoding="utf-8"))
    pairs = []
    for i, (path, keys, name, town, cc, lat, lng) in enumerate(rows):
        for p in pinned:
            d = km(lat, lng, p["lat"], p["lng"])
            if d > 25:
                continue
            place = f"{town} {p.get('city') or ''} {p.get('country') or ''}"
            sc = name_score(p["name"], name, place)
            ce = core_equal(p["name"], name, place)
            if (d <= 1.0 and (sc >= 0.5 or ce)) or (d <= 5.0 and (sc >= 0.75 or ce)) or sc >= 0.75:
                pairs.append(((0.95 if ce and sc < 0.75 else sc) - d / 100, i, p["id"]))
        # Exact slug match in the same country (catches rough/missing pins or brand renames keeping old slug)
        slug_hit = props_by_id.get(slugify(name))
        if slug_hit and (not cc or iso_of(slug_hit.get("country") or "") == cc.upper()):
            pairs.append((0.92, i, slug_hit["id"]))
    pairs.sort(reverse=True)
    row_to_pid: dict[int, str] = {}
    taken: set[str] = set()
    for sc, i, pid in pairs:
        if i in row_to_pid or pid in taken:
            continue
        row_to_pid[i] = pid
        taken.add(pid)
    new_props, tags, unsure = [], [], []
    matched = len(row_to_pid)
    for i, (path, keys, name, town, cc, lat, lng) in enumerate(rows):
        pid = row_to_pid.get(i)
        if not pid:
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
        hits = []
        for p in everyone:
            if iso_of(p.get("country") or "") != cc:
                continue
            p_city = p.get("city") or ""
            place_all = f"{town} {p_city} {p.get('country') or ''} {country}"
            if name_score(p["name"], name, place_all) >= 0.75:
                hits.append(p)
                continue
            # core_equal: only drop the shared/country place (never another city's name!)
            shared_place = f"{p.get('country') or ''} {country}"
            if town and p_city and (tok(town) & tok(p_city)):
                shared_place += f" {town} {p_city}"
            elif not town or not p_city:
                shared_place += f" {town} {p_city}"
            if core_equal(p["name"], name, shared_place):
                hits.append(p)
        if len(hits) > 1 and town:
            hits = [p for p in hits if tok(town) & (tok(p.get("city") or "") | tok(p["name"]))] or hits
        if not hits:
            slug_hit = props_by_id.get(nslug)
            if slug_hit and iso_of(slug_hit.get("country") or "") == cc:
                hits = [slug_hit]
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
               "region": resolve_macro_region(country, ""), "lat": None, "lng": None,
               "tier": "global_directory", "visited_by_founder": False,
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

    for batch_list in (new_props, ll_new):
        for i in range(0, len(batch_list), 200):
            upsert("properties", batch_list[i:i + 200], "id")
    # dedupe tags by (property_id, award_body, label) so PostgreSQL ON CONFLICT never hits duplicate keys in one batch
    dedup_tags = list({(t["property_id"], t["award_body"], t["label"]): t for t in tags}.values())
    # a hotel holds one Key level: replace any older MICHELIN Key tag with the 2026 one
    have: dict[str, set[str]] = {}
    for r in sb_all("official_awards", "property_id,award_body,label"):
        if r["award_body"] == "MICHELIN Guide" and "Key" in (r["label"] or ""):
            have.setdefault(r["property_id"], set()).add(r["label"])
    for t in dedup_tags:
        old = have.get(t["property_id"], set()) - {t["label"]}
        for lab in old:
            sb("DELETE", f"/rest/v1/official_awards?property_id=eq.{urllib.parse.quote(t['property_id'])}"
                         f"&award_body=eq.{urllib.parse.quote('MICHELIN Guide')}&label=eq.{urllib.parse.quote(lab)}",
               None, {"Prefer": "return=minimal"})
    for i in range(0, len(dedup_tags), 300):
        upsert("official_awards", dedup_tags[i:i + 300], "property_id,award_body,label")
    print(f"Saved: {len(new_props)} MICHELIN hotels, {len(ll_new)} LA LISTE hotels, {len(dedup_tags)} Key tags")
    return 0


if __name__ == "__main__":
    sys.exit(main())
