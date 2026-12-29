"""Programmatic "best of" landing pages for stayodds.com (Dec 2026, Oliver's SEO plan, part 3).

/best/<place>-<theme>/ for destination x feature combinations with at least MIN_HOTELS matching hotels, e.g.
"Best overwater villas in the Maldives", "Best adults-only hotels in Mexico", "Best hotels with a heated pool in
Switzerland". Ranked by StayOdds score from data/stayodds-directory.json on every publish, so rankings and counts
follow the data. Each page: H1, short data intro (top hotel, score range, live count), ranked cards linking to the
scorecards, matchups for the top hotels when they exist, title/description/OG, canonical, ItemList + BreadcrumbList.
/best/ lists every page. Only themes with real coverage in the data are used (no star ratings or house-reef field).
"""
from __future__ import annotations

import html
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from build_award_lists import PAGE_CSS, _shell
from build_collections import COLLECTIONS, CSS as CO_CSS, SITE, _card, _logos, _meta, _photos, _text
from build_matchups import area_of
from site_look import pair, small_photo, tile

MIN_HOTELS = 5
MAX_PAGES = 40
PER_THEME = 6
PER_PLACE = 3
esc = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731


# index tiles: the hotel whose photo shows the subject (villas over water), and the ones whose saved photo beats the full-size one
TILE_HOTEL = {"maldives-overwater-villas": "ozen-reserve-bolifushi"}
TILE_SAVED = {"india-castles-palaces", "france-ski-hotels"}


def _kf(h: dict[str, Any], key: str) -> str:
    kf = h.get("keyFacts") or {}
    return str(kf.get(key) or "") if isinstance(kf, dict) else ""


def _guest(h: dict[str, Any]) -> tuple[Any, int]:
    g = ((h.get("verifiedGuest") or {}).get("licensed") or {})
    return g.get("normalized100"), int(g.get("reviewCount") or 0)


_COL = {c["slug"]: c for c in COLLECTIONS}
# theme slug, phrase used in the title ("Best {phrase} in {place}"), test(h, text)
THEMES: list[tuple[str, str, Callable[[dict[str, Any], str], bool]]] = [
    ("overwater-villas", "overwater villa resorts", _COL["overwater-villas"]["test"]),
    ("safari-lodges", "safari lodges & camps", _COL["safari-lodges"]["test"]),
    ("ski-hotels", "ski hotels", _COL["ski-hotels"]["test"]),
    ("adults-only", "adults-only hotels", _COL["adults-only"]["test"]),
    ("private-islands", "private island resorts", _COL["private-islands"]["test"]),
    ("ryokans", "ryokans & onsen stays", _COL["ryokans"]["test"]),
    ("castles-palaces", "castle & palace hotels", _COL["castles-and-palaces"]["test"]),
    ("beachfront", "beachfront hotels", lambda h, t: _kf(h, "beachOrReef") in ("Direct beachfront access", "Private beach area")
     or bool(re.search(r"\bbeachfront\b|on the beach|private beach", t))),
    ("heated-pool", "hotels with a heated pool", lambda h, t: _kf(h, "poolHeating") == "Heated pool confirmed"),
    ("infinity-pool", "hotels with an infinity pool", lambda h, t: _kf(h, "poolHeating") == "Infinity pool on property"
     or "infinity pool" in t),
    ("michelin-key", "MICHELIN Key hotels", lambda h, t: any("MICHELIN" in str(a.get("name") if isinstance(a, dict) else a)
                                                             for a in (h.get("officialAwards") or []))),
    ("guest-favourites", "hotels guests love", lambda h, t: (_guest(h)[0] or 0) >= 95 and _guest(h)[1] >= 300),
]
# themes that are the point of the trip get a page sooner than generic ones
PRIORITY = {"overwater-villas": 3, "safari-lodges": 3, "ski-hotels": 3, "private-islands": 3, "ryokans": 3,
            "adults-only": 2, "castles-palaces": 2, "beachfront": 2, "infinity-pool": 1.5, "heated-pool": 1.5,
            "michelin-key": 1.5, "guest-favourites": 1}


def _slug(s: str) -> str:
    s = s.lower().replace("&", "and")
    s = re.sub(r"[^\w\s-]", "", s, flags=re.U)
    return re.sub(r"[\s_-]+", "-", s).strip("-")


def _place_phrase(place: str) -> str:
    return ("the " + place) if place in ("Maldives", "Seychelles", "Bahamas", "Dominican Republic", "Philippines",
                                         "Cayman Islands", "Turks and Caicos Islands", "Amalfi Coast", "Riviera Maya",
                                         "United States", "United Kingdom", "United Arab Emirates", "Alps") else place


def _og_image(head: str, h: dict[str, Any], photos: dict[str, list[str]]) -> str:
    """Social preview image = the hotel's own photo (absolute URL)."""
    from build_collections import _imgs
    l = _imgs(h, photos)
    if not l:
        return head
    u = l[0] if l[0].startswith("http") else SITE + l[0]
    head = re.sub(r'(<meta property="og:image" content=")[^"]*(")', lambda m: m.group(1) + esc(u) + m.group(2), head)
    return re.sub(r'(<meta name="twitter:image" content=")[^"]*(")', lambda m: m.group(1) + esc(u) + m.group(2), head)


def write_best_pages(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    # tidy names scraped with a site suffix ("Hyatt Zilara Cancun - Google Hoteles")
    hotels = [dict(h, name=re.sub(r"\s+[-–|]\s+Google\s+Hot\w*$", "", h.get("name") or "").strip() or h.get("name"))
              if re.search(r"Google\s+Hot\w*$", h.get("name") or "") else h for h in hotels]
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    cache: dict[str, int | None] = {}

    def score(h: dict[str, Any]) -> int | None:
        if h["id"] not in cache:
            try:
                cache[h["id"]] = compute(h).get("greatStayOdds")
            except Exception:
                cache[h["id"]] = None
        return cache[h["id"]]

    live = [h for h in hotels if score(h) is not None
            and "closed" not in str((h.get("propertyStatus") or {}).get("operatingStatus", "open")).lower()]
    texts = {h["id"]: _text(h) for h in live}
    # places: every country, plus towns/areas inside big countries (Bali, Tokyo, Marrakech...)
    places: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for h in live:
        c = (h.get("country") or "").strip()
        if c:
            places[c].append(h)
        a = area_of(h)
        if a and a != c:
            places[a].append(h)
    cands = []
    for place, rows in places.items():
        for tslug, phrase, test in THEMES:
            match = [h for h in rows if test(h, texts[h["id"]])]
            if len(match) < MIN_HOTELS:
                continue
            match.sort(key=lambda h: (-(score(h) or 0), h["name"].lower()))
            avg_top = sum(score(h) or 0 for h in match[:5]) / 5
            cands.append((PRIORITY[tslug] * (1 + min(len(match), 30) / 30) + avg_top / 100, place, tslug, phrase, match))
    cands.sort(key=lambda t: -t[0])
    # a spread: no more than PER_THEME pages of one theme or PER_PLACE pages for one place
    chosen, per_theme, per_place = [], defaultdict(int), defaultdict(int)
    for c in cands:
        if per_theme[c[2]] >= PER_THEME or per_place[c[1]] >= PER_PLACE:
            continue
        if c[2] == "beachfront" and c[1] in ("Maldives", "Seychelles", "Mauritius", "French Polynesia"):
            continue  # every resort there is on the beach; the overwater page covers it
        chosen.append(c)
        per_theme[c[2]] += 1
        per_place[c[1]] += 1
        if len(chosen) >= MAX_PAGES:
            break
    try:
        mu = json.loads((dist / "data" / "stayodds-matchups.json").read_text(encoding="utf-8"))["pairs"]
    except (OSError, ValueError, KeyError):
        mu = []
    photos, logos = _photos(), _logos()
    paths: list[str] = []
    index_items = []
    shown: set[str] = set(TILE_HOTEL.values())
    for _, place, tslug, phrase, rows in chosen:
        slug = f"{_slug(place)}-{tslug}"
        url = f"{SITE}/best/{slug}/"
        pp = _place_phrase(place)
        title = f"Best {phrase} in {pp}"
        top, n = rows[0], len(rows)
        lo, hi = min(score(h) or 0 for h in rows), max(score(h) or 0 for h in rows)
        intro = (f"{n} hotels, ranked by StayOdds score. {top['name']} leads with {score(top)}%; "
                 f"scores run from {lo}% to {hi}%.")
        desc = (f"{n} {phrase} in {pp}, ranked by StayOdds score. {top['name']} leads with {score(top)}%. "
                "Verified guest reviews, published critics and our own filmed stays in one score.")
        # head-to-heads that involve the top three hotels (built by build_matchups.py)
        top3 = {h["id"] for h in rows[:3]}
        ids = {h["id"] for h in rows}
        by = {h["id"]: h for h in hotels}
        near = [p for p in mu if p["a"] in top3 or p["b"] in top3] + [
            p for p in mu if p["a"] in ids and p["b"] in ids and not (p["a"] in top3 or p["b"] in top3)]
        mlinks = [pair(f'/compare/{p["slug"]}/', by[p["a"]], by[p["b"]], score(by[p["a"]]), score(by[p["b"]]))
                  for p in near if p["a"] in by and p["b"] in by]
        mlinks = mlinks[:6]
        ld = ('<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org", "@type": "ItemList", "name": title, "url": url, "numberOfItems": n,
            "itemListElement": [{"@type": "ListItem", "position": i, "name": h["name"], "url": f"{SITE}/stayodds/{h['id']}/"}
                                for i, h in enumerate(rows, 1)]}, ensure_ascii=False) + "</script>"
              + '<script type="application/ld+json">' + json.dumps({
                  "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                      {"@type": "ListItem", "position": 1, "name": "StayOdds", "item": SITE + "/"},
                      {"@type": "ListItem", "position": 2, "name": "Best of", "item": SITE + "/best/"},
                      {"@type": "ListItem", "position": 3, "name": title, "item": url}]}, ensure_ascii=False) + "</script>")
        body = (
            f'<main><div class="al-wrap"><div class="al-eyebrow"><a href="/best/">Best of</a> · {esc(place)}</div>'
            f"<h1>{esc(title)}</h1><p class=\"al-sub\">{esc(intro)}</p>"
            f'<ol class="co-grid">{"".join(_card(i, h, score(h), photos, logos) for i, h in enumerate(rows, 1))}</ol>'
            + (f'<h2>Head-to-head</h2><ul class="prs">{"".join(mlinks)}</ul>' if mlinks else "")
            + '<p class="al-note" style="margin-top:22px">Ranked by StayOdds score (verified guests, published critics and our own filmed stays). '
            'A hotel is listed when its own description, facts or location place it here. '
            '<a href="/methodology/">How StayOdds scores hotels &rarr;</a></p></div></main>'
        )
        out = dist / "best" / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            _og_image(_meta(head, f"{title} (2026)", desc, url), top, photos).replace("</head>", PAGE_CSS + CO_CSS + ld + "</head>", 1) + body + foot + "</body>\n</html>\n",
            encoding="utf-8")
        paths.append(f"/best/{slug}/")
        # the tile's photo: the highest hotel in the list that no other tile shows
        face = next((h for h in rows if h["id"] == TILE_HOTEL.get(slug)), None) or next((h for h in rows if h["id"] not in shown and small_photo(h)), rows[0])
        shown.add(face["id"])
        index_items.append((place, title, slug, n, face))
    idx = '<div class="pg-tiles">' + "".join(
        tile(f"/best/{sl}/", small_photo(face, sharp=sl not in TILE_SAVED), t, f"{n} hotels") for _, t, sl, n, face in sorted(index_items, key=lambda x: (x[0], x[1]))) + "</div>"
    page = (
        _meta(head, "Best luxury hotels by destination and feature",
              "Overwater villas in the Maldives, adults-only hotels in Mexico, ski hotels in Switzerland and more, ranked by StayOdds score.",
              f"{SITE}/best/").replace("</head>", PAGE_CSS + CO_CSS + "</head>", 1)
        + '<main><div class="al-wrap"><div class="al-eyebrow">Best of</div><h1>The best hotels, by place and by what you want</h1>'
        '<p class="al-sub">Each list is ranked by StayOdds score and updates as hotels are added.</p>'
        + idx + '<p class="al-actions" style="margin-top:22px"><a class="al-btn ghost" href="/collections/">Collections &rarr;</a> '
        '<a class="al-btn ghost" href="/matchups/">Hotel matchups &rarr;</a></p></div></main>' + foot + "</body>\n</html>\n")
    (dist / "best").mkdir(parents=True, exist_ok=True)
    (dist / "best" / "index.html").write_text(page, encoding="utf-8")
    return ["/best/"] + paths
