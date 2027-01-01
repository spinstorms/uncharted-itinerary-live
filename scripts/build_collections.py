#!/usr/bin/env python3
"""/collections/ — hotels grouped by the kind of stay (overwater villas, safari lodges, ski, adults-only...).

  /collections/                    index (one photo card per collection)
  /collections/<slug>/             every hotel in that collection, best StayOdds score first
  /data/stayodds-collections.json  the same lists for the iOS and Android apps

A hotel is in a collection only when its own name, place or our written verdict says so (or, for overwater
villas, it is a Maldives / French Polynesia resort); nothing is guessed from photos. Ordering uses the same
StayOdds score as everywhere else; scores are never changed here.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Callable

from logo_plates import usable

from build_award_lists import PAGE_CSS, _shell
from score_logo import mark as score_mark, tier as score_tier

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://stayodds.com"

SAFARI_COUNTRIES = {"Kenya", "Tanzania", "Botswana", "Rwanda", "Uganda", "Namibia", "Zambia", "Zimbabwe",
                    "South Africa", "Malawi", "Mozambique"}
SKI_PLACES = re.compile(
    r"courchevel|méribel|meribel|val d'is[eè]re|val-d'is[eè]re|megève|megeve|chamonix|verbier|zermatt|st\.? moritz|"
    r"gstaad|crans-montana|lech|zürs|zurs|st\.? anton|kitzbühel|kitzbuhel|ischgl|cortina|alta badia|madonna di campiglio|"
    r"aspen|vail|beaver creek|telluride|jackson hole|park city|deer valley|whistler|niseko|hakuba|tignes|les arcs|"
    r"andermatt|arosa|davos|klosters|saas-fee|obergurgl|sölden|solden|big sky|sun valley", re.I)

# island resorts that have no villas over the water (beach / land villas only)
NO_WATER_VILLAS = {"the-brando", "soneva-fushi", "banyan-tree-vabbinfaru"}

NOT_A_PALACE = re.compile(
    r"riu palace|b[aá]varo palace|iberostar|\bh10\b|hipotels|gloria palace|palazzo versace|wynn palace|grand lisboa|"
    r"elba palace|minos palace|platinum palace|chateau marmont|chateau whistler|fort lauderdale|palace hotel tokyo|"
    r"loft hotel|\bga palace|lido palace|altus palace|coolrooms|patria palace|princes' palace|castle hill inn|"
    r"castello del sole|gran meli[aá] palacio de isora|il palazzo experimental|palazzo president", re.I)


def whole_hotel_only(t: str) -> str:
    """Takes out "an adults-only pool", "family and adults-only wings", "choose an adults-only hotel nearby": one part of a
    hotel that takes children. The same rule as wholeHotelOnly in the app (lib/askRules.ts); without it Four Seasons
    Punta Mita and 10 more family resorts were on the adults-only list (28 Dec 2026)."""
    t = re.sub(r"no (?:children|kids)['’]?s? ?(?=club|pool|menu|activit|facilit|play)", "", t, flags=re.I)
    t = re.sub(r"(?:family (?:and|&) |neighbou?ring |no |tier |transitioning to |including an |with an |choose an |into an |"
               r"ambassador, )adults?[-\s]?only(?: \(\d+\+\))?", "", t, flags=re.I)
    t = re.sub(r"adults?[-\s]?only (?:[A-Za-z]+ ){0,2}(?:pools?|wings?|zone|section|area|floor|beach|manor|tower|lounge)\b", "", t, flags=re.I)
    return re.sub(r"no children under \d+ in the [a-z ]*rooms", "", t, flags=re.I)


# slug, title, short label, one-line description, test(h, text) -> bool
COLLECTIONS: list[dict[str, Any]] = [
    {"slug": "overwater-villas", "title": "Best overwater villas", "short": "Overwater villas",
     "sub": "Villas over the lagoon in the Maldives, French Polynesia and beyond, best StayOdds score first.",
     "test": lambda h, t: h.get("id") not in NO_WATER_VILLAS
     and (bool(re.search(r"over-?water|water villa|water bungalow|lagoon villa|water pavilion|on stilts", t))
          or h.get("country") in ("Maldives", "French Polynesia"))},
    {"slug": "safari-lodges", "title": "Best safari lodges & camps", "short": "Safari lodges", "cover": "sabi-sabi-earth-lodge",
     "sub": "Lodges and tented camps in Africa's great game reserves, best StayOdds score first.",
     "test": lambda h, t: h.get("country") in SAFARI_COUNTRIES
     and bool(re.search(r"safari|game (reserve|drive|lodge)|tented|\bcamp\b|maasai|masai|mara\b|serengeti|ngorongoro|"
                        r"kruger|sabi sand|okavango|delta|chobe|kalahari|volcanoes|gorilla|bwindi|grumeti|wilderness|"
                        r"andbeyond|&beyond|singita|londolozi|lion sands|reserve", t))},
    {"slug": "ski-hotels", "title": "Best ski hotels & chalets", "short": "Ski hotels",
     "sub": "Hotels in the world's great ski resorts, from the Alps to the Rockies and Japan.",
     "test": lambda h, t: bool(SKI_PLACES.search(f"{h.get('location') or ''} {h.get('name') or ''}"))
     or bool(re.search(r"ski-in|ski in|ski-out|on the slopes|\bpistes?\b|ski resort", t))},
    {"slug": "adults-only", "title": "Best adults-only hotels", "short": "Adults only",
     "sub": "Hotels that only take adults: quieter pools, calmer dinners.",
     "test": lambda h, t: bool(re.search(r"adults?[ -]only|adult-only|no children|over-?16s only|over-?18s only", whole_hotel_only(t)))},
    {"slug": "private-islands", "title": "Best private island resorts", "short": "Private islands",
     "sub": "A whole island to share with only a few other guests.",
     "test": lambda h, t: bool(re.search(r"private island|private-island|own island", t))},
    {"slug": "ryokans", "title": "Best ryokans & onsen stays", "short": "Ryokans",
     "sub": "Traditional Japanese inns with hot-spring baths and kaiseki dinners.",
     "test": lambda h, t: h.get("country") == "Japan" and bool(re.search(r"ryokan|onsen|hot spring|kaiseki|hoshinoya", t))},
    {"slug": "castles-and-palaces", "title": "Best castle & palace hotels", "short": "Castles & palaces",
     "sub": "Stay in a real castle, palace, château or palazzo.",
     "test": lambda h, t: bool(re.search(r"\b(castle|palace|ch[aâ]teau|schloss|palazzo|castello|palacio|fort)\b",
                                         (h.get("name") or "").lower()))
     and not NOT_A_PALACE.search(h.get("name") or "")},
    {"slug": "desert-escapes", "title": "Best desert escapes", "short": "Desert escapes",
     "sub": "Dunes, canyons and starry skies, from the Sahara to Utah.",
     "test": lambda h, t: bool(re.search(r"\bdesert\b|\bdunes?\b|sahara|wadi|canyon point|kalahari|sossusvlei|atacama", t))},
]

# Written guide for each collection (Oliver 11 Dec 2026: AdSense wants more original writing on stayodds.com)
GUIDE_TEXT: dict[str, str] = {
    "overwater-villas": "An overwater villa is worth the money when the water under it is worth looking at. Ask which side of the jetty the villa faces: sunset villas cost more and get the evening light, sunrise villas are often calmer and cheaper. Check that the ladder goes straight into swimmable water rather than a shallow sandbank, and whether the house reef is close enough to snorkel from the deck. Seaplane transfers and meal plans can add as much as the room itself, so compare the full price.",
    "safari-lodges": "The lodge matters less than the land it sits on. A camp inside a private concession can drive off-road and run night drives, which most national-park camps cannot, and that decides how close you get. Look at the number of guests per vehicle, whether game drives and park fees are included, and the season: the dry months put the animals around the waterholes, while the green season brings lower prices and newborn animals.",
    "ski-hotels": "For a ski trip the location within the resort counts as much as the hotel. Ski-in, ski-out sounds simple but often means a short walk or a shuttle, so read the small print. Boot rooms, a ski valet and lift-pass sales at the desk save a lot of time each morning. Early and late season bring the best prices, while snow is surest from mid January to early March in the Alps.",
    "adults-only": "Adults-only can mean very different things. Some hotels never take children, others only keep certain pools or restaurants adult-only, and a few set the age limit at 12 or 16. Read the policy before you book. The best ones use the quiet well, with more space around the pool, later dinners and fewer room types.",
    "private-islands": "On a private island the island is the hotel, so everything from food to transfers costs island prices. Find out how you get there and how long it takes, whether meals and drinks are included, and how many other guests share the island. With only a few villas, the quality of the staff shapes the whole stay, which is why guest reviews matter here more than usual.",
    "ryokans": "A ryokan stay is built around the evening: a long kaiseki dinner, often served in your room, then the hot-spring baths. Check whether your room has its own open-air bath or whether you use the shared baths, which may have set hours for men and women. Most ryokans include dinner and breakfast in the price, so compare like with like, and expect futons on tatami in traditional rooms.",
    "castles-and-palaces": "A grand building does not always make a comfortable hotel. In castles and palaces, room sizes and views vary a lot between the historic wing and newer extensions, so ask which part your room is in. Thick walls can mean weak wifi and few lifts. The best of them keep the history while running like a modern luxury hotel.",
    "desert-escapes": "Desert hotels are about space, silence and the sky. Days can be very hot and nights cold, so check when the pools are heated and when activities run. Most offer dune drives, camel rides or stargazing; see which are included. The best months are usually the cooler ones, from October to April north of the equator.",
    "christmas-in-lapland": "Lapland at Christmas means snow, reindeer, huskies and four or five hours of soft blue daylight, with the northern lights possible on clear nights. Rovaniemi has Santa Claus Village on the Arctic Circle and is the easiest to reach, with direct winter flights from the UK; Saariselkä, Inari and Levi are quieter and darker, so better for the aurora. Glass igloos and treehouses sell out first for Christmas week and New Year, so book early, and check what the price includes: many places bundle husky or reindeer safaris, snowmobiles and warm clothing. Expect minus 10 to minus 25 °C, so bring thermal layers even where suits are lent.",
    "northern-lights": "Seeing the aurora takes darkness, clear skies and luck. These hotels sit far enough north to see it on a good night between September and March. Choose a place away from town lights, stay three nights or more to give the weather a chance, and look for hotels that offer a wake-up call when the lights appear or rooms with glass roofs.",
    "christmas-markets": "These hotels are close enough to a well-known Christmas market to walk there and back. Most markets open from late November to Christmas Eve, and a few stay on into early January. Weekends are busy and prices rise, so a midweek stay gets you quieter stalls and better room rates.",
    "winter-sun": "These hotels are warm when Europe is cold, from December to March. Check the local rainy season before you book: the Caribbean, the Gulf and the Indian Ocean are at their best in this window, while parts of Southeast Asia can still be wet. School holidays push prices up sharply over Christmas and February half-term.",
    "budget-gems": "Here guest scores are high and prices are low for the area. A budget gem usually means a smaller hotel that does a few things very well, such as a friendly team, a good breakfast or a great location, rather than one with every facility. Check what is included and how far it is from what you want to see.",
}


def _guide_html(c: dict[str, Any], rows: list[dict[str, Any]], score) -> str:
    txt = GUIDE_TEXT.get(c["slug"], "")
    countries = sorted({h.get("country") for h in rows if h.get("country")})
    top = [h for h in rows[:3]]
    facts = f"This list has {len(rows)} hotels in {len(countries)} {'country' if len(countries) == 1 else 'countries'}."
    if top:
        names = [f"{h['name']} ({score(h)})" if score(h) is not None else h["name"] for h in top]
        facts += " The highest scored are " + (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]) + "."
    prices = sorted(int((h.get("priceSnapshot") or {}).get("nightlyGbp")) for h in rows
                    if isinstance((h.get("priceSnapshot") or {}).get("nightlyGbp"), (int, float)) and (h.get("priceSnapshot") or {}).get("nightlyGbp") > 0)
    if len(prices) >= 3:
        mid = prices[len(prices) // 2]
        facts += f" In our latest price check, rooms ran from £{prices[0]:,} to £{prices[-1]:,} a night, with half of them under £{mid:,}."
    filmed = sum(1 for h in rows if h.get("visitedByUs"))
    if filmed:
        facts += f" We have stayed at and filmed {filmed} of them ourselves."
    return (f'<section class="co-guide" style="margin:6px 0 18px;max-width:780px;font-size:15.5px;line-height:1.6">'
            + (f'<h2 style="font-size:18px;margin:0 0 6px">What to look for</h2><p>{esc(txt)}</p>' if txt else "")
            + f'<p>{esc(facts)}</p></section>')

def _lat(h: dict[str, Any]) -> float | None:
    try:
        return float(h.get("lat"))
    except (TypeError, ValueError):
        return None


AURORA_PLACES = re.compile(r"lofoten|nusfjord|troms[oø]|abisko|kiruna|lapland|rovaniemi|saariselk|levi\b|svalbard|"
                           r"fairbanks|yukon|yellowknife|greenland|ilulissat", re.I)
# Lapland towns, for hotels whose map pin isn't in yet (Finland, Sweden, Troms and Finnmark)
LAPLAND_PLACES = re.compile(r"lapland|lappi|rovaniemi|saariselk|inari|ivalo|nellim|levi\b|kittil|k[oö]ng[aä]s|muonio|ranua|pallas|"
                            r"sodankyl|harads|kiruna|jukkasj|abisko|kangos|kalix|gunnarsbyn|lule[aå]|alta\b|kirkenes|lyngen|olderdalen|utsjoki|luosto|riksgr|ul[oø]ya|"
                            r"malangen|balsfjord|troms[oø]|finnmark", re.I)
# stays built for the Arctic winter: glass igloos, aurora cabins, ice and snow hotels, treehouses, wilderness lodges
LAPLAND_THEMED = re.compile(r"igloo|iglut|glass|aurora|northern light|ice ?hotel|snow ?hotel|tree ?house|treehotel|arctic bath|"
                            r"wilderness|skyland|skyra|star arctic|apukka|octola|torassieppi|beana|mobile cabins|lyngen|niehku|"
                            r"abisko|arctic panorama|ripan|m[aá]tt[aá]r|sky ounasvaara|husky|natur lodge|j[aá]vri|kakslauttanen", re.I)
XMAS_MARKETS = re.compile(r"vienna|wien|prague|praha|strasbourg|colmar|munich|münchen|nuremberg|nürnberg|salzburg|"
                          r"copenhagen|zurich|zürich|budapest|tallinn|cologne|köln|dresden|brussels|bruges|innsbruck|basel|"
                          r"krak[oó]w|edinburgh|riga|stockholm|berlin|hamburg|frankfurt", re.I)
# warm in December and January
WINTER_SUN = {"Maldives", "Seychelles", "Mauritius", "Thailand", "United Arab Emirates", "Oman", "Barbados", "Saint Lucia",
              "St Lucia", "Antigua and Barbuda", "Bahamas", "Turks and Caicos Islands", "Anguilla", "Saint Barthélemy",
              "St Barts", "British Virgin Islands", "Mexico", "Sri Lanka", "Indonesia", "French Polynesia", "Fiji",
              "Mozambique", "Costa Rica", "Jamaica", "Dominican Republic", "Puerto Rico", "Cayman Islands", "Grenada",
              "Saint Vincent and the Grenadines", "Vietnam", "Cambodia", "Philippines", "Malaysia", "Singapore", "Egypt",
              "Qatar", "Cape Verde", "Brazil", "Colombia", "Belize", "Australia", "South Africa"}

# winter collections (Dec 2026, Oliver): shown first from November to February
COLLECTIONS += [
    # Oliver 14 Dec 2026: "a Christmas Lapland list": Finnish, Swedish and Norwegian Lapland (above 65.5° N), the same
    # rule the app's search uses for "Lapland" (stayscore-app lib/placeAreas.ts)
    # Oliver 15 Dec 2026: the list looked "boring", so the glass igloos, aurora cabins, ice and tree hotels and wilderness
    # lodges come first (best score first among them), then the ordinary hotels
    {"slug": "christmas-in-lapland", "title": "Best hotels for Christmas in Lapland", "short": "Christmas in Lapland", "winter": True,
     "first": LAPLAND_THEMED, "skip": {"lapland-guesthouse"},  # Oliver 15 Dec: a small guesthouse, not a Lapland Christmas stay
     "sub": "Snow, reindeer and the northern lights: Finnish, Swedish and Norwegian Lapland for Christmas and New Year.",
     "test": lambda h, t: (h.get("country") in ("Finland", "Sweden", "Norway") and _lat(h) is None
                           and bool(LAPLAND_PLACES.search(f"{h.get('location') or ''} {h.get('name') or ''}")))
                         or (h.get("country") in ("Finland", "Sweden") and (_lat(h) or 0) >= 65.5)
                         # Norway's Lapland is Troms and Finnmark (Tromsø eastwards), not Lofoten
                         or (h.get("country") == "Norway" and (_lat(h) or 0) >= 68.5 and float(h.get("lng") or 0) >= 17)},
    {"slug": "northern-lights", "title": "Best hotels for the Northern Lights", "short": "Northern Lights", "winter": True,
     "sub": "Far enough north to see the aurora on clear, dark nights, September to March.",
     "test": lambda h, t: ((_lat(h) or 0) >= 63.5 or h.get("country") == "Iceland"
                           or bool(AURORA_PLACES.search(f"{h.get('location') or ''} {h.get('name') or ''}")))},
    {"slug": "christmas-markets", "title": "Best hotels for Christmas markets", "short": "Christmas markets", "winter": True, "cover": "altstadt-vienna",
     "sub": "Europe's Christmas-market cities, from Vienna and Prague to Copenhagen.",
     "test": lambda h, t: bool(XMAS_MARKETS.search(f"{h.get('city') or ''} {h.get('location') or ''}"))},
    {"slug": "winter-sun", "title": "Best hotels for winter sun", "short": "Winter sun", "winter": True, "cap": 100,
     "sub": "The 100 best-scored hotels where December and January are warm and sunny.", "cover": "ambergris-cay-turks-caicos",
     "test": lambda h, t: h.get("country") in WINTER_SUN},
]

# budget but high quality (Oliver, 7 Dec 2026): midscale brands or a price range topping out at £180 or less, that
# guests rate 88% or more from at least 200 reviews
BUDGET_BRANDS = re.compile(r"^(ibis( styles| budget)?|holiday inn( express)?|hyatt (place|house)|fairfield( by marriott)?|"
                           r"moxy|citizenm|premier inn|hampton( by hilton)?|hilton garden inn|aloft( hotels)?|"
                           r"element( by (westin|marriott))?|motel one|yotel|novotel|mercure|courtyard( by marriott)?|"
                           r"four points( by sheraton)?|tryp|ruby|zoku|boutique capsule)$", re.I)


def _max_price(h: dict[str, Any]) -> int | None:
    m = re.findall(r"£([\d,]+)", h.get("priceRange") or "")
    return max(int(x.replace(",", "")) for x in m) if m else None


def _budget_gem(h: dict[str, Any]) -> bool:
    g = ((h.get("verifiedGuest") or {}).get("licensed") or {})
    n, rc = g.get("normalized100"), g.get("reviewCount") or 0
    if not n or n > 100 or n < 88 or rc < 200:
        return False
    mp = _max_price(h)
    if mp is not None:
        return mp <= 180
    return bool(BUDGET_BRANDS.match((h.get("brand") or "").strip()))


COLLECTIONS.append(
    {"slug": "budget-gems", "title": "Best budget hotels that guests love", "short": "Budget gems",
     "sub": "Affordable hotels guests rate like luxury ones: 88% or more from at least 200 reviews.",
     "test": lambda h, t: _budget_gem(h)})

from datetime import date as _date, timedelta as _days  # noqa: E402

if _date.today().month in (11, 12, 1, 2):
    COLLECTIONS.sort(key=lambda c: not c.get("winter"))

MIN_IN_COLLECTION = 4

# New hotels (Oliver, 1 Jan 2027: "are they in a new hotel list as well?"). It fills itself from the date every hotel row
# carries (created_at in data/app-tables.json): latest day first, best score first within a day, off the list after
# NEW_DAYS days, and no list at all when nothing is new. The hotels StayOdds was first filled with (to 29 Dec 2026) are
# not "new", so the list starts with the ones added from NEW_FROM on.
NEW_DAYS = 60
NEW_FROM = "2027-01-01"
NEW: dict[str, Any] = {"slug": "new-hotels", "title": "New hotels", "short": "New hotels",
                       "sub": "Just added to StayOdds, newest first.", "newest": True}


def _added() -> dict[str, str]:
    """hotel id -> the day it was added"""
    try:
        rows = json.loads((ROOT / "data" / "app-tables.json").read_text(encoding="utf-8"))["properties"]
    except (OSError, ValueError, KeyError):
        return {}
    return {p["id"]: str(p.get("created_at") or "")[:10] for p in rows}


def new_hotels(hotels: list[dict[str, Any]], added: dict[str, str], score: Callable[[dict[str, Any]], int | None],
               today: _date | None = None) -> list[dict[str, Any]]:
    since = max(NEW_FROM, ((today or _date.today()) - _days(days=NEW_DAYS)).isoformat())
    rows = [h for h in hotels if added.get(h["id"], "") >= since and score(h) is not None]
    rows.sort(key=lambda h: (-(score(h) or 0), h["name"].lower()))
    rows.sort(key=lambda h: added[h["id"]], reverse=True)  # keeps the score order within a day
    return rows


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def _text(h: dict[str, Any]) -> str:
    kf = " ".join(str(v) for v in (h.get("keyFacts") or {}).values())
    return " ".join(str(h.get(k) or "") for k in ("name", "location", "country", "verdict", "standout", "whereWeDiffer")).lower() + " " + kf.lower()


def _photos() -> dict[str, list[str]]:
    try:
        g = json.loads((ROOT / "data" / "hotel-gallery.json").read_text(encoding="utf-8"))
        g = g.get("hotels", g)
        return {k: [p["u"] if isinstance(p, dict) else p for p in (v.get("photos", v) if isinstance(v, dict) else v)] for k, v in g.items()}
    except Exception:
        return {}


def _logos() -> dict[str, str]:
    try:
        b = json.loads((ROOT / "data" / "brand-logos.json").read_text(encoding="utf-8"))["brands"]
        return {k: "/" + v["file"] for k, v in b.items() if v.get("file") and (ROOT / v["file"]).exists()}
    except Exception:
        return {}


def _cover(c: dict[str, Any], sel: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    rows = sel[c["slug"]]
    return next((h for h in rows if h["id"] == c.get("cover")), rows[0])


def select(hotels: list[dict[str, Any]], score: Callable[[dict[str, Any]], int | None]) -> dict[str, list[dict[str, Any]]]:
    live = [h for h in hotels if "closed" not in str((h.get("propertyStatus") or {}).get("operatingStatus", "open")).lower()]
    out: dict[str, list[dict[str, Any]]] = {}
    for c in COLLECTIONS:
        rows = [h for h in live if c["test"](h, _text(h)) and score(h) is not None and h["id"] not in c.get("skip", ())]
        rows.sort(key=lambda h: (not (c.get("first") and c["first"].search(h["name"])), -(score(h) or 0), h["name"].lower()))
        if c.get("cap"):
            rows = rows[: c["cap"]]
        if len(rows) >= MIN_IN_COLLECTION:
            out[c["slug"]] = rows
    fresh = new_hotels(live, _added(), score)
    if fresh:
        out[NEW["slug"]] = fresh
    return out


CSS = """
<style>
.co-grid{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:18px}
.co-card{position:relative;border-radius:18px;overflow:hidden;background:#3A342F;aspect-ratio:4/3;box-shadow:0 6px 22px rgba(15,23,42,.14)}
.co-card a{position:absolute;inset:0;color:#fff;text-decoration:none}
.co-card img.co-ph{width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s}
.co-card:hover img.co-ph{transform:scale(1.04)}
.co-card .co-shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 35%,rgba(0,0,0,.78))}
.co-card .co-txt{position:absolute;left:14px;right:14px;bottom:12px}
.co-card .co-name{font-weight:800;font-size:18px;line-height:1.2;text-shadow:0 1px 6px rgba(0,0,0,.4)}
.co-card .co-loc{font-size:13px;opacity:.9;margin-top:2px}
.co-pct{position:absolute;top:12px;right:12px;background:#ff5d22;color:#fff;font-weight:800;font-size:15px;padding:5px 10px;border-radius:999px;box-shadow:0 2px 8px rgba(0,0,0,.25)}
.co-rank{position:absolute;top:12px;left:12px;background:rgba(255,255,255,.92);color:#0f172a;font-weight:800;font-size:13px;min-width:28px;height:28px;border-radius:999px;display:flex;align-items:center;justify-content:center;padding:0 8px}
.co-logo{display:inline-flex;align-items:center;background:#fff;border-radius:8px;padding:4px 8px;height:30px;margin:0 0 8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
.co-logo img{max-height:22px;max-width:96px;display:block}
.co-film{display:inline-block;margin-top:6px;background:#FFE4D6;color:#9A3412;font-size:11.5px;font-weight:700;padding:2px 8px;border-radius:999px}
.co-tabs{display:flex;gap:8px;overflow-x:auto;padding:2px 0 8px;margin:0 0 18px}
.co-tabs a{flex:none;padding:8px 14px;border-radius:999px;border:1px solid #FDBA74;background:#FFF7ED;color:#9A3412;font-size:13.5px;font-weight:700;text-decoration:none}
.co-tabs a.on{background:#FF5D22;border-color:#FF5D22;color:#fff}
.co-big{aspect-ratio:16/10}
.co-big .co-name{font-size:24px}
.co-count{font-size:13px;font-weight:700;opacity:.95;margin-top:4px}
</style>
"""


THUMBS = {p.stem for p in (ROOT / "assets" / "thumbs").glob("*.webp")}


_SHARP: dict[str, str] | None = None


def _sharp(hid: str) -> str:
    """A 1500px+ landscape photo from the hotel's own gallery, measured 6 Dec 2026 (data/collection-photos.json):
    the big collection cards looked soft with the 800px card copies (Oliver)."""
    global _SHARP
    if _SHARP is None:
        try:
            _SHARP = json.loads((Path(__file__).resolve().parent.parent / "data" / "collection-photos.json").read_text(encoding="utf-8")).get("photos", {})
        except (OSError, ValueError):
            _SHARP = {}
    return _SHARP.get(hid, "")


def _imgs(h: dict[str, Any], photos: dict[str, list[str]]) -> list[str]:
    """Best first: a sharp gallery photo when we measured one, our own saved copy, then the hotel's gallery (remote),
    then its listed thumbnail. Each later one is the fallback if a photo fails to load."""
    out: list[str] = []
    if _sharp(h["id"]):
        out.append(_sharp(h["id"]))
    # Oliver (8 Dec 2026): real hotel photos on cards, not our video thumbnails or the placeholder art,
    # so the hotel's own gallery comes before our saved card photo / thumbnail
    out += (photos.get(h["id"]) or [])[:3]
    if h.get("cardPhoto"):
        out.append("/" + h["cardPhoto"])
    if h["id"] in THUMBS:
        out.append(f"/assets/thumbs/{h['id']}.webp")
    if (h.get("thumbnail") or "").startswith("assets/"):
        out.append("/" + h["thumbnail"])
    out += (photos.get(h["id"]) or [])[:3]
    if str(h.get("thumbnail") or "").startswith("http"):
        out.append(h["thumbnail"])
    seen: list[str] = []
    for u in out:
        if u not in seen:
            seen.append(u)
    return seen


def _img(h: dict[str, Any], photos: dict[str, list[str]]) -> str:
    l = _imgs(h, photos)
    return l[0] if l else ""


def _img_tag(h: dict[str, Any], photos: dict[str, list[str]], alt: str) -> str:
    l = _imgs(h, photos)
    if not l:
        return ""
    rest = "|".join(l[1:])
    # if a photo fails to load, try the next one; with none left, hide it (the card's colour shows instead)
    onerr = "var n=(this.dataset.next||'').split('|').filter(Boolean);if(n.length){this.dataset.next=n.slice(1).join('|');this.src=n[0];}else{this.remove();}"
    return (f'<img class="co-ph" src="{esc(l[0])}" data-next="{esc(rest)}" onerror="{esc(onerr)}" alt="{esc(alt)}" '
            'loading="lazy" referrerpolicy="no-referrer">')


_LOGO_ALIAS = {"Taj": "Taj Hotels", "The Oberoi": "Oberoi", "Bulgari": "Bulgari Hotels", "Peninsula": "The Peninsula",
               "Montage Hotels": "Montage", "Rosewood Hotels": "Rosewood", "Rosewood Hotels & Resorts": "Rosewood",
               "Conrad Hotels": "Conrad", "Nobu": "Nobu Hotels", "Auberge": "Auberge Resorts Collection",
               "Maybourne Group": "Maybourne", "SLH": "Small Luxury Hotels", "Small Luxury Hotels of the World": "Small Luxury Hotels",
               "Leading Hotels": "Leading Hotels of the World", "Sofitel Legend": "Sofitel", "Luxury Collection": "The Luxury Collection",
               "Marriott Luxury Collection": "The Luxury Collection", "Elewana": "Elewana Collection", "Thompson": "Thompson Hotels"}
# names that say the brand even when the brand field is empty or a group ("Marriott / EDITION")
_NAME_BRANDS = ["Ritz-Carlton Reserve", "Ritz-Carlton", "Ritz Carlton", "St. Regis", "Four Seasons", "Six Senses", "InterContinental",
                "Mandarin Oriental", "EDITION", "Park Hyatt", "Grand Hyatt", "Hyatt Regency", "Hyatt Centric", "Hyatt Ziva", "Hyatt Zilara", "Andaz", "Alila",
                "Waldorf Astoria", "Conrad", "JW Marriott", "W ", "Luxury Collection", "Autograph Collection", "Shangri-La", "Fairmont",
                "Raffles", "Sofitel", "Banyan Tree", "Anantara", "Rosewood", "Belmond", "Aman", "Capella", "One&Only", "Kempinski",
                "Jumeirah", "Regent", "Kimpton", "Langham", "Peninsula", "Oberoi", "Taj ", "Bulgari", "Bvlgari", "Thompson", "Auberge",
                "Rocco Forte", "Dorchester Collection", "Nobu", "Montage", "COMO", "Janu", "Vignette Collection", "Le Méridien", "Westin"]
_NAME_KEY = {"Ritz Carlton": "Ritz-Carlton", "W ": "W Hotels", "Luxury Collection": "The Luxury Collection", "Taj ": "Taj Hotels",
             "Bulgari": "Bulgari Hotels", "Bvlgari": "Bulgari Hotels", "Peninsula": "The Peninsula", "Thompson": "Thompson Hotels",
             "Auberge": "Auberge Resorts Collection", "Nobu": "Nobu Hotels"}


def _logo_for(h: dict[str, Any], logos: dict[str, str]) -> str:
    b = (h.get("brand") or "").strip()
    for k in (b, b.split("/")[-1].strip(), _LOGO_ALIAS.get(b, ""), _LOGO_ALIAS.get(b.split("/")[-1].strip(), "")):
        if k and logos.get(k):
            return logos[k]
    name = " " + (h.get("name") or "") + " "
    for nb in _NAME_BRANDS:
        if (" " + nb) in name or (nb.endswith(" ") and name.startswith(" " + nb)):
            k = _NAME_KEY.get(nb, nb)
            if logos.get(k):
                return logos[k]
    # independents: the hotel's own logo when we have one
    for d in ("hotel-logos-hd", "hotel-logos"):
        if (ROOT / "assets" / d / f"{h['id']}.png").exists() and usable(f"assets/{d}/{h['id']}.png"):
            return f"/assets/{d}/{h['id']}.png"
    return ""


def _card(i: int | None, h: dict[str, Any], pct: int, photos: dict[str, list[str]], logos: dict[str, str]) -> str:
    src = _img(h, photos)
    logo = _logo_for(h, logos)
    return (
        f'<li class="co-card"><a href="/stayodds/{esc(h["id"])}/">'
        + _img_tag(h, photos, h["name"])
        + '<span class="co-shade"></span>'
        + (f'<span class="co-rank">{i}</span>' if i else "") + f'<span class="co-pct">{pct}%</span>'
        + f'<span class="co-txt">'
        + (f'<span class="co-logo"><img src="{esc(logo)}" alt="{esc(h.get("brand"))}" loading="lazy"></span>' if logo else "")
        + f'<div class="co-name">{esc(h["name"])}</div>'
        f'<div class="co-loc">{esc(", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip()))}</div>'
        + ('<span class="co-film">&#9654; We filmed it</span>' if h.get("visitedByUs") else "")
        + f'</span><span class="co-tier">{score_mark(score_tier(h, pct), 44)}</span></a></li>'
    )


def _meta(head: str, title: str, desc: str, url: str) -> str:
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(title)} | StayOdds</title>", head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), head)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    return re.sub(r'<script type="application/ld\+json">.*?</script>', "", head, count=1, flags=re.S)


def write_collections(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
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

    photos, logos = _photos(), _logos()
    sel = select(hotels, score)
    live = [c for c in [NEW, *COLLECTIONS] if c["slug"] in sel]
    paths = ["/collections/"]
    tabs = lambda cur: "".join(  # noqa: E731
        f'<a href="/collections/{c["slug"]}/"{" class=on" if c["slug"] == cur else ""}>{esc(c["short"])}</a>' for c in live)
    for c in live:
        rows = sel[c["slug"]]
        url = f"{SITE}/collections/{c['slug']}/"
        newest = bool(c.get("newest"))  # in order of date, so no numbers on the cards
        desc = (f"{c['sub']} {len(rows)} hotels, each with its StayOdds score, photos and prices." if newest else
                f"{c['sub']} {len(rows)} hotels ranked by StayOdds score, with guest and critic scores and video reviews.")
        ld = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","name":%s,"url":%s,'
              '"numberOfItems":%d,"itemListElement":[%s]}</script>' % (
                  json.dumps(c["title"]), json.dumps(url), len(rows),
                  ",".join('{"@type":"ListItem","position":%d,"name":%s,"url":%s}' % (i, json.dumps(h["name"], ensure_ascii=False),
                           json.dumps(f"{SITE}/stayodds/{h['id']}/")) for i, h in enumerate(rows, 1))))
        body = (
            f'<main><div class="al-wrap"><div class="al-eyebrow">Collections</div><h1>{esc(c["title"])}</h1>'
            f'<p class="al-sub">{esc(c["sub"])} {len(rows)} hotels.</p>'
            f'<nav class="co-tabs" aria-label="Collections">{tabs(c["slug"])}</nav>'
            f'{_guide_html(c, sorted(rows, key=lambda h: -(score(h) or 0)) if newest else rows, score)}'
            f'<ol class="co-grid">{"".join(_card(None if newest else i, h, score(h), photos, logos) for i, h in enumerate(rows, 1))}</ol>'
            '<p class="al-note" style="margin-top:22px">'
            + ("" if newest else 'Ranked by StayOdds score (verified guests, published critics and our own filmed stays). '
               'A hotel is listed when its own description or location places it in this collection. ')
            + '<a href="/methodology/">How StayOdds scores hotels &rarr;</a></p></div></main>'
        )
        out = dist / "collections" / c["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            _meta(head, c["title"] if newest else f"{c['title']} {2026}", desc, url).replace("</head>", PAGE_CSS + CSS + ld + "</head>", 1) + body + foot + "</body>\n</html>\n",
            encoding="utf-8")
        paths.append(f"/collections/{c['slug']}/")
    if NEW["slug"] not in sel:  # nothing new: an old link goes to all collections
        gone = dist / "collections" / NEW["slug"]
        gone.mkdir(parents=True, exist_ok=True)
        (gone / "index.html").write_text(
            '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Collections | StayOdds</title>'
            '<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=/collections/">'
            '</head><body><a href="/collections/">Collections</a></body></html>\n', encoding="utf-8")
    # index
    cards = "".join(
        f'<li class="co-card co-big"><a href="/collections/{c["slug"]}/">'
        f'{_img_tag(_cover(c, sel), photos, "")}'
        '<span class="co-shade"></span>'
        f'<span class="co-txt"><div class="co-name">{esc(c["title"])}</div><div class="co-loc">{esc(c["sub"])}</div>'
        f'<div class="co-count">{len(sel[c["slug"]])} hotels &rarr;</div></span></a></li>'
        for c in live)
    page = (
        _meta(head, "Hotel collections: overwater villas, safari lodges, ski hotels & more",
              "The best overwater villas, safari lodges, ski hotels, adults-only hotels, private islands, ryokans and castles, ranked by StayOdds score.",
              f"{SITE}/collections/").replace("</head>", PAGE_CSS + CSS + "</head>", 1)
        + '<main><div class="al-wrap"><div class="al-eyebrow">Collections</div><h1>Find your kind of stay</h1>'
        '<p class="al-sub">Northern Lights, Christmas markets, winter sun, overwater villas, safari camps, ski chalets and more, each ranked by StayOdds score.</p>'
        f'<ol class="co-grid">{cards}</ol>'
        '<p class="al-actions" style="margin-top:22px"><a class="al-btn ghost" href="/lists/">Award lists &rarr;</a> '
        '<a class="al-btn ghost" href="/best/">Best by destination &rarr;</a> '
        '<a class="al-btn ghost" href="/matchups/">Hotel matchups &rarr;</a></p>'
        "</div></main>" + foot + "</body>\n</html>\n"
    )
    (dist / "collections").mkdir(parents=True, exist_ok=True)
    (dist / "collections" / "index.html").write_text(page, encoding="utf-8")
    # Home page: the collections as one slim row of photo cards (Oliver 6 Dec: they were hard to find), same as the apps
    strip_cards = "".join(
        f'<li><a class="soc-card" href="/collections/{c["slug"]}/">'
        f'{_img_tag(_cover(c, sel), photos, "")}'
        f'<span class="soc-txt"><b>{esc(c["short"])}</b><small>{len(sel[c["slug"]])} hotels</small></span></a></li>'
        for c in live)
    strip = (
        '<style>.soc{margin:22px 0 6px}.soc-head{display:flex;align-items:center;justify-content:space-between;margin:0 2px 10px}'
        '.soc-head h2{margin:0;font-size:26px;font-weight:800;letter-spacing:-.03em}.soc-head a{color:#E8501A;font-weight:800;text-decoration:none;font-size:16px}'
        '.soc-row{list-style:none;margin:0;padding:0 0 4px;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(150px,1fr);gap:10px;overflow-x:auto;scrollbar-width:none}'
        '.soc-row::-webkit-scrollbar{display:none}.soc-card{position:relative;display:block;height:232px;border-radius:24px;overflow:hidden;background:#1D1916;color:#fff;text-decoration:none}'
        '.soc-card .co-ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:transform .4s}.soc-card:hover .co-ph{transform:scale(1.04)}'
        '.soc-card:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 45%,rgba(0,0,0,.82))}'
        '.soc-txt{position:absolute;left:12px;right:12px;bottom:11px;z-index:1;display:flex;flex-direction:column}'
        '.soc-txt b{font-size:20px;line-height:1.15;letter-spacing:-.02em}.soc-txt small{font-size:14px;color:#E7DFD6;font-weight:700;margin-top:2px}</style>'
        '<div class="soc" aria-label="Collections"><div class="soc-head"><h2>Collections</h2>'
        '<a href="/collections/" style="color:#C2410C">See all &rarr;</a></div>'
        f'<ol class="soc-row">{strip_cards}</ol></div>'
    )
    home = dist / "index.html"
    if home.is_file():
        text = home.read_text(encoding="utf-8")
        if "<!--SO_COLLECTIONS_STRIP-->" in text:
            home.write_text(text.replace("<!--SO_COLLECTIONS_STRIP-->", strip, 1), encoding="utf-8")
    # data for the apps: ids only (the apps already have every hotel)
    app_cols = [{"slug": c["slug"], "title": c["title"], "short": c["short"], "sub": c["sub"],
                 "ids": [h["id"] for h in sel[c["slug"]]]} for c in live]
    # apps only: hotels bookable with free VIP perks (the website has its own /perks/ page, built by build_perks_page.py)
    try:
        _wh = json.loads((Path(__file__).resolve().parent.parent / "data" / "whatahotel-ids.json").read_text(encoding="utf-8"))
        _pk = sorted((h for h in hotels if h["id"] in _wh), key=lambda h: (-(score(h) or 0), h["name"].lower()))
        if _pk:
            app_cols.insert(0, {"slug": "vip-perks", "title": "Hotels with free VIP perks", "short": "VIP perks",
                                "sub": "Book through our travel-agent partner for extras like breakfast, a hotel credit and an upgrade.",
                                "ids": [h["id"] for h in _pk]})
    except (OSError, ValueError):
        pass
    app_cols.sort(key=lambda c: c["slug"] != NEW["slug"])  # right after the Top 10 and Guest Favourites (build_top_lists.py)
    (dist / "data" / "stayodds-collections.json").write_text(json.dumps({
        "collections": app_cols},
        separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return paths


def write_destinations_index(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    """/destinations/: every destination guide as a photo card (cover = its top-scoring hotel)."""
    from build_stayodds_site import DESTINATION_GUIDES, destination_matches

    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    photos = _photos()

    def score(h: dict[str, Any]) -> int:
        try:
            return int(compute(h).get("greatStayOdds") or 0)
        except Exception:
            return 0

    cards = []
    used: set[str] = set()  # Bali and Asia, or Greece and Europe, never show the same hotel
    for g in DESTINATION_GUIDES:
        if not (dist / "destinations" / g["slug"] / "index.html").is_file():
            continue
        rows = destination_matches(g, hotels)
        pics = [h for h in rows if _imgs(h, photos)]
        if not pics:
            continue
        cover = max([h for h in pics if h["id"] not in used] or pics, key=score)
        used.add(cover["id"])
        cards.append(
            f'<li class="co-card co-big"><a href="/destinations/{g["slug"]}/">'
            f'{_img_tag(cover, photos, "")}'
            '<span class="co-shade"></span>'
            f'<span class="co-txt"><div class="co-name">{esc(g["title"])}</div>'
            f'<div class="co-count">{len(rows):,} hotels</div></span></a></li>')
    if not cards:
        return []
    page = (
        _meta(head, "Luxury hotel guides by destination",
              "StayOdds destination guides: the best luxury hotels and resorts in the Maldives, Bali, Japan, Italy, the Caribbean and more, ranked by StayOdds score.",
              f"{SITE}/destinations/").replace("</head>", PAGE_CSS + CSS + "</head>", 1)
        + '<main><div class="al-wrap"><div class="al-eyebrow">Destinations</div><h1>Where do you want to go?</h1>'
        '<p class="al-sub">Every destination guide, with its hotels ranked by StayOdds score.</p>'
        f'<ol class="co-grid">{"".join(cards)}</ol>'
        '<p class="al-actions" style="margin-top:22px"><a class="al-btn ghost" href="/collections/">Collections &rarr;</a></p>'
        "</div></main>" + foot + "</body>\n</html>\n"
    )
    (dist / "destinations" / "index.html").write_text(page, encoding="utf-8")
    return ["/destinations/"]
