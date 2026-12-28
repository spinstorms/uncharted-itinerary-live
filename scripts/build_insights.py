"""StayOdds Insights page (/insights/) and the per-hotel guest rank line.

Everything is computed from the directory at build time:
  * guest_ranks(): each hotel's rank by guest score among StayOdds hotels in its city (10+ hotels) or else its
    country (10+ hotels). Only guest scores from 20 or more reviews take part.
  * write_insights(): award winners guests rank lowest, guest scores by brand, critics vs guests, awards vs guests.
"""
from __future__ import annotations

from count_sync import over_thousands

import json
import re
import statistics as st
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from logo_plates import usable

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "insights_template.html"
MIN_GROUP = 10  # for the insights charts
MIN_REVIEWS = 20

BRAND_NORMALISE = {
    "Leading Hotels": "Leading Hotels of the World", "Auberge Resorts": "Auberge Resorts Collection",
    "IHG / Six Senses": "Six Senses", "Accor / Raffles": "Raffles", "The Ritz-Carlton": "Ritz-Carlton",
    "Ritz-Carlton Reserve": "Ritz-Carlton",
}
NOT_A_BRAND = {"Independent", "Boutique", "Leading Hotels of the World", "Small Luxury Hotels", "Relais & Châteaux", "",
               "Boutique Ultra-Luxury", "SLH", "Marriott Bonvoy", "Marriott", "IHG", "Hyatt", "Design Hotels"}
# the same brand written different ways in the data ("Marriott / St. Regis", "Bulgari Hotels" ...)
BRAND_ALIAS = {
    "Ritz-Carlton Reserve": "Ritz-Carlton", "The Ritz-Carlton": "Ritz-Carlton", "Rosewood Hotels & Resorts": "Rosewood",
    "Rosewood Hotels": "Rosewood", "Bulgari Hotels": "Bulgari", "COMO Hotels": "COMO", "Oberoi": "The Oberoi",
    "Capella Hotels": "Capella", "Conrad Hotels": "Conrad", "EDITION Hotels": "EDITION", "Luxury Collection": "The Luxury Collection",
    "Marriott Luxury Collection": "The Luxury Collection", "JW": "JW Marriott", "Sofitel Legend": "Sofitel",
    "Auberge Resorts": "Auberge Resorts Collection", "Auberge": "Auberge Resorts Collection",
    "Leading Hotels of the World": "Leading Hotels of the World", "LHW": "Leading Hotels of the World",
    "SLH": "Small Luxury Hotels", "Small Luxury Hotels of the World": "Small Luxury Hotels",
    "LXR Hotels & Resorts": "LXR", "Taj Hotels": "Taj", "Montage Hotels": "Montage",
    "Maybourne Group": "Maybourne", "&Beyond": "andBeyond", "Hoshinoya": "HOSHINOYA",
}
# logo lookup only (does not change how brands are grouped in the charts): brand strings in the directory that are
# the same brand as a logo file we have (Oliver, 6 Dec 2026: no missing logos)
LOGO_ALIAS = {
    "Oberoi Hotels & Resorts": "The Oberoi", "Peninsula": "The Peninsula", "Sandals Resorts": "Sandals / Beaches",
    "Beaches Resorts": "Sandals / Beaches", "Hoshino Resorts": "HOSHINOYA", "Viceroy Hotels": "Viceroy",
    "Zoëtry Wellness & Spa Resorts": "Zoëtry", "Courtyard": "Courtyard by Marriott", "Marriott Hotels": "Marriott Bonvoy",
    "Marriott": "Marriott Bonvoy", "Aloft Hotels": "Aloft", "Preferred Hotels & Resorts": "Preferred Hotels",
    "The Excellence Collection": "Excellence Collection", "Excellence Group": "Excellence Collection",
    "Vignette Collection (IHG)": "Vignette Collection", "Dreams": "Dreams Resorts", "Secrets": "Secrets Resorts",
    "Impression by Secrets": "Secrets Resorts", "The House Collective": "Swire / House Collective", "Nobu": "Nobu Hotels",
    "Four Seasons Yachts": "Four Seasons", "Elewana": "Elewana Collection", "Ikos": "Ikos Resorts",
    "Wilderness": "Wilderness Safaris", "Karisma": "Karisma Hotels & Resorts", "Sani": "Sani Resort",
    "Centara": "Centara Hotels & Resorts", "Pullman Hotels": "Pullman", "AC Hotels by Marriott": "AC Hotels",
    "DoubleTree by Hilton": "DoubleTree", "Ramada by Wyndham": "Ramada", "Residence Inn by Marriott": "Residence Inn",
    "TownePlace Suites by Marriott": "TownePlace Suites", "Thon Hotels": "Thon", "TRS": "TRS Hotels",
    "Mövenpick Hotels & Resorts": "Mövenpick", "Renaissance Hotels": "Renaissance", "Fusion": "Fusion Resorts",
    "The Unbound Collection by Hyatt": "Unbound Collection", "Lindner Hotels": "Lindner", "Avani Hotels": "Avani",
}
# whole brand strings to read before splitting "Group / Brand" (the split would keep the wrong half)
RAW_BRAND = {"Belmond / LVMH": "Belmond", "Design Hotels / Marriott": "Design Hotels", "Aman / Janu": "Janu"}
# hotel groups: brand -> parent company, for the group tabs on /insights/
BRAND_GROUP = {
    "Ritz-Carlton": "Marriott", "St. Regis": "Marriott", "W Hotels": "Marriott", "The Luxury Collection": "Marriott",
    "Bulgari": "Marriott", "EDITION": "Marriott", "JW Marriott": "Marriott", "Courtyard by Marriott": "Marriott",
    "Autograph Collection": "Marriott", "Tribute Portfolio": "Marriott", "Westin": "Marriott",
    "Le Méridien": "Marriott", "Sheraton": "Marriott", "Marriott Hotels": "Marriott",
    "Waldorf Astoria": "Hilton", "Conrad": "Hilton", "LXR": "Hilton", "Curio Collection": "Hilton",
    "Canopy by Hilton": "Hilton", "Tapestry Collection by Hilton": "Hilton",
    "Park Hyatt": "Hyatt", "Andaz": "Hyatt", "Alila": "Hyatt", "Grand Hyatt": "Hyatt", "Hyatt Regency": "Hyatt",
    "Hyatt Centric": "Hyatt", "Hyatt Zilara": "Hyatt", "Hyatt Ziva": "Hyatt", "Thompson Hotels": "Hyatt",
    "Unbound Collection": "Hyatt", "Secrets Resorts": "Hyatt", "Dreams Resorts": "Hyatt", "Zoëtry": "Hyatt",
    "Alua Hotels": "Hyatt",
    "Six Senses": "IHG", "Regent": "IHG", "InterContinental": "IHG", "Kimpton": "IHG",
    "Vignette Collection (IHG)": "IHG", "Crowne Plaza": "IHG", "Hotel Indigo": "IHG",
    "Raffles": "Accor", "Fairmont": "Accor", "Sofitel": "Accor", "Orient Express": "Accor", "Banyan Tree": "Accor",
}


GROUP_LOGO = {"Marriott": "Marriott Bonvoy", "Hilton": "Hilton Honors", "Hyatt": "World of Hyatt", "IHG": "IHG One Rewards",
              "Accor": "Accor"}
_LOGOS: dict[str, str] | None = None
LAST_NAMED: list[str] = []


def brand_logo(brand: str | None) -> str | None:
    """Site path of a brand's (or hotel group's) logo, matching canonical names ("Bulgari" -> "Bulgari Hotels" file)."""
    global _LOGOS
    if _LOGOS is None:
        _LOGOS = {}
        try:
            raw = json.loads((ROOT / "data" / "brand-logos.json").read_text(encoding="utf-8"))["brands"]
        except Exception:
            raw = {}
        for k, v in raw.items():
            f = (v or {}).get("file")
            if f and (ROOT / f).exists():
                _LOGOS.setdefault(k, "/" + f)
        for k, v in raw.items():
            f = (v or {}).get("file")
            if f and (ROOT / f).exists():
                _LOGOS.setdefault(canonical_brand(k), "/" + f)
    b = str(brand or "").replace(" (all brands)", "").strip()
    c = canonical_brand(b)
    return (_LOGOS.get(b) or _LOGOS.get(c) or _LOGOS.get(LOGO_ALIAS.get(b, "")) or _LOGOS.get(LOGO_ALIAS.get(c, "")) or _LOGOS.get(GROUP_LOGO.get(b, ""))
            or _LOGOS.get({"The Oberoi": "Oberoi", "Taj": "Taj Hotels"}.get(c, "")))


_HOTEL_LOGOS: dict[str, str] | None = None


def hotel_logo(hid: str | None) -> str | None:
    """Site path of a hotel's own logo (data/hotel-logos.json, for independents and one-off hotels), or None."""
    global _HOTEL_LOGOS
    if _HOTEL_LOGOS is None:
        _HOTEL_LOGOS = {}
        try:
            raw = json.loads((ROOT / "data" / "hotel-logos.json").read_text(encoding="utf-8")).get("hotels") or {}
        except Exception:
            raw = {}
        for k, v in raw.items():
            f = (v or {}).get("file")
            if f and usable(f) and (ROOT / f).exists():
                _HOTEL_LOGOS[k] = "/" + f
    return _HOTEL_LOGOS.get(str(hid or ""))


def logo_for(h: dict[str, Any]) -> str | None:
    """Best logo for one hotel: its own logo if we saved one, else its brand's (or group's)."""
    return hotel_logo(h.get("id")) or brand_logo(h.get("brand"))


def canonical_brand(raw: str | None) -> str:
    b = str(raw or "").strip()
    b = RAW_BRAND.get(b, b)
    if " / " in b:  # "Marriott / St. Regis" -> "St. Regis", "IHG / Six Senses" -> "Six Senses"
        b = b.split(" / ", 1)[1].strip()
    b = BRAND_NORMALISE.get(b, b)
    return BRAND_ALIAS.get(b, b)


def _guest(h: dict[str, Any]) -> tuple[int | None, int | None]:
    lic = (h.get("verifiedGuest") or {}).get("licensed") or {}
    n100, rc = lic.get("normalized100"), lic.get("reviewCount")
    if n100 is None or (rc or 0) < MIN_REVIEWS:
        return None, None
    return int(n100), int(rc)


COUNTRY_ALIAS = {"UAE": "United Arab Emirates", "USA": "United States", "Virgin Islands (US)": "US Virgin Islands"}


def _country(h: dict[str, Any]) -> str:
    c = str(h.get("country") or "").strip()
    return COUNTRY_ALIAS.get(c, c)


def _city(h: dict[str, Any]) -> str:
    loc = str(h.get("location") or "").strip()
    c = loc.split(",")[-1].strip() if loc else ""
    return CITY_ALIAS.get(c, c)


CITY_ALIAS = {"New York City": "New York", "NYC": "New York", "Manhattan": "New York"}
AREA_MIN = 6  # smallest group worth ranking in


PRICE_BANDS = ((0, 300, "under £300"), (300, 600, "£300–£600"), (600, 1000, "£600–£1,000"), (1000, 10**9, "£1,000+"))


def _gbp(h: dict[str, Any]) -> int | None:
    """what a night usually costs: the middle week of the year of prices (26 Dec 2026), else the latest single check"""
    from year_insights import usual_price

    return usual_price(h["id"]) or (h.get("priceSnapshot") or {}).get("nightlyGbp")


def _price_band(h: dict[str, Any]) -> str | None:
    gbp = _gbp(h)
    if not gbp:
        return None
    for lo, hi, label in PRICE_BANDS:
        if lo <= gbp < hi:
            return label
    return None


def _rank_rows(rows: list, label: str) -> dict[str, dict[str, Any]]:
    ordered = sorted(rows, key=lambda r: (-r[1], -r[2], r[0]["name"]))
    return {h["id"]: {"rank": i, "of": len(ordered), "group": label, "top": ordered[0][0]["name"],
                      "topScore": ordered[0][1], "low": ordered[-1][1]}
            for i, (h, g, rc) in enumerate(ordered, 1)}


def _slug(*parts: str) -> str:
    import unicodedata
    t = "-".join(p for p in parts if p)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().replace("&", "and").replace("£", "")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def rank_lists(hotels: list[dict[str, Any]]) -> dict[str, Any]:
    """The full lists behind every "3rd of 28" on hotel pages and in insights, so each can be opened in full.
    Returns {"lists": {slug: {"title", "rows": [...]}}, "hotels": {hotel_id: {"area": slug, "price": slug}}}."""
    gr = guest_ranks(hotels)
    by_id = {h["id"]: h for h in hotels}
    members: dict[str, list] = defaultdict(list)
    titles: dict[str, str] = {}
    hotel_keys: dict[str, dict[str, str]] = {}
    for hid, r in gr.items():
        h = by_id[hid]
        a = r.get("area")
        if a:
            k = _slug("area", *a["key"].split("|"))
            titles[k] = f'{a["group"]} hotels on StayOdds'
            members[k].append(hid)
            hotel_keys.setdefault(hid, {})["area"] = k
        pr = r.get("price")
        if pr:
            k = _slug("price", pr.get("where") or "worldwide", pr["group"])
            titles[k] = f'Hotels {pr["group"]} a night' + (f' in {pr["where"]}' if pr.get("where") else ", worldwide")
            members[k].append(hid)
            hotel_keys.setdefault(hid, {})["price"] = k
    # every country with enough rated hotels gets a list too (insights quote "59th of 59 in Japan")
    cc: dict[str, int] = defaultdict(int)
    for h in hotels:
        if _guest(h)[0] is not None and _country(h):
            cc[_country(h)] += 1
    for c, k_ in cc.items():
        if k_ >= AREA_MIN:
            titles.setdefault(_slug("area", "country", c), f"{c} hotels on StayOdds")
    # every rated hotel that belongs to each referenced list (not only those whose own area it is)
    want = set(titles)
    full: dict[str, list] = defaultdict(list)
    for h in hotels:
        g, rc = _guest(h)
        if g is None:
            continue
        cands = [_slug("area", "city", _country(h), _city(h)) if _city(h) else "", _slug("area", "country", _country(h)) if _country(h) else "",
                 _slug("area", "region", h.get("region") or "") if h.get("region") else ""]
        band = _price_band(h)
        if band:
            cands += [_slug("price", h.get("region") or "", band) if h.get("region") else "", _slug("price", "worldwide", band)]
        for k in cands:
            if k and k in want:
                full[k].append({"id": h["id"], "name": h["name"], "where": _city(h) or _country(h), "g": g, "rc": rc,
                                "gbp": (h.get("priceSnapshot") or {}).get("nightlyGbp")})
    lists = {}
    for k, rows in full.items():
        rows.sort(key=lambda x: (-x["g"], -x["rc"], x["name"]))
        lists[k] = {"title": titles[k], "rows": rows}
    return {"lists": lists, "hotels": hotel_keys}


def guest_ranks(hotels: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """{hotel_id: {"area": rank, "price": rank or absent}} for every hotel with a guest score (20+ reviews).

    area: the smallest of town/island, country, wider region that has AREA_MIN+ rated hotels.
    price: rank among rated hotels in the same price band (from the latest indicative nightly price check)."""
    scored = [(h, *_guest(h)) for h in hotels]
    scored = [(h, g, rc) for h, g, rc in scored if g is not None]
    groups: dict[tuple, list] = defaultdict(list)
    for row in scored:
        h = row[0]
        if _city(h):
            groups[("city", _country(h), _city(h))].append(row)
        if _country(h):
            groups[("country", _country(h))].append(row)
        if h.get("region"):
            groups[("region", h["region"])].append(row)
        band = _price_band(h)
        if band:
            groups[("price", band)].append(row)
            if h.get("region"):
                groups[("pricereg", h["region"], band)].append(row)
    ranked = {k: _rank_rows(v, k[-1]) for k, v in groups.items() if len(v) >= AREA_MIN or k[0] in ("region", "price")}
    out: dict[str, dict[str, Any]] = {}
    for h, g, rc in scored:
        hid = h["id"]
        for key in (("city", _country(h), _city(h)), ("country", _country(h)), ("region", h.get("region") or "")):
            if key in ranked and hid in ranked[key] and key[-1]:
                out[hid] = {"area": {**ranked[key][hid], "key": "|".join(key)}}
                break
        band = _price_band(h)
        if band and hid in out:
            rk = ("pricereg", h.get("region") or "", band)
            if rk in ranked:  # same price level in the same part of the world, else worldwide
                out[hid]["price"] = {**ranked[rk][hid], "group": band, "where": h.get("region") or ""}
            elif ("price", band) in ranked:
                out[hid]["price"] = {**ranked[("price", band)][hid], "group": band, "where": ""}
    return out


def _awards(h: dict[str, Any]) -> list[str]:
    return [str(a.get("label") or "") for a in h.get("officialAwards") or []]


def _award_chips(h: dict[str, Any], pattern: str, n: int = 2) -> list[dict[str, str]]:
    """Award chips for the pages: {"t": "No. 6 · T+L World's Best 2026", "href": "/lists/.../"} (href only when the award has a list)."""
    from award_labels import award_list_href, award_short_label
    out = []
    for a in h.get("officialAwards") or []:
        if re.search(pattern, str(a.get("label") or "")):
            c = {"t": award_short_label(a)}
            if award_list_href(a):
                c["href"] = award_list_href(a)
            out.append(c)
    return out[:n]


def _data(hotels: list[dict[str, Any]], compute) -> dict[str, Any]:
    rows = []
    for h in hotels:
        g, rc = _guest(h)
        o = compute(h)
        rows.append({"h": h, "g": g, "rc": rc, "c": o.get("critic100"), "awards": _awards(h),
                     "brand": canonical_brand(h.get("brand"))})
    guests = [r for r in rows if r["g"] is not None]

    # award winners guests rank lowest in their country (10+ hotels)
    by_country: dict[str, list] = defaultdict(list)
    for r in guests:
        by_country[_country(r["h"])].append(r)
    low = []
    for country, rs in by_country.items():
        if len(rs) < MIN_GROUP:
            continue
        ordered = sorted(rs, key=lambda r: (-r["g"], -r["rc"]))
        for i, r in enumerate(ordered, 1):
            big = [a for a in r["awards"] if re.search(r"in the World|3 MICHELIN Keys|Forbes Five-Star", a)]
            if any(re.search(r"in the World|3 MICHELIN Keys", a) for a in big):
                low.append({"id": r["h"]["id"], "name": r["h"]["name"], "guest": r["g"], "reviews": r["rc"], "rank": i, "of": len(ordered),
                            "group": country, "awards": _award_chips(r["h"], r"in the World|3 MICHELIN Keys|Forbes Five-Star"),
                            "pct": i / len(ordered)})
    low.sort(key=lambda x: (-x["pct"], x["guest"]))
    for x in low:
        x.pop("pct")

    # brands with 8+ rated hotels
    by_brand: dict[str, list] = defaultdict(list)
    for r in guests:
        if r["brand"] not in NOT_A_BRAND:
            by_brand[r["brand"]].append(r)
    brands = []
    for b, rs in by_brand.items():
        if len(rs) < 8:
            continue
        gs = sorted(r["g"] for r in rs)
        q = st.quantiles(gs, n=4)
        best = max(rs, key=lambda r: (r["g"], r["rc"]))
        worst = min(rs, key=lambda r: (r["g"], -r["rc"]))
        brands.append({"brand": b, "n": len(rs), "median": st.median(gs), "q1": round(q[0], 1), "q3": round(q[2], 1),
                       "min": gs[0], "max": gs[-1], "best": best["h"]["name"], "worst": worst["h"]["name"]})
    brands.sort(key=lambda x: (-x["median"], -x["n"]))
    for b in brands:  # official logos (Wikimedia Commons etc.), only where the file has been downloaded
        if brand_logo(b["brand"]):
            b["logo"] = brand_logo(b["brand"])

    # award tiers
    tiers: dict[str, list] = defaultdict(list)
    for r in guests:
        a = r["awards"]
        if any(re.search(r"in the World", x) for x in a):
            tiers["World's 50 Best Top 100"].append(r["g"])
        for k in ("3 MICHELIN Keys", "2 MICHELIN Keys", "1 MICHELIN Key", "Forbes Five-Star"):
            if k in a:
                tiers[k].append(r["g"])
        if not a:
            tiers["No major award"].append(r["g"])
    tier_rows: dict[str, list] = defaultdict(list)
    for r in guests:
        a = r["awards"]
        for k in ("3 MICHELIN Keys", "2 MICHELIN Keys", "1 MICHELIN Key", "Forbes Five-Star"):
            if k in a:
                tier_rows[k].append(r)
        if any(re.search(r"in the World", x) for x in a):
            tier_rows["World's 50 Best Top 100"].append(r)
    tier_stats = {k: {"n": len(v), "median": st.median(v), "q1": st.quantiles(v, n=4)[0], "q3": st.quantiles(v, n=4)[2]}
                  for k, v in tiers.items() if len(v) >= 8}
    for k, v in tier_stats.items():  # the best-rated hotels in each award, so the section can show their brands
        v["ids"] = [r["h"]["id"] for r in sorted(tier_rows.get(k) or [], key=lambda r: (-r["g"], -r["rc"]))[:8]]

    scatter = [{"id": r["h"]["id"], "n": r["h"]["name"], "c": r["c"], "g": r["g"]} for r in guests if r["c"] is not None]

    def _spread(vals: list[int]) -> dict[str, Any]:
        q = st.quantiles(sorted(vals), n=4)
        return {"n": len(vals), "median": st.median(vals), "q1": round(q[0], 1), "q3": round(q[2], 1),
                "min": min(vals), "max": max(vals)}

    # guest score by price level (latest indicative nightly price check), with the best-rated hotels in each band
    by_band: dict[str, list] = defaultdict(list)
    for r in guests:
        b = _price_band(r["h"])
        if b:
            by_band[b].append(r)
    price = []
    for lo, hi, label in PRICE_BANDS:
        rs = by_band.get(label) or []
        if len(rs) < 8:
            continue
        top = sorted(rs, key=lambda r: (-r["g"], -r["rc"]))[:3]
        price.append({"band": label, **_spread([r["g"] for r in rs]),
                      "top": [{"id": r["h"]["id"], "name": r["h"]["name"], "g": r["g"], "rc": r["rc"]} for r in top]})

    # guest score by destination (town or island with 8+ rated hotels)
    by_area: dict[tuple[str, str], list] = defaultdict(list)
    for r in guests:
        if _city(r["h"]):
            by_area[(_country(r["h"]), _city(r["h"]))].append(r)
    areas = []
    for (country, area), rs in by_area.items():
        if len(rs) < 8:
            continue
        best = max(rs, key=lambda r: (r["g"], r["rc"]))
        label = area if area == country or area in ("Hong Kong", "Singapore", "Macau") else f"{area}, {country}"
        areas.append({"area": label, **_spread([r["g"] for r in rs]), "best": best["h"]["name"], "bestId": best["h"]["id"]})
    have_city = {a["area"].split(", ")[-1] for a in areas}
    by_cty: dict[str, list] = defaultdict(list)
    for r in guests:
        by_cty[_country(r["h"])].append(r)
    for country, rs in by_cty.items():  # whole countries (e.g. the Maldives) where no single town or island has 8+
        if country and len(rs) >= 8 and country not in have_city:
            best = max(rs, key=lambda r: (r["g"], r["rc"]))
            areas.append({"area": country, **_spread([r["g"] for r in rs]), "best": best["h"]["name"], "bestId": best["h"]["id"]})
    areas.sort(key=lambda x: (-x["median"], -x["n"]))

    # guests' favourites: highest guest score, from 500+ reviews so a small sample can't top the list
    fav = sorted((r for r in guests if r["rc"] >= 500), key=lambda r: (-r["g"], -r["rc"]))[:15]
    favourites = [{"id": r["h"]["id"], "name": r["h"]["name"], "where": _city(r["h"]) or _country(r["h"]), "g": r["g"], "rc": r["rc"]} for r in fav]
    # --- more insights (Nov 2026) ---------------------------------------------------------------------------------
    import math

    def _hid(r):
        return {"id": r["h"]["id"], "name": r["h"]["name"], "g": r["g"], "rc": r["rc"]}

    # 1. our filmed stays vs guests: where we and guests disagree most
    ours = []
    for r in guests:
        o = compute(r["h"])
        if o.get("firstHand") and o.get("ours100") is not None:
            ours.append({**_hid(r), "ours": int(o["ours100"]), "gap": int(o["ours100"]) - int(r["g"])})
    ours.sort(key=lambda x: -abs(x["gap"]))

    # 2. next-door rivals: hotels within 2 km whose guest scores differ the most (both 200+ reviews)
    pts = [r for r in guests if r["rc"] >= 200 and r["h"].get("lat") is not None and r["h"].get("lng") is not None]
    pairs = []
    for i, a in enumerate(pts):
        la, lo = math.radians(float(a["h"]["lat"])), math.radians(float(a["h"]["lng"]))
        for b in pts[i + 1:]:
            lb, lob = math.radians(float(b["h"]["lat"])), math.radians(float(b["h"]["lng"]))
            d = 6371 * 2 * math.asin(math.sqrt(math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lob - lo) / 2) ** 2))
            if d <= 2 and abs(a["g"] - b["g"]) >= 6:
                hi, lo_ = (a, b) if a["g"] >= b["g"] else (b, a)
                pairs.append({"km": round(d, 1), "where": _city(hi["h"]) or _country(hi["h"]), "hi": _hid(hi), "lo": _hid(lo_),
                              "gap": hi["g"] - lo_["g"]})
    pairs.sort(key=lambda x: (-x["gap"], x["km"]))
    seen, rivals = set(), []
    for pr in pairs:
        k = (pr["hi"]["id"], pr["lo"]["id"])
        if pr["hi"]["id"] in seen or pr["lo"]["id"] in seen:
            continue
        seen.update(k)
        rivals.append(pr)
        if len(rivals) >= 8:
            break

    # 3. does a MICHELIN-starred restaurant on site mean happier guests?
    starred = [r["g"] for r in guests if any("MICHELIN Star" in (d.get("distinction") or "") for d in (r["h"].get("dining") or []))]
    keyed_no_star = [r["g"] for r in guests if any("MICHELIN Key" in a for a in r["awards"])
                     and not any("MICHELIN Star" in (d.get("distinction") or "") for d in (r["h"].get("dining") or []))]
    dining = None
    if len(starred) >= 8 and len(keyed_no_star) >= 8:
        top_star = sorted((r for r in guests if any("MICHELIN Star" in (d.get("distinction") or "") for d in (r["h"].get("dining") or []))),
                          key=lambda r: (-r["g"], -r["rc"]))[:10]
        dining = {"starred": _spread(starred), "keyedNoStar": _spread(keyed_no_star), "all": _spread([r["g"] for r in guests]),
                  "ids": [r["h"]["id"] for r in top_star]}

    # 4. free water by brand (isthewaterfree.com policy), brands with 8+ checked hotels
    wb: dict[str, list] = defaultdict(list)
    for r in rows:
        st_ = ((r["h"].get("itwf") or {}).get("status") or "")
        if st_ and r["brand"] not in NOT_A_BRAND:
            wb[r["brand"]].append(st_)
    water = []
    for b, sts in wb.items():
        if len(sts) < 8:
            continue
        free = sum(1 for x in sts if x == "Free bottled water")
        water.append({"brand": b, "n": len(sts), "free": free, "pct": round(free / len(sts) * 100)})
    water.sort(key=lambda x: (-x["pct"], -x["n"]))
    water_charged = [{"id": r["h"]["id"], "name": r["h"]["name"], "status": r["h"]["itwf"]["status"], "summary": r["h"]["itwf"].get("summary", "")}
                     for r in rows if (r["h"].get("itwf") or {}).get("status") in ("Water isn't free", "Free, but rationed")][:12]

    # 5. The Telegraph vs guests: biggest disagreements
    tel = []
    for r in guests:
        for e in r["h"].get("editorialRatings") or []:
            if "telegraph" in str(e.get("sourceName") or "").lower() and e.get("normalized100") is not None:
                tel.append({**_hid(r), "t": int(e["normalized100"]), "gap": int(e["normalized100"]) - int(r["g"])})
                break
    tel_over = sorted([x for x in tel if x["gap"] > 0], key=lambda x: -x["gap"])[:5]
    tel_under = sorted([x for x in tel if x["gap"] < 0], key=lambda x: x["gap"])[:5]

    # 6. best value: guest score 95+ (300+ reviews), by the usual price over the whole year
    from year_insights import best_value

    val = best_value(hotels, _guest)
    value_checked = ""

    return {"disappoint": low[:6], "brands": brands, "tiers": tier_stats, "scatter": scatter, "n": len(guests),
            "price": price, "areas": areas, "favourites": favourites,
            "ours": ours[:10], "rivals": rivals, "dining": dining, "water": water, "waterCharged": water_charged,
            "telOver": tel_over, "telUnder": tel_under, "telN": len(tel), "value": val[:10], "valueChecked": value_checked}


def write_insights(dist: Path, hotels: list[dict[str, Any]], template: str, compute) -> list[str]:
    from build_award_lists import _shell  # same header and footer as the award list pages

    head, foot = _shell(template)
    d = _data(hotels, compute)
    page = TEMPLATE.read_text(encoding="utf-8")
    b = d["brands"]
    if b:
        steady = min(b, key=lambda x: (x["max"] - x["min"], -x["n"]))
        wide = max(b, key=lambda x: (x["max"] - x["min"], x["n"]))
        brand_note = (f"Most consistent: {steady['brand']}, where every rated hotel scores between {steady['min']} and "
                      f"{steady['max']}. Widest spread: {wide['brand']}, from {wide['min']} to {wide['max']}.")
    else:
        brand_note = ""
    t = d["tiers"]
    award_meds = [v["median"] for k, v in t.items() if k != "No major award"]
    tier_note = ""
    if award_meds and "No major award" in t:
        tier_note = (f"Award-winning hotels have a typical guest score of {min(award_meds):g} to {max(award_meds):g}, "
                     f"against {t['No major award']['median']:g} for hotels with no major award. Awards point to good "
                     "hotels, but guests separate them far less than the lists do.")
    pr = d["price"]
    price_note = ""
    if len(pr) >= 2:
        price_note = (f"Typical guest score {'rises' if pr[-1]['median'] > pr[0]['median'] else 'goes'} from {pr[0]['median']:g} ({pr[0]['band']}) to {pr[-1]['median']:g} ({pr[-1]['band']}), "
                      "but every price level has hotels guests rate 98 or more, so a higher price is no guarantee.") if all(b["max"] >= 98 for b in pr) else (
                      f"Typical guest score: {pr[0]['median']:g} at {pr[0]['band']}, {pr[-1]['median']:g} at {pr[-1]['band']}.")
    data = {k: d[k] for k in ("disappoint", "brands", "tiers", "scatter", "price", "areas", "favourites", "ours", "rivals",
                              "dining", "water", "waterCharged", "telOver", "telUnder", "telN", "value", "valueChecked")}
    from year_insights import page_data

    data["year"] = page_data(hotels, _guest)  # the Prices and Weather tabs
    # headline numbers for the hero, and a photo + brand logo for every hotel the page names (thumbnails are already
    # on the site; logos are the same files as the brand chart)
    rated = [(h, *_guest(h)) for h in hotels]
    rated = [(h, g, rc) for h, g, rc in rated if g is not None]
    brand_set = {canonical_brand(h.get("brand")) for h, _, _ in rated}
    brand_set = {b for b in brand_set if b and b not in NOT_A_BRAND}
    data["stats"] = {
        "hotels": len(rated),
        "reviews": sum(rc or 0 for _, _, rc in rated),
        "brands": len(brand_set),
        "countries": len({_country(h) for h, _, _ in rated if _country(h)}),
        "top": sum(1 for _, g, _ in rated if g >= 95),
    }
    by_id = {h.get("id"): h for h in hotels}
    want: set[str] = set()
    def _ids(x):
        if isinstance(x, dict):
            for kk in ("id", "bestId"):
                if isinstance(x.get(kk), str):
                    want.add(x[kk])
            for v in x.get("ids") or []:
                want.add(v)
            for v in x.values():
                _ids(v)
        elif isinstance(x, list):
            for v in x:
                _ids(v)
    for k in ("disappoint", "price", "favourites", "ours", "rivals", "telOver", "telUnder", "value", "waterCharged",
              "tiers", "areas", "dining", "year"):
        _ids(data.get(k))
    want.update(x["id"] for x in sorted(d["scatter"], key=lambda x: x["g"] - x["c"])[:12])
    global LAST_NAMED
    LAST_NAMED = sorted(want)  # every hotel the page names (logo coverage checks)
    photos, hlogos = {}, {}
    for i in want:
        h = by_id.get(i)
        if not h:
            continue
        t = str(h.get("thumbnail") or "")
        if t:
            photos[i] = t if t.startswith(("http://", "https://", "/")) else "/" + t
        lg = logo_for(h)
        if lg:
            hlogos[i] = lg
    data["photos"], data["hlogos"] = photos, hlogos

    # brand logos for the top of every section: the brands of the hotels (or the brands) that section names, in order
    def _sec(ids=(), brands=(), cap=6):
        out, seen = [], set()
        for lg in [hlogos.get(i) for i in ids] + [brand_logo(b) for b in brands]:
            if lg and lg not in seen:
                seen.add(lg)
                out.append(lg)
            if len(out) >= cap:
                break
        return out
    gap6 = sorted(d["scatter"], key=lambda x: x["g"] - x["c"])[:12]
    data["seclogos"] = {
        "disappoint": _sec([x["id"] for x in d["disappoint"]]),
        "brands": _sec(brands=[b["brand"] for b in d["brands"]]),
        "scatter": _sec([x["id"] for x in gap6]),
        "tiers": _sec([i for v in d["tiers"].values() for i in v.get("ids", [])[:2]]),
        "price": _sec([t["id"] for p in d["price"] for t in p["top"]]),
        "areas": _sec([a["bestId"] for a in d["areas"]]),
        "fav": _sec([x["id"] for x in d["favourites"]]),
        "rivals": _sec([i for pr in d["rivals"] for i in (pr["hi"]["id"], pr["lo"]["id"])]),
        "ours": _sec([x["id"] for x in d["ours"]]),
        "tel": _sec([x["id"] for x in d["telOver"] + d["telUnder"]]),
        "diningCards": _sec((d["dining"] or {}).get("ids", [])),
        "waterBars": _sec(brands=[w["brand"] for w in d["water"]]),
        "valueList": _sec([x["id"] for x in d["value"]]),
    }
    # the hero's big photos: the full-size one (scripts/sharp_photos.py), not the small list picture stretched
    sharp = json.loads((ROOT / "data" / "sharp-photos.json").read_text())
    picked = json.loads((ROOT / "data" / "list-photos.json").read_text(encoding="utf-8"))["hotels"]  # chosen by hand: daytime ones
    data["heroPhotos"] = {f["id"]: u for f in d["favourites"][:8] + d["disappoint"] if (u := (picked.get(f["id"]) or [""])[0] or sharp["same"].get(f["id"]) or sharp["other"].get(f["id"]))}
    page = (page.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
            .replace("__DATE__", datetime.now(timezone.utc).strftime("%-d %B %Y"))
            .replace("__NHOTELS__", over_thousands(d["n"]))
            .replace("__NSCATTER__", f"{len(d['scatter']):,}")
            .replace("__BRAND_NOTE__", brand_note)
            .replace("__TIER_NOTE__", tier_note)
            .replace("__PRICE_NOTE__", price_note))
    site = "https://stayodds.com"
    h2 = re.sub(r"<title>.*?</title>", "<title>Guest Insights | StayOdds</title>", head, flags=re.S)
    h2 = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + f"{site}/insights/" + m.group(2), h2)
    h2 = re.sub(r'(<meta name="description" content=")[^"]*(")',
                lambda m: m.group(1) + "How guests rate luxury hotels: rankings by destination, brand and price, critics versus guests, and guests' favourites." + m.group(2), h2)
    out = dist / "insights"
    out.mkdir(parents=True, exist_ok=True)
    # the full list behind every "Nth of N" (hotel pages, insights): one small file per list + a hotel -> lists map
    rl = rank_lists(hotels)
    (out / "ranks").mkdir(parents=True, exist_ok=True)
    (out / "ranks" / "hotels.json").write_text(json.dumps(rl["hotels"], separators=(",", ":")), encoding="utf-8")
    for k, v in rl["lists"].items():
        (out / "ranks" / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # brand and group tabs: a small index plus one file per tab, loaded only when its tab is opened
    bi = brand_insights(hotels, compute)
    (out / "brands").mkdir(parents=True, exist_ok=True)
    index = {"order": bi["order"], "groups": bi["groups"], "all": bi["all"], "value": bi["value"], "bandMedians": bi["bandMedians"],
             "tabs": {k: {"name": v["name"], "kind": v["kind"], "n": v["n"], "median": v["median"], "logo": v.get("logo")} for k, v in bi["tabs"].items()}}
    (out / "brands" / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for k, v in bi["tabs"].items():
        (out / "brands" / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "index.html").write_text(
        h2 + '<main><div style="max-width:1180px;margin:0 auto;padding:28px 16px 56px">' + page + "</div></main>" + foot + "</body>\n</html>\n",
        encoding="utf-8",
    )
    return ["/insights/"]


def better_alternatives(hotels: list[dict[str, Any]], limit: int = 3) -> dict[str, list[dict[str, Any]]]:
    """Up to `limit` hotels guests rate at least 2 points higher, in the same area used for the rank scale, at the same
    price level or cheaper (when both prices are known), that still come out ahead once review numbers are weighed.
    Guest scores need 20+ reviews."""
    ranks = guest_ranks(hotels)
    scored = {h["id"]: (h, *_guest(h)) for h in hotels}
    scored = {k: v for k, v in scored.items() if v[1] is not None}
    band_order = {label: i for i, (_, _, label) in enumerate(PRICE_BANDS)}
    by_group: dict[str, list] = defaultdict(list)
    for hid, r in ranks.items():
        by_group[r["area"]["key"]].append(hid)
    out: dict[str, list[dict[str, Any]]] = {}
    for hid, r in ranks.items():
        h, g, rc = scored[hid]
        key = r["area"]["key"]
        my_band = _price_band(h)
        alts = []
        for oid in by_group[key]:
            if oid == hid:
                continue
            o, og, orc = scored[oid]
            if og < g + 2:
                continue
            # the other hotel must also win once review numbers are weighed (same idea as the Top 10 lists): a 99 from
            # 300 reviews is not "better-rated" than a 97 from 4,300 (Oliver, 11 Dec 2026: Il San Pietro, No. 1 in the
            # world, was told "Italy has better-rated options at this price")
            if (og * orc + 90 * 2000) / (orc + 2000) <= (g * rc + 90 * 2000) / (rc + 2000):
                continue
            ob = _price_band(o)
            if my_band and ob and band_order[ob] > band_order[my_band]:
                continue
            alts.append({"id": oid, "name": o["name"], "g": og, "rc": orc, "band": ob or "", "where": _city(o) or _country(o)})
        alts.sort(key=lambda a: (-a["g"], -a["rc"], a["name"]))
        if alts:
            out[hid] = alts[:limit]
    return out


def nearby_compare(hotels: list[dict[str, Any]], limit: int = 5, max_km: float = 15.0) -> dict[str, list[dict[str, Any]]]:
    """The closest StayOdds hotels (within max_km) that have a guest score, nearest first, for a side-by-side
    'how guests compare nearby' list. Same guest scores (20+ reviews) as the rank scales."""
    import math

    pts = []
    for h in hotels:
        g, rc = _guest(h)
        if g is None or h.get("lat") is None or h.get("lng") is None:
            continue
        pts.append((h, g, rc, math.radians(float(h["lat"])), math.radians(float(h["lng"]))))
    out: dict[str, list[dict[str, Any]]] = {}
    for h in hotels:
        if h.get("lat") is None or h.get("lng") is None:
            continue
        la, lo = math.radians(float(h["lat"])), math.radians(float(h["lng"]))
        near = []
        for o, g, rc, ola, olo in pts:
            if o["id"] == h["id"]:
                continue
            a = math.sin((ola - la) / 2) ** 2 + math.cos(la) * math.cos(ola) * math.sin((olo - lo) / 2) ** 2
            km = 6371 * 2 * math.asin(math.sqrt(a))
            if km <= max_km:
                near.append({"id": o["id"], "name": o["name"], "g": g, "rc": rc, "km": round(km, 1),
                             "band": _price_band(o) or "",
                             "gbp": int(_gbp(o) or 0) or None})
        near.sort(key=lambda x: x["km"])
        if near:
            out[h["id"]] = near[:limit]
    return out


def brand_insights(hotels: list[dict[str, Any]], compute, min_hotels: int = 5) -> dict[str, Any]:
    """Per brand and per hotel group (Marriott, Hilton, Hyatt, IHG, Accor): every rated hotel ranked, where each sits
    against its own country, awards, price, free water, our stays, the Telegraph and nearby hotels guests rate higher.
    Only guest scores from 20+ reviews; a brand or group needs `min_hotels` rated hotels."""
    ranks = guest_ranks(hotels)
    alts = better_alternatives(hotels, limit=1)
    rows = []
    for h in hotels:
        g, rc = _guest(h)
        if g is None:
            continue
        b = canonical_brand(h.get("brand"))
        o = compute(h)
        tel = next((int(e["normalized100"]) for e in h.get("editorialRatings") or []
                    if "telegraph" in str(e.get("sourceName") or "").lower() and e.get("normalized100") is not None), None)
        loc = (ranks.get(h["id"]) or {}).get("area") or {}
        rows.append({
            "h": h, "brand": b, "group": BRAND_GROUP.get(b, ""),
            "out": {"id": h["id"], "name": h["name"], "where": _city(h) or _country(h), "country": _country(h), "g": g, "rc": rc,
                    "local": {"rank": loc.get("rank"), "of": loc.get("of"), "in": loc.get("group")} if loc.get("of") else None,
                    "gbp": _gbp(h), "band": _price_band(h) or "",
                    "awards": _award_chips(h, r"in the World|MICHELIN Key|Forbes Five-Star"),
                    "ours": int(o["ours100"]) if o.get("firstHand") and o.get("ours100") is not None else None,
                    "tel": tel, "water": ((h.get("itwf") or {}).get("status") or ""),
                    "brand": b,
                    "beaten": ({"id": alts[h["id"]][0]["id"], "name": alts[h["id"]][0]["name"], "g": alts[h["id"]][0]["g"]}
                               if alts.get(h["id"]) else None)}})

    # value for money: each hotel against the typical guest score of all StayOdds hotels at the same price level
    band_g: dict[str, list] = defaultdict(list)
    for r in rows:
        if r["out"]["band"]:
            band_g[r["out"]["band"]].append(r["out"]["g"])
    band_med = {b: st.median(v) for b, v in band_g.items() if len(v) >= 8}
    for r in rows:
        o_ = r["out"]
        o_["vs"] = round(o_["g"] - band_med[o_["band"]], 1) if o_["band"] in band_med and o_["gbp"] else None

    def value_of(hs: list[dict[str, Any]]) -> dict[str, Any] | None:
        priced = [x for x in hs if x["vs"] is not None]
        if len(priced) < 3:
            return None
        best = max(priced, key=lambda x: (x["vs"], x["g"]))
        worst = min(priced, key=lambda x: (x["vs"], x["g"]))
        return {"n": len(priced), "of": len(hs), "price": round(st.median(x["gbp"] for x in priced)), "vs": round(st.mean(x["vs"] for x in priced), 1),
                "beats": sum(1 for x in priced if x["vs"] > 0),
                "best": {k: best[k] for k in ("id", "name", "g", "gbp", "vs", "where")},
                "worst": {k: worst[k] for k in ("id", "name", "g", "gbp", "vs", "where")}}

    def stats(vals):
        vals = sorted(vals)
        q = st.quantiles(vals, n=4) if len(vals) > 1 else [vals[0]] * 3
        return {"n": len(vals), "median": st.median(vals), "q1": round(q[0], 1), "q3": round(q[2], 1), "min": vals[0], "max": vals[-1]}

    def block(name: str, kind: str, rs: list[dict[str, Any]]) -> dict[str, Any]:
        hs = sorted((r["out"] for r in rs), key=lambda x: (-x["g"], -x["rc"], x["name"]))
        by_c: dict[str, list] = defaultdict(list)
        for x in hs:
            by_c[x["country"]].append(x["g"])
        countries = sorted(({"country": c, "n": len(v), "median": st.median(v)} for c, v in by_c.items() if len(v) >= 2),
                           key=lambda x: (-x["median"], -x["n"]))
        aw = [x["g"] for x in hs if x["awards"]]
        no = [x["g"] for x in hs if not x["awards"]]
        wat = [x["water"] for x in hs if x["water"]]
        local = [x for x in hs if x["local"]]
        top_q = sum(1 for x in local if x["local"]["rank"] <= max(1, round(x["local"]["of"] / 4)))
        by_b: dict[str, list] = defaultdict(list)
        for x in hs:
            if x["band"]:
                by_b[x["band"]].append(x["g"])
        bands = [{"band": lbl, "n": len(by_b[lbl]), "median": st.median(by_b[lbl])} for _, _, lbl in PRICE_BANDS if by_b.get(lbl)]
        out = {"name": name, "kind": kind, **stats([x["g"] for x in hs]), "hotels": hs, "countries": countries,
               "awards": {"with": stats(aw) if aw else None, "without": stats(no) if no else None},
               "water": {"n": len(wat), "free": sum(1 for w in wat if w == "Free bottled water")} if wat else None,
               "local": {"n": len(local), "topQuarter": top_q}, "bands": bands,
               "ours": [x for x in hs if x["ours"] is not None], "tel": [x for x in hs if x["tel"] is not None],
               "beaten": [x for x in hs if x["beaten"]], "value": value_of(hs)}
        if kind == "group":
            mb: dict[str, list] = defaultdict(list)
            for x in hs:
                mb[x["brand"]].append(x)
            out["members"] = sorted(({"brand": b, **stats([x["g"] for x in v]), "value": value_of(v)} for b, v in mb.items()),
                                    key=lambda x: (-x["median"], -x["n"]))
        return out

    tabs = {}
    by_brand: dict[str, list] = defaultdict(list)
    by_group: dict[str, list] = defaultdict(list)
    for r in rows:
        if r["brand"] and r["brand"] not in NOT_A_BRAND:
            by_brand[r["brand"]].append(r)
        if r["group"]:
            by_group[r["group"]].append(r)
    import unicodedata
    slug = lambda t: re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().replace("&", "and")).strip("-")
    for b, rs in by_brand.items():
        if len(rs) >= min_hotels:
            tabs[slug(b)] = block(b, "brand", rs)
    for g_, rs in by_group.items():
        if len(rs) >= min_hotels:
            tabs["group-" + slug(g_)] = block(g_ + " (all brands)", "group", rs)
    # league position among brands (by median, then size)
    brand_keys = sorted((k for k, v in tabs.items() if v["kind"] == "brand"), key=lambda k: (-tabs[k]["median"], -tabs[k]["n"]))
    for i, k in enumerate(brand_keys, 1):
        tabs[k]["place"] = {"rank": i, "of": len(brand_keys)}
    order = brand_keys and sorted(brand_keys, key=lambda k: (-tabs[k]["n"], tabs[k]["name"]))
    groups = sorted((k for k, v in tabs.items() if v["kind"] == "group"), key=lambda k: tabs[k]["name"])
    # price against quality, brand by brand (brands with 3+ priced hotels): the typical price, and how far its
    # hotels score above or below other hotels at the same price level
    value = sorted(({"key": k, "brand": tabs[k]["name"], "group": BRAND_GROUP.get(tabs[k]["name"], ""), **tabs[k]["value"]}
                    for k in brand_keys if tabs[k].get("value")), key=lambda x: (-x["vs"], x["price"]))
    for v in value:
        if brand_logo(v["brand"]):
            v["logo"] = brand_logo(v["brand"])
    for k, t in tabs.items():
        if brand_logo(t["name"]):
            t["logo"] = brand_logo(t["name"])
        for m in t.get("members") or []:
            if brand_logo(m["brand"]):
                m["logo"] = brand_logo(m["brand"])
    return {"tabs": tabs, "order": order or [], "groups": groups, "all": stats([r["out"]["g"] for r in rows]),
            "value": value, "bandMedians": band_med}


def share_facts(hotels: list[dict[str, Any]], compute, best_months, root: Path) -> dict[str, Any]:
    """Everything a share card shows for each hotel, in one small file (stayodds.com/data/share-facts.json):
    photo saved on our site, StayOdds score, every guest rating source with its review count, critics and awards,
    our own stay, guest ranks (area and price), price and best months. Only real data; missing parts are left out."""
    ranks = guest_ranks(hotels)
    out: dict[str, Any] = {}
    for h in hotels:
        pid = h["id"]
        try:
            o = compute(h) or {}
        except Exception:  # noqa: BLE001
            o = {}
        photo = ""
        for rel in (f"assets/card-photos/{pid}.webp", f"assets/thumbs/{pid}.webp"):
            if (root / rel).exists():
                photo = rel
                break
        lic = ((h.get("verifiedGuest") or {}).get("licensed") or {})
        src = [[p.get("name"), p.get("rating"), p.get("scale"), p.get("reviewCount") or 0] for p in (lic.get("sources") or [])]
        if not src and lic.get("rating") is not None:
            src = [[lic.get("sourceName") or "Guest reviews", lic.get("rating"), lic.get("scale") or 10, lic.get("reviewCount") or 0]]
        crit = []
        for e in o.get("scoredEditorial") or []:
            raw = str(e.get("rawScore") or "").split(" (")[0]
            crit.append(f"{e.get('sourceName')} {raw}".strip())
        for a in h.get("officialAwards") or []:
            if a.get("label"):
                crit.append(str(a["label"]))
        r = ranks.get(pid) or {}
        ar, pr = r.get("area"), r.get("price")
        where = ", ".join(x for x in (h.get("location"), h.get("country")) if x)
        rec: dict[str, Any] = {"n": h.get("name"), "w": where}
        brand = canonical_brand(h.get("brand"))
        if brand and brand.lower() not in ("independent", "independent & boutique"):
            rec["b"] = brand
        if photo:
            rec["p"] = photo
        if o.get("greatStayOdds") is not None:
            rec["s"] = o["greatStayOdds"]
        if src:
            rec["g"] = src
        if crit:
            rec["c"] = crit[:3]
        if o.get("firstHand") and o.get("personalScoreLabel"):
            rec["u"] = o["personalScoreLabel"]
        elif h.get("visitedByUs"):
            rec["u"] = "visited"
        if ar:
            rec["ar"] = [ar.get("rank"), ar.get("of"), ar.get("group")]
        if pr:
            rec["pr"] = [pr.get("rank"), pr.get("of"), pr.get("group"), pr.get("where")]
        gbp = (h.get("priceSnapshot") or {}).get("nightlyGbp")
        if gbp:
            rec["gbp"] = gbp
        try:
            bm = best_months(h)[0]
            if bm:
                rec["bm"] = bm
        except Exception:  # noqa: BLE001
            pass
        out[pid] = rec
    return out
