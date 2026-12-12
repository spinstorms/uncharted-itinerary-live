#!/usr/bin/env python3
"""uncharteditinerary.com/best-hotels/: "The Uncharted Itinerary's best hotels in the world, with StayOdds" (Oliver, 11 Dec 2026).

The same lists as stayodds.com/top-10/ and /guest-favourites/ (scripts/build_top_lists.py), shown in the hub's own style,
with links to every country list on StayOdds (opening in a new tab). Built from data/stayodds-directory.json in this repo,
so it runs in sync-and-deploy with no downloads.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_collections import _photos  # noqa: E402
from build_top_lists import _imgs  # noqa: E402  (hand-picked lead photos first)
from build_stayodds_site import compute_stayodds_py  # noqa: E402
from build_top_lists import (COUNTRY, FAV_N, HOLD_COUNTRIES, TOP_N, WORLD, _awards, _slug, by_guest,  # noqa: E402
                             is_top_class, rank)

esc = html.escape
SITE = "https://uncharteditinerary.com"
SO = "https://stayodds.com"


def card(i: int, r: dict, photos: dict) -> str:
    h = r["h"]
    imgs = _imgs(h, photos)
    img = f'<img src="{esc(imgs[0])}" alt="{esc(h["name"])}" loading="lazy" referrerpolicy="no-referrer">' if imgs else ""
    where = ", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip())
    aw = " · ".join(_awards(h)[:2])
    sites = r["sites"]
    site_txt = ", ".join(sites[:-1]) + " and " + sites[-1] if len(sites) > 1 else sites[0]
    return (
        f'<a class="rev-photo-card" href="{SO}/stayodds/{esc(h["id"])}/" target="_blank" rel="noopener">'
        f'<div class="ph">{img}<span class="sc" title="Guest score">#{i} · Guests {r["guest"]}%</span></div>'
        f'<div class="tx"><span class="where">{esc(where)}</span><strong>{esc(h["name"])}</strong>'
        f'<span class="sum">{r["reviews"]:,} guest reviews on {esc(site_txt)}{(" · " + esc(aw)) if aw else ""}</span>'
        '<span class="go">See the full StayOdds breakdown &rarr;</span></div></a>'
    )


def main() -> int:
    d = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))
    hotels = d if isinstance(d, list) else d.get("hotels", [])
    # Same order as stayodds.com/top-10/ and the apps: the chosen hotels by guest score, highest first (12 Dec)
    world = by_guest(rank(hotels, compute_stayodds_py, WORLD["sites"], WORLD["reviews"], is_top_class)[:TOP_N])
    favs = by_guest(rank(hotels, compute_stayodds_py, WORLD["sites"], WORLD["reviews"])[:FAV_N])[:10]
    if len(world) < TOP_N:
        print("not enough data; page not written")
        return 0
    by_c: dict[str, int] = {}
    for r in rank(hotels, compute_stayodds_py, COUNTRY["sites"], COUNTRY["reviews"], is_top_class):
        c = (r["h"].get("country") or "").strip()
        if c:
            by_c[c] = by_c.get(c, 0) + 1
    countries = sorted(c for c, n in by_c.items() if n >= 10 and c not in HOLD_COUNTRIES)
    photos = _photos()
    tpl = (ROOT / "guides" / "index.html").read_text(encoding="utf-8")
    title = "The Best Hotels in the World, Ranked With StayOdds | The Uncharted Itinerary"
    desc = ("The Uncharted Itinerary's best hotels in the world: award-winning hotels ranked by what guests say on Google, "
            "Tripadvisor, Booking.com and Expedia, using StayOdds.")
    head = tpl.split("<main>", 1)[0]
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + f"{SITE}/best-hotels/", head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(title), head)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + f"{SITE}/best-hotels/", head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>',
                  '<script type="application/ld+json">' + json.dumps({
                      "@context": "https://schema.org", "@type": "ItemList", "name": "The best hotels in the world",
                      "url": f"{SITE}/best-hotels/", "numberOfItems": len(world),
                      "itemListElement": [{"@type": "ListItem", "position": i, "name": r["h"]["name"],
                                           "url": f"{SO}/stayodds/{r['h']['id']}/"} for i, r in enumerate(world, 1)]},
                      ensure_ascii=False) + "</script>", head, count=1, flags=re.S)
    head = head.replace('class="active" aria-current="page"', "")
    foot = "</main>" + tpl.split("</main>", 1)[1]
    pills = "".join(f'<a class="rev-pill" href="{SO}/top-10/{_slug(c)}/" target="_blank" rel="noopener">{esc(c)}</a>' for c in countries)
    body = (
        '<main>\n<div class="rev-wrap wide">'
        '<div class="rev-card"><span class="faq-kicker is-orange">Best hotels in the world</span>'
        '<h1 style="margin:6px 0 10px;font-size:clamp(26px,4vw,38px);">The Uncharted Itinerary\'s Best Hotels in the World</h1>'
        '<p style="font-size:15.5px;color:#475569;line-height:1.68;margin:0;">We stay in a lot of hotels, but no one can stay in all of them. '
        'So this list uses StayOdds, the hotel scoring site we built, to rank the world\'s award-winning hotels by what guests actually say '
        f'across Google, Tripadvisor, Booking.com and Expedia: {sum(r["reviews"] for r in world):,} reviews behind the top ten alone. '
        "Awards only decide which hotels are considered; guests decide the order.</p></div>"
        f'<section class="rev-card"><h2 style="margin:0 0 14px;font-size:22px;">The top 10</h2><div class="rev-photo-grid">'
        + "".join(card(i, r, photos) for i, r in enumerate(world, 1)) + "</div>"
        f'<p class="rev-credit" style="margin-top:14px">The % is each hotel\'s guest score, highest first, the same order as on StayOdds. '
        f'<a href="{SO}/top-10/" target="_blank" rel="noopener">How the list is made &rarr;</a></p></section>'
        '<section class="rev-card"><h2 style="margin:0 0 6px;font-size:22px;">Guest favourites</h2>'
        '<p style="font-size:15px;color:#475569;line-height:1.65;margin:0 0 14px;">Any hotel, at any price: the ten that guests rate highest of all. '
        f'<a href="{SO}/guest-favourites/" target="_blank" rel="noopener">See the full top 50 &rarr;</a></p><div class="rev-photo-grid">'
        + "".join(card(i, r, photos) for i, r in enumerate(favs, 1)) + "</div></section>"
        '<section class="rev-card"><h2 style="margin:0 0 6px;font-size:22px;">The top 10 in each country</h2>'
        '<p style="font-size:15px;color:#475569;line-height:1.65;margin:0 0 8px;">Planning a trip? Each country has its own StayOdds top 10.</p>'
        f'<div class="rev-pill-row">{pills}</div></section>'
        "</div>\n"
    )
    out = ROOT / "best-hotels"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(head + body + foot, encoding="utf-8")
    sm = ROOT / "sitemap.xml"
    t = sm.read_text(encoding="utf-8")
    if f"{SITE}/best-hotels/" not in t:
        t = t.replace("</urlset>", f"  <url>\n    <loc>{SITE}/best-hotels/</loc>\n    <changefreq>weekly</changefreq>\n  </url>\n</urlset>", 1)
        sm.write_text(t, encoding="utf-8")
    print(f"best-hotels: top {len(world)}, favourites {len(favs)}, {len(countries)} country links")
    return 0


if __name__ == "__main__":
    sys.exit(main())
