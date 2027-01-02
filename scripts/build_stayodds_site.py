#!/usr/bin/env python3
"""
StayOdds Static SEO & Directory Builder (250+ Verified Luxury Hotels from Supabase)
- Reads the single source of truth from Supabase Postgres (zero AI-estimated data).
- Generates:
    1) data/stayodds-directory.json  (verified directory snapshot for fast initial paint)
    2) stayodds/<slug>/index.html    (250 real indexable SEO pages with JSON-LD Hotel/Review schema,
                                      Consensus Badge, Dual-Mode Opinion Gap, Middle Key Facts,
                                      Travelpayouts Drive monetization, and live Google Places hydration)
    3) sitemap.xml                   (256+ clean indexable URLs)
"""

from __future__ import annotations

from brand_logo_map import logo_for_hotel
from sharp_photos import OCCASION
import html
import json
from urllib.parse import urlparse
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from logo_plates import plate as logo_plate
from pathlib import Path
from typing import Any

from score_logo import NAMES as TIER_NAMES, mark as score_mark, one_per_award, tier as score_tier, without_award_repeats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_rate_policy import apply_live_rate_policy  # noqa: E402
from award_labels import award_list_href, award_short_label  # noqa: E402
from third_person import fix_rows as third_person_rows  # noqa: E402
from stayodds_chrome import (  # noqa: E402
    ICO_ALERT,
    ICO_BED,
    ICO_CAM,
    ICO_LINK,
    ICO_PIN,
    ICO_SPARK,
    ICO_TROPHY,
    header as chrome_header,
    DETAIL_OTA_STRIP,
    partner_strip as chrome_partner_strip,
    yt_overlay,
    yt_watch_btn,
    YT_GLYPH as YT_GLYPH_INLINE,
)

ROOT = Path(__file__).resolve().parent.parent
# WhataHotel! (Lorraine Travel) booking partner, referral code "uncharted": {stayodds_id: whatahotel_hotel_id}
# from scripts/match_whatahotel.py. Their links open the hotel with free WhataHotel! perks (Oliver, 8 Dec 2026).
try:
    WHATAHOTEL_IDS = json.loads((ROOT / "data" / "whatahotel-ids.json").read_text(encoding="utf-8"))
except Exception:
    WHATAHOTEL_IDS = {}
try:  # what WhataHotel! calls a hotel, where our name finds no live rates there (all of Belmond, 25 Dec 2026)
    WHATAHOTEL_NAMES = json.loads((ROOT / "data" / "whatahotel-names.json").read_text(encoding="utf-8"))
except Exception:
    WHATAHOTEL_NAMES = {}
SITE_URL = "https://uncharteditinerary.com"



MIN_GUEST_REVIEWS = 20


# --- Marriott direct booking through Partnerize (Nov 2026) ---------------------------------
# data/partnerize-campaigns.json is written by scripts/partnerize_campaigns.py (keys stay in repo
# secrets). Until a Marriott campaign is approved there is no camref and nothing changes.
MARRIOTT_BRAND_RE = re.compile(
    r"marriott|ritz-carlton|st\.? regis|\bw hotels?\b|\bjw\b|edition|luxury collection|bulgari|westin|sheraton|"
    r"le m[eé]ridien|autograph collection|design hotels|courtyard|element by westin|renaissance|aloft|tribute portfolio|gaylord",
    re.I,
)
MARRIOTT_NAME_RE = re.compile(r"ritz-carlton|st\.? regis|jw marriott|marriott|luxury collection|\bedition\b|bulgari|bvlgari", re.I)


_GALLERY = None
# local thumbnails that show the wrong place (checked by hand)
try:
    _BAD_LOCAL_THUMBS = set(json.loads((ROOT / "data" / "bad-photos.json").read_text(encoding="utf-8")).get("ids") or [])
except Exception:
    _BAD_LOCAL_THUMBS = set()



_MACRO_REGIONS = {"Europe", "Asia", "Maldives & Indian Ocean", "Australia & Pacific", "Americas", "Caribbean & Mexico", "Middle East", "Africa"}


def _canon_region(country, region):
    """Keep only the 8 map regions so a stray value (e.g. 'Thailand') never becomes its own chip."""
    r = (region or "").strip()
    if r in _MACRO_REGIONS:
        return r
    import sys as _s
    _s.path.insert(0, str(ROOT / "scripts"))
    from normalize_regions_and_prices import resolve_macro_region
    return resolve_macro_region(country or "", r)


def so_gallery(hid: str) -> list[dict]:
    global _GALLERY
    if _GALLERY is None:
        try:
            _GALLERY = json.loads((ROOT / "data" / "hotel-gallery.json").read_text(encoding="utf-8")).get("hotels") or {}
        except Exception:
            _GALLERY = {}
        for g in _GALLERY.values():  # same photo twice (other host, size or crop) shows once, on the site and in the apps
            if isinstance(g, dict) and isinstance(g.get("photos"), list):
                seen, keep = set(), []
                for ph in g["photos"]:
                    k = so_photo_key(ph.get("u", "") if isinstance(ph, dict) else str(ph))
                    if k and k not in seen:
                        seen.add(k)
                        keep.append(ph)
                g["photos"] = keep
    return (_GALLERY.get(hid) or {}).get("photos") or []


def so_photo_key(u: str) -> str:
    """One key per picture: Booking.com and Cupid copies share an id; size/crop variants share a file name."""
    import urllib.parse as _up
    if not u:
        return ""
    m = re.search(r"(?:bstatic\.com/.*/|cupid\.travel/hotels/)(\d{5,})\.jpe?g", u)
    if m:
        return "bk" + m.group(1)
    pr = _up.urlparse(u)
    q = _up.parse_qs(pr.query)
    if "url" in q:  # Next.js / proxy image URLs
        return q["url"][0].lower()
    path = re.sub(r"/(?:[a-z]{1,2}_[^/,]+,?)+/", "/", pr.path)  # Cloudinary transforms
    path = re.sub(r"^/\d{3,4}/", "/", path) if "showit.co" in pr.netloc else path  # Showit size folder
    base = path.rsplit("/", 1)[-1]
    if "." in base:
        base = re.sub(r"(_z|_b|_y|-\d{2,4}x\d{2,4}|@2x)(?=\.\w+$)", "", base)
        return (pr.netloc + "|" + base).lower()
    return (pr.netloc + path).lower()


def so_big(u: str) -> str:
    """Larger copy of a gallery photo for the full-screen viewer (same host, no extra cost to us)."""
    return re.sub(r"/max\d+(x\d+)?/", "/max1920x1080/", u) if "bstatic.com" in u else u


def hero_tiles(h: dict, o: dict, vg: dict | None, raw_thumb: str, hero_src: str) -> str:
    """The app's photo tiles under the big photo (28 Dec 2026): one number each, and a tap goes to the full section. With no
    photo left for one it keeps its colour: orange is us, gold is weather, green is guests, teal is getting around."""
    from build_home import MONTHS, photo
    from datetime import date
    from year_insights import _dec, _files, usual_price, year_of

    lead = {so_photo_key(raw_thumb), so_photo_key(hero_src)} - {""}
    pics = [p["u"] for p in so_gallery(h["id"]) if p.get("u") and so_photo_key(p["u"]) not in lead and not OCCASION.search(p["u"].split("/")[-1])]
    weeks, year = (_files()[0].get("h") or {}).get(h["id"], ""), year_of(h["id"])
    price, climate = (h.get("priceSnapshot") or {}).get("nightlyGbp"), _files()[1].get(h["id"])
    tiles = []

    def add(cls: str, href: str, kicker: str, big: str, small: str, extra: str = "") -> None:
        tiles.append((cls, href, kicker, big, small, extra))

    if o["firstHand"] and o.get("personalScore25") is not None:
        add("is-ours", "#our-stay", "Our stay", f'{fmt_score_num(o["personalScore25"])}/{o["personalScoreMax"]}', "")
    if price or year:
        week = ""
        if year:  # the same week as the chart below names; stayodds-price-year.js sets it again on the day it is read
            start = date.fromisoformat(_files()[0]["from"])
            ahead = [(g, start + timedelta(days=7 * k)) for k in range(52) if (g := _dec(weeks[k * 2:k * 2 + 2])) and start + timedelta(days=7 * k) >= date.today()]
            if ahead and max(ahead)[0] / min(ahead)[0] >= 1.15:  # when every week costs about the same there is no cheap one
                d = min(ahead)[1]
                week = " - ".join(f"{x.day} {x:%b}" for x in (d, d + timedelta(days=6)))
        add("is-price", "#soYear" if len(weeks) >= 104 and year else "#so2-dates", "Prices", f'~£{usual_price(h["id"]):,}' if year else f'£{int(price):,}',
            f'<span>Cheapest week</span><br><span class="pt-week">{week}</span>' if week else "a night")
    if climate:
        now = date.today().month - 1
        add("is-sun", "#soWx", "Weather", f"{climate[0][now]}°", f"<span>{MONTHS[now]}</span>", f' data-high="{",".join(map(str, climate[0]))}"')
    if vg and vg.get("rating"):
        add("is-good", "#guest-scores", "Guests", f'{vg["rating"]:g}/{int(vg.get("scale", 10))}', f'{int(vg.get("reviewCount") or 0):,} reviews' if vg.get("reviewCount") else "")
    if h.get("lat") and h.get("lng"):
        add("is-way", "#soAround", "Nearby", "", "Airport, town and sights")
    if len(tiles) < 2:
        return ""
    if len(pics) > len(tiles):  # a gallery opens with the same view as the hotel's main photo
        pics = pics[1:]
    out = ""
    for i, (cls, href, kicker, big, small, extra) in enumerate(tiles):
        name = f'<b class="pt-big">{big}</b>' if big else ""
        out += (f'<a class="pt {cls}" href="{href}"{extra}>{photo(pics[i]) if i < len(pics) else ""}<span class="pt-in"><span class="{"pt-k" if big else "pt-t"}">{kicker}</span>'
                f'{name}{f"<span class={chr(34)}pt-s{chr(34)}>{small}</span>" if small else ""}</span></a>')
    return f'<nav class="sh-tiles is-{len(tiles)}" aria-label="On this page">{out}</nav>'


def so_photo_strip(h: dict, raw_thumb: str, hero_src: str = "") -> str:
    """Every photo of the hotel behind one small button on its big photo; the photos themselves are on the tiles below."""
    lead = {so_photo_key(raw_thumb), so_photo_key(hero_src)} - {""}
    pics = [p["u"] for p in so_gallery(h["id"]) if p.get("u") and p["u"] != raw_thumb and so_photo_key(p["u"]) not in lead]
    plain = [u for u in pics if not OCCASION.search(u.split("/")[-1])]  # a party or an offer banner says nothing about the hotel
    pics = plain if len(plain) >= 2 else pics
    if len(pics) < 2:
        return ""
    allp = ([hero_src] if hero_src else []) + pics
    big = json.dumps([so_big(u) for u in allp])
    btns = [f'<button type="button" class="so2-ph sh-count" data-ph="0" aria-label="{esc(h["name"])}, {len(allp)} photos">'
            '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" aria-hidden="true">'
            f'<rect x="3" y="7" width="14" height="13" rx="2.5"/><path d="M7 7V5.5A1.5 1.5 0 0 1 8.5 4h11A1.5 1.5 0 0 1 21 5.5v9a1.5 1.5 0 0 1-1.5 1.5H17"/></svg>{len(allp)}</button>']
    # openly licensed photos (Wikimedia Commons) need their credit next to them (Oliver 8 Dec 2026: fill thin galleries)
    creds = list(dict.fromkeys(p["cr"] for p in so_gallery(h["id"]) if isinstance(p, dict) and p.get("cr")))
    credit = (f'<p class="so2-phcredit" style="font-size:12px;opacity:.7;margin:6px 2px 0">Photos: {esc("; ".join(creds))}, via Wikimedia Commons</p>'
              if creds else "")
    return f"<div class=\"so2-photos\" data-photos='{esc(big)}' data-name=\"{esc(h['name'])}\">{''.join(btns)}</div>{credit}"


_SHARP: dict[str, dict[str, str]] | None = None


def _webp_width(path: Path) -> int:
    """Width of one of our own .webp photos, from its first bytes (0: not a .webp we have)."""
    try:
        with path.open("rb") as f:
            b = f.read(30)
    except OSError:
        return 0
    if b[12:16] == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little")
    if b[12:16] == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF
    if b[12:16] == b"VP8L":
        return 1 + (int.from_bytes(b[21:25], "little") & 0x3FFF)
    return 0


def hero_photo(hid: str, raw_thumb: str, img_src: str) -> tuple[str, str, int]:
    """The big photo on a hotel's page, by the app's rule (data/sharp-photos.json, made by sharp_photos.py): the full-size
    original of its cover first, else another sharp photo of the hotel. Gives (the <img> attributes, the photo for the
    viewer, the widest it may be drawn: 0 for no limit). The small copy stays for screens it is sharp enough for, and
    takes over if the hotel's own site does not answer."""
    global _SHARP
    if _SHARP is None:
        try:
            _SHARP = json.loads((ROOT / "data" / "sharp-photos.json").read_text(encoding="utf-8"))
        except Exception:
            _SHARP = {}
    small = f'src="{esc(img_src)}"'
    width = _webp_width(ROOT / raw_thumb) if raw_thumb.startswith("assets/") else 0
    back = f"""referrerpolicy="no-referrer" onerror="this.onerror=null;this.removeAttribute('srcset');this.src='{esc(img_src)}'\""""
    same = (_SHARP.get("same") or {}).get(hid)
    if same and width:
        # a computer screen draws it about 720 wide, so an 800 copy is enough there; phones and fine screens take the original
        return (f'{small} srcset="{esc(img_src)} {width}w, {esc(same).replace(",", "%2C").replace(" ", "%20")} 2400w" sizes="(max-width: 900px) 94vw, 720px" {back}', same, 0)
    if same:
        return f'src="{esc(same)}" {back}', same, 0
    other = (_SHARP.get("other") or {}).get(hid)
    if other and width < 1000:
        return f'src="{esc(other)}" {back}', other, 0
    return small, "", width


def no_lone_tile(tiles: list[str]) -> list[str]:
    """The wall of scores never ends in one tile stretched right across the page (Oliver, 28 Dec 2026). Our own tile counts
    as two. Computers show four a row: one left over makes the end three and two instead (t3, t2). Tablets show two a row:
    an odd one makes the last row three (m3). On phones the last one lies down: number beside words (p1). A hotel's only
    tile always lies down (t1)."""
    def add(i: int, cls: str) -> None:
        tiles[i] = tiles[i].replace('class="so-t ', f'class="so-t {cls} ', 1)

    ours = 1 if tiles and "is-ours" in tiles[0] else 0
    rest = len(tiles) - ours
    if rest == 1 and not ours:
        add(0, "t1")
        return tiles
    if (rest + 2 * ours) % 4 == 1 and rest + 2 * ours >= 5:
        last = len(tiles)
        for i in (last - 2, last - 1):
            add(i, "t2")
        for i in range(0 if rest + 2 * ours == 5 else last - 5, last - 2):
            add(i, "t3")
    if rest % 2:
        add(len(tiles) - 1, "p1")
        if rest >= 3:
            for i in range(len(tiles) - 3, len(tiles)):
                add(i, "m3")
    return tiles


def _marriott_camref() -> str:
    try:
        data = json.loads((ROOT / "data" / "partnerize-campaigns.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    for pub in data.get("publishers") or []:
        for c in pub.get("campaigns") or []:
            title = f"{c.get('title') or ''} {c.get('name') or ''}"
            if "marriott" in title.lower() and c.get("camref"):
                return str(c["camref"])
    return ""


MARRIOTT_CAMREF = _marriott_camref()


def marriott_affiliate_link(pid: str, name: str, city: str, brand: str) -> str:
    """Partnerize tracking link to the hotel on marriott.com, or "" when not Marriott / not approved yet."""
    if not MARRIOTT_CAMREF:
        return ""
    if not (MARRIOTT_BRAND_RE.search(brand) or MARRIOTT_NAME_RE.search(name)):
        return ""
    from urllib.parse import quote, urlencode
    dest = "https://www.marriott.com/search/findHotels.mi?" + urlencode(
        {"destinationAddress.destination": f"{name}, {city}".strip(", "), "roomCount": "1", "numAdultsPerRoom": "2"}
    )
    return f"https://prf.hn/click/camref:{MARRIOTT_CAMREF}/pubref:{pid}/destination:{quote(dest, safe='')}"

# Oliver 17 Dec 2026: "Can we add a Westin logo? And not just Marriott". A hotel whose brand is only the Marriott
# Bonvoy programme, but whose own name says which Marriott brand it is, shows that brand (and its logo) instead.
_MARRIOTT_SUB_BRANDS: list[tuple[str, str]] = [
    (r"\bjw marriott\b", "JW Marriott"),
    (r"\britz-carlton reserve\b", "Ritz-Carlton Reserve"),
    (r"\britz-carlton\b", "The Ritz-Carlton"),
    (r"\bst\.? regis\b", "St. Regis"),
    (r"\bedition\b", "EDITION"),
    (r"\bluxury collection\b", "The Luxury Collection"),
    (r"\bw (hotel|resort|retreat)|^w [a-z]", "W Hotels"),
    (r"\belement by westin\b", "Element by Westin"),
    (r"\bwestin\b", "Westin"),
    (r"\bfour points\b", "Four Points by Sheraton"),
    (r"\bsheraton\b", "Sheraton"),
    (r"\ble m[eé]ridien\b", "Le Méridien"),
    (r"\brenaissance\b", "Renaissance"),
    (r"\baloft\b", "Aloft Hotels"),
    (r"\bcourtyard\b", "Courtyard by Marriott"),
]


def _marriott_sub_brand(name: str, brand: str) -> str | None:
    """The Marriott brand a hotel's name gives, when its brand is only the programme ("Marriott Bonvoy") or empty."""
    if (brand or "").strip().lower() not in ("", "marriott bonvoy", "marriott", "marriott international"):
        return None
    n = (name or "").strip().lower()
    for pat, sub in _MARRIOTT_SUB_BRANDS:
        if re.search(pat, n):
            return sub
    return None


# filed under a group they don't belong to (25 Dec 2026): two were down as Aman, and Cheval Blanc Lembach is a family
# hotel in Alsace, not one of LVMH's Cheval Blanc hotels
_NOT_A_BRAND = {"rachamankha", "las-alamandas", "cheval-blanc-lembach"}


def _fix_marriott_brands(props: list[dict[str, Any]]) -> None:
    """Rows are changed in place, so the website and data/app-tables.json (what the apps read) both get the brand."""
    for p in props:
        if p.get("id") in _NOT_A_BRAND:
            p["brand"] = "Independent"
        sub = _marriott_sub_brand(p.get("name") or "", p.get("brand") or "")
        if sub and (p.get("brand") or "").strip():
            p["brand"] = sub


def _fill_written_takeaways(props: list[dict[str, Any]], facts: dict[str, dict[str, Any]]) -> None:
    """Fill EMPTY "standout" (why go) and "watch_out" (know before you book) lines from data/written-takeaways.json.

    Oliver 10 Dec 2026: hotel text lives on GitHub, not in Supabase (writes and downloads there cost him). The lines
    were written by StayOdds from data we already hold. A line already in the database is never replaced, and hotels
    Oliver has stayed at (visited_by_founder) keep his own notes. Rows are changed in place, so the website pages AND
    data/app-tables.json (what the apps and their on-device AI read) both get them.
    """
    written = _load_json("written-takeaways.json")
    if not written:
        return
    visited = {p.get("id") for p in props if p.get("visited_by_founder")}
    known = {p.get("id") for p in props}
    rows = _APP_TABLES.get("property_facts")
    for pid, w in written.items():
        if pid in visited or pid not in known:
            continue
        row = facts.get(pid)
        if row is None:
            row = {"property_id": pid}
            facts[pid] = row
            if rows is not None:
                rows.append(row)
        for f in ("standout", "watch_out"):
            have = str(row.get(f) or "").strip()
            # also replace a line copied from guest comments in another script (Japanese, Chinese, Hebrew, Arabic):
            # the English app showed "非常に暖かく親切な従業員" as Why guests love it (Oliver 10 Dec 2026)
            if str(w.get(f) or "").strip() and (not have or _non_latin(have)):
                row[f] = w[f]


# "None mentioned" under Know before you book (17 hotels), "Loyal Marriott member" as Why guests love it (29 Dec 2026)
_SAYS_NOTHING = re.compile(
    r"^(none( (mentioned|reported|noted|specified|given))?(\s*•.*)?$|no negative (aspects|points|comments) mentioned|(loyal|long-?time|returning) [\w ]*\b(member|guest|visitor)\b)", re.I)


def _non_latin(s: str) -> bool:
    import unicodedata
    return any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in s)


def _load_json(name: str) -> dict[str, Any]:
    try:
        return json.loads((Path(__file__).resolve().parent.parent / "data" / name).read_text(encoding="utf-8"))
    except Exception:
        return {}


GUEST_RANKS: dict[str, dict[str, Any]] = {}  # filled in render_static_pages_from_directory()
NEARBY: dict[str, list[dict[str, Any]]] = {}  # closest scored hotels (build_insights.nearby_compare)
ALTERNATIVES: dict[str, list[dict[str, Any]]] = {}  # better-rated hotels nearby (build_insights.better_alternatives)
TOP_RANKS: dict[str, str] = {}  # id -> "No. 1 in the world on the StayOdds Top 10" (build_top_lists), shown in the verdict
from water_rules import summarise as water_summary  # noqa: E402
ITWF = _load_json("isthewaterfree.json")  # water policy, critic lists (isthewaterfree.com, shared by its owner)
DINING = _load_json("hotel-dining.json")  # restaurants at the hotel, MICHELIN Guide (scripts/michelin_dining.py)
GUEST_QUOTES = _load_json("guest-quotes.json")  # real guest comments (scripts/fetch_guest_quotes.py)
COMMUNITY = _load_json("community-mentions.json").get("hotels", {})  # forum threads, blogs, press links
_NO_PLACE = {k for k, v in (_load_json("property-corrections.json").get("properties") or {}).items()
             if "google_place_id" in v and not v["google_place_id"]}  # Google listing was a different place: ignore it
GOOGLE_RATINGS = {k: v for k, v in _load_json("google-ratings.json").get("hotels", {}).items()
                  if (v.get("reviewCount") or 0) >= MIN_GUEST_REVIEWS and k not in _NO_PLACE}  # saved Google Maps ratings (fetch_google_ratings.py)


def _ta_ok(pid: str, t: dict[str, Any]) -> bool:
    return (t.get("reviewCount") or 0) >= MIN_GUEST_REVIEWS


_SKIP_TA = {k for k, v in (_load_json("property-corrections.json").get("skip_sources") or {}).items() if "tripadvisor" in v}
TRIPADVISOR = ({k: v for k, v in _load_json("tripadvisor.json").get("hotels", {}).items() if _ta_ok(k, v) and k not in _SKIP_TA}
               if _load_json("tripadvisor-settings.json").get("enabled", True) else {})
# Tripadvisor ratings with fewer than 20 reviews: listed on the hotel page for information, never counted in any score
TRIPADVISOR_FEW = ({k: v for k, v in _load_json("tripadvisor.json").get("hotels", {}).items()
                    if v.get("rating") is not None and 0 < (v.get("reviewCount") or 0) < MIN_GUEST_REVIEWS}
                   if _load_json("tripadvisor-settings.json").get("enabled", True) else {})


# Extra review sites collected in the browser (Booking.com, Expedia, Hotels.com guest scores; critic reviews with bylines)
# a score above its own scale is a misread page (ibis Styles Siem Reap showed Expedia 109.4/10, 7 Dec 2026): drop it
EXTRA_SOURCES = {k: [r for r in v if not (isinstance(r, dict) and r.get("score") is not None and r.get("scale")
                                         and float(r["score"]) > float(r["scale"]))]
                 for k, v in _load_json("browser-extra-sources.json").items() if isinstance(v, list)}
# Oliver 6 Dec 2026: no guest rating unless a listing matches the exact bookable property (umbrella resorts, towers,
# club levels, villas inside a resort). property-corrections.json "no_guest_rating": {id: reason}
NO_GUEST_RATING = set((_load_json("property-corrections.json").get("no_guest_rating") or {}).keys())



# Guest-rating site logos (each site's own icon via Google's favicon service, so none of our bandwidth), with a coloured
# letter underneath that shows until the icon loads or if it can't. Same list as the app (components/HotelSections.tsx).
_SITE_MARKS = [
    (r"verified|nuit|licen", "\u2713", "#1F7A4D", "#FFFFFF", None),
    (r"tripadvisor", "T", "#34E0A1", "#0B3B2A", "tripadvisor.com"),
    (r"google", "G", "#FFFFFF", "#4285F4", "google.com"),
    (r"booking\.com|^booking$", "B.", "#003580", "#FFFFFF", "booking.com"),
    (r"hotels\.com", "H", "#D32F2F", "#FFFFFF", "hotels.com"),
    (r"expedia", "E", "#FFC94D", "#1B1B3A", "expedia.com"),
    (r"agoda", "A", "#5C2D91", "#FFFFFF", "agoda.com"),
    (r"trip\.com", "T", "#287DFA", "#FFFFFF", "trip.com"),
    (r"tongcheng|ly\.com", "\u540c", "#00A862", "#FFFFFF", "ly.com"),
    (r"priceline", "P", "#0068EF", "#FFFFFF", "priceline.com"),
    (r"kayak", "K", "#FF690F", "#FFFFFF", "kayak.com"),
    (r"yelp", "Y", "#D32323", "#FFFFFF", "yelp.com"),
]


def _site_mark_html(name: str, size: int, cls: str = "") -> str:
    m = next((x for x in _SITE_MARKS if re.search(x[0], name, re.I)), None)
    if not m:
        m = ("", (re.sub(r"[^A-Za-z]", "", name)[:1].upper() or "\u2022"), "#6B6157", "#FFFFFF", None)
    _, mark, bg, fg, dom = m
    img = (f'<img src="https://www.google.com/s2/favicons?domain={dom}&amp;sz=128" alt="" loading="lazy" decoding="async" '
           'onload="this.previousSibling&&this.previousSibling.remove()" onerror="this.remove()">') if dom else ""
    fs = round(size * (0.34 if len(mark) > 1 else 0.42))
    return (f'<span class="so-mk{(" " + cls) if cls else ""}" style="width:{size}px;height:{size}px;border-radius:{round(size * .28)}px;'
            f'background:{bg if not dom else "#FFFFFF"};color:{fg};font-size:{fs}px" title="{esc(name)}" aria-hidden="true">'
            f'<span class="so-mk-l" style="background:{bg}">{esc(mark)}</span>{img}</span>')


def _guest_ratings_e(sites: list, guest100) -> str:
    def pct(sp):
        return float(sp["rating"]) / (5.0 if float(sp.get("scale") or 10) == 5 else 10.0) * 100
    counted = [sp for sp in sites if not sp["faded"]]
    ps = sorted(pct(sp) for sp in counted)
    med = ps[(len(ps) - 1) // 2] if ps else 0
    agree = sum(1 for sp in counted if abs(pct(sp) - med) <= 8)
    lo, hi = (min(ps), max(ps)) if ps else (0, 0)
    frm = max(0, min(80, int((lo - 6) // 10 * 10)))
    x = lambda p: (max(frm, min(100, p)) - frm) / (100 - frm) * 100
    head = ""
    if guest100 is not None:
        ag = ""
        if len(counted) >= 2:
            ok = agree == len(counted)
            ag = (f'<span class="so-ge-agree{"" if ok else " is-mixed"}">'
                  f'{f"All {len(counted)} sites agree" if ok else f"{agree} of {len(counted)} sites agree"}</span>')
        head = f'<div class="so-ge-head"><span><b>{int(guest100)}%</b> guests</span>{ag}</div>'
    strip = ""
    if len(counted) >= 2:
        dots = "".join(
            f'<span class="so-ge-pin{" is-low" if i % 2 else ""}" style="left:{x(p):.1f}%">{_site_mark_html(sp["name"], 30)}</span>'
            for i, (p, sp) in enumerate(sorted(((pct(sp), sp) for sp in counted), key=lambda t: t[0])))
        strip = (f'<div class="so-ge-strip"><div class="so-ge-line"><i style="left:{x(lo):.1f}%;width:{max(1.5, x(hi) - x(lo)):.1f}%"></i></div>{dots}</div>'
                 f'<div class="so-ge-axis"><span>{frm}%</span><span>{round(lo)}\u2013{round(hi)}%</span><span>100%</span></div>')
    tiles = []
    for sp in sites:
        out = 5 if float(sp.get("scale") or 10) == 5 else 10
        note = (f'{int(sp["reviewCount"]):,} reviews' if sp.get("reviewCount") else "") + (
            (", " if sp.get("reviewCount") else "") + "not counted: under 20 reviews" if sp["faded"] else "")
        inner = (f'{_site_mark_html(sp["name"], 44)}<span class="so-ge-tx"><b>{float(sp["rating"]):.1f}<small>/{out}</small></b>'
                 f'<span class="so-ge-nm">{esc(sp["name"])}</span>{f"<small>{note}</small>" if note else ""}</span>')
        cls = "so-ge-tile" + (" is-faded" if sp["faded"] else "")
        tiles.append(f'<a class="{cls}" href="{esc(sp["url"])}" target="_blank" rel="noopener">{inner}</a>' if sp.get("url")
                     else f'<div class="{cls}">{inner}</div>')
    n_t = len(tiles)
    return (f'<div class="so-ge">{head}{strip}<div class="so-ge-tiles{" is-three" if n_t == 3 else ""}">{"".join(tiles)}</div></div>')


def _extra_guest_parts(pid: str) -> list[dict[str, Any]]:
    """Guest scores from other booking sites, counted like the others (by review count, 20+ reviews only)."""
    out = []
    for r in EXTRA_SOURCES.get(pid) or []:
        if r.get("type") == "critic" or r.get("score") is None or not r.get("scale"):
            continue
        n = int(r.get("reviews") or 0)
        if n < MIN_GUEST_REVIEWS:
            continue
        sc = float(r["scale"])
        out.append({
            "name": str(r.get("source") or "Guest reviews"), "rating": float(r["score"]), "scale": sc,
            "normalized100": int(round(float(r["score"]) / sc * 100)), "reviewCount": n,
            "checked": r.get("checked"), "url": r.get("url"),
        })
    return out


def _extra_critics(pid: str) -> list[dict[str, Any]]:
    """Critic reviews found in the browser: a published score (e.g. Telegraph 8/10) counts; others are listed only."""
    out = []
    for r in EXTRA_SOURCES.get(pid) or []:
        if r.get("type") != "critic" or not str(r.get("url") or "").startswith("http"):
            continue
        has = r.get("score") is not None and r.get("scale")
        by = f" by {r['byline']}" if r.get("byline") else ""
        out.append({
            "sourceName": str(r.get("source") or "Critic"),
            "sourceUrl": r["url"],
            "rawScore": f"{float(r['score']):g}/{float(r['scale']):g}" if has else "Editorial Review",
            "normalized100": int(round(float(r["score"]) / float(r["scale"]) * 100)) if has else None,
            "takeaway": f"{r.get('source')} review{by}.",
        })
    return out


def with_listed(vg: dict[str, Any] | None, pid: str) -> dict[str, Any] | None:
    """Add sources shown for information only (not counted) to a hotel's guest score."""
    t = TRIPADVISOR_FEW.get(pid)
    if not t or not vg or not vg.get("licensed"):
        return vg
    vg["licensed"]["listed"] = [{
        "name": "Tripadvisor", "rating": float(t["rating"]), "scale": 5.0, "reviewCount": int(t["reviewCount"]),
        "url": t.get("url"), "checked": t.get("fetched"), "counted": False, "why": "under 20 reviews",
    }]
    return vg  # one switch removes it all  # a guest score needs at least this many verified reviews to be shown

def load_env_local() -> None:
    env_path = ROOT / ".env.local"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def _sb_fingerprint(sb_url: str, key: str, table: str) -> str | None:
    """When the table last changed (public.table_versions, bumped by a trigger: migration 006). None = unknown,
    so the caller downloads the table as before."""
    hdr = {"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"}
    try:
        url = f"{sb_url}/rest/v1/table_versions?select=changed_at&table_name=eq.{urllib.parse.quote(table)}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=20) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        return rows[0]["changed_at"] if rows else None
    except Exception:
        return None


_APP_TABLES: dict[str, list[dict[str, Any]]] = {}  # whole tables read this run, published for the apps (data/app-tables.json)


def _unbacked_verdict(r: dict[str, Any]) -> bool:
    """Oliver 16 Dec 2026: Moxy Bangkok showed "Not recommended on The Flip-Flop Traveller's YouTube channel", but that
    came from a pin in a "Do Not Recommend" folder on the Google map he exported (6 Dec), with no video and no review
    behind it; he has stayed there 4 or 5 times and rates it. A verdict we can't point to never shows: the 21 unscored
    "Not recommended" Flip-Flop rows are left out of the website and the apps (the Supabase rows are untouched)."""
    # Oliver, same day: the 84 unscored "Recommended" ones go too; no video or page backs them either. His scored
    # hotels (x/100) stay, and any verdict that links one of his videos stays.
    return (r.get("source_name") == "The Flip-Flop Traveller" and r.get("normalized_100") is None
            and str(r.get("raw_score") or "").strip().lower() in ("not recommended", "recommended")
            and "youtube.com/watch" not in str(r.get("source_url") or "") and "youtu.be/" not in str(r.get("source_url") or ""))


def _with_editorial_overlay(table: str, rows: list[dict[str, Any]], select: str) -> list[dict[str, Any]]:
    """Checked additions and removals kept in the repo (data/editorial-overlay.json), so nothing has to be written to
    Supabase: "add" holds written reviews (editorial_ratings rows), "remove" holds wrong YouTube matches (property id ->
    video ids). A review without a printed score has normalized_100 null and never counts in a score. A publication
    already listed for a hotel is not added again."""
    overlay = _load_json("editorial-overlay.json")
    if table == "youtube_reviews":
        wrong = (overlay.get("remove") or {}).get(table) or {}
        verdict = overlay.get("verdict") or {}
        rows = [({**r, "sentiment": verdict[r["creator_name"]][r["property_id"]]}
                 if r.get("property_id") in (verdict.get(r.get("creator_name")) or {}) else r) for r in rows]
        return [r for r in rows if not any(v in str(r.get("source_url") or "") for v in wrong.get(r.get("property_id")) or [])]
    if table != "editorial_ratings" or select != "*":
        return rows

    def keys(r: dict[str, Any]) -> set[tuple[str, str]]:
        host = urlparse(str(r.get("source_url") or "")).netloc.lower().removeprefix("www.")
        return {(r["property_id"], host), (r["property_id"], str(r.get("source_name") or "").strip().lower())}

    # a creator's score opens their own film of that hotel, not just their channel (Oliver, 2 Jan 2027)
    films = overlay.get("films") or {}
    rows = [({**r, "source_url": f"https://www.youtube.com/watch?v={f['video']}", **{k: f[k] for k in ("takeaway", "published_at") if f.get(k)}}
             if (f := (films.get(r.get("source_name")) or {}).get(r.get("property_id"))) else r) for r in rows]
    have = {k for r in rows for k in keys(r)}
    out = list(rows)
    for r in (overlay.get("add") or {}).get(table) or []:
        if not keys(r) & have:
            have |= keys(r)
            out.append(r)
    return out


def awards_as_on_site(rows: list[dict[str, Any]], directory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The apps' award rows, with every award the website shows for a hotel. A duplicate's awards move to the hotel it was
    merged into on the site only, so 24 hotels (Le Royal Monceau, La Bastide de Gordes...) missed 28 awards in the apps."""
    have = {(r.get("property_id"), r.get("label")) for r in rows}
    extra = []
    for h in directory:
        for a in h.get("officialAwards") or []:
            key = (h.get("id"), a.get("label"))
            if not a.get("label") or key in have:
                continue
            have.add(key)
            extra.append({"id": f"site-{key[0]}-{len(extra)}", "property_id": key[0], "award_body": a.get("awardBody"), "label": a["label"],
                          "award_year": a.get("year"), "normalized_100": a.get("normalized100"), "source_url": a.get("sourceUrl")})
    return rows + extra


def press_as_on_site(rows: list[dict[str, Any]], directory: list[dict[str, Any]], table: str, kept: set[str]) -> list[dict[str, Any]]:
    """The same for critics and films (2 Jan 2027): the ones a merged duplicate brought were on the website and never in the apps,
    so those hotels had another score in the apps. Sites found in the browser are left out: the apps read those by themselves."""
    critics = table == "editorial_ratings"
    have = {(r.get("property_id"), r.get("source_url")) for r in rows}
    extra = []
    for h in directory:
        pid = h.get("id")
        if pid not in kept:
            continue
        own = {c["sourceUrl"] for c in _extra_critics(pid)} if critics else set()
        for a in h.get("editorialRatings" if critics else "youtubeReviews") or []:
            url = a.get("sourceUrl")
            if not url or url in own or (pid, url) in have:
                continue
            have.add((pid, url))
            row = {"id": f"site-{pid}-{len(extra)}", "property_id": pid, "source_url": url, "takeaway": a.get("takeaway"),
                   "published_at": a.get("publishedAt"), "verified_at": a.get("verifiedAt")}
            row.update({"source_name": a.get("sourceName"), "raw_score": a.get("rawScore"), "normalized_100": a.get("normalized100")} if critics
                       else {"creator_name": a.get("creatorName"), "sentiment": a.get("sentiment")})
            extra.append(row)
    return rows + extra


def sb_get_all(sb_url: str, key: str, table: str, select: str = "*") -> list[dict[str, Any]]:
    rows = _sb_get_all_cached(sb_url, key, table, select)
    if table == "editorial_ratings":
        rows = [r for r in rows if not _unbacked_verdict(r)]
    rows = _with_editorial_overlay(table, rows, select)
    if select == "*":  # hotels added in the repo (data/added-hotels.json), for the site and the apps, with no Supabase write
        _key = "id" if rows and "id" in rows[0] else "property_id"
        _have = {r.get(_key) for r in rows}
        rows = rows + [dict(r) for r in _load_json("added-hotels.json").get(table) or [] if r.get(_key) not in _have]
    if table == "properties":
        # Oliver 22 Dec 2026: Street View faced the back of the Four Seasons Bangkok because its pin was 200 m off.
        # Checked pin fixes live in data/pin-overrides.json (Supabase writes are on hold), for the site and the apps.
        _po = _load_json("pin-overrides.json").get("hotels") or {}
        if _po:
            rows = [({**r, "lat": _po[r["id"]]["lat"], "lng": _po[r["id"]]["lng"]} if r.get("id") in _po else r) for r in rows]
    if select == "*" and table in ("official_awards", "licensed_guest_scores", "editorial_ratings"):
        # rows that belong to another hotel, and Forbes pages that moved (data/property-corrections.json, 29 Dec 2026):
        # left out here, for the site and the apps; the database is not touched
        _pc = _load_json("property-corrections.json") or {}
        _hide = [{k: v for k, v in x.items() if k not in ("table", "why")} for x in _pc.get("hide") or [] if x["table"] == table]
        rows = [r for r in rows if not any(all(r.get(k) == v for k, v in x.items()) for x in _hide)]
        _fl = (_pc.get("award_links") or {}) if table == "official_awards" else {}
        rows = [({**r, "source_url": _fl[r["property_id"]]} if r["property_id"] in _fl and r.get("award_body") == "Forbes Travel Guide" else r) for r in rows]
    rows = third_person_rows(table, rows)  # reviewers' words never read as ours (Oliver 24 Dec 2026)
    if select == "*":
        for _r in rows:  # "Aman&#x27;s" reads "Aman's", for the website and the apps (Oliver, 28 Dec 2026, Amanpuri)
            for _k in ("takeaway", "liked", "disliked", "standout", "watch_out"):
                if isinstance(_r.get(_k), str) and "&" in _r[_k]:
                    _r[_k] = html.unescape(html.unescape(_r[_k]))
            for _k in ("standout", "watch_out"):  # nothing to say, or about the reviewer and not the hotel
                if _SAYS_NOTHING.match(str(_r.get(_k) or "").strip()):
                    _r[_k] = ""
        _APP_TABLES[table] = rows
    return rows


def _sb_get_all_cached(sb_url: str, key: str, table: str, select: str = "*") -> list[dict[str, Any]]:
    """Whole table. With SB_CACHE_DIR set (CI), a table is only downloaded again when it changed, so repeated
    site builds don't use Supabase's free 5 GB egress (Dec 2026: 34 builds a day pulled everything each time)."""
    cache_dir = os.environ.get("SB_CACHE_DIR") or (".sb-cache" if os.environ.get("GITHUB_ACTIONS") else None)
    if cache_dir:
        import hashlib
        cdir = Path(cache_dir)
        cdir.mkdir(parents=True, exist_ok=True)
        cfile = cdir / (hashlib.sha1(f"{table}|{select}".encode()).hexdigest() + ".json")
        fp = _sb_fingerprint(sb_url, key, table)
        if fp and cfile.exists():
            try:
                cached = json.loads(cfile.read_text(encoding="utf-8"))
                if cached.get("fp") == fp:
                    print(f"supabase cache: {table} unchanged, reused")
                    return cached["rows"]
            except Exception:
                pass
        rows = _sb_get_all_live(sb_url, key, table, select)
        if fp:
            cfile.write_text(json.dumps({"fp": fp, "rows": rows}), encoding="utf-8")
        return rows
    return _sb_get_all_live(sb_url, key, table, select)


def _sb_get_all_live(sb_url: str, key: str, table: str, select: str = "*") -> list[dict[str, Any]]:
    page_size = 1000
    all_rows: list[dict[str, Any]] = []
    for offset in range(0, 10000, page_size):
        url = f"{sb_url}/rest/v1/{table}?select={urllib.parse.quote(select)}&limit={page_size}&offset={offset}"
        req = urllib.request.Request(
            url,
            # gzip: the same rows in about a sixth of the bytes, which is what Supabase's 5 GB egress counts (15 Dec 2026)
            headers={"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json", "Accept-Encoding": "gzip"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                import gzip
                raw = gzip.decompress(raw)
            page = json.loads(raw.decode("utf-8"))
        all_rows.extend(page)
        if len(page) < page_size:
            break
    return all_rows


def _takeaway(v: Any) -> str:
    """A guest takeaway line, or "" for junk left by a bad write (Ritz-Carlton Fari had just "E" and "A")."""
    t = str(v or "").strip()
    return "" if len(t) < 4 or t.lower() in ("none", "n/a", "null", "all") else t


def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


_FALLBACK_HOTEL_PARTNERS = ("Trip.com", "Agoda", "Expedia", "Hotels.com")


def _hotel_partner_links() -> list[tuple[str, str]]:
    """(label, href) for the hotel booking partners already listed in DETAIL_OTA_STRIP (single source)."""
    found = {
        label.strip(): href
        for href, label in re.findall(r'href="([^"]+)"[^>]*>([^<]*?)\s*&nearr;', DETAIL_OTA_STRIP)
    }
    return [(name, found[name]) for name in _FALLBACK_HOTEL_PARTNERS if name in found]


def _photo_credit(src: Any, thumb: str) -> dict[str, str] | None:
    """Credit line for openly licensed (Wikimedia Commons) photos: 'wikimedia|<license>|<artist>|<file page url>'."""
    if not isinstance(src, str) or not src.startswith("wikimedia|"):
        return None
    parts = (src.split("|") + ["", "", ""])[:4]
    _, lic, artist, page = parts
    text = f"Photo: {artist.strip() or 'Wikimedia Commons'}" + (f", {lic.strip()}" if lic.strip() else "") + " via Wikimedia Commons"
    return {"text": text, "url": page.strip()}


def live_rate_unavailable_html(h: dict[str, Any]) -> str:
    """Message shown when someone asks for live pricing on a hotel we can't price reliably."""
    name = esc(h.get("name"))
    site = h.get("officialSite")
    if site:
        return (
            f'<span class="live-rate-note"><strong>Live pricing isn&rsquo;t available</strong> for {name}. '
            f"Check current rates and availability on the official site: "
            f'<a href="{esc(site["url"])}" target="_blank" rel="noopener noreferrer">{esc(site["partner"])} &nearr;</a></span>'
        )
    links: list[str] = []
    if h.get("bookingUrl"):
        links.append(
            f'<a href="{esc(h["bookingUrl"])}" target="_blank" rel="sponsored noopener noreferrer">Booking.com &nearr;</a>'
        )
    links += [
        f'<a href="{esc(href)}" target="_blank" rel="sponsored noopener noreferrer">{esc(label)} &nearr;</a>'
        for label, href in _hotel_partner_links()
    ]
    return (
        f'<span class="live-rate-note"><strong>Live pricing isn&rsquo;t available</strong> for {name} right now. '
        f"Compare current rates on: {' &bull; '.join(links)}</span>"
    )


def fmt_score_num(v: float | int | None) -> str:
    if v is None:
        return ""
    f = float(v)
    if f.is_integer():
        return str(int(f))
    return f"{f:.2f}".rstrip("0").rstrip(".")


def is_score_unverified(e: dict[str, Any]) -> bool:
    if not isinstance(e, dict):
        return False
    if e.get("scoreUnverified") is True:
        return True
    txt = f"{e.get('rawScore') or ''} {e.get('takeaway') or ''}".lower()
    return "unable to verify" in txt or "unverified" in txt


def evidence_label(review_count: Any, has_guest: bool, critics: int) -> str:
    """'4,438 reviews + 2 critics' - what a StayOdds score is based on."""
    parts = []
    if has_guest:
        try:
            rc = int(review_count or 0)
        except (TypeError, ValueError):
            rc = 0
        parts.append(f"{rc:,} review{'' if rc == 1 else 's'}" if rc > 0 else "guest reviews")
    if critics:
        parts.append(f"{critics} critic{'' if critics == 1 else 's'}")
    return " + ".join(parts) if parts else "no scores yet"


def _round_half_up(x: float) -> int:
    """Same rounding as the site's JavaScript (Math.round): 92.5 -> 93, so page and live scores always match."""
    import math
    return int(math.floor(float(x) + 0.5))


def compute_stayodds_py(h: dict[str, Any]) -> dict[str, Any]:
    first_hand = bool(h.get("visitedByUs") and h.get("overall") is not None and h.get("scores"))
    visited = bool(h.get("visitedByUs"))
    personal_score_25 = None
    personal_score_max = 25
    personal_score_label = None
    if first_hand and h.get("scores"):
        s = h["scores"]
        vals = [float(s[k]) for k in ("value", "rooms", "grounds", "food", "service") if s.get(k) is not None]
        if vals:
            personal_score_25 = round(sum(vals), 2)
            personal_score_max = len(vals) * 5
            personal_score_label = f"{fmt_score_num(personal_score_25)} / {personal_score_max}"
    ours100 = (
        _round_half_up(((personal_score_25 / personal_score_max) * 100))
        if personal_score_25 is not None
        else (_round_half_up((float(h["overall"]) * 20)) if first_hand else None)
    )

    editorial = [e for e in (h.get("editorialRatings") or []) if str(e.get("sourceUrl", "")).startswith("http")]
    # copies with the list-naming label and the /lists/ page (Oliver 21 Dec: every award says whose list and opens it)
    awards = [dict(a, shortLabel=award_short_label(a), listHref=award_list_href(a))
              for a in (h.get("officialAwards") or []) if str(a.get("sourceUrl", "")).startswith("http")]
    yt_reviews = [y for y in (h.get("youtubeReviews") or []) if str(y.get("sourceUrl", "")).startswith("http")]

    # STRICT RULE: Numeric critic score ONLY comes from published, verified numeric critic reviews (e.g. 9/10, 18/20, 88/100).
    # Any score_unverified entry ("Score/points awarded — unable to verify exact figure"), non-scored editorial article,
    # or official award is strictly excluded from numeric math and displayed transparently with its direct source link.
    scored_editorial = [
        e for e in editorial if e.get("normalized100") is not None and not is_score_unverified(e)
    ]
    unverified_editorial = [e for e in editorial if is_score_unverified(e)]
    critic_scores = [int(e["normalized100"]) for e in scored_editorial]
    critic100 = _round_half_up((sum(critic_scores) / len(critic_scores))) if critic_scores else None
    primary_critic = scored_editorial[0] if scored_editorial else None

    vg = (h.get("verifiedGuest") or {}).get("licensed")
    raw_guest100 = int(vg["normalized100"]) if vg and vg.get("normalized100") else None
    guest_rc = vg.get("reviewCount") if vg else None
    if raw_guest100 is not None and guest_rc is not None and 0 < int(guest_rc) < 40:
        guest100 = _round_half_up(((raw_guest100 * int(guest_rc) + 90 * 8) / (int(guest_rc) + 8)))
        guest_dampened = True
    else:
        guest100 = raw_guest100
        guest_dampened = False

    # LAYER 1: Universal External Consensus Baseline
    market_odds = None
    market_src_cnt = 0
    source_basis_short = "Live Google"
    if critic100 is not None and guest100 is not None:
        market_odds = _round_half_up((critic100 * 0.35 + guest100 * 0.65))
        market_src_cnt = 2
        source_basis_short = "2 sources • Critics + Guests"
    elif guest100 is not None:
        market_odds = guest100
        market_src_cnt = 1
        source_basis_short = "Guest scores combined"
    elif critic100 is not None:
        market_odds = critic100
        market_src_cnt = 1
        source_basis_short = "Critics & awards only"

    # LAYER 2: Two-Track Score ("Uncharted Verified" vs "StayOdds")
    score_track = "verified" if (first_hand and ours100 is not None) else "market"
    if score_track == "verified":
        score_track_label = "Uncharted Verified"
    elif market_src_cnt >= 1:
        # show what the score rests on: number of guest reviews and published critics
        score_track_label = "StayOdds • " + evidence_label(
            guest_rc if guest100 is not None else None, guest100 is not None, len(critic_scores) if critic100 is not None else 0
        )
    else:
        score_track_label = "StayOdds"
    founder_vs_market_delta = (ours100 - market_odds) if (first_hand and ours100 is not None and market_odds is not None) else None

    weights = {"firstHand": 0, "market": 0, "critics": 0, "guests": 0}
    overall_idx = None
    odds = None
    spread100 = None
    status_badge = "Award-Winning" if awards else "Global Directory"
    status_tone = "teal" if awards else "slate"
    is_consensus = False
    formula = (
        f"Awarded {' • '.join(a['label'] for a in awards)} — live Google reviews check on this page."
        if awards
        else "Live Google guest reviews check on this page."
    )

    active = [v for v in [ours100, critic100, guest100] if v is not None]
    src_cnt = len(active)

    if score_track == "verified" and ours100 is not None:
        if market_odds is not None:
            overall_idx = _round_half_up((ours100 * 0.70 + market_odds * 0.30))
            weights = {
                "firstHand": 70,
                "market": 30,
                "critics": 11 if (critic100 is not None and guest100 is not None) else (30 if critic100 is not None else 0),
                "guests": 19 if (critic100 is not None and guest100 is not None) else (30 if guest100 is not None else 0),
            }
            formula = f"70% Uncharted Stay ({personal_score_label or f'{ours100}%'}) • 30% Consensus ({market_odds}%)"
            source_basis_short = f"Uncharted Stay + {market_src_cnt} source{'s' if market_src_cnt != 1 else ''}"
        else:
            overall_idx = ours100
            weights = {"firstHand": 100, "market": 0, "critics": 0, "guests": 0}
            status_badge = "Uncharted Verified"
            status_tone = "accent"
            formula = f"100% Uncharted Video Stay ({personal_score_label or f'{ours100}%'})"
            source_basis_short = "Our own stay"
    else:
        overall_idx = market_odds
        if critic100 is not None and guest100 is not None:
            weights = {"firstHand": 0, "market": 100, "critics": 35, "guests": 65}
            formula = "Critics & awards (35%) + guest scores combined (65%)"
        elif guest100 is not None:
            weights = {"firstHand": 0, "market": 100, "critics": 0, "guests": 100}
            status_badge = "Guest scores combined"
            status_tone = "teal"
            formula = "Guest scores combined" + (" (small-sample adjusted)" if guest_dampened else "")
        elif critic100 is not None:
            weights = {"firstHand": 0, "market": 100, "critics": 100, "guests": 0}
            status_badge = "Critics & awards only"
            status_tone = "slate"
            formula = "Critics & awards only"

    odds = overall_idx
    if src_cnt >= 2 and overall_idx is not None:
        is_consensus = True
        spread100 = abs(founder_vs_market_delta) if (score_track == "verified" and founder_vs_market_delta is not None) else (max(active) - min(active))
        if spread100 <= 6:
            status_badge, status_tone = "Strong Agreement", "accent"
        elif spread100 <= 12:
            status_badge, status_tone = "Mostly Aligned", "teal"
        else:
            status_badge, status_tone = "Opinions Differ", "amber"

    left100 = ours100 if first_hand else critic100
    right100 = guest100  # guests alone: mixed with critics it said "Guests 90" when guests gave 96 (30 Dec 2026)
    delta100 = (left100 - right100) if (left100 is not None and right100 is not None) else None

    if delta100 is not None:
        critic_name = (
            primary_critic["sourceName"]
            if len(scored_editorial) == 1 and primary_critic
            else f"{len(scored_editorial)} published critics"
        )
        if abs(delta100) <= 5:
            gap_head = (
                f"Tight agreement ({'+' if delta100 >= 0 else ''}{delta100} pts) — The Uncharted Itinerary stay matched the wider consensus."
                if first_hand
                else f"Tight agreement ({'+' if delta100 >= 0 else ''}{delta100} pts) — {critic_name} and real guests agree."
            )
        elif delta100 > 5:
            gap_head = (
                f"The Uncharted Itinerary rated this +{delta100} pts higher than the wider consensus — see what stood out below."
                if first_hand
                else f"{critic_name} rated this +{delta100} pts higher than real guests."
            )
        else:
            gap_head = (
                f"The Uncharted Itinerary rated this {delta100} pts stricter than the wider consensus — see what held it back below."
                if first_hand
                else f"Real guests rated this +{abs(delta100)} pts higher than {critic_name}."
            )
    else:
        if first_hand:
            gap_head = "The Uncharted Itinerary's filmed stay leads here — live Google reviews check on this page."
        elif unverified_editorial and not scored_editorial:
            names = ", ".join(u["sourceName"] for u in unverified_editorial)
            gap_head = f"{names} awards a score (unverified figure — excluded from numeric math)."
        elif awards:
            gap_head = f"Recognised with {' • '.join(a['label'] for a in awards)} — compare with real guest reviews below."
        else:
            gap_head = f"{formula}."

    is_full_unscored = visited and not first_hand and h.get("coverageType") != "Short Tour"
    return {
        "firstHand": first_hand,
        "visited": visited,
        "scoreTrack": score_track,
        "scoreTrackLabel": score_track_label,
        "sourceBasisShort": source_basis_short,
        "tierLabel": (
            "Uncharted Verified"
            if first_hand
            else ("Uncharted Video" if is_full_unscored else ("Uncharted Short" if visited else "Global Directory"))
        ),
        "personalScore25": personal_score_25,
        "personalScoreMax": personal_score_max,
        "personalScoreLabel": personal_score_label,
        "ours100": ours100,
        "critic100": critic100,
        "primaryCritic": primary_critic,
        "scoredEditorial": scored_editorial,
        "unverifiedEditorial": unverified_editorial,
        "guest100": guest100,
        "marketOdds": market_odds,
        "marketSourceCount": market_src_cnt,
        "founderVsMarketDelta": founder_vs_market_delta,
        "overallIndex": overall_idx,
        "greatStayOdds": odds,
        "spread100": spread100,
        "sourceCount": src_cnt,
        "isConsensus": is_consensus,
        "statusBadge": status_badge,
        "statusTone": status_tone,
        "weights": weights,
        "formula": formula,
        "left100": left100,
        "right100": right100,
        "delta100": delta100,
        "gapHeadline": gap_head,
        "editorial": editorial,
        "awards": awards,
        "ytReviews": yt_reviews,
        "vg": vg,
    }


CLIMATE_RULES_PY: list[tuple[re.Pattern[str], str, str]] = [
    # specific Indian Ocean islands first: the Maldives rule would otherwise match their region name
    (re.compile(r"seychelles|mah[eé]|praslin|f[eé]licit[eé]|platte|desroches|north island", re.I), "Apr–May & Oct–Nov", "Calmest seas & best diving in Apr–May and Oct–Nov transition windows"),
    (re.compile(r"mauritius", re.I), "May–Nov", "Cool, dry winter & spring avoiding Jan–Mar cyclone season"),
    (re.compile(r"sri lanka|yala|galle|tangalle|weligama|colombo", re.I), "Dec–Apr", "Dry south & west coast season with calm seas"),
    (re.compile(r"maldives|baa atoll|noonu|raa atoll|ari atoll|mal[eé]|lhaviyani|gaafu|laamu|dhaalu", re.I), "Nov–Apr", "Dry NE monsoon, calmest lagoons & clearest house-reef visibility"),
    (re.compile(r"ubud|payangan|tegallalang|sidemen|munduk|bedugul", re.I), "May–Oct", "Dry season with sunny skies & lower humidity, cooler nights in the hills"),
    (re.compile(r"bali|lombok|gili|labuan bajo|flores|sumba|ubud|seminyak|canggu|nusa dua|uluwatu|jimbaran|indonesia|penida|bintan|jakarta", re.I), "May–Oct", "Dry season with sunny skies, lower humidity & calm seas"),
    (re.compile(r"koh samui|samui|koh phangan", re.I), "Jan–Aug", "Gulf of Thailand dry window (avoids Oct–Dec NE monsoon)"),
    (re.compile(r"krabi|phuket|yao noi|khao lak|koh lanta|phi phi", re.I), "Nov–Apr", "Cool dry season & calm Andaman Sea conditions"),
    (re.compile(r"koh kood|koh chang|koh mak|hua hin|pattaya", re.I), "Nov–Apr", "Cool dry season & calm Gulf of Thailand seas"),
    (re.compile(r"bangkok|chiang mai|chiang rai|thailand", re.I), "Nov–Apr", "Cool dry season, the least humid months"),
    (re.compile(r"bora bora|tahiti|tetiaroa|moorea|french polynesia", re.I), "May–Oct", "Dry winter season with lower humidity and clear turquoise lagoons"),
    (re.compile(r"fiji|laucala|vomo|kokomo|malolo", re.I), "May–Oct", "Dry trade-wind season outside Nov–Apr cyclone window"),
    (re.compile(r"riviera maya|cancun|canc[uú]n|costa mujeres|playa mujeres|tulum|mayakoba|caribbean|st\.?\s*barts|st\.?\s*lucia|anguilla|turks|caicos|antigua|barbados|jamaica|bahamas|grenada|aruba|cura[cç]ao|st\.?\s*kitts|dominican|punta cana|cap cana|la romana|puerto rico|bermuda|cayman|st\.?\s*vincent|canouan|nevis|british virgin|virgin gorda", re.I), "Dec–Apr", "Dry season with lower hurricane & summer sargassum seaweed risk"),
    (re.compile(r"cabo|punta mita|punta de mita|nayarit|riviera nayarit|zihuatanejo|careyes|mexico city|san miguel|oaxaca|mexico", re.I), "Nov–May", "Dry Pacific season with sunny skies and whale-watching in winter"),
    (re.compile(r"costa rica|papagayo|belize|panama|nicaragua", re.I), "Dec–Apr", "Dry season with clearest coastal water & trail access"),
    (re.compile(r"st\.?\s*moritz|gstaad|courchevel|meg[eè]ve|andermatt|zermatt|verbier|bürgenstock|burgenstock|alps|dolomites|aspen|vail|jackson hole|deer valley|park city|whistler|niseko|estes park|banff|chamonix|lech|kitzb", re.I), "Dec–Mar (Ski) & Jun–Sep", "Prime snowpack in winter; crisp alpine hiking & lakes in summer"),
    (re.compile(r"dubai|abu dhabi|oman|muscat|zighy|doha|qatar|red sea|alula|saudi|jordan|marrakech|morocco|egypt", re.I), "Nov–Apr", "Pleasant 22–30°C sunshine avoiding extreme summer heat"),
    (re.compile(r"udaipur|jaipur|jodhpur|mumbai|new delhi|delhi|hyderabad|bengaluru|chennai|rajasthan|ranthambore|jawai|india", re.I), "Oct–Mar", "Cool dry season outside summer heat and Jun–Sep monsoon"),
    (re.compile(r"tokyo|kyoto|osaka|hakone|amanemu|naoshima|okinawa|japan", re.I), "Mar–May & Oct–Nov", "Cherry blossom spring & crisp autumn foliage seasons"),
    # mainland China's big cities and Korea have hard winters, so they come before the tropical rule (Sanya stays there)
    (re.compile(r"seoul|korea|shanghai|beijing|hangzhou|suzhou|nanjing", re.I), "Apr–May & Sep–Nov", "Mild, clear spring & autumn between humid summers and freezing winters"),
    (re.compile(r"singapore|langkawi|kuala lumpur|malaysia|hong kong|seoul|korea|vietnam|hanoi|ph[uú] qu[oố]c|ninh van|bai san ho|cambodia|song saa|phnom penh|siem reap|shanghai|beijing|china|taipei", re.I), "Nov–Apr", "Drier, less humid months across East & Southeast Asia"),
    (re.compile(r"serengeti|masai mara|kenya|tanzania|botswana|okavango|kruger|sabi|singita|rwanda|zambia|zimbabwe|namibia|safari", re.I), "Jun–Oct & Jan–Feb", "Dry safari game-viewing season with sparse bush & wildlife concentrations"),
    (re.compile(r"cape town|winelands|franschhoek|hermanus|south africa", re.I), "Nov–Apr", "Warm, dry austral summer ideal for beaches & wine country"),
    (re.compile(r"sydney|melbourne|brisbane|kangaroo island|southern ocean|qualia|hayman|australia|queenstown|auckland|new zealand", re.I), "Nov–Apr", "Warm Southern Hemisphere spring, summer & early autumn"),
    (re.compile(r"tenerife|lanzarote|gran canaria|fuerteventura|la gomera|la palma|costa adeje|maspalomas|meloneras|playa blanca|corralejo|canary", re.I), "Year-Round (Oct–May Winter Sun)", "Europe's warm year-round subtropical islands — sunny 21–27°C beaches even in winter"),
    (re.compile(r"amalfi|positano|capri|como|portofino|tuscany|florence|rome|milan|venice|sardinia|sicily|taormina|puglia|italy|greece|santorini|mykonos|athens|paros|crete|mallorca|ibiza|marbella|barcelona|madrid|spain|algarve|lisbon|douro|comporta|portugal|bodrum|istanbul|turkey|antibes|cannes|st\.?\s*tropez|riviera|provence|monaco|croatia|dubrovnik|montenegro", re.I), "May–Oct", "Warm Mediterranean sunshine & full seasonal beach-club openings"),
    (re.compile(r"london|cotswolds|castle combe|wiltshire|somerset|scotland|uk|united kingdom|ireland|paris|france|zurich|geneva|switzerland|vienna|austria|amsterdam|netherlands|germany|munich|berlin|stockholm|copenhagen|norway|iceland|blue lagoon", re.I), "May–Sep", "Long daylight hours, mild temperatures & peak garden/terrace season"),
    (re.compile(r"hawaii|maui|lanai|lānaʻi|kauai|oahu|big island|kona", re.I), "Year-Round (Apr–Oct driest)", "Warm year-round; Apr–Oct driest, Dec–Mar peak whale-watching"),
    (re.compile(r"mendoza|buenos aires|patagonia|argentina|rio|s[aã]o paulo|brazil|peru|cusco|chile|atacama|colombia|cartagena", re.I), "Oct–Apr", "Warm spring/summer weather & wine harvest months in South America"),
    (re.compile(r"florida|miami|palm beach|keys|scottsdale|arizona|sedona|amangiri|utah|desert", re.I), "Nov–Apr", "Comfortable sunny winter/spring escaping summer heat & humidity"),
    (re.compile(r"california|napa|big sur|santa monica|beverly hills|los angeles|malibu|montecito|new york|manhattan|vermont|new england|georgia|sea island|charleston|washington|chicago|boston|usa|united states|canada|toronto|vancouver", re.I), "Apr–Oct", "Pleasant spring, summer & crisp autumn travel seasons"),
]

ROOM_TIP_KEYWORDS_PY = re.compile(
    r"\b(villa|suite|main\s+building|overwater|beach\s+villa|pool\s+villa|pavilion|cottage|room|book\s+direct|upgrade|lagoon|sunset|sunrise|cliff|2-bedroom|bunk|pod|bungalow|ground[- ]floor)\b",
    re.I,
)


def get_best_months_py(h: dict[str, Any]) -> tuple[str, str]:
    hay = f"{h.get('name', '')} {h.get('location', '')} {h.get('country', '')} {h.get('region', '')}"
    for pat, label, reason in CLIMATE_RULES_PY:
        if pat.search(hay):
            return label, reason
    return "Spring & Autumn", "Mild shoulder-season conditions"


VERIFIED_FIRST_HAND_ROOM_TIPS_PY: dict[str, str] = {
    "st-regis-bali": "Skip the older 2008 main-building suites — book a private villa instead for fresher finishes and more space.",
    "ritz-carlton-bali": "Book a Pavilion Pool Villa for newer interiors, direct lagoon-style privacy, and strong value vs. nearby Nusa Dua rivals.",
    "the-sira-lombok": "Book a Beachfront Pool Villa for a brand-new layout, private pool, butler care, and direct sand access.",
    "w-bali-seminyak": "Book a One-Bedroom Oasis Pool Villa (~£400/night) — one of the best-value private-pool villa categories in Seminyak.",
    "radisson-blu-maldives": "Every villa category includes a private infinity pool and overwater hammock — even entry villas deliver the full Maldives setup.",
    "four-seasons-jimbaran": "Ask for a renovated villa — older 30-year-old villa interiors felt noticeably bare on our stay (3/5 Rooms score).",
    "w-maldives": "Book a refurbished overwater villa with direct reef access so you can snorkel straight off your deck.",
    "bask-gili-meno": "Book a Beachfront Pool Villa for large private pools with turtle snorkeling steps from your sun lounger.",
    "phulay-bay-krabi": "Book a Pool Villa — the cavernous 20ft-ceiling layouts are the centerpiece (and a standout 80k Bonvoy points sweet spot).",
    "w-koh-samui": "All 75 villas come with a private pool — just note 2010 villa finishes feel slightly older than newer Samui rivals.",
    "como-uma-canggu": "Modern rooms feature outdoor showers and real soundproofing from busy Canggu — a sharp ~£200/night luxury base.",
    "regent-bali-canggu": "Book a 1-Bedroom Suite — flawlessly designed, spacious room hardware is a standout highlight right on Canggu beach.",
    "taaktana-labuan-bajo": "Pick between the brand-new Private Pool Villas or Overwater Villas — both include dedicated 24/7 butler service.",
    "finolhu-baa-atoll": "Book an Ocean Water Villa for spacious overwater living with easy access to the 1.8km sandbank.",
    "st-regis-bora-bora": "Overwater Villas start at a massive 1,550+ sq ft — classic styling with one of Bora Bora's largest room footprints.",
    "westin-bora-bora": "Fresh modern Polynesian bungalows & villas — newer and more comfortable inside than St. Regis next door.",
    "four-seasons-koh-samui": "Hillside Pool Villas deliver iconic palm-framed ocean views, though classic interiors feel slightly dated for the price.",
    "le-meridien-maldives": "Stylish modern beach and overwater villas — one of the smartest Marriott Bonvoy points redemptions in the Maldives.",
    "w-algarve": "Watch for elite suite upgrades (the Supreme Two-Bedroom Suite is standout) — note a few suite layouts have quirky details.",
    "rayavadee-krabi": "Two-story jungle Pavilions tucked beneath limestone cliffs offer real privacy across the boat-only peninsula.",
    "cocana-gili-t": "Book a Private Pool Villa for true modern 5-star resort comfort on Gili Trawangan.",
    "manor-house-castle-combe": "Choose between historic 14th-century manor rooms or picturesque garden cottages beside Castle Combe village.",
    "heights-melasti-bali": "The modern 2-Bedroom Private Pool Villa is strong Uluwatu value (pack mosquito repellent for open-air bathrooms).",
    "the-pod-singapore": "Book a single 'bookshelf' capsule with privacy blind for 1–2 night solo stopovers (expect shared-room noise).",
    "the-edge-bali": "Book an ultra-private Cliffside Villa — includes privileged quiet access outside busy dayclub hours.",
    "sebali-nusa-penida": "Book a Pool-Access Room to step straight into the water from your room.",
    "hiliwatu-ubud": "Modern rainforest-valley balcony suites deliver dramatic jungle views at a fraction of Mandapa's nightly rate.",
    "four-seasons-bangkok": "Standard riverside rooms already outclass many resort suites — spacious Jean-Michel Gathy design throughout.",
    "the-ungasan-bali": "Private multi-bedroom clifftop villas are grouped into intimate neighborhoods sharing huge infinity pools.",
    "kin-house-wiltshire": "Primarily booked as an exclusive-use Georgian house for private groups and weddings rather than individual rooms.",
}

SPECIFIC_ROOM_CATEGORY_PY = re.compile(
    r"\b(\d+[- ]?(?:bedroom|room|suite|villa|casita|bungalow|pavilion|tented\s+(?:suite|villa))s?|"
    r"all[- ](?:suite|villa|casita|pool[- ]villa)|"
    r"overwater\s+(?:pool\s+)?villas?|beachfront\s+(?:pool\s+)?villas?|beach\s+(?:pool\s+)?villas?|"
    r"private[- ]pool\s+(?:villas?|suites?)|swim[- ]up\s+(?:rooms?|suites?)|"
    r"ocean[- ]view\s+(?:rooms?|suites?|villas?)|cliffside\s+(?:pool\s+)?villas?|"
    r"hillside\s+(?:pool\s+)?(?:villas?|casitas?)|lagoon\s+(?:pool\s+)?villas?|"
    r"tented\s+(?:suites?|villas?|camps?)|treehouses?|penthouse\s+suites?|"
    r"junior\s+suites?|garden\s+(?:pool\s+)?villas?|bungalows?|casitas?)\b",
    re.I,
)


def _extract_strict_room_clause_py(raw_text: str | None) -> str | None:
    txt = str(raw_text or "").strip()
    if not txt:
        return None
    parts = [s.strip() for s in re.split(r"(?:(?<=[.!?])\s+|\s+[—–]\s+|;\s+)", txt) if s.strip()]
    for part in parts:
        if not SPECIFIC_ROOM_CATEGORY_PY.search(part):
            continue
        sub_parts = re.split(r",\s+", part)
        room_segs = [seg for seg in sub_parts if SPECIFIC_ROOM_CATEGORY_PY.search(seg)]
        if room_segs:
            clean = ", ".join(room_segs[:2])
            clean = re.sub(r"^(?:featuring|with|and|plus)\s+", "", clean, flags=re.I).strip().rstrip(".;, ")
            if 16 <= len(clean) <= 180:
                return clean[0].upper() + clean[1:] + "."
    return None


def get_verified_room_tip_py(h: dict[str, Any]) -> dict[str, Any] | None:
    hid = str(h.get("id") or "").strip()
    if hid in VERIFIED_FIRST_HAND_ROOM_TIPS_PY:
        return {
            "text": VERIFIED_FIRST_HAND_ROOM_TIPS_PY[hid],
            "is_uncharted": True,
            "label": "Rooms to Book (Uncharted Note)",
        }
    for cand in (h.get("standout"), h.get("verdict")):
        clause = _extract_strict_room_clause_py(cand)
        if clause:
            return {
                "text": clause,
                "is_uncharted": False,
                "label": "Room & Villa Setup",
            }
    return None


def compute_price_medians(directory: list[dict[str, Any]]) -> dict[str, dict[str, tuple[int, int]]]:
    """Compute real GBP nightly medians per country and region (only when >=3 priced properties exist)."""
    import statistics

    by_country: dict[str, list[float]] = {}
    by_region: dict[str, list[float]] = {}
    for h in directory:
        snap = h.get("priceSnapshot") or {}
        gbp = snap.get("nightlyGbp")
        if isinstance(gbp, (int, float)) and gbp > 0:
            if h.get("country"):
                by_country.setdefault(h["country"], []).append(float(gbp))
            if h.get("region"):
                by_region.setdefault(h["region"], []).append(float(gbp))
    return {
        "country": {k: (int(round(statistics.median(v))), len(v)) for k, v in by_country.items() if len(v) >= 3},
        "region": {k: (int(round(statistics.median(v))), len(v)) for k, v in by_region.items() if len(v) >= 3},
    }


_CITY_TOKENS_RE = re.compile(
    r"\b(tokyo|kyoto|osaka|london|paris|rome|milan|venice|florence|new york|manhattan|miami|beverly hills|los angeles|san francisco|chicago|boston|bangkok|singapore|hong kong|seoul|sydney|melbourne|dubai|abu dhabi|doha|cairo|istanbul|barcelona|madrid|lisbon|zurich|geneva|vienna|amsterdam|munich|berlin|stockholm|copenhagen|mumbai|new delhi|delhi|kuala lumpur|taipei|shanghai|beijing|mexico city|buenos aires|s[aã]o paulo|rio de janeiro|cape town|auckland)\b",
    re.I,
)
_SAFARI_LODGE_RE = re.compile(
    r"\b(safari|serengeti|masai mara|okavango|kruger|sabi|singita|tented camp|game reserve|bush|wilderness|gorilla|nyungwe|jawai|ranthambore|uluru|outback|kangaroo island|fiordland)\b",
    re.I,
)
_SKI_ALPINE_RE = re.compile(
    r"\b(ski|courchevel|st\.?\s*moritz|gstaad|zermatt|verbier|meg[eè]ve|andermatt|alps|dolomites|aspen|vail|jackson hole|deer valley|park city|whistler|niseko|chamonix|lech|kitzb|mountain lodge)\b",
    re.I,
)
_BEACH_ISLAND_RE = re.compile(
    r"\b(maldives|atoll|island|beach|overwater|lagoon|reef|bali|lombok|gili|samui|phuket|krabi|bora bora|tahiti|fiji|seychelles|mauritius|santorini|mykonos|paros|crete|amalfi|capri|sardinia|mallorca|ibiza|bodrum|riviera maya|canc[uú]n|tulum|cabo|punta mita|anguilla|st\.?\s*barth|turks|caicos|antigua|barbados|jamaica|bahamas|st\.?\s*lucia|hawaii|maui|lanai|kauai|okinawa|zanzibar|red sea|alula)\b",
    re.I,
)
_COUNTRYSIDE_RE = re.compile(
    r"\b(cotswolds|somerset|wiltshire|countryside|estate|manor|ch[aâ]teau|tuscany|umbria|provence|winelands|franschhoek|napa|sonoma|hudson valley|vermont|farm|ryokan|hakone|karuizawa|yakushima|naoshima|kyushu|highlands|scotland|ireland)\b",
    re.I,
)
_ALL_INCLUSIVE_RE = re.compile(r"\ball[- ]inclusive\b", re.I)


def _extract_nightly_gbp(h: dict[str, Any]) -> float | None:
    snap = h.get("priceSnapshot") or {}
    gbp = snap.get("nightlyGbp")
    if isinstance(gbp, (int, float)) and gbp > 0:
        return float(gbp)
    pr = str(h.get("priceRange") or "")
    m = re.search(r"([\d,]{3,6})", pr)
    if m:
        try:
            v = float(m.group(1).replace(",", ""))
            if v > 0:
                return v
        except ValueError:
            pass
    return None


def _classify_setting(h: dict[str, Any]) -> str:
    hay = f"{h.get('name', '')} {h.get('location', '')} {h.get('standout', '')} {(h.get('keyFacts') or {}).get('beachOrReef', '')}"
    if _SAFARI_LODGE_RE.search(hay):
        return "safari"
    if _SKI_ALPINE_RE.search(hay):
        return "alpine"
    # Urban city check before beach so "Four Seasons Bangkok" or "Claridge's Mayfair, London" stays city
    loc_name = f"{h.get('name', '')} {h.get('location', '')}"
    if _CITY_TOKENS_RE.search(loc_name) and not re.search(r"\b(beach resort|overwater|island resort|atoll)\b", loc_name, re.I):
        return "city"
    if _BEACH_ISLAND_RE.search(hay):
        return "beach"
    if _COUNTRYSIDE_RE.search(hay):
        return "countryside"
    return "resort"


def _locality_tokens(h: dict[str, Any]) -> set[str]:
    raw = f"{h.get('location', '')}"
    stop = {"the", "of", "and", "at", "in", "by", "bay", "beach", "island", "resort", "city", "north", "south", "east", "west", "new"}
    parts = [p.strip().lower() for p in re.split(r"[,/&–—\-]+", raw) if p.strip()]
    tokens: set[str] = set()
    for p in parts:
        if len(p) >= 3 and p not in stop:
            tokens.add(p)
        for w in p.split():
            if len(w) >= 4 and w not in stop:
                tokens.add(w)
    return tokens


def _rival_similarity_score(
    base: dict[str, Any],
    cand: dict[str, Any],
    odds_map: dict[str, dict[str, Any]],
) -> float:
    score = 0.0
    base_loc = _locality_tokens(base)
    cand_loc = _locality_tokens(cand)
    same_country = base.get("country") == cand.get("country")
    same_region = base.get("region") == cand.get("region")

    if same_country and base_loc and cand_loc and (base_loc & cand_loc):
        score += 48.0
    elif same_country:
        score += 18.0
    elif same_region:
        score += 5.0
    else:
        return -999.0

    set_a = _classify_setting(base)
    set_b = _classify_setting(cand)
    if set_a == set_b:
        score += 24.0
    elif (set_a == "city" and set_b in ("beach", "safari", "countryside", "alpine")) or (
        set_b == "city" and set_a in ("beach", "safari", "countryside", "alpine")
    ):
        score -= 22.0
    elif (set_a == "safari" and set_b == "beach") or (set_b == "safari" and set_a == "beach"):
        score -= 16.0

    ai_a = bool(_ALL_INCLUSIVE_RE.search(f"{base.get('priceRange', '')} {base.get('name', '')}"))
    ai_b = bool(_ALL_INCLUSIVE_RE.search(f"{cand.get('priceRange', '')} {cand.get('name', '')}"))
    if ai_a != ai_b:
        score -= 12.0

    p_a = _extract_nightly_gbp(base)
    p_b = _extract_nightly_gbp(cand)
    if p_a and p_b:
        ratio = max(p_a, p_b) / min(p_a, p_b)
        if ratio <= 1.45:
            score += 22.0
        elif ratio <= 1.95:
            score += 12.0
        elif ratio <= 2.6:
            score += 2.0
        else:
            score -= 20.0

    oa = odds_map[base["id"]]
    ob = odds_map[cand["id"]]
    sa, sb = oa.get("greatStayOdds"), ob.get("greatStayOdds")
    if sa is not None and sb is not None:
        diff = abs(sa - sb)
        if diff <= 6:
            score += 8.0
        elif diff <= 12:
            score += 4.0
        score += 4.0
    elif sb is not None or ob.get("awards"):
        score += 3.0

    # Gentle preference for first-hand verified stays ONLY as a relevance boost, never overriding locality/price fit
    if ob.get("firstHand"):
        score += 7.0
    elif ob.get("visited"):
        score += 3.0

    # Tie-breaker toward stronger peer StayOdds %
    score += ((sb or 80) / 1000.0)
    return score


def pick_comparable_rivals(
    hotel: dict[str, Any],
    directory: list[dict[str, Any]],
    odds_map: dict[str, dict[str, Any]],
    limit: int = 3,
) -> list[dict[str, Any]]:
    pool = [r for r in directory if r["id"] != hotel["id"] and r["country"] == hotel["country"]]
    if len(pool) < limit:
        seen = {r["id"] for r in pool}
        pool += [r for r in directory if r["id"] != hotel["id"] and r["id"] not in seen and r["region"] == hotel["region"]]
    if len(pool) < limit:
        seen = {r["id"] for r in pool}
        pool += [r for r in directory if r["id"] != hotel["id"] and r["id"] not in seen]

    scored = sorted(
        pool,
        key=lambda r: (-_rival_similarity_score(hotel, r, odds_map), r["name"]),
    )
    return scored[:limit]


def pick_destination_matchups(
    dest_hotels: list[dict[str, Any]],
    odds_map: dict[str, dict[str, Any]],
    limit: int = 3,
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]]]:
    """Pick up to 3 diverse, genuinely comparable local matchups + a cohesive 3-hotel trio for a destination guide."""
    if len(dest_hotels) < 2:
        return [], dest_hotels[:3]

    # Rank anchor candidates: iconic / first-hand / high-StayOdds + priced/awarded stays first
    def anchor_rank(h: dict[str, Any]) -> tuple[int, int, int, str]:
        o = odds_map[h["id"]]
        fh = 1 if o.get("firstHand") else 0
        has_awards = 1 if o.get("awards") else 0
        sc = o.get("greatStayOdds") or 0
        return (-fh, -has_awards, -sc, h["name"])

    anchors = sorted(dest_hotels, key=anchor_rank)
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    seen_pairs: set[tuple[str, str]] = set()
    used_anchors: set[str] = set()

    for a in anchors:
        if len(pairs) >= limit:
            break
        if a["id"] in used_anchors and len(anchors) >= 6:
            continue
        best_b = None
        best_sim = -999.0
        for b in dest_hotels:
            if b["id"] == a["id"]:
                continue
            key = tuple(sorted((a["id"], b["id"])))
            if key in seen_pairs:
                continue
            sim = _rival_similarity_score(a, b, odds_map)
            # Small bonus for unused B so the 3 matchups showcase varied local rivalries
            if b["id"] not in used_anchors:
                sim += 4.0
            if sim > best_sim:
                best_sim = sim
                best_b = b
        if best_b is not None:
            pairs.append((a, best_b))
            seen_pairs.add(tuple(sorted((a["id"], best_b["id"]))))
            used_anchors.add(a["id"])
            used_anchors.add(best_b["id"])

    # Cohesive 3-hotel trio anchored on the top matchup's hotel A + its top 2 comparable rivals in dest_hotels
    trio: list[dict[str, Any]] = []
    if len(dest_hotels) >= 3 and pairs:
        lead = pairs[0][0]
        rivals = sorted(
            [h for h in dest_hotels if h["id"] != lead["id"]],
            key=lambda r: (-_rival_similarity_score(lead, r, odds_map), r["name"]),
        )
        trio = [lead, rivals[0], rivals[1]]
    else:
        trio = dest_hotels[:3]
    return pairs, trio


LANG_NAMES = {"fr": "French", "de": "German", "es": "Spanish", "it": "Italian", "nl": "Dutch", "pt": "Portuguese", "ja": "Japanese",
              "zh": "Chinese", "ko": "Korean", "ru": "Russian", "ar": "Arabic", "he": "Hebrew", "pl": "Polish", "sv": "Swedish",
              "da": "Danish", "no": "Norwegian", "fi": "Finnish", "tr": "Turkish", "th": "Thai", "id": "Indonesian", "cs": "Czech",
              "el": "Greek", "hu": "Hungarian", "ro": "Romanian", "uk": "Ukrainian", "vi": "Vietnamese"}


def combined_guest_score(gs: dict[str, Any] | None, ta: dict[str, Any] | None,
                         gg: dict[str, Any] | None = None, extra: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """One guest score from every real guest rating we hold, weighted by how many reviews each is based on.

    Booking-platform guest ratings are out of 10, Tripadvisor and Google ratings out of 5; both become a % of the maximum
    (9.2/10 -> 92, 4.5/5 -> 90) and are averaged by review count, so 4,000 Tripadvisor reviews count for more than
    40 booking reviews. Each part keeps its own source, rating and review count for display.
    """
    parts = []
    if gs and gs.get("normalized_100") is not None:
        parts.append({
            "name": "Verified booking guests", "rating": float(gs["rating"]), "scale": float(gs.get("scale") or 10.0),
            "normalized100": int(gs["normalized_100"]), "reviewCount": gs.get("review_count"),
            "checked": gs.get("verified_at"),
        })
    if ta and ta.get("rating") is not None and (ta.get("reviewCount") or 0) >= MIN_GUEST_REVIEWS:
        parts.append({
            "name": "Tripadvisor", "rating": float(ta["rating"]), "scale": 5.0,
            "normalized100": int(round(float(ta["rating"]) * 20)), "reviewCount": int(ta["reviewCount"]),
            "checked": ta.get("fetched"), "url": ta.get("url"),
        })
    if gg and gg.get("rating") is not None and (gg.get("reviewCount") or 0) >= MIN_GUEST_REVIEWS:
        parts.append({
            "name": "Google", "rating": float(gg["rating"]), "scale": 5.0,
            "normalized100": int(round(float(gg["rating"]) * 20)), "reviewCount": int(gg["reviewCount"]),
            "checked": gg.get("fetched"),
        })
    for x in extra or []:
        if not any(p["name"].lower() == x["name"].lower() for p in parts):
            parts.append(x)
    if not parts:
        return None
    counts = [int(p["reviewCount"] or 0) for p in parts]
    if sum(counts) > 0:
        from site_weights import _capped  # no one site over 40% of the score (Oliver 11 Dec)

        w = _capped(counts)
        n100 = int(round(sum(p["normalized100"] * c for p, c in zip(parts, w)) / sum(w)))
    else:
        n100 = int(round(sum(p["normalized100"] for p in parts) / len(parts)))
    total = sum(counts) or None
    return {
        "licensed": {
            "sourceName": "Guest Reviews" if len(parts) > 1 else parts[0]["name"],
            "rating": round(n100 / 10, 1),
            "scale": 10.0,
            "normalized100": n100,
            "reviewCount": total,
            "attribution": " + ".join(p["name"] for p in parts),
            "verifiedAt": max((str(p.get("checked") or "") for p in parts), default=None),
            "sources": parts,
        }
    }


def nice_date(iso: str) -> str:
    """2026-11-25 -> 25 November 2026 (anything else is returned unchanged)."""
    try:
        d = datetime.strptime(str(iso)[:10], "%Y-%m-%d")
        return f"{d.day} {d.strftime('%B %Y')}"
    except Exception:
        return str(iso or "")


def voices_section_html(h: dict[str, Any]) -> str:
    """Real guest comments (dated, sourced, unedited) and links to traveller discussions and reviews. No scores made up."""
    # read the data files directly too, so a publish-only run picks up newly added links and ratings
    quotes = h.get("guestQuotes") or GUEST_QUOTES.get(h.get("id", "")) or {}
    qs = quotes.get("quotes") or []
    mentions = COMMUNITY.get(h.get("id", "")) or h.get("communityMentions") or []
    ta = h.get("tripadvisor") or TRIPADVISOR.get(h.get("id", "")) or {}
    if not qs and not mentions and not ta.get("rating"):
        return ""
    ta_html = ""
    if ta.get("rating") is not None:
        bits = [f'<strong>Tripadvisor: {float(ta["rating"]):.1f} / 5</strong>'
                + (f' from {int(ta["reviewCount"]):,} reviews' if ta.get("reviewCount") else "")]
        if ta.get("ranking"):
            bits.append(esc(ta["ranking"]))
        for a in ta.get("awards") or []:
            bits.append(esc(f'{a.get("name")} {a.get("year") or ""}'.strip()))
        link = f' <a href="{esc(ta["url"])}" target="_blank" rel="noopener noreferrer">Read the reviews on Tripadvisor &#8599;</a>' if ta.get("url") else ""
        ta_html = (f'<div class="channel-row" style="display:block;">{"<br>".join(bits)}{link}'
                   f'<small class="detail-panel-sub" style="display:block;margin-top:6px;">Source: Tripadvisor</small></div>')
    q_html = ""
    for q in qs:
        parts = []
        if q.get("headline"):
            parts.append(f'<strong>{esc(q["headline"])}</strong>')
        if q.get("liked"):
            parts.append(f'<span><b>Liked:</b> {esc(q["liked"])}</span>')
        if q.get("disliked"):
            parts.append(f'<span><b>Disliked:</b> {esc(q["disliked"])}</span>')
        meta = " · ".join(x for x in (
            f"{q['score']:g}/10" if isinstance(q.get("score"), (int, float)) else "",
            q.get("travellerType", "").title(),
            nice_date(q.get("date", "")),
            f"{'Verified booking guest' if q.get('source') in ('LiteAPI guest', 'Verified guest') else q.get('source', '')} review",
            f"written in {LANG_NAMES.get(q.get('language', ''), q.get('language', '').upper())}" if q.get("language") not in ("", "en", None) else "",
        ) if x)
        q_html += (f'<div class="channel-row" style="display:block;"><div style="display:flex;flex-direction:column;gap:4px;">'
                   f'{"".join(parts)}</div><small class="detail-panel-sub" style="display:block;margin-top:6px;">{esc(meta)}</small></div>')
    m_html = ""
    for m in mentions:
        quote = f'<span>&ldquo;{esc(m["quote"])}&rdquo;</span>' if m.get("quote") else ""
        meta = " · ".join(x for x in (m.get("site", ""), m.get("author", ""), m.get("date", "")) if x)
        m_html += (f'<div class="channel-row" style="display:block;"><a href="{esc(m["url"])}" target="_blank" rel="noopener noreferrer">'
                   f'<strong>{esc(m.get("title") or m["url"])}</strong> &#8599;</a>{"<br>" + quote if quote else ""}'
                   f'<small class="detail-panel-sub" style="display:block;margin-top:6px;">{esc(meta)}</small></div>')
    left = (f'''<div class="detail-panel"><div class="detail-panel-head"><h3>Recent Guest Comments</h3><span class="tag">{len(qs)} real review{"" if len(qs) == 1 else "s"}</span></div>
      <p class="detail-panel-sub">The most recent reviews written by guests who stayed here, shown word for word, whether positive or negative. Each one shows the guest's score, their type of trip, the date and the source of the review.</p>
      <div class="channel-breakdown-list" style="margin-top:12px;">{q_html}</div></div>''') if qs else ""
    right = (f'''<div class="detail-panel"><div class="detail-panel-head"><h3>Travellers &amp; Reviewers Elsewhere</h3><span class="tag">{len(mentions) + (1 if ta_html else 0)} linked</span></div>
      <p class="detail-panel-sub">This hotel's rating on Tripadvisor, plus forum discussions and independent reviews by travel writers. Each link opens the original page.</p>
      <div class="channel-breakdown-list" style="margin-top:12px;">{ta_html}{m_html}</div></div>''') if (mentions or ta_html) else ""
    return f'''<section class="detail-section"><h2 class="section-title" style="margin-bottom:14px;">What Guests &amp; Travellers Say</h2>
      <div class="detail-two-col">{left}{right}</div></section>'''



def _in_brief_html(h: dict[str, Any], o: dict[str, Any], gr: dict[str, Any], price_medians: dict[str, Any] | None,
                   best_lbl: str, best_reason: str) -> str:
    """A short written summary of the facts on the page, unique to each hotel (Oliver 11 Dec 2026: AdSense found the
    directory pages thin, but he wants every hotel page to stay in Google). Only facts the page already holds: no
    invented claims, no estimates."""
    import hashlib as _hb
    pick = int(_hb.md5(h.get("id", "").encode()).hexdigest(), 16)
    def v(*opts):
        return opts[pick % len(opts)]
    name = h.get("name") or ""
    loc = ", ".join(x for x in [h.get("location"), h.get("country")] if x)
    out: list[str] = []
    brand = (h.get("brand") or "").strip()
    generic = brand.lower() in ("", "boutique", "independent", "luxury")
    kind = "an independent hotel" if generic else f"a {brand} hotel"
    first = f"{name} is {kind} in {loc}" if loc else name
    if o.get("greatStayOdds") is not None:
        first += v(f", with a StayOdds score of {o['greatStayOdds']}%.", f". It scores {o['greatStayOdds']}% on StayOdds.")
    else:
        first += "."
    out.append(first)
    vg = o.get("vg") or {}
    srcs = [x for x in (vg.get("sources") or []) if x.get("reviewCount")]
    if vg.get("reviewCount") and srcs:
        names = [("verified booking sites" if str(x.get("name")).lower().startswith("verified") else x.get("name")) for x in srcs]
        nm = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        out.append(v(f"Guests give it {vg.get('normalized100')} out of 100 across {int(vg['reviewCount']):,} reviews on {nm}.",
                     f"Across {int(vg['reviewCount']):,} reviews on {nm}, guests rate it {vg.get('normalized100')} out of 100."))
    crit = o.get("scoredEditorial") or []
    if crit and o.get("critic100") is not None:
        outlets = [c.get("sourceName") for c in crit if c.get("sourceName")][:3]
        ol = outlets[0] if len(outlets) == 1 else ", ".join(outlets[:-1]) + " and " + outlets[-1] if outlets else "published critics"
        line = f"Published critic scores from {ol} average {o['critic100']}."
        if o.get("guest100") is not None:
            d = int(o["guest100"]) - int(o["critic100"])
            if abs(d) >= 3:
                line += f" Guests rate it {abs(d)} points {'higher' if d > 0 else 'lower'} than the critics do."
            else:
                line += " Guests and critics broadly agree."
        out.append(line)
    a = (gr or {}).get("area")
    if a and a.get("of", 0) >= 3:
        def _ord(n: int) -> str:
            return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
        if a["rank"] == 1:
            out.append(f"Guests rate it the best of the {a['of']} {a['group']} hotels we track.")
        else:
            out.append(v(f"Of the {a['of']} {a['group']} hotels on StayOdds, guests rank it {_ord(a['rank'])}; {a['top']} leads with {a['topScore']}.",
                         f"It sits {_ord(a['rank'])} of {a['of']} {a['group']} hotels by guest score, behind {a['top']} ({a['topScore']})."))
    snap = h.get("priceSnapshot") or {}
    gbp = snap.get("nightlyGbp")
    if isinstance(gbp, (int, float)) and gbp > 0:
        src = "on Booking.com" if str(snap.get("source") or "").startswith("Booking") else "in our latest price check"
        line = f"Rooms started at £{int(gbp):,} a night {src}"
        med = None
        if price_medians:
            if h.get("country") in price_medians.get("country", {}):
                med = (price_medians["country"][h["country"]], h["country"])
            elif h.get("region") in price_medians.get("region", {}):
                med = (price_medians["region"][h["region"]], h["region"])
        if med:
            (mg, _mc), scope = med
            pct = int(round((float(gbp) - mg) / mg * 100))
            line += (", about the typical price for " + scope if abs(pct) <= 5 else
                     f", {abs(pct)}% {'below' if pct < 0 else 'above'} the typical luxury price in {scope} (£{mg:,})")
        out.append(line + ".")
    aw = [x.get("label") for x in (o.get("awards") or []) if x.get("label")]
    if aw:
        bodies = [x.get("awardBody") for x in (o.get("awards") or []) if x.get("awardBody")]
        out.append(f"Recognition includes {aw[0]}" + (f" from {bodies[0]}" if bodies and bodies[0] not in aw[0] else "")
                   + (f", plus {len(aw) - 1} more award{'s' if len(aw) > 2 else ''}" if len(aw) > 1 else "") + ".")
    st = str(h.get("propertyStatus") or "")
    if best_lbl and best_reason:
        out.append(f"The best time to go is {best_lbl}: {best_reason[:1].lower() + best_reason[1:]}.")
    if len(out) < 3:
        return ""
    return (f'<section class="so2-section" id="in-brief"><details class="so-brief"><summary><h2 class="so2-h2">{esc(name)} in brief</h2></summary>'
            f'<p class="so3-text" style="font-size:16px;line-height:1.6">{esc(" ".join(out))}</p></details></section>')

def _award_tile(a: dict[str, Any], tile) -> str:
    """An award in its owner's colours with its own logo (the app: components/AwardFace.tsx; files and sources in assets/awards)."""
    body, label = a.get("awardBody") or "", a.get("label") or a.get("shortLabel") or ""
    href = a.get("listHref") or a.get("sourceUrl") or ""
    year = str(a["year"]) if a.get("year") and str(a["year"]) not in label else ""

    def logo(file: str, w: int, h: int, name: str) -> str:
        return f'<img src="/assets/awards/{file}.webp" alt="{esc(name)}" width="{w}" height="{h}" loading="lazy">'
    if re.search(r"la ?liste", body, re.I):
        m = re.match(r"la ?liste\s+(.*?):\s*([\d.]+/100)$", label, re.I)
        return tile("is-laliste has-logo", m.group(2) if m else "", m.group(1) if m else label, href=href, logo=logo("laliste", 133, 24, "La Liste"))
    if re.search(r"forbes", body, re.I):
        return tile("is-forbes has-logo", "", re.sub(r"^forbes\s+", "", label, flags=re.I), year, href, logo("forbes", 146, 42, "Forbes Travel Guide"))
    if re.search(r"michelin", body, re.I):
        n = re.match(r"([123]) MICHELIN Key", label)
        keys = f'<span class="so-keys">{logo("michelin-key", 31, 34, "") * int(n.group(1))}</span>' if n else ""
        return tile("is-white has-logo", "", label, year, href, logo("michelin", 182, 15, "MICHELIN Guide") + keys)
    if re.search(r"50 best", body, re.I):
        return tile("is-fifty has-logo", "", label, body, href, logo("fifty-best", 99, 58, "The World's 50 Best"))
    if re.search(r"travel\s*\+\s*leisure", body, re.I):
        return tile("is-white has-logo", "", label, re.sub(r"^travel\s*\+\s*leisure\s*", "", body, flags=re.I), href, logo("travel-leisure", 179, 42, "Travel + Leisure"))
    return tile("is-white has-logo", "", label, body, href, f'<span class="so-medal">{ICO_TROPHY}</span>')


def render_seo_page(
    h: dict[str, Any],
    o: dict[str, Any],
    related: list[dict[str, Any]],
    total_props: int = 500,
    price_medians: dict[str, dict[str, tuple[int, int]]] | None = None,
    rivals: list[dict[str, Any]] | None = None,
) -> str:
    slug = h["id"]
    canonical = f"{SITE_URL}/stayodds/{slug}/"
    vg = o["vg"]
    tag_class = {
        "amber": "tag-caution",
        "accent": "tag-accent",
        "teal": "tag-teal",
    }.get(o["statusTone"], "tag-slate")

    odds_str = f"{o['greatStayOdds']}%" if o["greatStayOdds"] is not None else "Live"
    title_text = f"{h['name']} — StayOdds Score ({odds_str}) & Honest Review | Worth It?"
    meta_desc = (
        f"Is {h['name']} in {h['location']}, {h['country']} worth it? Compare verified guest ratings, "
        f"official awards, key hotel facts, and {'first-hand stay scores' if o['firstHand'] else 'hype vs. reality opinion gap'} on StayOdds."
    )
    raw_thumb = h.get("thumbnail") or ""
    if raw_thumb.startswith("assets/"):
        img_src = f"../../{raw_thumb}?v=169"
        img_abs = f"{SITE_URL}/{raw_thumb}"
    elif raw_thumb.startswith("http"):
        img_src = raw_thumb
        img_abs = raw_thumb
    else:
        img_src = "../../assets/placeholders/default-stayodds.webp?v=169"
        img_abs = f"{SITE_URL}/assets/placeholders/default-stayodds.webp"

    hero_attrs, hero_big, hero_max = hero_photo(h["id"], raw_thumb, img_src)

    # Build JSON-LD structured data (Hotel + Review if First-Hand Verified)
    ld: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Hotel",
        "name": h["name"],
        "url": canonical,
        "image": img_abs,
        "address": {
            "@type": "PostalAddress",
            "addressLocality": h["location"],
            "addressCountry": h["country"],
        },
    }
    if h.get("lat") and h.get("lng"):
        ld["geo"] = {"@type": "GeoCoordinates", "latitude": h["lat"], "longitude": h["lng"]}
    if vg and vg.get("rating"):
        ld["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": vg["rating"],
            "bestRating": vg.get("scale", 10),
            "reviewCount": vg.get("reviewCount") or 1,
        }
    if o["firstHand"] and o.get("personalScore25") is not None:
        max_pts = o.get("personalScoreMax") or 25
        ld["review"] = {
            "@type": "Review",
            "author": {"@type": "Organization", "name": "The Uncharted Itinerary"},
            "reviewRating": {
                "@type": "Rating",
                "ratingValue": o["personalScore25"],
                "bestRating": max_pts,
                "worstRating": max(1, max_pts // 5),
            },
            "reviewBody": h.get("whereWeDiffer") or h.get("verdict") or "",
        }

    # Build Middle Key Facts tiles (strictly non-blank verified fields only!)
    kf = h.get("keyFacts") or {}
    fact_tiles = []
    if kf.get("poolHeating"):
        fact_tiles.append(("Pool & Heating", kf["poolHeating"]))
    if kf.get("beachOrReef"):
        fact_tiles.append(("Beach & Reef", kf["beachOrReef"]))
    if kf.get("renovationYear"):
        fact_tiles.append(("Opened / Renovated", str(kf["renovationYear"])))
    if kf.get("transferLogistics"):
        fact_tiles.append(("Transfer Logistics", kf["transferLogistics"]))
    if h.get("priceRange"):
        fact_tiles.append(("Price Tier", h["priceRange"]))
    if h.get("brand"):
        fact_tiles.append(("Brand / Collection", h["brand"]))

    facts_html = "".join(
        f'<div class="key-fact-tile"><small>{esc(lbl)}</small><strong>{esc(val)}</strong></div>'
        for lbl, val in fact_tiles
    )
    red_flags_html = "".join(
        f'<span class="tag tag-caution">{ICO_ALERT} {esc(rf)}</span>' for rf in (h.get("redFlags") or [])
    )

    # First-hand 6-category scorecard (Value, Room, Facilities, Resort Feel, Food, Service & Communication)
    # Maps cleanly from recorded hotels.json fields without inventing or splitting legacy scores.
    scores_html = ""
    if o["firstHand"] and h.get("scores"):
        s = h["scores"]
        has_split_grounds = s.get("facilities") is not None or s.get("resortFeel") is not None
        if has_split_grounds:
            cat_rows = [
                ("Value", s.get("value")),
                ("Room", s.get("room") if s.get("room") is not None else s.get("rooms")),
                ("Facilities", s.get("facilities")),
                ("Resort Feel", s.get("resortFeel")),
                ("Food", s.get("food")),
                ("Service &amp; Communication", s.get("serviceCommunication") if s.get("serviceCommunication") is not None else s.get("service")),
            ]
        else:
            cat_rows = [
                ("Value", s.get("value")),
                ("Room", s.get("room") if s.get("room") is not None else s.get("rooms")),
                ("Facilities &amp; Resort Feel", s.get("grounds")),
                ("Food", s.get("food")),
                ("Service &amp; Communication", s.get("serviceCommunication") if s.get("serviceCommunication") is not None else s.get("service")),
            ]
        for lbl, raw in cat_rows:
            if raw is None:
                continue
            val = float(raw)
            pct = int(round((val / 5.0) * 100))
            scores_html += (
                f'<div class="detail-bar-row"><div class="detail-bar-top"><span>{lbl}</span>'
                f'<strong>{fmt_score_num(val)} / 5</strong></div><div class="detail-bar-track">'
                f'<div class="detail-bar-fill" style="width:{pct}%"></div></div></div>'
            )
        if scores_html:
            scores_html += (
                '<p class="detail-panel-sub" style="margin-top:10px;font-size:12.5px;">'
                'Scored from our own self-funded stay across our six-category rubric '
                '(Value, Room, Facilities, Resort Feel, Food, and Service &amp; Communication). '
                '<a href="/methodology/">How StayOdds scores hotels &rarr;</a></p>'
            )

    review_href = ""
    if h.get("videoId"):
        if h.get("coverageType") == "Short Tour":
            review_href = f"https://www.youtube.com/shorts/{urllib.parse.quote(h['videoId'])}"
        else:
            review_href = f"https://www.youtube.com/watch?v={urllib.parse.quote(h['videoId'])}"

    scored_ed = o.get("scoredEditorial") or [e for e in o["editorial"] if e.get("normalized100") is not None and not is_score_unverified(e)]
    unverified_ed = o.get("unverifiedEditorial") or [e for e in o["editorial"] if is_score_unverified(e)]
    pc = scored_ed[0] if scored_ed else None
    left_label = (
        "My First-Hand Stay"
        if o["firstHand"]
        else (
            pc["sourceName"]
            if (len(scored_ed) == 1 and pc)
            else (
                unverified_ed[0]["sourceName"]
                if (not scored_ed and len(unverified_ed) == 1)
                else "Published Critics"
            )
        )
    )
    if o["firstHand"] and o.get("personalScoreLabel"):
        left_display = f"{o['personalScoreLabel']} ({o['ours100']}/100)"
    elif o["firstHand"]:
        left_display = f"{fmt_score_num(h['overall'])} / 5 ({o['ours100']}/100)"
    elif len(scored_ed) == 1 and pc:
        raw_sc = pc.get("rawScore") or f"{o['critic100']}/100"
        left_display = f"{raw_sc} ({o['critic100']}/100)"
    elif o["critic100"] is not None:
        left_display = f"{o['critic100']} / 100 ({len(scored_ed)} critics)"
    elif unverified_ed:
        left_display = "Score/points awarded — unable to verify exact figure"
    else:
        left_display = "No numeric critic review yet"

    right_display = (
        (f"{o['guest100']} / 100 ({int(vg['reviewCount']):,} reviews)" if vg.get("reviewCount") else f"{o['guest100']} / 100")
        if vg and vg.get("rating")
        else "Checking Google Reviews…"
    )
    guest_parts = (vg or {}).get("sources") or []
    guest_breakdown_html = (
        '<small class="detail-panel-sub" style="display:block;margin-top:6px;">'
        + " · ".join(
            f"{esc(p['name'])} {p['rating']:g}/{int(p['scale'])}"
            + (f" ({int(p['reviewCount']):,})" if p.get("reviewCount") else "")
            for p in guest_parts
        )
        + (" — combined by number of reviews" if len(guest_parts) > 1 else "")
        + "</small>"
    ) if guest_parts else ""
    gr = GUEST_RANKS.get(h.get("id", "")) or {}
    rank_html = ""
    if gr and vg:
        def _ord(n: int) -> str:
            return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

        def _scale(r: dict[str, Any], title: str) -> str:
            pos = 0 if r["of"] <= 1 else round((r["rank"] - 1) / (r["of"] - 1) * 100)
            return (
                f'<div style="margin-top:12px;font-size:13.5px;font-weight:600">{title}</div>'
                f'<div style="position:relative;height:8px;border-radius:99px;background:rgba(100,110,130,.18);margin:8px 0 4px" aria-hidden="true">'
                f'<div style="position:absolute;top:50%;left:{pos}%;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;'
                f'background:#ff5d22;box-shadow:0 0 0 3px #fff"></div></div>'
                f'<div style="display:flex;justify-content:space-between;gap:8px;font-size:11px;opacity:.7"><span>Top: {esc(r["top"])} ({r["topScore"]})</span>'
                f'<span>Lowest: {r["low"]}</span></div>'
            )

        a = gr.get("area")
        if a:
            rank_html += _scale(
                a, f'Guests rank it <span style="color:#ff5d22">{_ord(a["rank"])} of {a["of"]}</span> {esc(a["group"])} hotels on StayOdds')
        pr = gr.get("price")
        if pr:
            rank_html += _scale(
                pr, f'Against hotels at a similar price ({esc(pr["group"])} a night{(" in " + esc(pr["where"])) if pr.get("where") else ", worldwide"}): <span style="color:#ff5d22">{_ord(pr["rank"])} of {pr["of"]}</span>')
        rank_html += ('<div style="font-size:11px;opacity:.7;margin-top:6px">Ranked by guest score (20+ reviews). Price level from our latest nightly price check. '
                                 '<a href="/insights/" style="color:inherit">More guest insights</a></div>')
        alts = ALTERNATIVES.get(h.get("id", "")) or []
        near = NEARBY.get(h.get("id", "")) or []
        my_g = (vg or {}).get("normalized100")
        if near and my_g is not None:
            rows = sorted([{"id": h["id"], "name": h["name"], "g": int(my_g), "rc": int((vg or {}).get("reviewCount") or 0), "km": 0, "gbp": int((h.get("priceSnapshot") or {}).get("nightlyGbp") or 0) or None, "me": True}]
                          + near, key=lambda r: (-r["g"], -r["rc"]))
            lo = min(r["g"] for r in rows) - 2
            span = max(1, 100 - lo)

            def _row(r: dict[str, Any]) -> str:
                w = max(4, round((r["g"] - lo) / span * 100))
                name = (f'<b>{esc(r["name"])}</b> <span style="font-size:11px;color:#C2410C">(this hotel)</span>' if r.get("me")
                        else f'<a href="../../stayodds/{esc(r["id"])}/" style="font-weight:600">{esc(r["name"])}</a>')
                meta = (f'{r["rc"]:,} reviews' + (f' · {r["km"]:g} km away' if not r.get("me") else "")
                        + (f' · from £{r["gbp"]:,}' if r.get("gbp") else ""))
                return (f'<div class="so2-near-row{" is-me" if r.get("me") else ""}">'
                        f'<div class="so2-near-top"><span>{name}</span><b>{r["g"]}</b></div>'
                        f'<div class="so2-near-bar"><i style="width:{w}%"></i></div>'
                        f'<div class="so2-near-meta">{meta}</div></div>')

            rank_html += ('<div class="so2-near"><div class="so2-near-head">How guests compare nearby</div>'
                          + "".join(_row(r) for r in rows)
                          + f'<div style="font-size:11px;opacity:.7;margin-top:6px">Guest scores out of 100 for the closest StayOdds hotels (within 15 km). '
                          + (f'<a href="../../compare/?a={esc(h["id"])}&amp;b={esc(rows[0]["id"] if not rows[0].get("me") else rows[1]["id"])}" style="color:inherit">Compare side by side &rarr;</a>' if len(rows) > 1 else '')
                          + '</div></div>')
        elif alts:
            rank_html += (
                '<div style="margin-top:14px;padding:12px 14px;border:1px solid rgba(100,110,130,.22);border-radius:12px">'
                '<div style="font-size:13.5px;font-weight:700;margin-bottom:6px">Guests rate these higher nearby'
                + (' (same price level or less)' if gr.get("price") else '') + '</div>'
                + "".join(
                    f'<div style="display:flex;justify-content:space-between;gap:10px;font-size:13px;padding:4px 0">'
                    f'<a href="../../stayodds/{esc(a["id"])}/" style="font-weight:600">{esc(a["name"])}</a>'
                    f'<span style="white-space:nowrap;opacity:.85"><b style="color:#ff5d22">{a["g"]}</b>/100 · {a["rc"]:,} reviews'
                    + (f' · {esc(a["band"])}' if a["band"] else '') + '</span></div>'
                    for a in alts
                )
                + f'<div style="font-size:11px;opacity:.7;margin-top:4px">Guest scores 2+ points higher than this hotel\'s {(vg or {}).get("normalized100", "")}, in the same area. '
                f'<a href="../../compare/?a={esc(h.get("id", ""))}&amp;b={esc(alts[0]["id"])}" style="color:inherit">Compare with {esc(alts[0]["name"])} &rarr;</a></div></div>'
            )
        elif gr.get("area", {}).get("rank") == 1:
            rank_html += (f'<div style="margin-top:12px;font-size:13px;font-weight:600">Guests\' top-rated hotel in '
                                     f'{esc(gr["area"]["group"])} on StayOdds.</div>')
    delta_badge = (
        f"{'+' if o['delta100'] > 0 else ''}{o['delta100']} pts"
        if o["delta100"] is not None
        else "—"
    )
    delta_tone = (
        "is-caution"
        if (o["delta100"] is not None and abs(o["delta100"]) > 12)
        else ("is-aligned" if o["delta100"] is not None else "")
    )

    hero_awards_html = "".join(
        (f'<a class="tag tag-accent" href="{esc(a["listHref"])}" title="{esc(a["label"])}: see the list" style="text-decoration:none;">{ICO_TROPHY} {esc(a["shortLabel"])}</a>'
         if a.get("listHref") else
         f'<a class="tag tag-accent" href="{esc(a["sourceUrl"])}" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">{ICO_TROPHY} {esc(a["shortLabel"])} ↗</a>')
        for a in o["awards"]
    )

    awards_html = "".join(
        f'<article class="channel-row"><div class="channel-row-head"><div>'
        f'<span class="tag tag-accent">{esc(a.get("awardBody") or "Official Award")}</span>'
        + (f'<h4><a href="{esc(a["listHref"])}">{ICO_TROPHY} {esc(a["shortLabel"])}</a></h4>'
           f'<a class="detail-panel-sub" href="{esc(a["sourceUrl"])}" target="_blank" rel="noopener noreferrer">Official source ↗</a>'
           if a.get("listHref") else
           f'<h4><a href="{esc(a["sourceUrl"])}" target="_blank" rel="noopener noreferrer">{ICO_TROPHY} {esc(a["shortLabel"])} ↗</a></h4>')
        + f'</div><div class="channel-row-score"><strong>{esc(a.get("year") or "Official")}</strong>'
        f'<span>Official Honour</span></div></div></article>'
        for a in o["awards"]
    )
    editorial_parts = []
    for e in o["editorial"]:
        tk = f'<p class="channel-takeaway">{esc(e.get("takeaway"))}</p>' if e.get("takeaway") else ""
        if is_score_unverified(e):
            tag_html = '<span class="tag tag-caution">Score Awarded — Unverified</span>'
            sc_html = (
                '<strong style="font-size:12px;color:#b45309;">Score/points awarded — unable to verify exact figure</strong>'
                '<span>Excluded from numeric math</span>'
            )
        elif e.get("normalized100") is not None:
            tag_html = '<span class="tag tag-teal">Verified Score</span>'
            sc_html = f'<strong>{esc(e.get("rawScore") or "")}</strong><span>{esc(e["normalized100"])}/100</span>'
        else:
            tag_html = '<span class="tag">Editorial</span>'
            sc_html = '<strong>Review</strong><span>Read Article ↗</span>'
        _ed_url = str(e.get("sourceUrl") or "")
        _ed_is_itwf = "isthewaterfree.com" in _ed_url.lower()
        _ed_title = (
            f'<h4>{esc(e["sourceName"])}</h4>'
            if (not _ed_url or _ed_is_itwf)
            else f'<h4><a href="{esc(_ed_url)}" target="_blank" rel="noopener noreferrer">{esc(e["sourceName"])} ↗</a></h4>'
        )
        editorial_parts.append(
            f'<article class="channel-row"><div class="channel-row-head"><div>'
            f'{tag_html}'
            f'{_ed_title}'
            f'</div><div class="channel-row-score">{sc_html}</div></div>{tk}</article>'
        )
    editorial_html = "".join(editorial_parts)

    yt_html = ""
    if review_href:
        fh_score_lbl = (
            o["personalScoreLabel"]
            if (o["firstHand"] and o.get("personalScoreLabel"))
            else ("Short" if h.get("coverageType") == "Short Tour" else "Filmed Review")
        )
        yt_html += (
            f'<article class="channel-row"><div class="channel-row-head"><div>'
            f'<span class="tag tag-accent">Founding Contributor</span>'
            f'<h4><a href="{esc(review_href)}" target="_blank" rel="noopener noreferrer" data-yt-id="{esc(h.get("videoId"))}" data-yt-short="{1 if h.get("coverageType") == "Short Tour" else 0}" data-yt-title="{esc(h.get("name"))} - The Uncharted Itinerary">{YT_GLYPH_INLINE} The Uncharted Itinerary — {esc(h.get("coverageType"))}</a></h4>'
            f'</div><div class="channel-row-score"><strong>{fh_score_lbl}</strong></div></div>'
            f'<p class="channel-takeaway">{esc(h.get("verdict") or "")}</p></article>'
        )
    for y in o["ytReviews"]:
        raw_tk = y.get("takeaway") or ""
        tk = f'<p class="channel-takeaway">{esc(raw_tk)}</p>' if raw_tk else ""
        if "unable to verify" in raw_tk.lower():
            yt_tag = '<span class="tag tag-caution">Score Awarded — Unverified</span>'
            yt_score_box = (
                '<div class="channel-row-score">'
                '<strong style="font-size:12px;color:#b45309;">Score/points awarded — unable to verify exact figure</strong>'
                '<span>Excluded from numeric math</span></div>'
            )
        elif "/100" in raw_tk and "verified" in raw_tk.lower():
            m_sc = re.search(r"(\d{1,3}/100)", raw_tk)
            sc_str = m_sc.group(1) if m_sc else "Verified"
            yt_tag = '<span class="tag tag-teal">Verified Video Score</span>'
            yt_score_box = f'<div class="channel-row-score"><strong>{esc(sc_str)}</strong><span>Included in Critic Math</span></div>'
        else:
            yt_tag = f'<span class="tag">{esc(y.get("sentiment") or "Review")}</span>'
            yt_score_box = ""
        yt_html += (
            f'<article class="channel-row"><div class="channel-row-head"><div>'
            f'{yt_tag}'
            f'<h4><a href="{esc(y["sourceUrl"])}" target="_blank" rel="noopener noreferrer">{esc(y["creatorName"])} ↗</a></h4>'
            f'</div>{yt_score_box}</div>{tk}</article>'
        )

    related_html = ""
    for r in related:
        ro = compute_stayodds_py(r)
        r_odds = f"{ro['greatStayOdds']}% StayOdds" if ro["greatStayOdds"] is not None else ro["tierLabel"]
        r_thumb = r.get("thumbnail") or ""
        r_img = f"../../{r_thumb}?v=169" if r_thumb.startswith("assets/") else (r_thumb if r_thumb.startswith("http") else "../../assets/placeholders/default-stayodds.webp?v=169")
        related_html += f"""
          <article class="related-card">
            <img src="{esc(r_img)}" alt="{esc(r['name'])}" loading="lazy" decoding="async" />
            <div class="related-card-body">
              <div class="meta-line">
                <span class="tag {'tag-accent' if ro['firstHand'] else 'tag-slate'}">{esc(r_odds)}</span>
                <span>{esc(ro['statusBadge'])}</span>
              </div>
              <h4>{esc(r['name'])}</h4>
              <p>{esc(r['location'])}, {esc(r['country'])}</p>
              <div class="related-card-actions">
                <a class="btn btn-primary" href="../{esc(r['id'])}/">Full Breakdown</a>
                <a class="btn btn-outline" href="../../compare/?a={esc(slug)}&amp;b={esc(r['id'])}">Compare VS</a>
              </div>
            </div>
          </article>"""

    google_place_id = h.get("googlePlaceId") or ""
    region_q = urllib.parse.quote(h["region"])
    ta_query = f"{h['name']} {h.get('location') or h.get('country') or ''}".strip()
    tripadvisor_url = f"https://www.tripadvisor.com/Search?q={urllib.parse.quote(ta_query)}&ssrc=h"

    # Live-rate coverage: hotels without a trusted LiteAPI match (or sold via the official site only)
    # never show a live/indicative price. Clicking "Check Live Rate" explains that and offers alternatives.
    official_site = h.get("officialSite") or {}
    live_btn_cls = "btn btn-outline date-rate-check-btn" + ("" if h.get("nuiteeHotelId") else " is-unavailable")
    primary_book_label = (
        f"Check Rates on {esc(official_site.get('partner'))}" if official_site else "Check Live Rates on Booking.com"
    ) + " &nearr;"
    primary_book_rel = "noopener noreferrer" if official_site else "sponsored noopener noreferrer"
    date_hint = (
        f"Official rates are on {esc(official_site.get('partner'))} &mdash; choose your dates there."
        if official_site
        else "Select trip dates to pass them straight into Booking.com."
    )
    live_unavailable_js = json.dumps(live_rate_unavailable_html(h)).replace("</", "<\\/")

    if o["critic100"] is not None:
        critic_kpi_val = f'{o["critic100"]}<span>/100</span>'
        critic_kpi_lbl = (
            pc["sourceName"]
            if (len(scored_ed) == 1 and pc)
            else f"Published Critics ({len(scored_ed)})"
        )
    elif unverified_ed:
        critic_kpi_val = '<span style="font-size:15px;">Unverified</span>'
        critic_kpi_lbl = f"{unverified_ed[0]['sourceName']} (Score Awarded)"
    elif len(o["editorial"]) > 0:
        cnt_ed = len(o["editorial"])
        critic_kpi_val = f'{cnt_ed}<span> {"Review" if cnt_ed == 1 else "Reviews"}</span>'
        critic_kpi_lbl = "Editorial (No Score)"
    else:
        critic_kpi_val = "—"
        critic_kpi_lbl = "Published Critics"

    unverified_transparency_html = ""
    if unverified_ed:
        uv_names = ", ".join(u["sourceName"] for u in unverified_ed)
        unverified_transparency_html = (
            f'<div style="margin-top:12px;padding:10px 12px;border-radius:10px;background:#fffbeb;border:1px solid #fde68a;font-size:12.5px;color:#92400e;">'
            f'<strong>Score Verification Transparency:</strong> {esc(uv_names)} awards a points/rating score in their linked review, '
            f'but the exact figure could not be verified from published text or captions — marked '
            f'<strong>&ldquo;Score/points awarded — unable to verify exact figure&rdquo;</strong> and excluded from numeric StayOdds calculations.'
            f'</div>'
        )

    eq_parts = []
    if o["weights"]["firstHand"] > 0 and o["ours100"] is not None:
        raw_fh = f"{o['personalScoreLabel'].replace(' ', '')} → " if o.get("personalScoreLabel") else ""
        eq_parts.append(f"{o['weights']['firstHand']}% My Stay ({raw_fh}{o['ours100']}%)")
    if o["weights"]["critics"] > 0 and o["critic100"] is not None:
        eq_parts.append(f"{o['weights']['critics']}% Published Critics ({o['critic100']}%)")
    if o["weights"]["guests"] > 0 and o["guest100"] is not None:
        g_raw = f"{vg['rating']}/{int(vg.get('scale', 10))} → " if vg and vg.get("rating") else ""
        eq_parts.append(f"{o['weights']['guests']}% Guest Reviews ({g_raw}{o['guest100']}%)")

    if eq_parts and o["greatStayOdds"] is not None:
        equation_text = " + ".join(eq_parts) + f" = {o['greatStayOdds']}% StayOdds"
        if o["guest100"] is None and google_place_id:
            equation_text += " (updating with live Google rating…)"
    else:
        equation_text = "Waiting for live Google guest rating — StayOdds blends whichever verified numeric scores exist."

    ps = h.get("propertyStatus") or {}
    ps_op = (ps.get("operatingStatus") or "").strip()
    ps_reno = (ps.get("renovationsExtensions") or "").strip()
    ps_nearby = (ps.get("nearbyConstruction") or "").strip()
    ps_src_url = (ps.get("sourceUrl") or "").strip()
    ps_src_note = (ps.get("sourceNote") or "").strip()
    ps_verified = (ps.get("verifiedAt") or "").strip()[:10]
    ps_has = bool(ps_op or ps_reno or ps_nearby)
    ps_lower = ps_op.lower()
    if "closed" in ps_lower:
        ps_box_cls, ps_tag_cls, ps_badge_lbl = "is-danger", "tag-danger", ps_op
    elif "rebrand" in ps_lower or "transition" in ps_lower or ps_nearby:
        ps_box_cls, ps_tag_cls, ps_badge_lbl = "is-warn", "tag-caution", ps_op or "Status Notice"
    elif ps_op == "Open":
        ps_box_cls, ps_tag_cls, ps_badge_lbl = "is-open", "tag-teal", "Open · Confirmed Works" if ps_reno else "Open"
    else:
        ps_box_cls, ps_tag_cls, ps_badge_lbl = "", "tag-slate", "No Confirmed Works Listed"

    if ps_has:
        ps_items = []
        if ps_op:
            ps_items.append(
                f'<div class="property-status-item"><small>Operating / Closure Status</small><p><strong>{esc(ps_op)}</strong></p></div>'
            )
        if ps_reno:
            ps_items.append(
                f'<div class="property-status-item"><small>Renovations &amp; Extensions</small><p>{esc(ps_reno)}</p></div>'
            )
        if ps_nearby:
            ps_items.append(
                f'<div class="property-status-item"><small>Nearby / Neighboring Construction</small><p>{esc(ps_nearby)}</p></div>'
            )
        else:
            ps_items.append(
                '<div class="property-status-item"><small>Nearby / Neighboring Construction</small><p>No confirmed nearby construction listed.</p></div>'
            )
        ps_src_parts = []
        if ps_src_note:
            ps_src_parts.append(f"<span><strong>Source:</strong> {esc(ps_src_note)}</span>")
        if ps_src_url:
            ps_src_parts.append(f'<a href="{esc(ps_src_url)}" target="_blank" rel="noopener noreferrer">View verified report &nearr;</a>')
        if ps_verified:
            ps_src_parts.append(f"<span>Checked: {esc(ps_verified)}</span>")
        ps_source_html = f'<div class="property-status-source">{" &bull; ".join(ps_src_parts)}</div>' if ps_src_parts else ""
        ps_body_html = f'<div class="property-status-grid">{"".join(ps_items)}</div>{ps_source_html}'
    else:
        ps_body_html = '<p class="property-status-neutral">No confirmed renovations, closures, or nearby works listed. StayOdds never guesses or invents renovation dates or construction notices.</p>'

    property_status_html = f"""
          <div class="property-status-box {ps_box_cls}" id="propertyStatusBlock">
            <div class="property-status-head">
              <span class="property-status-title">Property Status &amp; Works</span>
              <span class="tag {ps_tag_cls}">{esc(ps_badge_lbl)}</span>
            </div>
            {ps_body_html}
          </div>"""

    # Trip Planning & Price-to-Score Context Strip (strictly zero invented data)
    best_months_lbl, best_months_reason = get_best_months_py(h)
    verified_room_tip = get_verified_room_tip_py(h)
    trip_tiles: list[str] = []

    snap = h.get("priceSnapshot") or {}
    gbp_val = snap.get("nightlyGbp")
    if isinstance(gbp_val, (int, float)) and gbp_val > 0:
        med_info = None
        med_scope = ""
        if price_medians:
            if h.get("country") in price_medians.get("country", {}):
                med_info = price_medians["country"][h["country"]]
                med_scope = h["country"]
            elif h.get("region") in price_medians.get("region", {}):
                med_info = price_medians["region"][h["region"]]
                med_scope = h["region"]
        if med_info:
            med_gbp, med_cnt = med_info
            pct_diff = int(round(((float(gbp_val) - med_gbp) / med_gbp) * 100))
            if abs(pct_diff) <= 5:
                rel_note = f"Right around the {med_scope} luxury median (£{med_gbp:,}/nt across {med_cnt} priced stays)."
            elif pct_diff < 0:
                rel_note = f"{abs(pct_diff)}% below the {med_scope} luxury median (£{med_gbp:,}/nt across {med_cnt} priced stays)."
            else:
                rel_note = f"{pct_diff}% above the {med_scope} luxury median (£{med_gbp:,}/nt across {med_cnt} priced stays)."
        else:
            rel_note = "Indicative nightly benchmark — pick your dates for live prices."
        trip_tiles.append(
            f'<div class="detail-trip-tile">'
            f'<span class="detail-trip-kicker">Indicative Nightly Rate</span>'
            f'<strong class="detail-trip-val">{esc(snap.get("label") or f"From £{int(round(gbp_val)):,}/nt")}</strong>'
            f'<span class="detail-trip-sub">{esc(rel_note)}</span>'
            f'</div>'
        )
    elif h.get("priceRange"):
        trip_tiles.append(
            f'<div class="detail-trip-tile">'
            f'<span class="detail-trip-kicker">Price Tier</span>'
            f'<strong class="detail-trip-val">{esc(h["priceRange"])}</strong>'
            f'<span class="detail-trip-sub">Select dates above to check live partner rates on Booking.com.</span>'
            f'</div>'
        )

    trip_tiles.append(
        f'<div class="detail-trip-tile">'
        f'<span class="detail-trip-kicker">☀ Best Dry Months</span>'
        f'<strong class="detail-trip-val">{esc(best_months_lbl)}</strong>'
        f'<span class="detail-trip-sub">{esc(best_months_reason)}</span>'
        f'</div>'
    )

    if ps_has:
        ps_short_sub = ps_reno or ps_nearby or "Confirmed operating status — full details in Property Status below."
        if len(ps_short_sub) > 130:
            ps_short_sub = ps_short_sub[:127].rsplit(" ", 1)[0] + "…"
        trip_tiles.append(
            f'<div class="detail-trip-tile {"is-alert" if ps_box_cls in ("is-danger", "is-warn") else ""}">'
            f'<span class="detail-trip-kicker">Property Status &amp; Works</span>'
            f'<strong class="detail-trip-val">{esc(ps_badge_lbl)}</strong>'
            f'<span class="detail-trip-sub">{esc(ps_short_sub)}</span>'
            f'</div>'
        )
    else:
        trip_tiles.append(
            '<div class="detail-trip-tile">'
            '<span class="detail-trip-kicker">Property Status &amp; Works</span>'
            '<strong class="detail-trip-val">No Confirmed Works Listed</strong>'
            '<span class="detail-trip-sub">No active closures, renovations, or nearby works flagged.</span>'
            '</div>'
        )

    if h.get("dining"):
        _d = h["dining"]
        _d_items = " · ".join(
            (
                f'{esc(r["name"])} ({esc(r["distinction"])})'
                if (not r.get("url") or "isthewaterfree.com" in str(r.get("url")).lower())
                else f'<a href="{esc(r["url"])}" target="_blank" rel="noopener noreferrer">{esc(r["name"])}</a> ({esc(r["distinction"])})'
            )
            for r in _d
        )
        trip_tiles.append(
            '<div class="detail-trip-tile">'
            '<span class="detail-trip-kicker">Dine at the hotel</span>'
            f'<strong class="detail-trip-val">{esc(_d[0]["name"])}: {esc(_d[0]["distinction"])}</strong>'
            f'<span class="detail-trip-sub">{_d_items}. Source: MICHELIN Guide.</span></div>'
        )

    # Drinking water: isthewaterfree.com's checked policy first, else what guests say in our reviews feed
    _iw = h.get("itwf") or {}
    _w = h.get("water") or {}
    if _iw.get("status"):
        _st = _iw["status"]
        _bad = bool(re.search(r"charg|rationed|paid|not free|cost", _st + " " + (_iw.get("summary") or ""), re.I))
        _extra = " · ".join(f"{k}: {v}" for k, v in (("Pool", _iw.get("pool")), ("Gym", _iw.get("gym"))) if v and "not checked" not in v.lower())
        trip_tiles.append(
            f'<div class="detail-trip-tile {"is-alert" if _bad else ""}">'
            f'<span class="detail-trip-kicker">Drinking water</span>'
            f'<strong class="detail-trip-val">{esc(_st)}{(" · " + esc(_iw["label"])) if _iw.get("label") else ""}</strong>'
            f'<span class="detail-trip-sub">{esc(_iw.get("summary") or "")}{(" " + esc(_extra) + ".") if _extra else ""} '
            f'Source: <a href="{esc(_iw["url"])}" target="_blank" rel="noopener">isthewaterfree.com</a>.</span>'
            f'</div>'
        )
    elif _w.get("reports"):
        _free, _paid = int(_w.get("free") or 0), int(_w.get("paid") or 0)
        if _paid and not _free:
            _wv, _wcls = "Guests say water isn't free", "is-alert"
        elif _free and not _paid:
            _wv, _wcls = "Guests report free water", ""
        else:
            _wv, _wcls = "Mixed reports on water", ""
        _rep = _w["reports"][0]
        _ym = _rep.get("date", "")[:7]
        _alt = ""
        if _paid > _free:
            for _r in (rivals or []):
                _rw = _r.get("water") or {}
                if int(_rw.get("free") or 0) > int(_rw.get("paid") or 0):
                    _alt = f' Guests report free water at <a href="../{esc(_r["id"])}/">{esc(_r["name"])}</a>.'
                    break
        _n = _free + _paid
        trip_tiles.append(
            f'<div class="detail-trip-tile {_wcls}">'
            f'<span class="detail-trip-kicker">Drinking water</span>'
            f'<strong class="detail-trip-val">{_wv}</strong>'
            f'<span class="detail-trip-sub">{_n} guest report{"s" if _n != 1 else ""} · latest {esc(_ym)}: '
            f'&ldquo;{esc(_rep.get("text", ""))}&rdquo; ({esc(_rep.get("source", ""))}).{_alt}</span>'
            f'</div>'
        )

    if verified_room_tip:
        trip_tiles.append(
            f'<div class="detail-trip-tile is-tip">'
            f'<span class="detail-trip-kicker">{ICO_BED} {esc(verified_room_tip["label"])}</span>'
            f'<strong class="detail-trip-val">{esc(verified_room_tip["text"])}</strong>'
            f'</div>'
        )

    trip_context_html = f'<div class="detail-trip-context-strip">{"".join(trip_tiles)}</div>'

    # Plain-English Quick Summary placed RIGHT AT THE TOP (before KPIs & detailed boxes)
    price_summary_str = (snap.get("label") if isinstance(snap, dict) else "") or h.get("priceRange") or ""
    awards_summary_str = " • ".join(a["shortLabel"] for a in o["awards"][:2]) if o["awards"] else ""
    if o["scoreTrack"] == "verified" and o["greatStayOdds"] is not None:
        my_bit = f" ({o['personalScoreLabel']} from our filmed stay)" if o.get("personalScoreLabel") else " (filmed on The Uncharted Itinerary)"
        score_summary_line = f"<strong>{o['greatStayOdds']}% StayOdds</strong> — Uncharted Verified{esc(my_bit)}"
        if o.get("founderVsMarketDelta") is not None:
            fd = o["founderVsMarketDelta"]
            score_summary_line += f" • The Uncharted Itinerary is {'+' if fd > 0 else ''}{fd} pts vs. wider consensus"
    elif o["greatStayOdds"] is not None:
        tone_word = "Standout" if o["greatStayOdds"] >= 92 else ("Strong" if o["greatStayOdds"] >= 86 else ("Solid" if o["greatStayOdds"] >= 78 else "Mixed"))
        score_summary_line = f"<strong>{tone_word} {o['greatStayOdds']}% StayOdds</strong> — {esc(o['formula'])}"
    else:
        score_summary_line = f"<strong>Live Google Check</strong> — {esc(o['formula'])}"
    if awards_summary_str:
        score_summary_line += f" • <strong>{esc(awards_summary_str)}</strong>"

    standout_summary = (h.get("standout") or h.get("verdict") or "").strip()
    if len(standout_summary) > 195:
        standout_summary = standout_summary[:192].rsplit(" ", 1)[0] + "…"
    watchout_summary = (h.get("watchOut") or "").strip()
    if len(watchout_summary) > 185:
        watchout_summary = watchout_summary[:182].rsplit(" ", 1)[0] + "…"

    weather_reason_lc = best_months_reason[:1].lower() + best_months_reason[1:] if best_months_reason else ""
    quick_bullets: list[str] = [
        f'<li class="qs-row"><span class="qs-label">Consensus:</span> <span id="glanceScoreBasis">{score_summary_line}</span></li>',
    ]
    if standout_summary:
        quick_bullets.append(
            f'<li class="qs-row is-pro"><span class="qs-label">Why Guests Love It:</span> {esc(standout_summary)}</li>'
        )
    quick_bullets.append(
        f'<li class="qs-row"><span class="qs-label">Best Weather:</span> <strong>{esc(best_months_lbl)}</strong> — {esc(weather_reason_lc)}{f" • Indicative rate: <strong>{esc(price_summary_str)}</strong>" if price_summary_str else ""}.</li>'
    )
    if watchout_summary:
        quick_bullets.append(
            f'<li class="qs-row is-con"><span class="qs-label">Heads-Up:</span> {esc(watchout_summary)}</li>'
        )
    room_summary_html = (
        f'<div class="qs-room-callout">'
        f'<span class="qs-room-kicker">{ICO_BED} {esc(verified_room_tip["label"])}</span>'
        f'<p>{esc(verified_room_tip["text"])}</p>'
        f'</div>'
        if verified_room_tip
        else ""
    )

    top_quick_summary_html = f"""
          <div class="top-quick-summary {'is-uncharted' if o['scoreTrack'] == 'verified' else ''}" aria-label="Quick hotel summary">
            <div class="top-quick-summary-head">
              <span class="top-quick-summary-eyebrow">{ICO_SPARK} Quick Summary &bull; The Bottom Line</span>
              <span class="top-quick-summary-jumps">
                <a href="#opinion-gap">Score Gap &darr;</a>
                <a href="#key-facts">Specs &amp; Facts &darr;</a>
                <a href="#score-sources">Sources &darr;</a>
              </span>
            </div>
            <ul class="top-quick-summary-list">
              {''.join(quick_bullets)}
            </ul>
            {room_summary_html}
          </div>"""

    # Pre-loaded Head-to-Head Rival Matchups (same country / region peers)
    rival_list = rivals if rivals is not None else related
    rival_cards: list[str] = []
    for rv in (rival_list or [])[:3]:
        rvo = compute_stayodds_py(rv)
        rv_odds = f"{rvo['greatStayOdds']}%" if rvo["greatStayOdds"] is not None else rvo["tierLabel"]
        rv_price = (rv.get("priceSnapshot") or {}).get("label") or rv.get("priceRange") or ""
        rv_meta = f"{rv['name']}: {rv_odds}" + (f" · {rv_price}" if rv_price else "")
        rival_cards.append(
            f'<a class="rival-matchup-card" href="../../compare/?a={esc(slug)}&amp;b={esc(rv["id"])}">'
            f'<div class="rival-matchup-vs">{esc(h["name"])} <span style="color:var(--accent);">vs</span> {esc(rv["name"])}</div>'
            f'<div class="rival-matchup-meta"><span>{esc(rv_meta)}</span><span class="rival-matchup-cta">Compare &rarr;</span></div>'
            f'</a>'
        )
    three_hotel_link = ""
    if len(rival_list or []) >= 2:
        three_hotel_link = (
            f'<a class="btn btn-outline" style="font-size:12.5px;padding:7px 12px;" '
            f'href="../../compare/?a={esc(slug)}&amp;b={esc(rival_list[0]["id"])}&amp;c={esc(rival_list[1]["id"])}">'
            f'Compare All 3 Side-by-Side &rarr;</a>'
        )
    rival_matchups_html = (
        f'<div class="rival-matchups-box">'
        f'<div class="rival-matchups-head"><h3>Pre-Loaded Head-to-Head Matchups</h3>{three_hotel_link}</div>'
        f'<div class="rival-matchups-grid">{"".join(rival_cards)}</div>'
        f'</div>'
        if rival_cards
        else ""
    )

    share_card_payload = {
        "hotel": {
            "id": h["id"],
            "name": h["name"],
            "location": h["location"],
            "country": h["country"],
            "brand": h.get("brand", ""),
            "priceRange": h.get("priceRange", ""),
            "standout": h.get("standout", ""),
            "watchOut": h.get("watchOut", ""),
            "keyFacts": h.get("keyFacts") or {},
            "thumbnail": h.get("thumbnail", ""),
        "cardPhoto": f"assets/card-photos/{h['id']}.webp" if (ROOT / "assets" / "card-photos" / f"{h['id']}.webp").exists() else "",
        "videoId": h.get("videoId", ""),
        "coverageType": h.get("coverageType", ""),
            "propertyStatus": h.get("propertyStatus") or None,
        },
        "odds": {
            "greatStayOdds": o["greatStayOdds"],
            "statusBadge": o["statusBadge"],
            "tierLabel": o["tierLabel"],
            "firstHand": o["firstHand"],
            "visited": o["visited"],
            "personalScoreLabel": o.get("personalScoreLabel"),
            "critic100": o["critic100"],
            "scoredEditorial": [
                {"sourceName": e["sourceName"], "rawScore": e.get("rawScore", ""), "normalized100": e["normalized100"]}
                for e in scored_ed
            ],
            "unverifiedEditorial": [
                {"sourceName": e["sourceName"], "rawScore": e.get("rawScore", "")}
                for e in (o.get("unverifiedEditorial") or [])
            ],
            "editorialCount": len(o.get("editorial") or []),
            "youtubeCount": len(o.get("ytReviews") or []),
            "verifiedGuest": {"rating": vg["rating"], "scale": int(vg.get("scale", 10))} if (vg and vg.get("rating")) else None,
            "officialAwards": [{"label": a["shortLabel"]} for a in o["awards"]],
            "opinionGap": {
                "title": "Uncharted Stay vs. Consensus" if o["firstHand"] else "Critics & Awards vs. Real Guest Score",
                "headline": o["gapHeadline"],
                "deltaLabel": delta_badge,
            },
        },
    }


    # ---------- Redesign (Nov 2026): score story first ----------
    so_odds = o["greatStayOdds"]
    _tier = score_tier(h, so_odds)
    so_left, so_right, so_d = o.get("left100"), o.get("right100"), o.get("delta100")
    so_alts = ALTERNATIVES.get(h.get("id", "")) or []
    so_area = (GUEST_RANKS.get(h.get("id", "")) or {}).get("area") or {}
    if so_odds is None:
        so_band = ""
    elif so_odds >= 90:
        so_band = "A great stay"
    elif so_odds >= 82:
        so_band = "A very good stay"
    elif so_odds >= 74:
        so_band = "A good stay, with caveats"
    else:
        so_band = "Mixed reviews"
    so_n_reviews = int((vg or {}).get("reviewCount") or 0)
    if o["firstHand"] and so_left is not None and so_right is not None:
        so_verdict = f"{so_band}."
        so_sub = f"Built from our filmed stay ({o['weights']['firstHand']}%)" + (
            (f" and {so_n_reviews:,} guest reviews" + (f" plus {len(scored_ed)} critic{'s' if len(scored_ed) != 1 else ''}" if o["critic100"] is not None else "")
             + f" ({100 - o['weights']['firstHand']}%).") if so_n_reviews else ".")
        so_gap_title, so_left_lbl, so_right_lbl = "Our score vs guests", "Us", "Guests"
    elif so_left is not None and so_right is not None:
        so_verdict = f"{so_band}."
        so_sub = f"Built from {so_n_reviews:,} guest reviews ({o['weights']['guests']}%) and {len(scored_ed)} published critic{'s' if len(scored_ed) != 1 else ''} ({o['weights']['critics']}%)."
        so_gap_title, so_left_lbl, so_right_lbl = "Critics vs guests", "Critics", "Guests"
    elif so_odds is not None:
        so_verdict = f"{so_band}, rated {o['guest100']}/100 by guests." if o.get("guest100") is not None else so_band + "."
        so_sub = (f"Built from {so_n_reviews:,} guest reviews." if so_n_reviews else "Built from guest scores combined.") + " No published critic score yet."
        so_gap_title = ""
        so_left_lbl = so_right_lbl = ""
    else:
        so_verdict = "Not enough reviews for a StayOdds score yet."
        so_sub = "We only show a score when there are 20+ guest reviews or a published critic score."
        so_gap_title = ""
        so_left_lbl = so_right_lbl = ""
    so_top = TOP_RANKS.get(h.get("id", ""))
    if so_top:
        so_verdict = so_verdict.rstrip(".") + f". {so_top}."
    elif so_alts and so_area.get("group"):
        so_verdict = so_verdict.rstrip(".") + f", but {so_area['group']} has better-rated options at this price."
    elif so_area.get("rank") == 1 and so_area.get("group"):
        so_verdict = so_verdict.rstrip(".") + f". Guests' top-rated hotel in {so_area['group']}."

    def _so_pos(v):  # place a 0-100 score on a 60-100 scale
        return max(0, min(100, round((float(v) - 60) / 40 * 100)))

    if so_gap_title:
        so_gap_txt = (f"{'+' if so_d > 0 else ''}{so_d} pts" if o["firstHand"] else
                      ("Level" if so_d == 0 else (f"Guests +{abs(so_d)} pts" if so_d < 0 else f"Critics +{so_d} pts")))
        lp, rp = _so_pos(so_left), _so_pos(so_right)
        why = ""
        if o["firstHand"] and h.get("scores"):
            low = [lbl for lbl, k in (("rooms", "rooms"), ("grounds", "grounds"), ("food", "food"), ("service", "service"), ("value", "value"))
                   if h["scores"].get(k) is not None and float(h["scores"][k]) < 4.5]
            if low and so_d < -5:
                why = f"We marked {', '.join(low[:-1]) + ' and ' + low[-1] if len(low) > 1 else low[0]} down a little. "
        if vg and vg.get("rating"):
            why += f"Guests rate it {vg['rating']}/{int(vg.get('scale', 10))} from {so_n_reviews:,} reviews."
        if not o["firstHand"] and pc:
            why = f"{pc.get('sourceName')} scored it {pc.get('rawScore') or str(o['critic100']) + '/100'}. " + why
        so_gap_html = (
            f'<div class="so2-gap"><div class="so2-gap-head"><span>{esc(so_gap_title)}</span><b>{esc(so_gap_txt)}</b></div>'
            f'<div class="so2-gap-track">'
            f'<i class="so2-dot is-a" style="left:{lp}%"></i><em class="so2-lbl is-a" style="left:{lp}%">{esc(so_left_lbl)} {so_left}</em>'
            f'<i class="so2-dot is-b" style="left:{rp}%"></i><em class="so2-lbl is-b" style="left:{rp}%">{esc(so_right_lbl)} {so_right}</em>'
            f'</div><div class="so2-gap-scale"><span>60</span><span>100</span></div>'
            f'<p>{esc(why.strip())}</p></div>'
        )
    else:
        so_gap_html = ""

    so_gap_photo = ""
    if so_gap_title and so_left is not None and so_right is not None:
        _gm = round(float(so_right) - float(so_left))  # guests minus us/critics
        _vs = "our stay" if o["firstHand"] else "critics"
        _big = "Guests agree" if abs(_gm) <= 3 else f"Guests {'+' if _gm > 0 else '−'}{abs(_gm)}"
        _tone = "is-eq" if abs(_gm) <= 3 else ("is-up" if _gm > 0 else "is-down")
        so_gap_photo = (f'<div class="so3-gap {_tone}" title="StayOdds Gap: how far guests are from {_vs}">'
                        f'<b>{esc(_big)}</b>'
                        f'<span class="so3-gap-l">{"Our stay" if o["firstHand"] else "Critics"} {round(float(so_left))} · Guests {round(float(so_right))}</span></div>')

    so_ring = (
        f'<div class="so2-ring">'
        f'<div><b>{so_odds}%</b><span>StayOdds</span></div></div>' if so_odds is not None else
        '<div class="so2-ring"><div><b>—</b><span>StayOdds</span></div></div>'
    )
    price_bits = ""
    if (h.get("priceSnapshot") or {}).get("nightlyGbp"):
        price_bits = f" · from £{int(h['priceSnapshot']['nightlyGbp']):,}"

    # ShareCard info pills right under the hotel name — every pill clicks straight to its detail section
    _spills: list[str] = []
    if vg and vg.get("rating"):
        _spills.append(
            f'<a class="so2-spill is-guest" href="#more-reviews" title="Read guest reviews &amp; sources">'
            f'<b>&#9733; {vg["rating"]:g}/{int(vg.get("scale", 10))}</b>'
            f'<span>{so_n_reviews:,} guests</span></a>'
        )
    if o["firstHand"] and o.get("personalScore25") is not None:
        _spills.append(
            f'<a class="so2-spill is-ours" href="#full-details" title="See our filmed stay scorecard">'
            f'<b>{fmt_score_num(o["personalScore25"])}/{o["personalScoreMax"]}</b>'
            f'<span>Our stay</span></a>'
        )
    elif o.get("critic100") is not None and scored_ed:
        _pc0 = scored_ed[0]
        _spills.append(
            f'<a class="so2-spill" href="#full-details" title="See critic scores &amp; breakdown">'
            f'<b>{esc(_pc0.get("rawScore") or str(o["critic100"]) + "/100")}</b>'
            f'<span>{esc(_pc0.get("sourceName") or "Critics")}</span></a>'
        )
    if so_area.get("rank") and so_area.get("of") and so_area.get("group"):
        _spills.append(
            f'<a class="so2-spill" href="#guest-rank" title="See how guests rank it nearby">'
            f'<b>#{int(so_area["rank"])} of {int(so_area["of"])}</b>'
            f'<span>in {esc(so_area["group"])}</span></a>'
        )
    if best_months_lbl:
        _spills.append(
            f'<a class="so2-spill" href="#before-book" title="See best months &amp; room tips">'
            f'<b>&#9728; {esc(best_months_lbl)}</b>'
            f'<span>Best weather</span></a>'
        )
    if price_summary_str:
        _spills.append(
            f'<a class="so2-spill" href="#so2-dates" title="Check live rates for your dates">'
            f'<b>{esc(price_summary_str)}</b>'
            f'<span>Live dates</span></a>'
        )
    if o["awards"]:
        _a0 = o["awards"][0]["shortLabel"]
        _a_extra = f" +{len(o['awards']) - 1}" if len(o["awards"]) > 1 else ""
        _a_href = o["awards"][0].get("listHref")
        _spills.append(
            (f'<a class="so2-spill is-award" href="{esc(_a_href)}" title="{esc(o["awards"][0]["label"])}: see the list">'
             if _a_href else
             f'<a class="so2-spill is-award" href="#more-reviews" data-open-tab="reviews" title="See official awards &amp; critic links">')
            + f'<b>{ICO_TROPHY} {esc(_a0)}{esc(_a_extra)}</b></a>'
        )
    if o["ytReviews"] or review_href:
        _vn = (1 if review_href else 0) + len(o["ytReviews"])
        _spills.append(
            f'<a class="so2-spill is-video" href="#more-reviews" data-open-tab="reviews" title="Watch video reviews">'
            f'<b>&#9654; {_vn} video review{"s" if _vn != 1 else ""}</b></a>'
        )
    so_share_pills_html = (
        '<div class="so2-share-pills" aria-label="Quick hotel facts — tap any pill for full breakdown">'
        + "".join(_spills)
        + '</div>'
    ) if _spills else ""

    _wh_id = WHATAHOTEL_IDS.get(slug)
    perks_btn_html = ""
    if _wh_id:
        import datetime as _dtm
        _d0 = _dtm.date.today() + _dtm.timedelta(days=60)
        _wh_href = (f"https://www.whatahotel.com/booking/showRates.cfm?hotelID={int(_wh_id)}&amp;guests=2"
                    f"&amp;checkIn={_d0.isoformat()}&amp;checkOut={(_d0 + _dtm.timedelta(days=1)).isoformat()}&amp;referCode=uncharted")
        perks_btn_html = (
            f'<a class="so2-btn-perks" id="detailPerksBtn" data-wh-id="{int(_wh_id)}" data-wh-name="{esc(WHATAHOTEL_NAMES.get(slug) or h["name"])}" '
            f'data-wh-city="{esc((h.get("location") or "").split(",")[0].strip())}" data-wh-loc="{esc(h.get("location") or "")}" href="{_wh_href}" target="_blank" '
            f'rel="sponsored noopener noreferrer" title="Book through WhataHotel! for free extra perks; WhataHotel! says you still earn the hotel loyalty points">'
            f'VIP perks rate &nearr;</a>'
            '<p class="so2-perks-note">The VIP perks rate adds extras like breakfast and hotel credit. '
            '<a href="#so2-dates">Compare both for your dates</a> · <a href="/perks/">All hotels with perks</a></p>'
        )
    so_hero_html = f"""
          <div class="so2-score"><div class="so2-verdict"><strong>{esc(so_verdict)}</strong><span>{esc(so_sub)}</span></div></div>
          <div class="so2-actions{" has-perks" if _wh_id else ""}">
            {perks_btn_html}
            <a class="so2-btn-price" id="detailPrimaryBookingBtn" data-base-url="{esc(h['bookingUrl'])}" href="{esc(tp_wrap(h['bookingUrl']))}" target="_blank" rel="{primary_book_rel}"{' data-quiet="1"' if _wh_id else ""}>{"Standard rate" if _wh_id else "Check live prices"}{price_bits} &nearr;</a>
            <div class="so2-actions-secondary">
              {yt_watch_btn(h, "Watch " + ("Short" if h.get("coverageType") == "Short Tour" else "review"), "btn btn-outline btn-yt-hero") if review_href else ""}
              <details class="so3-more"><summary class="btn btn-outline" aria-label="More actions">More <span aria-hidden="true">&#8943;</span></summary>
                <div class="so3-menu" role="menu">
                  <button type="button" class="so3-mi shortlist-btn" role="menuitem" data-shortlist-id="{esc(slug)}" data-resort-name="{esc(h['name'])}" aria-pressed="false">&#9825; Save</button>
                  <a class="so3-mi" role="menuitem" href="../../compare/?a={esc(slug)}">Compare</a>
                  <button type="button" class="so3-mi" role="menuitem" id="shareHotelCardBtn">{ICO_CAM} Share Card</button>
                  <a class="so3-mi" role="menuitem" href="/insights/">&#128202; Insights</a>
                </div>
              </details>
            </div>
          </div>"""

    perks_row_html = (
        '<div class="so2-rate-card is-vip" id="whLive"><div class="so2-rate-kicker">VIP perks rate</div>'
        '<details class="so2-rate-more"><summary>What is included</summary><div class="so2-rate-sub">Through our partner WhataHotel!: usually breakfast for two, a hotel credit and an upgrade if available</div><div class="so2-rate-sub" id="whLiveMore"></div></details>'
        '<div class="so2-rate-val" id="whLiveTxt">Checking the VIP perks rate for your dates…</div>'
        '<button type="button" class="so2-btn-perks" id="whLiveBtn" hidden>Check VIP perks rate</button>'
        f'<a class="so2-btn-perks" id="whLiveBook" href="{_wh_href}" target="_blank" rel="sponsored noopener noreferrer" hidden>Book VIP perks rate &nearr;</a></div>'
    ) if _wh_id else ""
    so_dates_html = f"""
          <section class="so2-dates" id="so2-dates" aria-label="Choose your dates">
            <div class="so2-dates-head"><strong>When are you going?</strong><span id="soDatesPicked"></span></div>
            <div class="so2-quick" id="soQuickDates" role="group" aria-label="Quick dates"></div>
            <a class="so2-hol-link" href="../../holidays/">See our top hotels for the holidays &rarr;</a>
            <div class="date-rate-bar" id="detailDateRateBar">
              <div class="date-rate-inputs">
                <label><span>Check-in</span><input type="date" id="detailCheckin" /></label>
                <label><span>Check-out</span><input type="date" id="detailCheckout" /></label>
                <label><span>Guests</span>
                  <select id="detailAdults"><option value="1">1 Adult</option><option value="2" selected>2 Adults</option><option value="3">3 Adults</option><option value="4">4 Adults</option></select>
                </label>
                <button type="button" class="{live_btn_cls}" id="detailLiveRateBtn" data-nuitee-id="{esc(h.get("nuiteeHotelId") or "")}">Check live rates</button>
              </div>
            </div>
            <div class="so2-rate-compare{' has-perks is-vip-only' if perks_row_html else ''}" id="soRateCompare">
              {perks_row_html}
              {'<details class="so2-std-more" id="soStdMore"><summary><span id="soStdSum">Standard rate, room only</span></summary>' if perks_row_html else ''}
              <div class="so2-rate-card is-std" id="soStdCard">
                <div class="so2-rate-kicker">Standard rate</div>
                <details class="so2-rate-more"><summary>What is included</summary><div class="so2-rate-sub">Room only, booked on Booking.com or our partner sites</div></details>
                <div class="date-rate-status" id="detailLiveRateStatus">
                  {f"Indicative: <strong>{esc(h['priceSnapshot']['label'])}</strong>" if h.get("priceSnapshot") else date_hint}
                </div>
                <a class="so2-btn-price so2-rate-book" id="detailStdBook" href="{esc(tp_wrap(h['bookingUrl']))}" target="_blank" rel="{primary_book_rel}" onclick="var b=document.getElementById('detailPrimaryBookingBtn');if(b)this.href=b.href;">Book standard rate &nearr;</a>
              </div>
              {'</details>' if perks_row_html else ''}
            </div>
          </section>
          <section id="soScout" aria-label="Rate Scout: cheapest dates" data-nid="{esc(h.get("nuiteeHotelId") or "")}" data-wh-id="{int(_wh_id) if _wh_id else ""}" data-wh-name="{esc(WHATAHOTEL_NAMES.get(slug) or h["name"])}" data-wh-loc="{esc(", ".join(x for x in [h.get("location") or "", h.get("country") or ""] if x))}"></section>
{tp_wrap_html(DETAIL_OTA_STRIP)}"""

    # Extra dining / press distinctions (only if not already covered by top ShareCard pills)
    _chips = []
    for _r in (h.get("dining") or [])[:2]:
        _rurl = str(_r.get("url") or "")
        if not _rurl or "isthewaterfree.com" in _rurl.lower():
            _chips.append(f'<span class="so2-chip is-award">{esc(_r["name"])} · {esc(_r["distinction"])}</span>')
        else:
            _chips.append(f'<a class="so2-chip is-award" href="{esc(_rurl)}" target="_blank" rel="noopener noreferrer">{esc(_r["name"])} · {esc(_r["distinction"])}</a>')
    _known = " ".join(a["label"] for a in o["awards"]).lower()
    _itwf_crit = [c for c in ((h.get("itwf") or {}).get("critics") or [])
                  if re.search(r"cond[eé] nast|travel \+ leisure|gault|la liste", c, re.I)
                  and not (re.search(r"la liste", c, re.I) and "laliste" in _known)]
    for _c in _itwf_crit[:2]:
        _chips.append(f'<span class="so2-chip is-award">{ICO_TROPHY} {esc(_c)}</span>')
    so_highlights_html = (
        '<section class="so2-highlights" aria-label="Dining and press distinctions"><span class="so2-hl-label">Also noted</span>'
        + "".join(_chips) + "</section>"
    ) if _chips else ""
    _rev_count = (1 if review_href else 0) + len(o["ytReviews"]) + len(o["awards"]) + len(o["editorial"])

    # Apple-style grouped lists (5 Dec 2026, same order as the app): scores first, each source with a bar and its count
    def _bar_row(label, pct, value, note="", faded=False, href=""):
        pct = max(0, min(100, round(pct)))
        lab = (f'<a href="{esc(href)}" target="_blank" rel="noopener">{esc(label)} &nearr;</a>' if href else esc(label))
        return (f'<div class="so3-row{" is-faded" if faded else ""}"><span class="so3-lab">{lab}</span>'
                f'<span class="so3-track"><i style="width:{pct}%"></i></span>'
                f'<span class="so3-val"><b>{value}</b>{f"<small>{note}</small>" if note else ""}</span></div>')

    def _group(title, sub, body, gid=""):
        return (f'<section class="so3-group"{f" id={chr(34)}{gid}{chr(34)}" if gid else ""}><div class="so3-head"><h2>{title}</h2>'
                f'{f"<p>{sub}</p>" if sub else ""}</div><div class="so3-list">{body}</div></section>')

    ours_group = ""
    if o["firstHand"] and o.get("personalScore25") is not None:
        ours_group = _group("Our stay", f'{fmt_score_num(o["personalScore25"])}/{o["personalScoreMax"]} from our filmed stay',
                            f'<div class="detail-bars so3-pad">{scores_html}</div>', "our-stay")
    elif o["visited"]:
        ours_group = _group("Our stay", "We filmed it", '<p class="so3-text">We reviewed this stay on video without a numeric '
                            'scorecard. We never add numbers afterwards.</p>', "our-stay")
    if vg and vg.get("rating"):
        # Oliver's design "E" (5 Dec 2026, same as the app): the guest % with an agreement strip of site logos,
        # then one tile per site with its logo, score and review count. No bars, no rings.
        _sites = [dict(sp, faded=False) for sp in (vg.get("sources") or [])] + [dict(sp, faded=True) for sp in (vg.get("listed") or [])]
        guest_group = _group("Guests", f'From {so_n_reviews:,} reviews'
                             f'{", combined by number of reviews" if len(vg.get("sources") or []) > 1 else ""}',
                             _guest_ratings_e(_sites, vg.get("normalized100")), "guest-scores")
    else:
        _few = TRIPADVISOR_FEW.get(slug)
        _rows = (_bar_row("Tripadvisor", float(_few["rating"]) / 5 * 100, f'{float(_few["rating"]):g}/5',
                          f'{int(_few["reviewCount"]):,} reviews · not counted: under 20 reviews', faded=True, href=_few.get("url") or "")
                 if _few else "")
        guest_group = _group("Guests", "Not enough reviews. We show a guest score only from 20+ reviews.", _rows, "guest-scores")
    so_voices_html = (ours_group + guest_group) if o["firstHand"] else (guest_group + ours_group)

    # the wall of scores, as in the app (28 Dec 2026): ours first in orange, critics near-black, each award in its owner's colours
    def _tile(cls, big, title, sub="", href="", logo="", alt=""):
        n, _, of = str(big).partition("/")
        head = f'<span class="so-tl">{logo}</span>' if logo else ""
        inner = (f'<span class="so-tb">{esc(n)}{f"<small>/{esc(of)}</small>" if of else ""}</span>{head}'
                 f'<span class="so-tx"><b>{esc(title)}</b>{f"<i>{esc(sub)}</i>" if sub else ""}</span>')
        attrs = f'class="so-t {cls}"' + (f' aria-label="{esc(alt)}"' if alt else "")
        out = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        return f'<a {attrs} href="{esc(href)}"{out}>{inner}</a>' if href else f'<div {attrs}>{inner}</div>'

    _wall = []
    if o["firstHand"] and o.get("personalScore25") is not None:
        _wall.append(_tile("is-ours", f'{fmt_score_num(o["personalScore25"])}/{o["personalScoreMax"]}', "Our filmed stay", "Watch the film" if review_href else "",
                           href=review_href, logo='<img class="so-mark" src="/assets/stayodds-logo.png?v=5" alt="" width="44" height="44">'))
    _shown = one_per_award(o["awards"])
    for a in _shown:
        _wall.append(_award_tile(a, _tile))
    for e in without_award_repeats(scored_ed, _shown):
        _raw = str(e.get("rawScore") or "")
        _m = re.match(r"\s*([\d.]+/\d+)\s*(?:\((.+)\))?", _raw)
        _wall.append(_tile("is-critic", _m.group(1) if _m else f'{e["normalized100"]}/100', e["sourceName"], (_m.group(2) or "") if _m else "", href=e.get("sourceUrl") or ""))
    _wall = no_lone_tile(_wall)
    so_critics_html = (f'<section class="so-wall-sec" id="critics"><h2 class="so2-h2">Critics &amp; awards</h2><div class="so-wall">{"".join(_wall)}</div></section>'
                       if _wall else "")

    so_love_html = ""
    if h.get("standout") or h.get("watchOut"):
        so_love_html = _group("Key takeaways", "", (
            f'<div class="so3-take is-love"><h3>Why guests love it</h3><p>{esc(re.sub(r"\s+[—–]\s+", ", ", h.get("standout")))}</p></div>' if h.get("standout") else "") + (
            f'<div class="so3-take is-know"><h3>Know before you book</h3><p>{esc(re.sub(r"\s+[—–]\s+", ", ", h.get("watchOut")))}</p></div>' if h.get("watchOut") else ""), "takeaways")
    so_more_facts = ""
    if facts_html or red_flags_html or ps_has:
        so_more_facts = (f'<details class="so2-more"><summary>Hotel facts &amp; property status</summary>'
                         f'{f"<div class=\'key-facts-grid\'>{facts_html}</div>" if facts_html else ""}'
                         f'{f"<div class=\'key-facts-flags\'>{red_flags_html}</div>" if red_flags_html else ""}'
                         f'{property_status_html if ps_has else ""}</details>')

    _hero_src = hero_big or (img_src if img_src.startswith("http") else "/" + img_src.lstrip("./").lstrip("/"))
    _hero_strip = so_photo_strip(h, raw_thumb, _hero_src)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light only" />
  <link rel="icon" type="image/svg+xml" href="../../assets/stayodds-favicon.svg?v=5" />
  <link rel="icon" type="image/png" sizes="32x32" href="../../assets/stayodds-favicon-32.png?v=5" />
  <link rel="shortcut icon" href="../../favicon.ico?v=5" />
  <link rel="apple-touch-icon" sizes="180x180" href="../../assets/stayodds-apple-touch-icon.png?v=5" />
  <meta name="google-adsense-account" content="ca-pub-4618281487216833" />
  {'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4618281487216833" crossorigin="anonymous"></script>' if h.get("visitedByUs") else ''}
  <title>{esc(title_text)}</title>
  <meta name="description" content="{esc(meta_desc)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{esc(title_text)}" />
  <meta property="og:description" content="{esc(meta_desc)}" />
  <meta property="og:image" content="{esc(img_abs)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" media="print" onload="this.media='all'" />
  <noscript><link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" /></noscript>
  <script>if(window.self!==window.top||location.search.includes("embed=1"))document.documentElement.classList.add("is-embedded");</script>
  <style>.site-header{{background:#071323!important;}}html.is-embedded .site-header,html.is-embedded .site-footer,html.is-embedded .hub-back-link{{display:none!important;}}</style>
  <link rel="stylesheet" href="../../assets/styles.min.css?v=48" />
  <link rel="stylesheet" href="../../assets/stayodds-hotel.css?v=27" />
  <script data-goatcounter="https://stayodds.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
  <script type="text/javascript">
      (function(c,l,a,r,i,t,y){{
          c[a]=c[a]||function(){{(c[a].q=c[a].q||[]).push(arguments)}};
          t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;
          y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
      }})(window, document, "clarity", "script", "zhmuw1amoy");
  </script>
  <script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
    (function () {{
        var script = document.createElement("script");
        script.async = 1;
        script.setAttribute("data-cmp-ab","2");
        script.src = 'https://emrld.ltd/NjA0NzQ3.js?t=604747';
        document.head.appendChild(script);
    }})();
  </script>
</head>
<body class="stayodds-warm-canvas">
{chrome_header("../../")}

  <main class="has-top-band">
    <div class="detail-top-band" aria-hidden="true"></div>
    <div class="container">
      <div class="detail-breadcrumb">
        <a id="crumbAllLink" href="../../compare/">&larr; All StayOdds Hotels</a>
        <span>/</span>
        <a id="crumbRegionLink" href="../../compare/?region={region_q}">{esc(h['region'])}</a>
        <span>/</span>
        <strong>{esc(h['name'])}</strong>
        <a id="crumbAltViewLink" href="../../hotels/?region={region_q}" style="margin-left:auto;font-size:12.5px;font-weight:600;color:var(--accent);white-space:nowrap;">{ICO_PIN} {esc(h['region'])} Map &rarr;</a>
      </div>

      <section class="detail-hero">
        <div class="detail-hero-media"{f' style="max-width:{hero_max}px"' if hero_max else ''}>
          <div class="yt-stage"{' data-yt-host' if h.get('videoId') else ''}>
            <img {hero_attrs} alt="{esc(h['name'])}" fetchpriority="high" decoding="async" />
            {yt_overlay(h, inline=True)}
          </div>
          {f'<a class="sh-tier" href="/lists/{"recommended" if _tier == "ours" else "stayodds-gold"}/">{score_mark(_tier, 34, True)}<span>{TIER_NAMES[_tier]}</span></a>' if _tier else ''}
          {_hero_strip}
          <div class="sh-over">
            <div class="sh-name">
              {(lambda lg: f'<span class="{logo_plate(lg[0])}"><img src="../..{esc(lg[0])}" alt="{esc(lg[1])}" title="{esc(lg[1])}" /></span>' if lg else '')(logo_for_hotel(h.get("brand"), h.get("id"), h.get("name") or ""))}
              <h1 class="detail-title">{esc(h['name'])}</h1>
              <p class="sh-where">{esc(h['location'])}, {esc(h['country'])}</p>
            </div>
            <div class="pt-plate sh-plate">{so_ring}{so_gap_photo}</div>
          </div>
        </div>
        <div class="detail-hero-body">
          {f'<div class="detail-hero-badges"><span class="tag {ps_tag_cls}">{esc(ps_badge_lbl)}</span></div>' if ps_box_cls in ('is-danger', 'is-warn') else ''}
          {(f'<p class="photo-credit" style="font-size:11.5px;color:var(--ink-muted,#76736c);margin:6px 2px 0;"><a href="{esc(h["photoCredit"]["url"])}" target="_blank" rel="noopener" style="color:inherit;">{esc(h["photoCredit"]["text"])}</a></p>') if h.get("photoCredit") else ""}
          {so_hero_html}
          {so_highlights_html}
        </div>
      </section>
      {hero_tiles(h, o, vg, raw_thumb, _hero_src)}
      {_in_brief_html(h, o, gr, price_medians, best_months_lbl, best_months_reason)}
      {so_critics_html}
      <div class="so3-stack">{so_voices_html}{so_love_html}</div>
      {so_dates_html}
      <div id="full-details" style="scroll-margin-top:84px"></div>

      {f'''<section class="detail-section" id="guest-rank">
        <div class="key-facts-panel">
          <h2 class="section-title" style="font-size:20px;margin:0 0 4px">How Guests Rank It</h2>
          <p class="section-subtitle" style="margin:0">Where this hotel's guest score sits against other StayOdds hotels nearby, and against hotels charging a similar price: are guests getting what they pay for? Left is the best-rated hotel, right the lowest.</p>
          {rank_html}
        </div>
      </section>''' if rank_html else ''}

      <section class="so2-section" id="before-book"><h2 class="so2-h2">Before you book</h2>{trip_context_html}{so_more_facts}</section>

      {f"""<section class="so2-section so-around" id="soAround" data-id="{esc(h['id'])}" data-name="{esc(h['name'])}" data-location="{esc(h.get('location') or '')}" data-country="{esc(h.get('country') or '')}" data-lat="{h['lat']}" data-lng="{h['lng']}" hidden></section>""" if h.get('lat') and h.get('lng') else ''}
      <section class="so2-tabs" data-so2-tabs id="more-reviews">
        <div class="so2-tablist" role="tablist">
          <button type="button" role="tab" aria-selected="true" data-tab="comments">Guest comments</button>
          <button type="button" role="tab" aria-selected="false" data-tab="reviews">Reviews, awards &amp; videos{f' <span class="so2-count">{_rev_count}</span>' if _rev_count else ''}</button>
          <button type="button" role="tab" aria-selected="false" data-tab="nearby">Compare nearby</button>
          <button type="button" role="tab" aria-selected="false" data-tab="score">How the score works</button>
        </div>
      <div class="so2-panel" data-panel="score" hidden>
      <details class="stayodds-explainer" open><summary><span>How is this StayOdds % calculated?</span></summary><div class="stayodds-explainer-body"><div class="stayodds-explainer-eq" id="stayOddsEquation">{esc(equation_text)}</div><ul class="stayodds-explainer-list"><li><strong>Hotels we stayed at:</strong> 70% our filmed stay + 30% guest &amp; critic consensus.</li><li><strong>Other hotels:</strong> 35% published critics + 65% guest reviews when both exist, otherwise the one source.</li><li><strong>No made-up numbers:</strong> awards and comment-only reviews are linked, never converted into points.</li></ul></div></details>
      <section class="detail-section" id="score-sources">
        <div class="detail-two-col">
          <div class="detail-panel">
            <div class="detail-panel-head">
              <h3>StayOdds Weighting</h3>
              <span class="tag">{esc(o['scoreTrackLabel'])}</span>
            </div>
            <p class="detail-panel-sub" id="weightFormulaSub">{esc(o['formula'])}</p>
            <div class="formula-grid" style="margin-top:14px; grid-template-columns: repeat(3, 1fr);">
              <div class="formula-step"><span class="formula-weight" id="weightFirstHandPct">{o['weights']['firstHand']}%</span><strong>{f"{o['personalScoreLabel'].replace(' ', '')} → {o['ours100']}%" if (o['ours100'] is not None and o.get('personalScoreLabel')) else (f"{o['ours100']}%" if o['ours100'] is not None else "—")}</strong><small>Uncharted Stay</small></div>
              <div class="formula-step"><span class="formula-weight" id="weightCriticsPct">{o['weights']['critics']}%</span><strong>{f"{o['critic100']}%" if o['critic100'] is not None else ("Unverified" if unverified_ed else "—")}</strong><small>Published Critics</small></div>
              <div class="formula-step"><span class="formula-weight" id="weightGuestsPct">{o['weights']['guests']}%</span><strong id="weightGuestVal">{f"{o['guest100']}%" if o['guest100'] is not None else "Live…"}</strong><small>Guest Reviews</small></div>
            </div>
            {unverified_transparency_html}
          </div>

          <div class="detail-panel">
            <div class="detail-panel-head">
              <h3>My Uncharted Scorecard</h3>
              <span class="tag {'tag-accent' if o['firstHand'] else 'tag-slate'}">{f"{o['personalScoreLabel']} Total" if (o['firstHand'] and o.get('personalScoreLabel')) else o['tierLabel']}</span>
            </div>
            {f'<div class="detail-bars" style="margin-top:12px;">{scores_html}</div>' if scores_html else ('<p class="detail-panel-sub" style="margin-top:12px;">We filmed and reviewed this stay qualitatively in our video without assigning a numeric scorecard — we never invent numbers after the fact. Watch our full video review above for our honest take.</p>' if o['visited'] else '<p class="detail-panel-sub" style="margin-top:12px;">We have not scored a personal stay here yet. Once we stay and publish a scored review, our Uncharted Scorecard will appear here.</p>')}
          </div>
        </div>
      </section>

      </div>
      <div class="so2-panel" data-panel="reviews" hidden>
      <section class="detail-section">
        <div class="detail-two-col">
          <div class="detail-panel">
            <div class="detail-panel-head">
              <h3>Official Awards &amp; Editorial Ratings</h3>
              <span class="tag">{len(o['awards']) + len(o['editorial'])} sourced</span>
            </div>
            <div class="channel-breakdown-list" style="margin-top:12px;">
              {awards_html + editorial_html if (awards_html or editorial_html) else '<p class="detail-panel-sub">No editorial reviews added yet — we only include awards and critic scores with a direct link to the published review.</p>'}
            </div>
          </div>
          <div class="detail-panel">
            <div class="detail-panel-head">
              <h3>Linked YouTube Video Reviews</h3>
              <span class="tag">{(1 if review_href else 0) + len(o['ytReviews'])} linked</span>
            </div>
            <div class="channel-breakdown-list" style="margin-top:12px;">
              {yt_html if yt_html else '<p class="detail-panel-sub">No video tours linked yet — we only feature full hotel walkthroughs we have personally checked.</p>'}
            </div>
          </div>
        </div>
      </section>

      </div>
      <div class="so2-panel" data-panel="comments">{voices_section_html(h)}</div>
      <div class="so2-panel" data-panel="nearby" hidden>
      <section class="detail-section" style="margin-bottom:24px;">
        <div class="section-header" style="margin-bottom:18px;flex-wrap:wrap;gap:12px;">
          <div>
            <h2 class="section-title">Compare Nearby Luxury Stays</h2>
            <p class="section-subtitle">Explore other personally curated properties in {esc(h['region'])}.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a class="btn btn-outline" id="nearbyMapLink" href="../../hotels/?region={region_q}">{ICO_PIN} All {esc(h['region'])} on Map &rarr;</a>
            <a class="btn btn-outline" id="nearbyListLink" href="../../compare/?region={region_q}">All {esc(h['region'])} in StayOdds &rarr;</a>
            <button type="button" class="so-request-btn" data-open-resort-request>+ Request a Resort</button>
          </div>
        </div>
        {rival_matchups_html}
        <div class="related-grid">{related_html}</div>
      </section>
      </div>
      </section>
    </div>
{chrome_partner_strip("../../")}  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div>
          <div class="footer-brand"><span class="stayodds-wordmark">StayOdds<span class="stayodds-dot">.</span></span> &bull; by The Uncharted Itinerary</div>
          <p class="footer-muted">Critics vs real guest reviews: luxury hotel comparisons with every source named.</p>
        </div>
        <div class="footer-links">
          <a href="../../compare/">StayOdds Directory</a>
          <a href="../../hotels/">Hotel Map</a>
          <a href="../../">Videos</a>
          <a href="../../links/">Deals &amp; Gear</a>
          <a href="../../about/">About</a>
          <a href="../../faq/">FAQ</a>
          <a href="../../contact/">Contact</a>
          <a href="../../privacy/">Privacy Policy</a>
          <button type="button" class="so-request-footer-link" data-open-resort-request>+ Request a Resort</button>
        </div>
      </div>
      <div class="footer-bottom">
        <span>&copy; {datetime.now().year} StayOdds &amp; The Uncharted Itinerary</span>
        <span>Disclosure: Booking &amp; gear links may earn an affiliate commission at no extra cost to you (<a href="../../privacy/" style="color:inherit;text-decoration:underline;">Privacy &amp; Ad Disclosure</a>).</span>
      </div>
    </div>
  </footer>

  <script src="../../assets/stayodds-feedback.js?v=4" defer></script>
  <script src="../../assets/stayodds-video.js?v=2" defer></script>
  <script src="../../assets/stayodds-price-watch.js?v=2" defer></script>
  <script src="../../assets/stayodds-rate-scout.js?v=2" defer></script>
  <script>
    document.querySelectorAll("[data-open-tab]").forEach(function (a) {{
      a.addEventListener("click", function (e) {{
        var t = document.querySelector('[data-so2-tabs] [data-tab="' + a.getAttribute("data-open-tab") + '"]');
        if (!t) return; e.preventDefault(); t.click();
        document.getElementById("more-reviews").scrollIntoView({{ behavior: "smooth", block: "start" }});
      }});
    }});
    document.querySelectorAll("[data-so2-tabs]").forEach(function (box) {{
      box.addEventListener("click", function (e) {{
        var b = e.target.closest("[data-tab]"); if (!b) return;
        box.querySelectorAll("[data-tab]").forEach(function (x) {{ x.setAttribute("aria-selected", x === b ? "true" : "false"); }});
        box.querySelectorAll("[data-panel]").forEach(function (p) {{ p.hidden = p.getAttribute("data-panel") !== b.getAttribute("data-tab"); }});
      }});
    }});
  </script>
  <script type="module">
    const pageRegion = {json.dumps(h['region'])};
    const qsParams = new URLSearchParams(window.location.search);
    const isEmbed = qsParams.get("embed") === "1";
    const fromMap = qsParams.get("from") === "map" || (document.referrer || "").includes("/hotels");
    const regionQ = encodeURIComponent(pageRegion);
    const embedSuffix = isEmbed ? "&embed=1" : "";
    const embedOnly = isEmbed ? "?embed=1" : "";

    const crumbAll = document.getElementById("crumbAllLink");
    const crumbRegion = document.getElementById("crumbRegionLink");
    const crumbAlt = document.getElementById("crumbAltViewLink");
    const nearbyMap = document.getElementById("nearbyMapLink");
    const nearbyList = document.getElementById("nearbyListLink");

    if (fromMap) {{
      if (crumbAll) {{
        crumbAll.href = "../../hotels/" + embedOnly;
        crumbAll.textContent = "← World Hotel Map";
      }}
      if (crumbRegion) {{
        crumbRegion.href = "../../hotels/?region=" + regionQ + embedSuffix;
      }}
      if (crumbAlt) {{
        crumbAlt.href = "../../compare/?region=" + regionQ + embedSuffix;
        crumbAlt.textContent = pageRegion + " in StayOdds →";
      }}
      document.getElementById("hubTabStayOdds")?.classList.remove("active");
      document.getElementById("hubTabStayOdds")?.removeAttribute("aria-current");
      document.getElementById("hubTabMap")?.classList.add("active");
      document.getElementById("hubTabMap")?.setAttribute("aria-current", "page");
      document.querySelectorAll('.related-grid a[href^="../"]').forEach((a) => {{
        const href = a.getAttribute("href") || "";
        if (!href.includes("?")) a.setAttribute("href", href + "?from=map" + embedSuffix);
      }});
    }} else if (isEmbed) {{
      if (crumbAll) crumbAll.href = "../../compare/?embed=1";
      if (crumbRegion) crumbRegion.href = "../../compare/?region=" + regionQ + "&embed=1";
      if (crumbAlt) crumbAlt.href = "../../hotels/?region=" + regionQ + "&embed=1";
    }}
    if (isEmbed) {{
      if (nearbyMap) nearbyMap.href = "../../hotels/?region=" + regionQ + "&embed=1";
      if (nearbyList) nearbyList.href = "../../compare/?region=" + regionQ + "&embed=1";
    }}

    // Date-aware outbound booking links + explicit on-demand live rate check
    const ciEl = document.getElementById("detailCheckin");
    const coEl = document.getElementById("detailCheckout");
    const adEl = document.getElementById("detailAdults");
    const bookBtn = document.getElementById("detailPrimaryBookingBtn");
    const rateBtn = document.getElementById("detailLiveRateBtn");
    const rateStatus = document.getElementById("detailLiveRateStatus");
    const hasPerks = !!document.getElementById("detailPerksBtn");
    const altRate = hasPerks ? "tap VIP perks rate above to check this stay on WhataHotel! (your dates are filled in)" : "click Check Live Rates on Booking.com above (your dates are already pre-filled)";

    const fmtDate = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
    const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
    const today = new Date(); today.setHours(0, 0, 0, 0);
    // Quick dates: the next upcoming occurrence of each, worked out from today
    function easterSunday(y) {{
      const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25),
        g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4,
        l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451), mo = Math.floor((h + l - 7 * m + 114) / 31);
      return new Date(y, mo - 1, ((h + l - 7 * m + 114) % 31) + 1);
    }}
    function nextOf(fn) {{ const y = today.getFullYear(); let r = fn(y); if (r[0] <= today) r = fn(y + 1); return r; }}
    const fri = addDays(today, ((5 - today.getDay() + 7) % 7) || 7);
    // Lunar New Year follows the moon, so its days are looked up; a holiday that has just gone stays away until it is within 300 days
    const MOON = {{ 2027: [1, 6], 2028: [0, 26], 2029: [1, 13], 2030: [1, 3], 2031: [0, 23] }};
    const moon = () => {{ for (const y of [today.getFullYear(), today.getFullYear() + 1]) {{ const m = MOON[y]; if (!m) continue; const d = new Date(y, m[0], m[1]); if (addDays(d, -1) > today) return [addDays(d, -1), addDays(d, 2)]; }} return [addDays(today, 9999), addDays(today, 9999)]; }};
    const QUICK = [
      {{ key: "weekend", label: (fri - today) <= 5 * 86400000 ? "This weekend" : "Next weekend", range: [fri, addDays(fri, 2)] }},
      {{ key: "christmas", label: "Christmas", range: nextOf((y) => [new Date(y, 11, 23), new Date(y, 11, 27)]) }},
      {{ key: "newyear", label: "New Year", range: nextOf((y) => [new Date(y, 11, 30), new Date(y + 1, 0, 2)]) }},
      {{ key: "lunar", label: "Lunar New Year", range: moon() }},
      {{ key: "valentines", label: "Valentine's", range: nextOf((y) => [new Date(y, 1, 13), new Date(y, 1, 15)]) }},
      {{ key: "easter", label: "Easter", range: nextOf((y) => {{ const e = easterSunday(y); return [addDays(e, -2), addDays(e, 2)]; }}) }},
      {{ key: "summer", label: "Summer week", range: nextOf((y) => [new Date(y, 7, 1), new Date(y, 7, 8)]) }},
    ].filter((q) => q.range[0] <= addDays(today, 300));
    const shortD = (d) => d.toLocaleDateString("en-GB", {{ day: "numeric", month: "short" }});
    const quickWrap = document.getElementById("soQuickDates");
    const pickedEl = document.getElementById("soDatesPicked");
    const nights = (a, b) => Math.round((new Date(b) - new Date(a)) / 86400000);
    function markPicked() {{
      const ci = ciEl?.value, co = coEl?.value;
      quickWrap?.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.ci === ci && b.dataset.co === co)));
      if (pickedEl) pickedEl.textContent = ci && co && co > ci ? `${{shortD(new Date(ci + "T12:00"))}} – ${{shortD(new Date(co + "T12:00"))}} · ${{nights(ci, co)}} night${{nights(ci, co) === 1 ? "" : "s"}}` : "";
      if (bookBtn && ci && co && co > ci) {{
        const priceTxt = bookBtn.dataset.label || (bookBtn.dataset.label = bookBtn.textContent.replace(/\s*↗\s*$/, ""));
        bookBtn.textContent = `${{document.getElementById("detailPerksBtn") ? "Standard rate" : "Check prices"}} · ${{shortD(new Date(ci + "T12:00"))}}–${{shortD(new Date(co + "T12:00"))}} ↗`;
        bookBtn.title = priceTxt;
      }}
      try {{ localStorage.setItem("so_dates", JSON.stringify({{ ci, co, ad: adEl?.value || "2" }})); }} catch (_) {{}}
    }}
    QUICK.forEach((q) => {{
      if (!quickWrap) return;
      const b = document.createElement("button");
      b.type = "button"; b.className = "so2-qd";
      b.dataset.ci = fmtDate(q.range[0]); b.dataset.co = fmtDate(q.range[1]); b.dataset.key = q.key;
      b.innerHTML = `<b>${{q.label}}</b><span>${{shortD(q.range[0])}} – ${{shortD(q.range[1])}}</span>`;
      b.addEventListener("click", () => {{
        ciEl.value = b.dataset.ci; coEl.value = b.dataset.co;
        updateDatedBookingLink(); markPicked();
        if (rateBtn && rateBtn.getAttribute("data-nuitee-id")) rateBtn.click();
      }});
      quickWrap.appendChild(b);
    }});
    let saved = null;
    try {{ saved = JSON.parse(localStorage.getItem("so_dates") || "null"); }} catch (_) {{}}
    if (saved && !(saved.ci > fmtDate(today))) saved = null;
    const whenQ = QUICK.find((q) => q.key === qsParams.get("when"));
    const defCi = addDays(today, 45), defCo = addDays(today, 47);
    if (ciEl && !ciEl.value) ciEl.value = qsParams.get("checkin") || (whenQ && fmtDate(whenQ.range[0])) || saved?.ci || fmtDate(defCi);
    if (coEl && !coEl.value) coEl.value = qsParams.get("checkout") || (whenQ && fmtDate(whenQ.range[1])) || saved?.co || fmtDate(defCo);
    if (adEl && (qsParams.get("adults") || saved?.ad)) adEl.value = qsParams.get("adults") || saved.ad;

    // Live WhataHotel! perks price: only after the visitor asks (button), then it follows their dates.
    // Small answers (about 1 KB) from our Supabase function, cached 30 minutes, to keep egress tiny.
    // Oliver 10 Dec 2026, same rule as the app: the VIP perks rate leads. When it costs the same as or less than the
    // standard rate (within £4) both sit side by side; otherwise, or until both prices are known, VIP shows alone and
    // the standard rate waits in a drop-down underneath with its price.
    // affiliate tracking for the dated Booking.com link (same pattern as tp_wrap in the build)
    const TP = {json.dumps(TP_PROGRAMS)};
    function soTp(url) {{
      try {{
        const host = new URL(url).hostname;
        const key = /booking\.com/.test(host) ? "booking" : /agoda\.com/.test(host) ? "agoda" : /expedia\./.test(host) ? "expedia" : /hotels\.com/.test(host) ? "hotels" : /trip\.com/.test(host) ? "trip" : "";
        const pr = TP[key];
        return pr ? `https://tp.media/r?marker=${{pr.marker}}&trs=${{pr.trs}}&p=${{pr.p}}&campaign_id=${{pr.campaign_id}}&u=${{encodeURIComponent(url)}}` : url;
      }} catch (_) {{ return url; }}
    }}
    window.__soArrange = function () {{
      const box = document.getElementById("soRateCompare"), card = document.getElementById("soStdCard");
      const more = document.getElementById("soStdMore"), sum = document.getElementById("soStdSum");
      if (!box || !card || !more) return;
      const p = window.__soPerksGBP, st = window.__soStdGBP;
      const side = p != null && st != null && st - p >= -4;
      box.classList.toggle("is-vip-only", !side);
      if (side && card.parentElement === more) box.appendChild(card);
      if (!side && card.parentElement !== more) more.appendChild(card);
      more.hidden = side;
      if (sum) sum.textContent = st != null ? `Standard rate, room only · £${{Math.round(st).toLocaleString("en-GB")}} total` : "Standard rate, room only";
      const heroStd = document.getElementById("detailPrimaryBookingBtn");
      if (heroStd && document.getElementById("detailPerksBtn")) {{
        heroStd.removeAttribute("data-quiet");
        heroStd.classList.toggle("is-quiet", !side);
        if (st != null && !side) heroStd.textContent = `Standard rate · £${{Math.round(st).toLocaleString("en-GB")}} ↗`;
      }}
    }};
    window.__whFetch = async function () {{
      const pb = document.getElementById("detailPerksBtn"), txt = document.getElementById("whLiveTxt");
      const btn = document.getElementById("whLiveBtn"), book = document.getElementById("whLiveBook");
      const ci = ciEl?.value || "", co = coEl?.value || "", ad = adEl?.value || "2";
      if (!pb || !txt || !(ci && co && co > ci)) return;
      txt.textContent = "Checking live perks prices…";
      try {{
        // WhataHotel! looks hotels up by name + a place. Our first location part is often a neighbourhood or island, so try the
        // other parts too (country first), and stop at the first one that returns rates (usually one call).
        const parts = String(pb.dataset.whLoc || pb.dataset.whCity || "").split(",").map((x) => x.trim()).filter(Boolean);
        const tries = Array.from(new Set(parts.length > 1 ? [...parts.slice(1).reverse(), parts[0]] : parts));
        let d = null;
        for (const place of tries.slice(0, 4)) {{
          const q = new URLSearchParams({{ id: pb.dataset.whId, name: pb.dataset.whName || "", city: place, checkin: ci, checkout: co, adults: ad }});
          const r = await fetch("https://yfupehkygkkccybefuam.supabase.co/functions/v1/whatahotel-rates?" + q.toString());
          d = r.ok ? await r.json() : null;
          if (d && d.rates && d.rates[0]) break;
        }}
        const best = d && d.rates && d.rates[0];
        if (!best) {{ window.__soPerksGBP = null; window.__soArrange(); txt.textContent = "No live perks rate came back for these dates. The perks button still opens WhataHotel! to check."; return; }}
        // WhataHotel! often quotes in US$ or €. The standard rate beside it is in £, so show the perks rate in £ too
        // (approximate, today's ECB rate from the free Frankfurter API) and keep what WhataHotel! charges small.
        const sym = {{ USD: "US$", EUR: "€", GBP: "£" }};
        const fmt = (c, n) => (sym[c] || (c + " ")) + Math.round(n).toLocaleString("en-GB");
        let gbp = null;
        if (best.currency && best.currency !== "GBP") {{
          try {{
            const fx = await fetch("https://api.frankfurter.dev/v1/latest?from=" + encodeURIComponent(best.currency) + "&to=GBP").then((r) => r.ok ? r.json() : null);
            const rate = fx && fx.rates && Number(fx.rates.GBP);
            if (rate > 0) gbp = best.total * rate;
          }} catch (_) {{}}
        }}
        const money = (n) => gbp != null ? "≈" + fmt("GBP", n === best.total ? gbp : n) : fmt(best.currency, n);
        const charged = gbp != null ? fmt(best.currency, best.total) : "";
        const perks = String(best.perks || "").replace(/(WhataHotel!\\s*)+/g, "WhataHotel! ").trim();
        const cxl = best.cancelBy ? new Date(best.cancelBy + "T12:00").toLocaleDateString("en-GB", {{ day: "numeric", month: "short" }}) : "";
        window.__soPerksGBP = gbp != null ? gbp : (best.currency === "GBP" ? Number(best.total) : null);
        window.__soArrange();
        pb.href = best.url;
        if (book) {{ book.href = best.url; book.hidden = false; book.textContent = `Book VIP perks rate · ${{money(best.total)}} ↗`; }}
        pb.textContent = `VIP perks rate · ${{money(best.total)}} total ↗`;
        if (btn) btn.hidden = true;
        txt.innerHTML = ""; const big = document.createElement("strong"); big.textContent = `${{money(best.total)}} total for your dates`; txt.appendChild(big); const more = document.getElementById("whLiveMore"); if (more) more.textContent = [best.room, perks ? "Includes: " + perks : "", cxl ? "Free cancellation until " + cxl : "", charged ? "A close guide at today's exchange rate: click through for the exact amount" : ""].filter(Boolean).join(". ") + ".";
      }} catch (_) {{ txt.textContent = "Live perks prices aren't available right now. The perks button still opens WhataHotel!."; }}
    }};
    document.getElementById("whLiveBtn")?.addEventListener("click", () => {{ window.__whLiveOn = true; window.__whFetch(); }});
    // live perks price loads by itself once the price box is on screen (one small call per visit)
    (() => {{
      const box = document.getElementById("whLive");
      if (!box) return;
      if (!("IntersectionObserver" in window)) {{ window.__whLiveOn = true; window.__whFetch(); return; }}
      const io = new IntersectionObserver((es) => {{
        if (es.some((e) => e.isIntersecting)) {{
          io.disconnect(); window.__whLiveOn = true;
          // the standard price comes too (one small call), so VIP and standard can be compared without a click
          const rb = document.getElementById("detailLiveRateBtn");
          if (rb && rb.getAttribute("data-nuitee-id")) rb.click(); else window.__whFetch();
        }}
      }}, {{ rootMargin: "200px" }});
      io.observe(box);
      const hero = document.getElementById("detailPerksBtn");
      if (hero) io.observe(hero);
    }})();
    document.getElementById("detailLiveRateBtn")?.addEventListener("click", () => {{ if (document.getElementById("whLive")) {{ window.__whLiveOn = true; window.__whFetch(); }} }});

    function updateDatedBookingLink() {{
      const perksBtn = document.getElementById("detailPerksBtn");
      if (perksBtn) {{
        let pci = ciEl?.value || "", pco = coEl?.value || "";
        if (!(pci && pco && pco > pci)) {{ const d0 = addDays(today, 60); pci = fmtDate(d0); pco = fmtDate(addDays(d0, 1)); }}
        perksBtn.href = `https://www.whatahotel.com/booking/showRates.cfm?hotelID=${{perksBtn.dataset.whId}}&guests=${{adEl?.value || "2"}}&checkIn=${{pci}}&checkOut=${{pco}}&referCode=uncharted`;
      }}
      if (perksBtn && window.__whLiveOn) {{
        clearTimeout(window.__whT);
        window.__whT = setTimeout(() => window.__whFetch && window.__whFetch(), 500);
      }}
      if (!bookBtn) return;
      const baseUrl = bookBtn.getAttribute("data-base-url") || bookBtn.href;
      const ci = ciEl?.value || "";
      const co = coEl?.value || "";
      const ad = adEl?.value || "2";
      try {{
        const u = new URL(baseUrl);
        if (/prf\\.hn$/i.test(u.hostname) && ci && co && co > ci) {{
          const m = baseUrl.match(/destination:(.+)$/);
          if (m) {{
            const d = new URL(decodeURIComponent(m[1]));
            const us = (x) => x.slice(5, 7) + "/" + x.slice(8, 10) + "/" + x.slice(0, 4);
            d.searchParams.set("fromDate", us(ci));
            d.searchParams.set("toDate", us(co));
            d.searchParams.set("numAdultsPerRoom", ad);
            bookBtn.href = baseUrl.slice(0, m.index) + "destination:" + encodeURIComponent(d.toString());
          }}
        }}
        if (/booking\\.com/i.test(u.hostname) && ci && co && co > ci) {{
          u.searchParams.set("checkin", ci);
          u.searchParams.set("checkout", co);
          u.searchParams.set("group_adults", ad);
          u.searchParams.set("no_rooms", "1");
          bookBtn.href = soTp(u.toString());
        }}
      }} catch (_) {{}}
    }}
    [ciEl, coEl, adEl].forEach((el) => el?.addEventListener("change", () => {{ updateDatedBookingLink(); markPicked(); }}));
    updateDatedBookingLink();
    markPicked();
    if (whenQ && rateBtn && rateBtn.getAttribute("data-nuitee-id")) rateBtn.click();

    rateBtn?.addEventListener("click", async () => {{
      const nid = rateBtn.getAttribute("data-nuitee-id");
      const ci = ciEl?.value || "";
      const co = coEl?.value || "";
      const ad = adEl?.value || "2";
      if (!nid) {{
        // Not covered by live pricing: say so and point to where rates can be checked.
        if (hasPerks) {{ window.__whLiveOn = true; if (window.__whFetch) window.__whFetch(); if (rateStatus) rateStatus.textContent = "Checking the VIP perks rate on WhataHotel! for your dates."; return; }}
        if (rateStatus) rateStatus.innerHTML = {live_unavailable_js};
        return;
      }}
      if (!ci || !co || co <= ci) {{
        if (rateStatus) rateStatus.textContent = "Please select a valid check-in and check-out date.";
        return;
      }}
      rateBtn.disabled = true;
      rateBtn.textContent = "Checking…";
      if (rateStatus) rateStatus.textContent = "Checking live nightly rate for your selected dates…";
      try {{
        const url = `https://yfupehkygkkccybefuam.supabase.co/functions/v1/live-hotel-rates?hotel_ids=${{encodeURIComponent(nid)}}&checkin=${{encodeURIComponent(ci)}}&checkout=${{encodeURIComponent(co)}}&adults=${{encodeURIComponent(ad)}}&currency=GBP`;
        const res = await fetch(url, {{ headers: {{ Accept: "application/json" }} }});
        const data = await res.json();
        const r = data?.rates?.[nid];
        window.__soStdGBP = r && r.total ? Number(r.total) : null;
        if (window.__soArrange) window.__soArrange();
        if (r && r.perNight) {{
          if (rateStatus) {{
            rateStatus.innerHTML = `<strong style="color:#0f766e;">Live Rate (${{ci}} → ${{co}}): £${{Number(r.perNight).toLocaleString("en-GB")}}/nt</strong> (£${{Number(r.total).toLocaleString("en-GB")}} total for ${{r.nights}} nt${{r.refundable ? " • Refundable" : ""}})`;
            if (window.soPriceWatch) window.soPriceWatch.button(rateStatus, {{ id: {json.dumps(h.get("id"))}, name: {json.dumps(h.get("name"))}, nid, ci, co, ad, start: Math.round(Number(r.total)), photo: {json.dumps(("/assets/card-photos/" + h["id"] + ".webp") if (ROOT / "assets" / "card-photos" / f"{h['id']}.webp").exists() else (h.get("thumbnail") if str(h.get("thumbnail") or "").startswith("http") else ""))} }});
          }}
        }} else if (data?.status === "cap_reached") {{
          if (rateStatus) rateStatus.textContent = "Daily live-rate quota reached, " + altRate + ".";
        }} else {{
          if (rateStatus) rateStatus.textContent = "No instant rooms returned for those exact dates, " + altRate + ".";
        }}
      }} catch (_) {{
        if (rateStatus) rateStatus.textContent = "Unable to check live rate right now, " + altRate + ".";
      }} finally {{
        rateBtn.disabled = false;
        rateBtn.textContent = "Check live rates";
      }}
    }});

    const placeId = {json.dumps(google_place_id)};
    const firstHand = {json.dumps(bool(o['firstHand']))};
    const ours100 = {json.dumps(o['ours100'])};
    const personalLabel = {json.dumps(o['personalScoreLabel'].replace(' ', '') if o.get('personalScoreLabel') else None)};
    const critic100 = {json.dumps(o['critic100'])};
    const staticGuest100 = {json.dumps(o['guest100'])};
    const left100 = {json.dumps(o['left100'])};
    const criticLabel = {json.dumps(pc["sourceName"] if (len(scored_ed) == 1 and pc) else f"{len(scored_ed)} published critics")};
    const mapsFallbackUrl = placeId
      ? "https://www.google.com/maps/place/?q=place_id:" + encodeURIComponent(placeId)
      : "";

    function showMapsFallback(mapsUrl) {{
      const strip = document.getElementById("liveGoogleStrip");
      const gDisp = document.getElementById("gapGuestDisplay");
      const kpiVal = document.getElementById("kpiGuestVal");
      const kpiOdds = document.getElementById("kpiOdds");
      const wGuestVal = document.getElementById("weightGuestVal");
      if (gDisp && gDisp.textContent.includes("Checking")) {{
        gDisp.textContent = "Google Maps ↗";
      }}
      if (kpiVal && kpiVal.textContent.includes("Live")) {{
        kpiVal.innerHTML = mapsUrl
          ? `<a href="${{mapsUrl}}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:none;">Maps ↗</a>`
          : "—";
      }}
      if (kpiOdds && kpiOdds.textContent.includes("Live")) {{
        kpiOdds.textContent = "—";
      }}
      if (wGuestVal && wGuestVal.textContent.includes("Live")) {{
        wGuestVal.textContent = "—";
      }}
      if (strip && mapsUrl) {{
        strip.style.display = "flex";
        strip.innerHTML = `<span><a href="${{mapsUrl}}" target="_blank" rel="noopener noreferrer">Check live reviews on Google Maps ↗</a></span><span class="powered-google">Google Maps</span>`;
      }}
    }}

    if (placeId && !document.getElementById("kpiOdds")) {{ showMapsFallback(mapsFallbackUrl); }}
    if (false && placeId) {{
      const grCacheKey = "stayodds_gr_v1_" + placeId;
      const GR_TTL_MS = 24 * 60 * 60 * 1000;
      let cachedGr = null;
      try {{
        const raw = localStorage.getItem(grCacheKey);
        if (raw) {{
          const parsed = JSON.parse(raw);
          if (parsed && parsed.ts && (Date.now() - parsed.ts) < GR_TTL_MS && parsed.data) {{
            cachedGr = parsed.data;
          }}
        }}
      }} catch (_) {{}}

      const grPromise = cachedGr
        ? Promise.resolve(cachedGr)
        : fetch("https://yfupehkygkkccybefuam.supabase.co/functions/v1/live-google-rating?place_id=" + encodeURIComponent(placeId))
            .then((r) => (r.ok ? r.json() : null))
            .then((g) => {{
              if (g && g.status === "ok" && typeof g.rating === "number") {{
                try {{ localStorage.setItem(grCacheKey, JSON.stringify({{ ts: Date.now(), data: g }})); }} catch (_) {{}}
              }}
              return g;
            }});

      grPromise
        .then((g) => {{
          if (!g || g.status !== "ok" || typeof g.rating !== "number") {{
            showMapsFallback((g && g.googleMapsUri) || mapsFallbackUrl);
            return;
          }}
          const rawG100 = typeof g.normalized100 === "number" ? g.normalized100 : Math.round(g.rating * 20);
          const rc = typeof g.reviewCount === "number" ? g.reviewCount : null;
          const g100 = rc && rc > 0 && rc < 40 ? Math.round((rawG100 * rc + 90 * 8) / (rc + 8)) : rawG100;
          const strip = document.getElementById("liveGoogleStrip");
          const mapsUrl = g.googleMapsUri || mapsFallbackUrl;
          if (strip) {{
            strip.style.display = "flex";
            const revText = g.reviewCount ? ` (${{g.reviewCount.toLocaleString("en-GB")}} reviews)` : "";
            const link = mapsUrl ? ` · <a href="${{mapsUrl}}" target="_blank" rel="noopener noreferrer">View on Google Maps ↗</a>` : "";
            const notice = g.policyNotice || "Reviews are not verified by Google.";
            strip.innerHTML = `<span><strong>Live Google Rating:</strong> ${{g.rating.toFixed(1)}} ★${{revText}}${{link}}<br><small style="color:#64748b;font-weight:400;">${{notice}}</small></span><span class="powered-google">Powered by Google</span>`;
          }}

          const gBar = document.getElementById("gapGuestBar");
          const gDisp = document.getElementById("gapGuestDisplay");
          const pill = document.getElementById("gapDeltaPill");
          const kpiVal = document.getElementById("kpiGuestVal");
          const kpiLbl = document.getElementById("kpiGuestLbl");

          if (kpiVal && kpiVal.textContent.includes("Live")) {{
            kpiVal.innerHTML = `${{g.rating.toFixed(1)}}<span>/5★</span>`;
            if (kpiLbl) kpiLbl.textContent = g.reviewCount ? `Google (${{g.reviewCount.toLocaleString("en-GB")}})` : "Google Guests";
          }}
          if (gDisp && gDisp.textContent.includes("Checking")) {{
            gDisp.textContent = `${{g.rating.toFixed(1)}} ★ (${{g100}}/100)`;
            if (gBar) gBar.style.width = `${{g100}}%`;
          }}

          // Recalculate Two-Track StayOdds % live when no static licensed guest score was already baked in
          if (staticGuest100 == null) {{
            const mkt = critic100 != null ? Math.round(critic100 * 0.35 + g100 * 0.65) : g100;
            let wFH = 0, wCr = 0, wGu = 0, odds = null, formula = "";
            if (firstHand && ours100 != null) {{
              wFH = 70;
              wCr = critic100 != null ? 11 : 0;
              wGu = critic100 != null ? 19 : 30;
              odds = Math.round(ours100 * 0.70 + mkt * 0.30);
              formula = `70% Uncharted Stay • 30% Consensus (${{mkt}}%)`;
            }} else if (critic100 != null) {{
              wFH = 0; wCr = 35; wGu = 65;
              odds = mkt;
              formula = "Critics & awards (35%) + guest scores combined (65%)";
            }} else {{
              wFH = 0; wCr = 0; wGu = 100;
              odds = mkt;
              formula = "Guest scores combined (Google Reviews)";
            }}

            const active = [firstHand ? ours100 : null, critic100, g100].filter((v) => v != null);
            let badgeText = active.length === 1 ? "Guest scores combined" : "Mostly Aligned";
            let badgeClass = "tag-teal";
            if (active.length >= 2) {{
              const spread = firstHand && ours100 != null ? Math.abs(ours100 - mkt) : Math.max(...active) - Math.min(...active);
              if (spread <= 6) {{ badgeText = "Strong Agreement"; badgeClass = "tag-accent"; }}
              else if (spread <= 12) {{ badgeText = "Mostly Aligned"; badgeClass = "tag-teal"; }}
              else {{ badgeText = "Opinions Differ"; badgeClass = "tag-caution"; }}
            }}

            const kpiOdds = document.getElementById("kpiOdds");
            const kpiOddsLbl = document.getElementById("kpiOddsLbl");
            const kpiOddsCard = document.getElementById("kpiOddsCard");
            if (kpiOdds && odds != null) kpiOdds.textContent = `${{odds}}%`;
            if (kpiOddsLbl) {{
              kpiOddsLbl.textContent = firstHand
                ? "Uncharted Verified"
                : active.length >= 2
                ? `StayOdds • ${{active.length}} Sources`
                : "StayOdds • Guest scores combined (Google)";
            }}
            if (kpiOddsCard) kpiOddsCard.classList.toggle("is-caution", badgeClass === "tag-caution");

            const glanceScoreEl = document.getElementById("glanceScoreBasis");
            if (glanceScoreEl && odds != null) {{
              glanceScoreEl.innerHTML = `<strong>${{odds}}% StayOdds</strong> — ${{formula}}`;
            }}

            const heroBadge = document.getElementById("heroStatusBadge");
            const gapBadge = document.getElementById("gapStatusBadge");
            [heroBadge, gapBadge].forEach((el) => {{
              if (!el) return;
              el.textContent = badgeText;
              el.className = `tag ${{badgeClass}}`;
            }});

            const rhs = firstHand ? mkt : g100;
            if (left100 != null && rhs != null) {{
              const d = left100 - rhs;
              if (pill) pill.innerHTML = `<strong>${{d > 0 ? "+" + d : d}} pts</strong><span>${{firstHand ? "Uncharted vs Consensus" : "Opinion Gap"}}</span>`;
              const gapHead = document.getElementById("gapHeadline");
              if (gapHead) {{
                if (Math.abs(d) <= 5) {{
                  gapHead.textContent = firstHand
                    ? `Tight agreement (${{d >= 0 ? "+" + d : d}} pts) — The Uncharted Itinerary stay matched the wider consensus.`
                    : `Tight agreement (${{d >= 0 ? "+" + d : d}} pts) — ${{criticLabel}} and real guests agree.`;
                }} else if (d > 5) {{
                  gapHead.textContent = firstHand
                    ? `The Uncharted Itinerary rated this +${{d}} pts higher than the wider consensus — see what stood out.`
                    : `${{criticLabel}} rated this +${{d}} pts higher than real guests.`;
                }} else {{
                  gapHead.textContent = firstHand
                    ? `The Uncharted Itinerary rated this ${{d}} pts stricter than the wider consensus — see what held it back.`
                    : `Real guests rated this +${{Math.abs(d)}} pts higher than ${{criticLabel}}.`;
                }}
              }}
            }}

            const eqEl = document.getElementById("stayOddsEquation");
            if (eqEl && odds != null) {{
              eqEl.textContent = firstHand && ours100 != null
                ? `70% Uncharted Stay (${{personalLabel ? personalLabel + " → " : ""}}${{ours100}}%) + 30% Consensus (${{mkt}}%) = ${{odds}}% StayOdds`
                : `${{formula}} = ${{odds}}% StayOdds`;
            }}

            const wSub = document.getElementById("weightFormulaSub");
            const wFhEl = document.getElementById("weightFirstHandPct");
            const wCrEl = document.getElementById("weightCriticsPct");
            const wGuEl = document.getElementById("weightGuestsPct");
            const wGuVal = document.getElementById("weightGuestVal");
            if (wSub) wSub.textContent = formula;
            if (wFhEl) wFhEl.textContent = `${{wFH}}%`;
            if (wCrEl) wCrEl.textContent = `${{wCr}}%`;
            if (wGuEl) wGuEl.textContent = `${{wGu}}%`;
            if (wGuVal) wGuVal.textContent = `${{g.rating.toFixed(1)}}★ → ${{g100}}%`;

            if (shareCardState && shareCardState.odds) {{
              shareCardState.odds.greatStayOdds = odds;
              shareCardState.odds.statusBadge = badgeText;
              shareCardState.odds.verifiedGuest = {{ rating: g.rating, scale: 5 }};
            }}
          }}
        }})
        .catch(() => showMapsFallback(mapsFallbackUrl));
    }} else {{
      showMapsFallback("");
    }}

    const shareCardState = {json.dumps(share_card_payload, ensure_ascii=False)};
    document.getElementById("shareHotelCardBtn")?.addEventListener("click", async () => {{
      const mod = await import("../../assets/stayodds-share-card.js?v=17");
      mod.openSingleHotelShareModal(shareCardState.hotel, shareCardState.odds);
      if (typeof window.trackEvent === "function") {{
        window.trackEvent("open_share_card", "single_hotel", shareCardState.hotel.name);
      }}
    }});
  </script>
</body>
</html>
"""


DESTINATION_GUIDES: list[dict[str, str]] = [
    {
        "slug": "maldives",
        "title": "Maldives",
        "headline": "Best Luxury Resorts in the Maldives — StayOdds Guide",
        "lead": "Compare Maldives overwater & beachfront luxury resorts side-by-side with our first-hand stays, sourced editorial critics, official MICHELIN Key & Forbes Five-Star awards, and verified guest scores.",
        "filterType": "country",
        "filterValue": "Maldives",
        "banner": "maldives.jpg",
        "compareRegion": "Maldives & Indian Ocean",
    },
    {
        "slug": "bali-indonesia",
        "title": "Bali & Indonesia",
        "headline": "Best Luxury Resorts in Bali & Indonesia — StayOdds Guide",
        "lead": "Explore personally curated luxury resorts across Uluwatu, Nusa Dua, Canggu, Ubud, Sumba, and Labuan Bajo — combining first-hand stays, sourced press reviews, and official awards.",
        "filterType": "country",
        "filterValue": "Indonesia",
        "banner": "bali.jpg",
        "compareRegion": "Asia",
    },
    {
        "slug": "europe",
        "title": "Europe",
        "headline": "Best Luxury Hotels in Europe — StayOdds Guide",
        "lead": "Compare Europe's most acclaimed grand dames, coastal resorts, and countryside estates — with transparent first-hand stays, linked newspaper & magazine reviews, and official awards.",
        "filterType": "region",
        "filterValue": "Europe",
        "banner": "seychelles.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "mexico",
        "title": "Mexico",
        "headline": "Best Luxury Resorts in Mexico — StayOdds Guide",
        "lead": "Compare Riviera Maya, Los Cabos, Punta Mita, Costalegre, San Miguel de Allende, and Mexico City luxury resorts side-by-side — including swimmable beaches, sargassum notes, all-inclusive vs. à la carte differences, and verified editorial links.",
        "filterType": "country",
        "filterValue": "Mexico",
        "banner": "bora-bora.jpg",
        "compareRegion": "Caribbean & Mexico",
    },
    {
        "slug": "caribbean",
        "title": "Caribbean",
        "headline": "Best Luxury Resorts in the Caribbean — StayOdds Guide",
        "lead": "Compare flagship luxury resorts across every Caribbean island & territory — from Anguilla, St. Barths, Turks & Caicos, and St. Lucia to Barbados, Jamaica, Cayman Islands, Aruba, Curaçao, Dominica, Grenada, and private BVI cays.",
        "filterType": "region_except_country",
        "filterValue": "Caribbean & Mexico|Mexico",
        "banner": "seychelles.jpg",
        "compareRegion": "Caribbean & Mexico",
    },
    {
        "slug": "americas",
        "title": "Americas",
        "headline": "Best Luxury Hotels in the Americas — StayOdds Guide",
        "lead": "From California, Hawaii, and New York icons to Costa Rica, Belize, Panama, Canada, and South American sanctuaries — every StayOdds profile links directly to verified editorial reviews and official awards.",
        "filterType": "region",
        "filterValue": "Americas",
        "banner": "bora-bora.jpg",
        "compareRegion": "Americas",
    },
    {
        "slug": "asia",
        "title": "Asia",
        "headline": "Best Luxury Hotels in Asia — StayOdds Guide",
        "lead": "Compare flagship urban sanctuaries and island escapes across Japan, Indonesia, Thailand, Singapore, Hong Kong, Vietnam, India, and beyond with verified StayOdds data.",
        "filterType": "region",
        "filterValue": "Asia",
        "banner": "bali.jpg",
        "compareRegion": "Asia",
    },
    {
        "slug": "middle-east",
        "title": "Middle East",
        "headline": "Best Luxury Hotels in the Middle East — StayOdds Guide",
        "lead": "Compare Dubai, Abu Dhabi, Doha, Oman, and Red Sea luxury resorts with verified awards, linked press reviews, and transparent StayOdds ratings.",
        "filterType": "region",
        "filterValue": "Middle East",
        "banner": "maldives.jpg",
        "compareRegion": "Middle East",
    },
    {
        "slug": "thailand",
        "title": "Thailand",
        "headline": "Best Luxury Resorts in Thailand — StayOdds Guide",
        "lead": "Explore curated luxury resorts across Krabi, Phuket, Koh Samui, Bangkok, and Chiang Mai — including first-hand filmed reviews and verified critic links.",
        "filterType": "country",
        "filterValue": "Thailand",
        "banner": "bali.jpg",
        "compareRegion": "Asia",
    },
    {
        "slug": "indian-ocean-africa",
        "title": "Indian Ocean & Africa",
        "headline": "Best Luxury Resorts in the Indian Ocean & Africa — StayOdds Guide",
        "lead": "Compare luxury island sanctuaries in Maldives, Seychelles, and Mauritius alongside iconic African safari lodges and city hotels — every source linked and verified.",
        "filterType": "regions",
        "filterValue": "Maldives & Indian Ocean|Africa",
        "banner": "seychelles.jpg",
        "compareRegion": "Africa",
    },
    {
        "slug": "bora-bora",
        "title": "Bora Bora",
        "headline": "Best Luxury Resorts in Bora Bora — StayOdds Guide",
        "lead": "Compare Bora Bora's iconic overwater lagoon resorts side-by-side with sourced press reviews, official awards, and direct rate links.",
        "filterType": "country",
        "filterValue": "French Polynesia",
        "banner": "bora-bora.jpg",
        "compareRegion": "Australia & Pacific",
    },
    {
        "slug": "italy",
        "title": "Italy",
        "headline": "Best Luxury Hotels in Italy — StayOdds Guide",
        "lead": "Compare Italy's celebrated luxury stays across Rome, Sardinia, Lake Como, Amalfi, Florence, Puglia, and Venice — combining first-hand stays, linked press reviews, and official awards.",
        "filterType": "country",
        "filterValue": "Italy",
        "banner": "seychelles.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "japan",
        "title": "Japan",
        "headline": "Best Luxury Hotels in Japan — StayOdds Guide",
        "lead": "Compare Japan's finest luxury hotels and independent ryokans across Tokyo, Kyoto, Osaka, Hokkaido, Hakone, Mount Fuji, Karuizawa, Naoshima, Kyushu, and Okinawa with verified awards and guest scores.",
        "filterType": "country",
        "filterValue": "Japan",
        "banner": "bali.jpg",
        "compareRegion": "Asia",
    },
    {
        "slug": "united-kingdom",
        "title": "United Kingdom",
        "headline": "Best Luxury Hotels in the United Kingdom — StayOdds Guide",
        "lead": "Compare London grand dames and British countryside retreats — including first-hand reviews, verified newspaper critiques, and MICHELIN Key honorees.",
        "filterType": "country",
        "filterValue": "United Kingdom",
        "banner": "seychelles.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "france",
        "title": "France",
        "headline": "Best Luxury Hotels in France — StayOdds Guide",
        "lead": "Compare Palace-distinction Parisian icons and Riviera retreats with verified official awards and linked editorial critiques.",
        "filterType": "country",
        "filterValue": "France",
        "banner": "bora-bora.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "australia-new-zealand",
        "title": "Australia & New Zealand",
        "headline": "Best Luxury Hotels & Lodges in Australia & New Zealand — StayOdds Guide",
        "lead": "Compare flagship luxury lodges and city icons across Sydney, Melbourne, Tasmania, Uluru, Kangaroo Island, the Great Barrier Reef, Queenstown, Bay of Islands, and Fiordland.",
        "filterType": "countries",
        "filterValue": "Australia|New Zealand",
        "banner": "seychelles.jpg",
        "compareRegion": "Australia & Pacific",
    },
    {
        "slug": "greece",
        "title": "Greece",
        "headline": "Best Luxury Resorts in Greece — StayOdds Guide",
        "lead": "Compare iconic Greek luxury resorts across Santorini, Mykonos, Athens Riviera, Peloponnese, Crete, Paros, and Milos with transparent StayOdds ratings and official awards.",
        "filterType": "country",
        "filterValue": "Greece",
        "banner": "maldives.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "turkey",
        "title": "Turkey",
        "headline": "Best Luxury Hotels in Turkey — StayOdds Guide",
        "lead": "Compare Istanbul Bosphorus palaces, Bodrum peninsula resorts, and Cappadocia cave sanctuaries with verified StayOdds guest scores and awards.",
        "filterType": "country",
        "filterValue": "Turkey",
        "banner": "bora-bora.jpg",
        "compareRegion": "Europe",
    },
    {
        "slug": "egypt",
        "title": "Egypt",
        "headline": "Best Luxury Hotels in Egypt — StayOdds Guide",
        "lead": "Compare Cairo Nile icons, Giza pyramid-view landmarks, historic Luxor and Aswan grand hotels, and Red Sea luxury escapes with verified StayOdds data.",
        "filterType": "country",
        "filterValue": "Egypt",
        "banner": "maldives.jpg",
        "compareRegion": "Africa",
    },
    {
        "slug": "canary-islands",
        "title": "Canary Islands",
        "headline": "Best Hotels & Resorts in the Canary Islands — StayOdds Guide",
        "lead": "Compare verified hotels across Tenerife, Lanzarote, Gran Canaria, Fuerteventura, La Gomera, and La Palma — from 5-star luxury and loyalty chains to top-rated family-friendly, adults-only, and great-value all-inclusive resorts.",
        "filterType": "location_regex",
        "filterValue": "tenerife|lanzarote|gran canaria|fuerteventura|la gomera|la palma",
        "banner": "seychelles.jpg",
        "compareRegion": "Europe",
    },
]


def destination_matches(guide: dict[str, str], directory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hotels that belong on a destination guide (shared by the guide pages and /destinations/)."""
    ft = guide["filterType"]
    if ft == "region":
        return [r for r in directory if r["region"] == guide["filterValue"]]
    if ft == "regions":
        allowed_r = {x.strip() for x in guide["filterValue"].split("|") if x.strip()}
        return [r for r in directory if r["region"] in allowed_r]
    if ft == "region_except_country":
        reg_val, excl_c = [x.strip() for x in guide["filterValue"].split("|", 1)]
        return [r for r in directory if r["region"] == reg_val and r["country"] != excl_c]
    if ft == "countries":
        allowed = {c.strip() for c in guide["filterValue"].split("|") if c.strip()}
        return [r for r in directory if r["country"] in allowed]
    if ft == "location_regex":
        loc_re = re.compile(guide["filterValue"], re.I)
        return [r for r in directory if loc_re.search(f"{r.get('location', '')} {r.get('name', '')}")]
    return [r for r in directory if r["country"] == guide["filterValue"]]


def render_destination_page(
    guide: dict[str, str],
    dest_hotels: list[dict[str, Any]],
    all_guides: list[dict[str, str]],
) -> str:
    slug = guide["slug"]
    title = guide["title"]
    canonical = f"{SITE_URL}/destinations/{slug}/"
    h1_text = guide["headline"].replace(" — StayOdds Guide", "")
    page_title = f"{h1_text} | StayOdds"
    meta_desc = f"Compare {len(dest_hotels)} curated luxury hotels in {title} on StayOdds — first-hand verified stays, official awards, linked newspaper & magazine reviews, and transparent ratings."
    banner_file = guide["banner"]
    banner_abs = f"{SITE_URL}/assets/banners/{banner_file}"
    compare_q = urllib.parse.quote(guide["compareRegion"])

    fh_count = sum(1 for h in dest_hotels if h.get("tier") == "first_hand_verified")
    award_count = sum(1 for h in dest_hotels if h.get("officialAwards"))
    press_count = sum(len(h.get("editorialRatings") or []) for h in dest_hotels)

    # ItemList structured data strictly using real curated properties
    item_list_ld = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": guide["headline"],
        "description": meta_desc,
        "url": canonical,
        "numberOfItems": len(dest_hotels),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx + 1,
                "name": h["name"],
                "url": f"{SITE_URL}/stayodds/{h['id']}/",
            }
            for idx, h in enumerate(dest_hotels)
        ],
    }

    dest_nav_pills = "".join(
        f'<a class="dest-nav-pill {"is-active" if g["slug"] == slug else ""}" href="../{esc(g["slug"])}/">{esc(g["title"])}</a>'
        for g in all_guides
    )

    cards_parts: list[str] = []
    for idx, h in enumerate(dest_hotels):
        o = compute_stayodds_py(h)
        raw_thumb = h.get("thumbnail") or "assets/placeholders/default-stayodds.webp"
        thumb_src = raw_thumb if raw_thumb.startswith(("http://", "https://")) else f"../../{raw_thumb.lstrip('/')}?v=169"
        odds_val = f"{o['greatStayOdds']}%" if o["greatStayOdds"] is not None else ("Award" if o["awards"] else "Open")
        odds_lbl = "StayOdds" if o["greatStayOdds"] is not None else ("Official Award" if o["awards"] else "Breakdown")

        award_badges = "".join(
            (f'<a class="source-chip" href="{esc(a["listHref"])}" title="{esc(a["label"])}: see the list">{ICO_TROPHY} {esc(a["shortLabel"])}</a>'
             if a.get("listHref") else
             f'<a class="source-chip" href="{esc(a["sourceUrl"])}" target="_blank" rel="noopener noreferrer">{ICO_TROPHY} {esc(a["shortLabel"])} &nearr;</a>')
            for a in o["awards"][:2]
        )
        press_badges = "".join(
            f'<a class="source-chip" href="{esc(e["sourceUrl"])}" target="_blank" rel="noopener noreferrer">{ICO_LINK} {esc(e["sourceName"])} &nearr;</a>'
            for e in o["editorial"][:2]
        )
        blurb = h.get("standout") or h.get("verdict") or ""
        if len(blurb) > 190:
            blurb = blurb[:187].rsplit(" ", 1)[0] + "…"

        cards_parts.append(
            f"""
        <article class="dest-card" data-resort-name="{esc(h['name'])}">
          <div class="dest-card-media-wrap">
            <a class="dest-card-media" href="../../stayodds/{esc(h['id'])}/">
              <img src="{esc(thumb_src)}" alt="{esc(h['name'])}" loading="lazy" decoding="async" />
              <span class="dest-card-rank">#{idx + 1}</span>
              <span class="dest-card-odds"><strong>{esc(odds_val)}</strong><small>{esc(odds_lbl)}</small></span>
            </a>
            {yt_overlay(h)}
            <button type="button" class="card-heart-fab shortlist-btn" data-shortlist-id="{esc(h['id'])}" data-shortlist-icon-only="1" data-resort-name="{esc(h['name'])}" aria-label="Save {esc(h['name'])} to shortlist" aria-pressed="false" title="Save to shortlist">&#9825;</button>
          </div>
          <div class="dest-card-body">
            <div class="meta-line">
              <span class="tag {'tag-accent' if o['firstHand'] else 'tag-slate'}">{esc(o['scoreTrackLabel'])}</span>
              {f'<span class="tag">{esc(h["brand"])}</span>' if h.get("brand") else ""}
            </div>
            <h3><a href="../../stayodds/{esc(h['id'])}/">{esc(h['name'])}</a></h3>
            <div class="dest-card-loc">{esc(h['location'])}, {esc(h['country'])}{f" &bull; {esc(h['priceRange'])}" if h.get("priceRange") else ""}</div>
            {f'<p class="dest-card-blurb">{esc(blurb)}</p>' if blurb else ""}
            {f'<div class="dest-card-sources">{award_badges}{press_badges}</div>' if (award_badges or press_badges) else ""}
            <div class="dest-card-actions">
              <a class="btn btn-primary" href="../../stayodds/{esc(h['id'])}/">Full Breakdown &rarr;</a>
              <a class="btn btn-outline" href="../../compare/?a={esc(h['id'])}">Compare VS</a>
              <button type="button" class="btn btn-outline shortlist-btn" data-shortlist-id="{esc(h['id'])}" data-shortlist-compact="1" data-resort-name="{esc(h['name'])}" aria-pressed="false">&#9825; Save</button>
              <a class="btn btn-primary check-prices-btn" style="background:#E8501A;border-color:#E8501A;color:#fff;font-weight:700" href="{esc(tp_wrap(h['bookingUrl']))}" target="_blank" rel="sponsored noopener noreferrer">Check prices{(" · from £" + format(int((h.get("priceSnapshot") or {}).get("nightlyGbp")), ",")) if (h.get("priceSnapshot") or {}).get("nightlyGbp") else ""} &nearr;</a>
            </div>
          </div>
        </article>"""
        )

    cards_html = "\n".join(cards_parts)

    # Build up to 3 genuinely comparable Head-to-Head Rival Matchups + cohesive 3-hotel trio
    dest_odds_map = {h["id"]: compute_stayodds_py(h) for h in dest_hotels}
    matched_pairs, trio = pick_destination_matchups(dest_hotels, dest_odds_map, limit=3)
    dest_matchup_cards: list[str] = []
    for ha, hb in matched_pairs:
        oa, ob = dest_odds_map[ha["id"]], dest_odds_map[hb["id"]]
        sa = f"{oa['greatStayOdds']}%" if oa["greatStayOdds"] is not None else oa["tierLabel"]
        sb = f"{ob['greatStayOdds']}%" if ob["greatStayOdds"] is not None else ob["tierLabel"]
        dest_matchup_cards.append(
            f'<a class="rival-matchup-card" href="../../compare/?a={esc(ha["id"])}&amp;b={esc(hb["id"])}">'
            f'<div class="rival-matchup-vs">{esc(ha["name"])} <span style="color:var(--accent);">vs</span> {esc(hb["name"])}</div>'
            f'<div class="rival-matchup-meta"><span>{esc(sa)} vs {esc(sb)}</span><span class="rival-matchup-cta">Compare &rarr;</span></div>'
            f'</a>'
        )
    dest_three_link = ""
    if len(trio) >= 3:
        dest_three_link = (
            f'<a class="btn btn-outline" style="font-size:12.5px;padding:7px 12px;" '
            f'href="../../compare/?a={esc(trio[0]["id"])}&amp;b={esc(trio[1]["id"])}&amp;c={esc(trio[2]["id"])}">'
            f'Compare Top 3 Side-by-Side &rarr;</a>'
        )
    dest_matchups_html = (
        f'<div class="rival-matchups-box">'
        f'<div class="rival-matchups-head"><h3>Popular Head-to-Head Rival Matchups in {esc(title)}</h3>{dest_three_link}</div>'
        f'<div class="rival-matchups-grid">{"".join(dest_matchup_cards)}</div>'
        f'</div>'
        if dest_matchup_cards
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light only" />
  <link rel="icon" type="image/svg+xml" href="../../assets/stayodds-favicon.svg?v=5" />
  <link rel="icon" type="image/png" sizes="32x32" href="../../assets/stayodds-favicon-32.png?v=5" />
  <link rel="shortcut icon" href="../../favicon.ico?v=5" />
  <link rel="apple-touch-icon" sizes="180x180" href="../../assets/stayodds-apple-touch-icon.png?v=5" />
  <meta name="google-adsense-account" content="ca-pub-4618281487216833" />
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4618281487216833" crossorigin="anonymous"></script>
  <title>{esc(page_title)}</title>
  <meta name="description" content="{esc(meta_desc)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(page_title)}" />
  <meta property="og:description" content="{esc(meta_desc)}" />
  <meta property="og:image" content="{esc(banner_abs)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(page_title)}" />
  <meta name="twitter:description" content="{esc(meta_desc)}" />
  <meta name="twitter:image" content="{esc(banner_abs)}" />
  <script type="application/ld+json">{json.dumps(item_list_ld, ensure_ascii=False)}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" media="print" onload="this.media='all'" />
  <noscript><link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" /></noscript>
  <script>if(window.self!==window.top||location.search.includes("embed=1"))document.documentElement.classList.add("is-embedded");</script>
  <style>.site-header{{background:#071323!important;}}html.is-embedded .site-header,html.is-embedded .site-footer,html.is-embedded .hub-back-link{{display:none!important;}}</style>
  <link rel="stylesheet" href="../../assets/styles.min.css?v=48" />
  <script data-goatcounter="https://stayodds.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
  <script type="text/javascript">
      (function(c,l,a,r,i,t,y){{
          c[a]=c[a]||function(){{(c[a].q=c[a].q||[]).push(arguments)}};
          t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;
          y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
      }})(window, document, "clarity", "script", "zhmuw1amoy");
  </script>
  <script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
    (function () {{
        var script = document.createElement("script");
        script.async = 1;
        script.setAttribute("data-cmp-ab","2");
        script.src = 'https://emrld.ltd/NjA0NzQ3.js?t=604747';
        document.head.appendChild(script);
    }})();
  </script>
</head>
<body class="stayodds-warm-canvas">
{chrome_header("../../")}

  <main class="has-top-band">
    <div class="detail-top-band" aria-hidden="true"></div>
    <section class="page-intro">
      <div class="container">
        <div class="detail-breadcrumb" style="margin-bottom:14px;">
          <a href="../../compare/">&larr; All StayOdds Hotels</a>
          <span>/</span>
          <span>Destinations</span>
          <span>/</span>
          <strong>{esc(title)}</strong>
        </div>

        <div class="hero-banner-card" style="--hero-bg: url('../../assets/banners/{esc(banner_file)}');">
          <div class="intro-row">
            <div class="hero-title-group">
              <img class="hero-emblem" src="../../assets/stayodds-logo.png?v=5" alt="StayOdds." width="60" height="60" style="border-radius:14px;" />
              <div>
                <h1 class="page-title">{esc(h1_text)}</h1>
                <p class="page-lead">{esc(guide['lead'])}</p>
              </div>
            </div>
            <div class="sync-meta">
              <span>{len(dest_hotels)} Curated Properties</span>
              <strong>{fh_count} First-Hand Verified &bull; {award_count} Awarded</strong>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;">
                <a class="btn btn-outline" href="../../compare/?region={compare_q}" style="background:#fff;color:#111;border-color:#fff;font-size:12.5px;padding:6px 12px;">Interactive Compare &rarr;</a>
                <a class="btn btn-outline" href="../../hotels/?region={compare_q}" style="background:rgba(255,255,255,0.14);color:#fff;border-color:rgba(255,255,255,0.35);font-size:12.5px;padding:6px 12px;">View on Map &rarr;</a>
              </div>
            </div>
          </div>
        </div>

        <div class="dest-stats-row">
          <div class="dest-stat-pill"><strong>{len(dest_hotels)}</strong><span>Curated Luxury Stays</span></div>
          <div class="dest-stat-pill"><strong>{fh_count}</strong><span>First-Hand Verified</span></div>
          <div class="dest-stat-pill"><strong>{award_count}</strong><span>Official Award Honorees</span></div>
          <div class="dest-stat-pill"><strong>{press_count}</strong><span>Linked Press &amp; Critic Reviews</span></div>
        </div>

        <nav class="dest-pills-bar" aria-label="Browse StayOdds Destination Guides">
          {dest_nav_pills}
        </nav>
      </div>
    </section>

    <section class="dest-list-section">
      <div class="container">
        <div class="section-header" style="margin-bottom:18px;flex-wrap:wrap;gap:12px;">
          <div>
            <h2 class="section-title">{esc(title)} Luxury Hotel Directory ({len(dest_hotels)})</h2>
            <p class="section-subtitle">Ordered with First-Hand Verified stays first, followed by highest verified guest scores. Save favourites to your zero-login Shortlist or jump into Head-to-Head Compare.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a class="btn btn-outline" href="../../compare/?scope=saved">&#9829; Open My Shortlist</a>
            <button type="button" class="so-request-btn" data-open-resort-request>+ Request a Resort</button>
          </div>
        </div>

        {dest_matchups_html}

        <div class="dest-grid">
          {cards_html}
        </div>
      </div>
    </section>
{chrome_partner_strip("../../")}  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div>
          <div class="footer-brand"><span class="stayodds-wordmark">StayOdds<span class="stayodds-dot">.</span></span> &bull; by The Uncharted Itinerary</div>
          <p class="footer-muted">Critics vs real guest reviews: luxury hotel comparisons with every source named.</p>
        </div>
        <div class="footer-links">
          <a href="../../compare/">StayOdds Directory</a>
          <a href="../../hotels/">Hotel Map</a>
          <a href="../../">Videos</a>
          <a href="../../links/">Deals &amp; Gear</a>
          <a href="../../about/">About</a>
          <a href="../../faq/">FAQ</a>
          <a href="../../contact/">Contact</a>
          <a href="../../privacy/">Privacy Policy</a>
          <button type="button" class="so-request-footer-link" data-open-resort-request>+ Request a Resort</button>
        </div>
      </div>
      <div class="footer-bottom">
        <span>&copy; {datetime.now().year} StayOdds &amp; The Uncharted Itinerary</span>
        <span>Disclosure: Booking &amp; gear links may earn an affiliate commission at no extra cost to you (<a href="../../privacy/" style="color:inherit;text-decoration:underline;">Privacy &amp; Ad Disclosure</a>).</span>
      </div>
    </div>
  </footer>

  <script src="../../assets/stayodds-feedback.js?v=4" defer></script>
  <script src="../../assets/stayodds-video.js?v=2" defer></script>
  <script src="../../assets/stayodds-price-watch.js?v=2" defer></script>
  <script src="../../assets/stayodds-rate-scout.js?v=2" defer></script>
</body>
</html>
"""


def main() -> None:
    load_env_local()
    sb_url = os.environ["SUPABASE_URL"].rstrip("/")
    sb_key = os.environ["SUPABASE_SECRET_KEY"]

    props = sb_get_all(sb_url, sb_key, "properties")
    facts = {r["property_id"]: r for r in sb_get_all(sb_url, sb_key, "property_facts")}
    _fill_written_takeaways(props, facts)
    _fix_marriott_brands(props)
    fh_map = {r["property_id"]: r for r in sb_get_all(sb_url, sb_key, "first_hand_reviews")}
    guest_map: dict[str, dict[str, Any]] = {}
    for r in sb_get_all(sb_url, sb_key, "licensed_guest_scores"):
        if r.get("partner_source") in ("tripadvisor", "google"):
            continue  # added from the saved data files in combined_guest_score()
        n = r.get("review_count")
        if (n is not None and int(n) < MIN_GUEST_REVIEWS) or (n is None and r.get("partner_source") == "nuitee_connect"):
            continue  # too few reviews to be a reliable guest score: leave it off
        guest_map[r["property_id"]] = r

    awards_map: dict[str, list[dict[str, Any]]] = {}
    for r in sb_get_all(sb_url, sb_key, "official_awards"):
        awards_map.setdefault(r["property_id"], []).append(
            {
                "awardBody": r.get("award_body", ""),
                "label": r["label"],
                "year": r.get("award_year", ""),
                "normalized100": r.get("normalized_100"),
                "sourceUrl": r["source_url"],
            }
        )

    ed_map: dict[str, list[dict[str, Any]]] = {}
    for r in sb_get_all(sb_url, sb_key, "editorial_ratings"):
        ed_map.setdefault(r["property_id"], []).append(
            {
                "sourceName": r["source_name"],
                "sourceUrl": r["source_url"],
                "rawScore": r.get("raw_score", ""),
                "normalized100": r["normalized_100"],
                "takeaway": r.get("takeaway", ""),
            }
        )

    yt_map: dict[str, list[dict[str, Any]]] = {}
    for r in sb_get_all(sb_url, sb_key, "youtube_reviews"):
        yt_map.setdefault(r["property_id"], []).append(
            {
                "creatorName": r["creator_name"],
                "sourceUrl": r["source_url"],
                "sentiment": r.get("sentiment", "Review"),
                "takeaway": r.get("takeaway", ""),
            }
        )

    bk_map: dict[str, list[dict[str, Any]]] = {}
    for r in sb_get_all(sb_url, sb_key, "booking_links"):
        # Oliver 10 Dec 2026: 3,942 hotels have a "StayOdds Web Rates" link that is the hotel's own StayOdds page, so on
        # the website "Standard rate" just reopened the page (The Reykjavik EDITION). Never link a page to itself; those
        # hotels get a Booking.com search instead (below). The apps keep the row (data/app-tables.json is unchanged).
        if re.match(r"https?://(www\.)?stayodds\.com/", str(r.get("url") or ""), re.I):
            continue
        bk_map.setdefault(r["property_id"], []).append(
            {
                "channelType": r["channel_type"],
                "partnerName": r["partner_name"],
                "url": r["url"],
                "mobileAllowed": bool(r.get("mobile_allowed", True)),
                "perksSummary": r.get("perks_summary", ""),
                "priority": r.get("priority", 1),
            }
        )

    # hand corrections (data/property-corrections.json) win over the database, so a fix shows even before it is written back
    corr = _load_json("property-corrections.json") or {}
    visited_src = {h["id"]: h for h in (_load_json("hotels.json") or {}).get("hotels", [])}

    def _corr(table: str, row: dict[str, Any] | None, pid: str) -> dict[str, Any] | None:
        fields = (corr.get(table) or {}).get(pid)
        if not fields or row is None:
            return row
        return {**row, **{k: (visited_src.get(pid, {}).get(k) if v == "from data/hotels.json" else v) for k, v in fields.items()}}

    # a LiteAPI id set to null here was another hotel's: drop everything that came from it until a correct id is found
    wrong_lite = {k for k, v in (corr.get("properties") or {}).items() if "nuitee_hotel_id" in v and not v["nuitee_hotel_id"]}
    guest_map = {k: v for k, v in guest_map.items() if not (k in wrong_lite and v.get("partner_source") == "nuitee_connect")}
    props = [_corr("properties", p, p["id"]) for p in props]
    facts = {k: _corr("property_facts", v, k) for k, v in facts.items()}
    fh_map = {k: _corr("first_hand_reviews", v, k) for k, v in fh_map.items()}

    directory: list[dict[str, Any]] = []
    for p in props:
        pid = p["id"]
        f = facts.get(pid) or {}
        fh = fh_map.get(pid)
        gs = guest_map.get(pid)
        bks = sorted(bk_map.get(pid) or [], key=lambda x: x.get("priority", 1))
        web_booking = next((b["url"] for b in bks if b["channelType"] == "ota_affiliate"), "") or (
            bks[0]["url"] if bks else ""
        )
        if not web_booking:
            # no booking partner: a Booking.com search for the hotel (the page fills in the dates picked)
            from urllib.parse import urlencode as _ue
            _where = ", ".join(x for x in (p.get("name") or "", p.get("city") or p.get("location") or "", p.get("country") or "") if x)
            web_booking = "https://www.booking.com/searchresults.html?" + _ue({"ss": _where})
        _mlink = marriott_affiliate_link(pid, p.get("name") or "", p.get("city") or p.get("location") or "", p.get("brand") or p.get("brand_name") or "")
        if _mlink:
            web_booking = _mlink
            bks = [{"channelType": "direct_brand", "partnerName": "Marriott.com", "url": _mlink, "mobileAllowed": True,
                    "perksSummary": "Book direct: Marriott Bonvoy points and member rates", "priority": 0}] + [
                b for b in bks if b.get("partnerName") != "Marriott.com"]

        rated = bool(fh and fh.get("overall_score") is not None)
        scores = (
            {
                "rooms": fh["rooms_score"],
                "grounds": fh["grounds_score"],
                "food": fh["food_score"],
                "service": fh["service_score"],
                "value": fh["value_score"],
            }
            if rated
            else None
        )

        local_thumb = ROOT / "assets" / "thumbs" / f"{pid}.webp"
        local_ph = ROOT / "assets" / "placeholders" / f"{pid}.webp"
        raw_hero = (p.get("hero_image_url") or "").strip()
        is_blocked = any(bad in raw_hero for bad in ("www.fourseasons.com", "www.lungarnocollection.com"))
        is_self_hosted_ph = f"/assets/placeholders/{pid}.webp" in raw_hero
        card_photo = ROOT / "assets" / "card-photos" / f"{pid}.webp"
        if card_photo.exists() and card_photo.stat().st_size > 1500:
            # Clean hotel photo (no YouTube thumbnail text/faces). Video is flagged with a badge + in-page player.
            resolved_thumb = f"assets/card-photos/{pid}.webp"
        elif local_thumb.exists() and local_thumb.stat().st_size > 1500 and pid not in _BAD_LOCAL_THUMBS:
            resolved_thumb = f"assets/thumbs/{pid}.webp"
        elif (not raw_hero or is_blocked or is_self_hosted_ph or pid in _BAD_LOCAL_THUMBS) and so_gallery(pid):
            # the hotel's own licensed photo (LiteAPI gallery) beats a placeholder graphic or a wrong photo
            resolved_thumb = so_gallery(pid)[0]["u"]
        elif (not raw_hero or is_blocked or is_self_hosted_ph) and local_ph.exists() and local_ph.stat().st_size > 1500:
            resolved_thumb = f"assets/placeholders/{pid}.webp"
        elif raw_hero and not is_blocked:
            resolved_thumb = raw_hero
        else:
            resolved_thumb = "assets/placeholders/default-stayodds.webp"

        price_snap_path = ROOT / "data" / "price-snapshots.json"
        if "_price_snaps_loaded" not in globals():
            globals()["_price_snaps_loaded"] = (
                json.loads(price_snap_path.read_text(encoding="utf-8")).get("prices", {})
                if price_snap_path.exists()
                else {}
            )
        price_snap = None if pid in wrong_lite else globals()["_price_snaps_loaded"].get(pid)
        # hotels the weekly sample has nothing for: the daily search's weeks, then a price read in the browser (price_extra.py)
        if not price_snap:
            from price_extra import extra as _extra_price
            _x = _extra_price(pid, ("LiteAPI",) if pid in wrong_lite else ())
            if _x:
                price_snap = _x

        rec = {
            "id": pid,
            "name": p["name"],
            "location": p["city"],
            "country": p["country"],
            "region": _canon_region(p.get("country"), p.get("region")),
            "lat": p.get("lat"),
            "lng": p.get("lng"),
            "brand": p.get("brand", ""),
            "priceRange": p.get("price_tier", ""),
            "priceSnapshot": price_snap,
            "tier": p["tier"],
            "visitedByUs": bool(p.get("visited_by_founder")),
            "coverageType": fh["coverage_type"] if fh else "Global Directory",
            "googlePlaceId": p.get("google_place_id"),
            "nuiteeHotelId": p.get("nuitee_hotel_id"),
            "thumbnail": resolved_thumb,
            "photoCredit": _photo_credit(p.get("image_license_source"), resolved_thumb),
            "videoId": fh.get("youtube_video_id", "") if fh else "",
            "inLiveFeed": bool(fh.get("in_live_feed")) if fh else False,
            "reviewedDate": fh.get("reviewed_date") if fh else None,
            "scores": scores,
            "overall": fh.get("overall_score") if rated else None,
            "verdict": fh.get("verdict", "") if fh else "",
            "whereWeDiffer": fh.get("where_we_differ", "") if fh else "",
            "shorts": fh.get("shorts", []) if fh else [],
            "standout": _takeaway(f.get("standout")),
            "watchOut": _takeaway(f.get("watch_out")),
            "keyFacts": {
                "poolHeating": f.get("pool_heating", ""),
                "beachOrReef": f.get("beach_or_reef", ""),
                "renovationYear": f.get("renovation_year"),
                "transferLogistics": f.get("transfer_logistics", ""),
            },
            "propertyStatus": (
                {
                    "operatingStatus": f.get("operating_status") or "",
                    "renovationsExtensions": f.get("renovations_extensions") or "",
                    "nearbyConstruction": f.get("nearby_construction") or "",
                    "sourceUrl": f.get("status_source_url") or "",
                    "sourceNote": f.get("status_source_note") or "",
                    "verifiedAt": f.get("status_verified_at") or "",
                }
                if (
                    f.get("operating_status")
                    or f.get("renovations_extensions")
                    or f.get("nearby_construction")
                )
                else None
            ),
            "redFlags": f.get("red_flag_tags") or [],
            "bookingUrl": web_booking,
            "bookingLinks": bks,
            "verifiedGuest": None if pid in NO_GUEST_RATING else with_listed(combined_guest_score(gs, TRIPADVISOR.get(pid), GOOGLE_RATINGS.get(pid), _extra_guest_parts(pid)), pid),
            "editorialRatings": (ed_map.get(pid) or []) + [
                c for c in _extra_critics(pid)
                if not any(urlparse(c["sourceUrl"]).netloc.replace("www.", "") == urlparse(str(e.get("sourceUrl") or "")).netloc.replace("www.", "")
                           for e in (ed_map.get(pid) or []))
            ],
            "youtubeReviews": yt_map.get(pid) or [],
            "officialAwards": awards_map.get(pid) or [],
            "guestQuotes": None if pid in wrong_lite else GUEST_QUOTES.get(pid),
            "water": None if pid in wrong_lite else water_summary((GUEST_QUOTES.get(pid) or {}).get("waterMentions")),
            "itwf": ITWF.get(pid),
            "dining": ([r for r in ((DINING.get(pid) or {}).get("restaurants") or []) if r.get("distinction") != "MICHELIN Guide selected"][:3]
                       or [{"name": m.group(1).strip(), "distinction": f"{m.group(2)} MICHELIN Star{'s' if m.group(2) != '1' else ''}", "url": (ITWF.get(pid) or {}).get("url", "")}
                           for a in ((ITWF.get(pid) or {}).get("award") or []) for m in [re.match(r"(.+?):\s*(\d) Michelin Stars?", a)] if m][:3] or None),
            "communityMentions": COMMUNITY.get(pid) or [],
            "tripadvisor": TRIPADVISOR.get(pid),
        }
        directory.append(rec)

    # Sort: First-Hand Scored first, then Filmed Full Reviews, then Short Tours, then Global Directory by score desc
    def sort_key(r: dict[str, Any]) -> tuple[int, int, str]:
        if r.get("scores") and r.get("overall") is not None:
            tier_rank = 0
        elif r.get("visitedByUs") and r.get("coverageType") != "Short Tour":
            tier_rank = 1
        elif r.get("visitedByUs"):
            tier_rank = 2
        else:
            tier_rank = 3
        g_score = -int(((r.get("verifiedGuest") or {}).get("licensed") or {}).get("normalized100") or 0)
        return (tier_rank, g_score, r["name"])

    directory.sort(key=sort_key)

    # Hide live/indicative prices we can't trust (lookalike LiteAPI matches, duplicate ids, hotels not sold
    # through Booking.com). Rules live in scripts/live_rate_policy.py + data/live-rate-coverage.json.
    live_decisions = apply_live_rate_policy(directory)
    print(f"Live-rate policy: {len(live_decisions)} hotels without live pricing {dict(Counter(live_decisions.values()))}")

    # Pre-build Brand & Loyalty Validation Gate (blocks fake/placeholder brand regressions)
    import sys as _sys

    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in _sys.path:
        _sys.path.insert(0, scripts_dir)
    from audit_brands_and_loyalty import audit_hotels, format_audit_summary

    # duplicates (same hotel twice in the database): fold the duplicate's awards, critic scores and videos into the
    # record we keep, then drop it. The dropped page redirects to the kept one (build_stayodds_domain.write_redirects).
    merges = (corr.get("merge") or {})
    if merges:
        by_id = {h["id"]: h for h in directory}
        for dup, keep in merges.items():
            a, b = by_id.get(dup), by_id.get(keep)
            if not a or not b:
                continue
            for field, key in (("officialAwards", "label"), ("editorialRatings", "sourceName"), ("youtubeReviews", "videoId")):
                have = {str(x.get(key)) for x in b.get(field) or []}
                b[field] = (b.get(field) or []) + [x for x in a.get(field) or [] if str(x.get(key)) not in have]
        directory = [h for h in directory if h["id"] not in merges]
    # hotels that have closed for good (property-corrections.json "remove"): left out everywhere
    removed = set((corr.get("remove") or {}).keys())
    if removed:
        directory = [h for h in directory if h["id"] not in removed]

    brand_errors, brand_warnings = audit_hotels(directory)
    print(format_audit_summary(directory, brand_errors, brand_warnings))
    if brand_errors:
        raise RuntimeError(f"Brand & Loyalty Audit failed with {len(brand_errors)} error(s). Fix Supabase before building.")

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    # the app shows the same photos as the website (card photos, galleries, official photos): id -> absolute url
    so_gallery("")
    def _abs(u: str) -> str:
        u = str(u or "")
        return u if u.startswith("http") else f"https://uncharteditinerary.com/{u.lstrip('/')}" if u else ""
    (ROOT / "data" / "app-photos.json").write_text(
        json.dumps({"updatedAt": now_iso, "photos": {h["id"]: _abs(h.get("thumbnail")) for h in directory if h.get("thumbnail")},
                    "galleries": {k: [p["u"] for p in v.get("photos", []) if not p.get("cr")][:12] for k, v in (_GALLERY or {}).items()}},  # credited (Commons) photos stay web-only: the apps show no credit line
                   separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    # tiny file the apps check (a few bytes) to know when the hotel data has really changed, instead of
    # re-downloading everything from Supabase on a timer
    import hashlib as _hl
    _sig = _hl.sha1(json.dumps([[h.get("id"), h.get("lat"), h.get("lng"), h.get("thumbnail"), h.get("overall"), h.get("scores"),
                                 h.get("name"), h.get("visitedByUs")] for h in directory]
                                + [len(_APP_TABLES.get(t) or []) for t in ("editorial_ratings", "youtube_reviews", "first_hand_reviews")]
                                + [_load_json("editorial-overlay.json").get(k) for k in ("films", "verdict")],  # a new film or words: phones look again
                                sort_keys=True, default=str).encode()).hexdigest()[:16]
    # (review counts are in the version too: a review taken away, like the unbacked Flip-Flop verdicts on 16 Dec,
    # has to reach the apps, and the hotel list alone didn't change)
    (ROOT / "data" / "data-version.json").write_text(json.dumps({"v": _sig, "at": now_iso}), encoding="utf-8")
    # Oliver 6 Dec 2026: the apps read these tables from the website (GitHub Pages, free) instead of Supabase,
    # so app use costs no Supabase egress. Same rows the app used to fetch itself; only rewritten when they change.
    _need = ("properties", "property_facts", "first_hand_reviews", "licensed_guest_scores", "official_awards",
             "editorial_ratings", "youtube_reviews", "booking_links")
    if all(t in _APP_TABLES for t in _need):
        # Oliver 24 Dec 2026 (Bulgari Bali 400 m out on the app's map): corrected map positions only reached the website's
        # own list, never the apps. Positions only: names and photos stay as the apps have them. Thompson Miami Beach waits:
        # its correction also renames it to another hotel (UNFRAMED), so moving only its pin would be wrong
        _pos = {k: {f: v[f] for f in ("lat", "lng")} for k, v in (corr.get("properties") or {}).items()
                if k != "thompson-miami-beach" and isinstance(v, dict) and isinstance(v.get("lat"), (int, float)) and isinstance(v.get("lng"), (int, float))}
        _APP_TABLES["properties"] = [{**r, **_pos.get(r["id"], {})} for r in _APP_TABLES["properties"]]
        # Oliver 28 Dec 2026 (FUFU Tokyo Ginza showed another hotel): a booking link found to be another hotel's gave the
        # apps that hotel's prices, guest score and photo until the database was corrected. Dropped here as on the website.
        _APP_TABLES["properties"] = [
            ({**r, **{f: v for f, v in corr["properties"][r["id"]].items() if f in ("nuitee_hotel_id", "hero_image_url", "image_license_source")}}
             if r["id"] in wrong_lite or r["id"] in (corr.get("apps_too") or []) else r) for r in _APP_TABLES["properties"]]
        _APP_TABLES["licensed_guest_scores"] = [r for r in _APP_TABLES["licensed_guest_scores"]
                                                if not (r["property_id"] in wrong_lite and r.get("partner_source") == "nuitee_connect")]
        # Oliver 7 Dec 2026: 558 hotels (the newer ones, e.g. most "Budget gems") had no hero_image_url in Supabase,
        # so the apps showed the placeholder although the site had a photo. Give the apps the same photo as the site.
        _thumb_by_id = {h.get("id"): h.get("thumbnail") for h in directory if h.get("thumbnail")}
        _APP_TABLES["properties"] = [
            ({**r, "hero_image_url": _thumb_by_id[r.get("id")]} if not str(r.get("hero_image_url") or "").strip()
             and _thumb_by_id.get(r.get("id")) else r)
            for r in _APP_TABLES["properties"]
        ]
        # Oliver 7 Dec 2026: "if there are no details for the hotels they should be removed". Hotels that were merged
        # into another listing or removed (51, e.g. crown-sydney -> crown-towers-sydney) are no longer on the site but
        # were still in the app tables with no photo. Keep the apps to exactly the hotels the website shows.
        _site_ids = {h.get("id") for h in directory}
        _APP_TABLES["properties"] = [r for r in _APP_TABLES["properties"] if r.get("id") in _site_ids]
        for _t in _need:
            if _t != "properties":
                _APP_TABLES[_t] = [r for r in _APP_TABLES[_t] if r.get("property_id") in _site_ids]
        # 29 Dec 2026: the awards of a duplicate that was merged into its hotel are on the site, and were cut off the apps
        _APP_TABLES["official_awards"] = awards_as_on_site(_APP_TABLES["official_awards"], directory)
        for _t in ("editorial_ratings", "youtube_reviews"):
            _APP_TABLES[_t] = press_as_on_site(_APP_TABLES[_t], directory, _t, set((corr.get("merge") or {}).values()))
        # Oliver 25 Dec 2026: a corrected stay (e.g. The Sebali's full video in place of its Short) reaches the apps too
        _APP_TABLES["first_hand_reviews"] = [_corr("first_hand_reviews", r, r["property_id"]) for r in _APP_TABLES["first_hand_reviews"]]
        _APP_TABLES["property_facts"] = [_corr("property_facts", r, r["property_id"]) for r in _APP_TABLES["property_facts"]]
        _tier = {k: v["tier"] for k, v in (corr.get("properties") or {}).items() if isinstance(v, dict) and v.get("tier")}
        _APP_TABLES["properties"] = [({**r, "tier": _tier[r["id"]]} if r["id"] in _tier else r) for r in _APP_TABLES["properties"]]
        _tables_out: dict[str, Any] = {t: _APP_TABLES[t] for t in _need}
        # Oliver 11 Dec 2026: the taxi card shows the hotel in the country's own language everywhere. Names and streets
        # come from OpenStreetMap (data/hotel-local-names.json, scripts/fill_hotel_local_names.py, free, ODbL); the app
        # also reads that file directly. Only hotels the site lists.
        _ln = _load_json("hotel-local-names.json").get("hotels")
        # hand-checked rows win over the map (data/hotel-local-names-overrides.json, 12 Dec 2026)
        _lno = _load_json("hotel-local-names-overrides.json").get("hotels")
        if isinstance(_ln, dict) and isinstance(_lno, dict):
            _ln = dict(_ln)
            for _k, _v in _lno.items():  # field by field; null removes the map's value
                if not isinstance(_v, dict):
                    continue
                _row = dict(_ln.get(_k) or {})
                for _f in ("lang", "name", "address"):
                    if _f in _v:
                        if _v[_f]:
                            _row[_f] = _v[_f]
                        else:
                            _row.pop(_f, None)
                if _row.get("name") or _row.get("address"):
                    _ln[_k] = _row
                else:
                    _ln.pop(_k, None)
        if isinstance(_ln, dict) and _ln:
            _tables_out["hotel_local_names"] = {k: v for k, v in _ln.items() if k in _site_ids}
        _blob = json.dumps(_tables_out, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
        _ap = ROOT / "data" / "app-tables.json"
        if not _ap.exists() or _ap.read_text(encoding="utf-8") != _blob:
            _ap.write_text(_blob, encoding="utf-8")
        # the apps only re-download when data-version.json changes, so a change in these tables (e.g. a photo filled
        # in for the app) must change the version too, not just the directory fields above (Oliver, 7 Dec 2026)
        _sig2 = _hl.sha1((_sig + _hl.sha1(_blob.encode()).hexdigest()).encode()).hexdigest()[:16]
        (ROOT / "data" / "data-version.json").write_text(json.dumps({"v": _sig2, "at": now_iso}), encoding="utf-8")
    out_json = ROOT / "data" / "stayodds-directory.json"
    out_json.write_text(
        json.dumps(
            {
                "updatedAt": now_iso,
                "brand": "StayOdds",
                "totalProperties": len(directory),
                "hotels": directory,
            },
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Guest ranks + better-rated alternatives for the app (same numbers as the hotel pages)
    from build_insights import better_alternatives, guest_ranks as _gr
    (ROOT / "data" / "guest-ranks.json").write_text(
        json.dumps({"updatedAt": now_iso,
                    "ranks": {k: {t: {f: r[f] for f in ("rank", "of", "group", "top", "topScore", "low", "where") if f in r}
                                  for t, r in v.items()} for k, v in _gr(directory).items()},
                    "nearby": {k: [{f: a[f] for f in ("id", "name", "g", "rc", "km")} for a in v] for k, v in NEARBY.items()},
                    "alternatives": {k: [{f: a[f] for f in ("id", "name", "g", "rc", "band")} for a in v]
                                     for k, v in better_alternatives(directory).items()},
                    "extras": {h["id"]: {k: v for k, v in {
                        "water": ({"free": h["water"]["free"], "paid": h["water"]["paid"], "latest": h["water"]["latest"],
                                   "text": h["water"]["reports"][0]["text"], "source": h["water"]["reports"][0]["source"]}
                                  if h.get("water") else None),
                        "dining": [{f: r[f] for f in ("name", "distinction", "url")} for r in (h.get("dining") or [])] or None,
                        "waterPolicy": ({"status": h["itwf"]["status"], "summary": h["itwf"].get("summary", ""), "url": h["itwf"]["url"]}
                                        if (h.get("itwf") or {}).get("status") else None),
                    }.items() if v} for h in directory if h.get("water") or h.get("dining") or (h.get("itwf") or {}).get("status")}},
                   separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )

    # Build lean index JSON specifically for fast /hotels/ map & /compare/ directory initial load
    lean_hotels = []
    for r in directory:
        vg_lic = (r.get("verifiedGuest") or {}).get("licensed")
        lean_kf = {k: v for k, v in (r.get("keyFacts") or {}).items() if v}
        item: dict[str, Any] = {
            "id": r["id"],
            "name": r["name"],
            "location": r["location"],
            "country": r["country"],
            "region": r["region"],
            "lat": r["lat"],
            "lng": r["lng"],
            "brand": r["brand"],
            "priceRange": r["priceRange"],
            "visitedByUs": r["visitedByUs"],
            "coverageType": r["coverageType"],
            "thumbnail": r["thumbnail"],
            **({"cardPhoto": f"assets/card-photos/{r['id']}.webp"} if (ROOT / "assets" / "card-photos" / f"{r['id']}.webp").exists() else {}),
            "bookingUrl": r["bookingUrl"],
        }
        if r.get("googlePlaceId"):
            item["googlePlaceId"] = r["googlePlaceId"]
        if r.get("nuiteeHotelId"):
            item["nuiteeHotelId"] = r["nuiteeHotelId"]
        if r.get("officialSite"):
            item["officialSite"] = r["officialSite"]
        if r.get("liveRateUnavailable"):
            item["liveRateUnavailable"] = r["liveRateUnavailable"]
        if r.get("priceSnapshot"):
            item["priceSnapshot"] = {
                "nightlyGbp": r["priceSnapshot"]["nightlyGbp"],
                "label": r["priceSnapshot"]["label"],
                "checkedAt": r["priceSnapshot"].get("checkedAt", ""),
            }
        if r["videoId"]:
            item["videoId"] = r["videoId"]
            item["inLiveFeed"] = r["inLiveFeed"]
        if r["scores"]:
            item["scores"] = r["scores"]
            item["overall"] = r["overall"]
        # The same StayOdds % the hotel page shows, so the Trip Planner and other tools never re-derive it
        try:
            _so = compute_stayodds_py(r).get("greatStayOdds")
        except Exception:
            _so = None
        if isinstance(_so, (int, float)):
            item["stayOdds"] = int(round(_so))
        if r["verdict"]:
            item["verdict"] = r["verdict"]
        if r["whereWeDiffer"]:
            item["whereWeDiffer"] = r["whereWeDiffer"]
        if r["standout"]:
            item["standout"] = r["standout"]
        if r["watchOut"]:
            item["watchOut"] = r["watchOut"]
        if lean_kf:
            item["keyFacts"] = lean_kf
        if r.get("propertyStatus"):
            item["propertyStatus"] = {k: v for k, v in r["propertyStatus"].items() if v}
        if r["redFlags"]:
            item["redFlags"] = r["redFlags"]
        if r["shorts"]:
            item["shorts"] = r["shorts"]
        if vg_lic:
            item["verifiedGuest"] = {
                "licensed": {
                    "rating": vg_lic["rating"],
                    "scale": vg_lic["scale"],
                    "normalized100": vg_lic["normalized100"],
                    "reviewCount": vg_lic.get("reviewCount"),
                }
            }
        if r["officialAwards"]:
            item["officialAwards"] = [
                {
                    "awardBody": a.get("awardBody", ""),
                    "label": a["label"],
                    "sourceUrl": a["sourceUrl"],
                }
                for a in r["officialAwards"]
            ]
        if r["editorialRatings"]:
            item["editorialRatings"] = [
                {
                    "sourceName": e["sourceName"],
                    "rawScore": e.get("rawScore", ""),
                    "normalized100": e["normalized100"],
                    "sourceUrl": e["sourceUrl"],
                }
                for e in r["editorialRatings"]
            ]
        if r["youtubeReviews"]:
            item["youtubeReviews"] = [
                {
                    "creatorName": y["creatorName"],
                    "sourceUrl": y["sourceUrl"],
                }
                for y in r["youtubeReviews"]
            ]
        if r.get("dining"):
            item["dining"] = [{"name": x["name"], "distinction": x["distinction"]} for x in r["dining"]]
        lean_hotels.append(item)

    lean_json = ROOT / "data" / "stayodds-index.json"
    lean_json.write_text(
        json.dumps(
            {
                "updatedAt": now_iso,
                "brand": "StayOdds",
                "totalProperties": len(lean_hotels),
                "hotels": lean_hotels,
            },
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    visited_hotels = [h for h in lean_hotels if h.get("videoId")]
    visited_json = ROOT / "data" / "stayodds-visited.json"
    visited_json.write_text(
        json.dumps(
            {
                "updatedAt": now_iso,
                "brand": "StayOdds",
                "totalProperties": len(visited_hotels),
                "hotels": visited_hotels,
            },
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Generate static SEO HTML pages at <out_dir>/stayodds/<slug>/index.html & destinations/<slug>/index.html
    args = sys.argv[1:]
    data_only = "--data-only" in args
    out_dir = ROOT
    if "--out-dir" in args:
        idx = args.index("--out-dir")
        if idx + 1 < len(args):
            out_dir = Path(args[idx + 1]).resolve()
            out_dir.mkdir(parents=True, exist_ok=True)

    # Build minified assets/styles.min.css from assets/styles.css (safe comment & whitespace stripping)
    css_src = ROOT / "assets" / "styles.css"
    css_min = ROOT / "assets" / "styles.min.css"
    if css_src.exists():
        raw_css = css_src.read_text(encoding="utf-8")
        min_css = re.sub(r"/\*[\s\S]*?\*/", "", raw_css)
        min_css = re.sub(r"\s+", " ", min_css)
        min_css = re.sub(r"\s*([{};,>~])\s*", r"\1", min_css)
        min_css = re.sub(r":\s+", ":", min_css)
        min_css = min_css.replace(";}", "}").strip()
        css_min.write_text(min_css + "\n", encoding="utf-8")

    if data_only:
        print(
            f"BUILT STAYODDS DATA (--data-only)!\n"
            f"  Directory JSON: {len(directory)} verified properties -> data/stayodds-directory.json ({out_json.stat().st_size/1024:.1f} KB)\n"
            f"  Lean Index JSON: {len(lean_hotels)} verified properties -> data/stayodds-index.json ({lean_json.stat().st_size/1024:.1f} KB)\n"
            f"  Minified CSS: assets/styles.css ({css_src.stat().st_size/1024:.1f} KB) -> assets/styles.min.css ({css_min.stat().st_size/1024:.1f} KB)"
        )
        return

    render_static_pages_from_directory(directory, out_dir, write_root_sitemap=(out_dir == ROOT))


def _tp_programs() -> dict[str, Any]:
    try:
        return json.loads((ROOT / "data" / "travelpayouts-programs.json").read_text(encoding="utf-8")).get("programs") or {}
    except Exception:
        return {}


TP_PROGRAMS = {k: v for k, v in _tp_programs().items() if k in ("booking", "agoda", "expedia", "hotels", "trip")}
_TP_HOSTS = (("booking.com", "booking"), ("agoda.com", "agoda"), ("expedia.", "expedia"), ("hotels.com", "hotels"), ("trip.com", "trip"))


def tp_wrap(url: str) -> str:
    """Oliver 10 Dec 2026: the website's Booking.com / Agoda / Expedia / Hotels.com / Trip.com links earned nothing.
    Wrap them in his Travelpayouts tracking (data/travelpayouts-programs.json), as the apps already do."""
    from urllib.parse import urlparse, quote
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return url
    for needle, key in _TP_HOSTS:
        pr = TP_PROGRAMS.get(key)
        # a link that is tracked already (expedia.tpx.lu) was wrapped a second time here, which broke it (found 2 Jan 2027)
        if pr and not host.endswith("tpx.lu") and needle in host:
            return (f"https://tp.media/r?marker={pr['marker']}&trs={pr['trs']}&p={pr['p']}&campaign_id={pr['campaign_id']}"
                    f"&u={quote(url, safe='')}")
    return url


def tp_wrap_html(fragment: str) -> str:
    return re.sub(r'href="(https://[^"]+)"', lambda m: 'href="' + esc(tp_wrap(html.unescape(m.group(1)))) + '"', fragment)


def fix_self_booking_links(directory: list[dict[str, Any]]) -> int:
    """Oliver 10 Dec 2026: "Standard rate" on The Reykjavik EDITION reopened the same page. 3,942 hotels had a "StayOdds
    Web Rates" booking link that is their own StayOdds page; on the website that link becomes a Booking.com search for
    the hotel (the page then fills in the dates picked). Hotels with a real partner link are left alone."""
    from urllib.parse import urlencode
    n = 0
    for h in directory:
        u = str(h.get("bookingUrl") or "")
        if u and not re.match(r"https?://(www\.)?stayodds\.com/", u, re.I):
            continue
        where = ", ".join(x for x in (h.get("name") or "", h.get("location") or "", h.get("country") or "") if x)
        h["bookingUrl"] = "https://www.booking.com/searchresults.html?" + urlencode({"ss": where})
        n += 1
    return n


def render_static_pages_from_directory(
    directory: list[dict[str, Any]],
    out_dir: Path,
    write_root_sitemap: bool = False,
) -> tuple[int, list[str]]:
    apply_live_rate_policy(directory)  # idempotent; keeps pages safe even if the data files are stale
    fix_self_booking_links(directory)  # idempotent; the saved directory still has the StayOdds self-links
    visited_hotels = [h for h in directory if h.get("videoId")]
    total_props = len(directory)
    world_props = total_props - len(visited_hotels)
    price_medians = compute_price_medians(directory)
    odds_map = {h["id"]: compute_stayodds_py(h) for h in directory}
    from build_insights import better_alternatives, guest_ranks

    GUEST_RANKS.clear()
    GUEST_RANKS.update(guest_ranks(directory))
    ALTERNATIVES.clear()
    ALTERNATIVES.update(better_alternatives(directory))
    # hotels on a StayOdds Top 10 say so in their verdict, instead of "has better-rated options at this price" (Oliver 11 Dec)
    TOP_RANKS.clear()
    try:
        from build_top_lists import (COUNTRY, COUNTRY_MIN, HOLD_COUNTRIES, TOP_N, WORLD, _slug, by_guest, is_top_class,
                                     rank as _top_rank)

        # same order as the published lists: the chosen ten by guest score (by_guest), so the verdict matches the page (13 Dec)
        for i, r in enumerate(by_guest(_top_rank(directory, compute_stayodds_py, WORLD["sites"], WORLD["reviews"], is_top_class)[:TOP_N]), 1):
            TOP_RANKS[r["h"]["id"]] = f'No. {i} in the world on the StayOdds Top 10'
        _byc: dict[str, list] = {}
        for r in _top_rank(directory, compute_stayodds_py, COUNTRY["sites"], COUNTRY["reviews"], is_top_class):
            _byc.setdefault((r["h"].get("country") or "").strip(), []).append(r)
        for c, rs in _byc.items():
            if c and len(rs) >= COUNTRY_MIN and c not in HOLD_COUNTRIES:
                for i, r in enumerate(by_guest(rs[:TOP_N]), 1):
                    TOP_RANKS.setdefault(r["h"]["id"], f'No. {i} on the StayOdds Top 10 for {c}')
    except Exception as e:  # lists are a bonus; never break the build
        print("top ranks skipped:", e)
    from build_insights import nearby_compare
    NEARBY.update(nearby_compare(directory))

    stayodds_dir = out_dir / "stayodds"
    stayodds_dir.mkdir(parents=True, exist_ok=True)
    for h in directory:
        o = odds_map[h["id"]]
        rivals = pick_comparable_rivals(h, directory, odds_map, limit=3)
        pdir = stayodds_dir / h["id"]
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(
            render_seo_page(h, o, rivals, total_props, price_medians=price_medians, rivals=rivals),
            encoding="utf-8",
        )

    # Sync recalculated total_props and world_props counts in templates when building to ROOT
    if out_dir == ROOT:
        for rel_html in ["stayodds-src/compare/index.html", "stayodds-src/hotels/index.html", "about/index.html", "faq/index.html"]:
            hp = ROOT / rel_html
            if hp.exists():
                txt = hp.read_text(encoding="utf-8")
                from count_sync import sync_counts

                visited_n = sum(1 for r in directory if r.get("tier") in ("first_hand_verified", "short_preview"))
                txt = sync_counts(txt, total_props, visited_n)
                txt = re.sub(r"(Global\s+Directory\s*\()\d{3,4}(\))", f"\\g<1>{world_props}\\2", txt)
                hp.write_text(txt, encoding="utf-8")

    # Generate static SEO destination landing pages at <out_dir>/destinations/<slug>/index.html
    dest_root = out_dir / "destinations"
    dest_root.mkdir(parents=True, exist_ok=True)
    generated_dests: list[str] = []
    for guide in DESTINATION_GUIDES:
        matched = destination_matches(guide, directory)
        if not matched:
            continue
        ddir = dest_root / guide["slug"]
        ddir.mkdir(parents=True, exist_ok=True)
        (ddir / "index.html").write_text(
            render_destination_page(guide, matched, DESTINATION_GUIDES),
            encoding="utf-8",
        )
        generated_dests.append(guide["slug"])

    if write_root_sitemap:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        urls = [
            (f"{SITE_URL}/", "1.0", "daily"),
            (f"{SITE_URL}/cameras/", "0.85", "monthly"),
            (f"{SITE_URL}/links/", "0.85", "weekly"),
            (f"{SITE_URL}/about/", "0.85", "monthly"),
            (f"{SITE_URL}/faq/", "0.85", "monthly"),
            (f"{SITE_URL}/contact/", "0.80", "monthly"),
            (f"{SITE_URL}/privacy/", "0.60", "monthly"),
        ]
        sm_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for loc, prio, freq in urls:
            sm_lines.append(
                f"  <url><loc>{esc(loc)}</loc><lastmod>{today}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
            )
        sm_lines.append("</urlset>\n")
        (ROOT / "sitemap.xml").write_text("\n".join(sm_lines), encoding="utf-8")

    print(
        f"RENDERED STAYODDS STATIC PAGES -> {out_dir}\n"
        f"  Static SEO Pages: {len(directory)} pages -> {stayodds_dir}\n"
        f"  Destination Guides: {len(generated_dests)} pages -> {dest_root}"
    )
    return len(directory), generated_dests


if __name__ == "__main__":
    if "--from-local-json" in sys.argv[1:]:
        out_dir = ROOT
        if "--out-dir" in sys.argv[1:]:
            idx = sys.argv.index("--out-dir")
            if idx + 1 < len(sys.argv):
                out_dir = Path(sys.argv[idx + 1]).resolve()
                out_dir.mkdir(parents=True, exist_ok=True)
        local_dir = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8")).get("hotels", [])
        render_static_pages_from_directory(local_dir, out_dir, write_root_sitemap=False)
    else:
        main()
