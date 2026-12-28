"""The photo tiles on the home page of stayodds.com (Oliver, 28 Dec 2026: "the website is a bit boring now compared to the
apps. It lacks lots of character"). Same rules as the app's DESIGN.md: a photo or one big number first, few words, colours
that mean something, and the detail behind a tap.

stayodds-src/compare/index.html holds a marker for each part; this fills them in the built home page, from data the site has:
  SO_HOME_TODAY    Score of the Day, Hotels near you, where it is warm and dry this month, and one place's cheapest month
  SO_HOME_COMPARE  two real hotels with today's scores, side by side
  SO_HOME_MAP      every hotel as a dot on the map (assets/home-map.svg is written here too)
  SO_HOME_FILMS    the four newest hotel films, from data/videos.json, which a workflow refreshes every two hours
  SO_HOME_AWARDS   Top 10, StayOdds Gold and StayOdds Recommended
  SO_HOME_PLACES   the destination guides as photos
Looks: assets/stayodds-tiles.css. The month and the day's hotel are chosen in the browser by assets/stayodds-today.js, so a
page built weeks ago still shows today's.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable

from build_collections import _imgs, _logo_for, _logos, _photos, esc
from logo_plates import plate as logo_plate

ROOT = Path(__file__).resolve().parent.parent
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = 35  # days of Score of the Day carried in the page, so its big photo is a sharp one; after that the script picks alone
PAIR = ("raffles-singapore", "marina-bay-sands")
# where to show for the sun, January to December: a well-known one of the places that are warm and dry then (checked against the figures)
SUNNY = ["Phu Quoc", "Riviera Maya", "Muscat", "Abu Dhabi", "Los Cabos", "Mallorca", "Lombok", "Bali", "Athens", "Mauritius", "Los Cabos", "Los Cabos"]
GUIDES = [("maldives", "Maldives", "MV"), ("bali-indonesia", "Bali & Indonesia", "ID"), ("europe", "Europe", "CH"),
          ("canary-islands", "Canary Islands", "ES"), ("mexico", "Mexico", "MX"), ("caribbean", "Caribbean", "JM"),
          ("americas", "Americas", "US"), ("asia", "Asia", "SG"), ("middle-east", "Middle East", "AE"), ("thailand", "Thailand", "TH"),
          ("indian-ocean-africa", "Indian Ocean & Africa", "SC"), ("bora-bora", "Bora Bora", "PF"), ("italy", "Italy", "IT"),
          ("japan", "Japan", "JP"), ("australia-new-zealand", "Australia & New Zealand", "AU"), ("greece", "Greece", "GR"),
          ("turkey", "Turkey", "TR"), ("egypt", "Egypt", "EG"), ("united-kingdom", "United Kingdom", "GB"), ("france", "France", "FR")]


def _sharp_photos() -> dict[str, str]:
    d = json.loads((ROOT / "data" / "sharp-photos.json").read_text(encoding="utf-8"))
    return {**d.get("other", {}), **d.get("same", {})}


def photo(src: str, back: str = "", alt: str = "", eager: bool = False) -> str:
    """a tile's photo; when the big one does not load, the saved copy, and with neither the tile's own colour shows"""
    err = f"this.onerror=function(){{this.remove()}};this.src='{back}'" if back and back != src else "this.remove()"
    return (f'<img class="pt-ph" src="{esc(src)}" alt="{esc(alt)}" onerror="{esc(err)}" decoding="async" '
            f'referrerpolicy="no-referrer"{"" if eager else " loading=" + chr(34) + "lazy" + chr(34)}>')


def list_tile(rank: str, h: dict[str, Any], src: str, back: str, logo: str, plate: str, small: str, extra: str = "", mark: str = "") -> str:
    """one hotel in a list (Top awards, Gold, Recommended): its photo, its place in the list, one big number"""
    where = ", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip())
    brand = f'<span class="{logo_plate(logo)}"><img src="{esc(logo)}" alt="{esc(h.get("brand"))}" loading="lazy"></span>' if logo else ""
    more = f'<span class="pt-s lt-aw">{extra}</span>' if extra else ""
    pic = photo(src, back) if src or back else ""
    return (f'<li class="lt-i"><a class="pt" href="/stayodds/{esc(h["id"])}/">{pic}<span class="lt-top">{rank}<span class="lt-r">{mark}'
            f'<span class="pt-plate"><b>{plate}</b><small>{small}</small></span></span></span><span class="pt-in">{brand}'
            f'<span class="pt-t{" is-long" if len(h["name"]) > 60 else ""}">{esc(h["name"])}</span><span class="pt-s">{esc(where)}</span>{more}</span></a></li>')


def _saved(h: dict[str, Any]) -> str:
    t = str(h.get("cardPhoto") or h.get("thumbnail") or "")
    return t if t.startswith("http") else "/" + t.lstrip("./") if t else ""


def _picks(dist: Path, sharp: dict[str, str], logos: dict[str, str]) -> dict[str, list[str]]:
    """day number -> [id, name, where, score, photo, saved photo, logo], by the same sum as stayodds-today.js and the apps"""
    d = json.loads((ROOT / "data" / "stayodds-index.json").read_text(encoding="utf-8"))
    pool = [h for h in d.get("hotels", d) if h.get("id") and h.get("stayOdds") and (h.get("cardPhoto") or h.get("thumbnail"))
            and (((h.get("verifiedGuest") or {}).get("licensed") or {}).get("reviewCount") or 0) >= 500 and h["stayOdds"] >= 88]
    if not pool:
        return {}
    first, out = int(time.time() // 86400) - 1, {}
    for day in range(first, first + DAYS):
        h = pool[(day * 7919) % len(pool)]
        where = ", ".join(x for x in (h.get("location"), h.get("country")) if x)
        out[str(day)] = [h["id"], h["name"], where, h["stayOdds"], sharp.get(h["id"], ""), _saved(h), (lg := _logo_for(h, logos)), int("is-pale" in logo_plate(lg))]
    return out


def _this_month(hotels: list[dict[str, Any]], sharp: dict[str, str]) -> list[dict[str, Any]]:
    """for each month: a place by the sea that is warm and dry, and a place with its cheapest month (the Insights figures)"""
    from build_insights import _guest
    from year_insights import page_data

    year = page_data(hotels, _guest) or {}
    by = {h["id"]: h for h in hotels}
    if not year:
        return []
    # a place whose hotel has no sharp photo is left out: these tiles are big
    pic = lambda x: [sharp.get(x["id"], ""), _saved(by[x["id"]])] if x["id"] in by else ["", ""]  # noqa: E731
    swing = [x for x in year["swing"] if x["loP"] <= -15 and pic(x)[0]]
    out = []
    for m in range(12):
        warm = [x for x in year["wx"] if x.get("sea") and 26 <= x["h"][m] <= 31 and x["r"][m] <= 45 and pic(x)[0]]
        warm.sort(key=lambda x: (x["place"] != SUNNY[m], x["r"][m]))
        w = warm[0] if warm else None
        near = [x for x in swing if not w or x["country"] != w["country"]] or swing
        c = near[m % len(near)] if near else None
        out.append({"w": [w["place"], w["h"][m], *pic(w)] if w else None,
                    "c": [c["place"], MONTHS[c["lo"]], *pic(c), -c["loP"]] if c else None})
    return out


def _map_svg(dist: Path, hotels: list[dict[str, Any]]) -> None:
    """every hotel as a dot, on the same flat map as assets/home/dots.webp (360 by 180, north at the top)"""
    seen = {(round(h["lng"] * 2) / 2, round(h["lat"] * 2) / 2) for h in hotels if h.get("lat") and h.get("lng")}
    path = "".join(f"M{x + 180:g} {90 - y:g}h0" for x, y in sorted(seen))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 180"><path d="{path}" fill="none" stroke="#FF8B5E" '
           'stroke-width="1.7" stroke-linecap="round"/></svg>')
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    (dist / "assets" / "home-map.svg").write_text(svg, encoding="utf-8")


def _count(dist: Path, page: str, words: str) -> str:
    f = dist / "lists" / page / "index.html"
    m = re.search(r"(\d+) " + words, f.read_text(encoding="utf-8")) if f.is_file() else None
    return f"{m.group(1)} {words}" if m else ""


def _films(by: dict[str, dict[str, Any]], sharp: dict[str, str], photos: Any, compute: Callable) -> str:
    """the four newest full films of a hotel we score: the hotel's own photo, never people; the name opens the film"""
    from build_home_content import reviews

    slugs = reviews()[1]
    v = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
    v = v if isinstance(v, list) else v["videos"]
    tiles: list[str] = []
    seen: set[str] = set()
    for x in sorted(v, key=lambda x: x.get("publishedAt") or "", reverse=True):
        h = by.get(slugs.get(x["id"], ""))
        if not h or h["id"] in seen or x.get("isShort") is True or len(tiles) == 4:
            continue
        seen.add(h["id"])
        imgs = _imgs(h, photos)
        tiles.append(f'<a class="pt ht-film" href="{esc(x["url"])}" target="_blank" rel="noopener">{photo(sharp.get(h["id"]) or imgs[0], _saved(h))}'
                     f'<span class="ht-play" aria-hidden="true"></span><span class="pt-plate"><b>{compute(h).get("greatStayOdds")}%</b></span>'
                     f'<span class="pt-in"><span class="pt-t">{esc(h["name"].split(",")[0])}</span><span class="pt-s">{esc(h.get("location") or "")}</span></span></a>')
    return ('<div class="ht-films-head"><h2>Our latest films</h2><a href="https://www.youtube.com/@TheUnchartedItinerary" target="_blank" rel="noopener">All films</a></div>'
            f'<div class="ht-films">{"".join(tiles)}</div>') if len(tiles) == 4 else ""


def write_home(dist: Path, hotels: list[dict[str, Any]], compute: Callable) -> None:
    home = dist / "index.html"
    text = home.read_text(encoding="utf-8")
    sharp, logos, photos = _sharp_photos(), _logos(), _photos()
    by = {h["id"]: h for h in hotels}

    # today: the pick is drawn by the script (it knows the day); its box is held open so nothing jumps
    months = _this_month(hotels, sharp)
    now = months[date.today().month - 1] if months else {}
    data = json.dumps({"p": _picks(dist, sharp, logos), "m": months}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    def month_tile(kind: str, href: str, kicker: str) -> str:
        x = now.get(kind)
        if not x:
            return ""
        big = f"{x[1]}°" if kind == "w" else x[1]
        extra = "" if kind == "w" else f'<span class="pt-s">{x[4]}% below usual</span>'
        return (f'<a class="pt {"is-sun" if kind == "w" else "is-good"} ht-half" id="htMonth{kind.upper()}" href="{href}">{photo(x[2], x[3])}'
                f'<span class="pt-in"><span class="pt-k">{kicker}</span><b class="pt-big{"" if kind == "w" else " is-word"}">{big}</b><span class="pt-n">{esc(x[0])}</span>{extra}</span></a>')

    today = (
        '<div class="ht-grid"><div class="ht-pick" id="htPick"></div>'
        f'<div class="pt ht-near">{photo("/assets/home/near.webp")}<div class="pt-in"><h2 class="pt-t">Hotels near you</h2>'
        '<button type="button" class="pt-btn" id="tnNearBtn">Show hotels near me</button>'
        '<span class="pt-s">Your location stays in your browser.</span></div></div>'
        + month_tile("w", "/insights/#weather", "Sunny this month") + month_tile("c", "/insights/#prices", "Cheapest month")
        + '<div class="tn-list" id="tnNearList" aria-live="polite"></div></div>'
        f'<script type="application/json" id="htData">{data}</script>')

    # compare: two real hotels, with the scores they have today
    halves = ""
    for hid in PAIR:
        h = by.get(hid)
        if not h:
            continue
        pct, l = compute(h).get("greatStayOdds"), _imgs(h, photos)
        halves += (f'<span class="ht-vs">{photo(sharp.get(hid) or l[0], _saved(h))}<span class="pt-plate"><b>{pct}%</b></span>'
                   f'<span class="ht-vs-n">{esc(h["name"])}</span></span>')
    _map_svg(dist, hotels)

    # awards: a photo with the number ten, then each logo on its own colour
    top = dist / "top-10" / "index.html"
    one = re.search(r'/stayodds/([a-z0-9-]+)/', top.read_text(encoding="utf-8").split("<main", 1)[-1]) if top.is_file() else None
    lead = by.get(one.group(1)) if one else None
    from build_top_lists import _imgs as lead_photos

    awards = ('<div class="ht-awards">'
              + (f'<a class="pt ht-ten" href="/top-10/">{photo(lead_photos(lead, photos)[0], _saved(lead))}' if lead else '<a class="pt is-ours" href="/top-10/">')
              + '<span class="pt-in ht-row"><b class="ht-10">10</b><span><span class="pt-t">StayOdds Top 10</span><span class="pt-s">The ten best of StayOdds Gold</span></span></span></a>'
              '<a class="pt is-gold" href="/lists/stayodds-gold/"><img class="ht-key" src="/assets/stayodds-logo-gold.png?v=5" alt="" width="84" height="84" loading="lazy">'
              f'<span class="pt-in"><span class="pt-t">StayOdds Gold</span><span class="pt-s">{_count(dist, "stayodds-gold", "hotels have earned it")}</span></span></a>'
              '<a class="pt is-ours" href="/lists/recommended/"><img class="ht-key" src="/assets/stayodds-logo-ours.png?v=5" alt="" width="84" height="84" loading="lazy">'
              f'<span class="pt-in"><span class="pt-t">StayOdds Recommended</span><span class="pt-s">{_count(dist, "recommended", "hotels we stayed in ourselves and recommend")}</span></span></a></div>')

    places = '<div class="ht-places">' + "".join(
        f'<a class="pt" href="/destinations/{s}/">{photo(f"/assets/home/{cc}.webp")}<span class="pt-in"><span class="pt-t">{esc(n)}</span></span></a>'
        for s, n, cc in GUIDES if (dist / "destinations" / s).is_dir()) + "</div>"

    for mark, part in (("TODAY", today), ("COMPARE", halves), ("FILMS", _films(by, sharp, photos, compute)), ("AWARDS", awards), ("PLACES", places)):
        text = text.replace(f"<!--SO_HOME_{mark}-->", part, 1)
    home.write_text(text, encoding="utf-8")
