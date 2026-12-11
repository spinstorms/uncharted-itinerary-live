"""StayOdds Top 100 hotels in the world (stayodds.com/top-100/), Oliver 11 Dec 2026.

Ranking (also explained on the page):
1. Who qualifies: open, guest scores from at least 3 review sites, at least 1,000 reviews in total, and the usual
   exact-listing rules (a hotel only has a guest score when the listing is the exact bookable property).
2. Each site is compared with itself: a hotel's score on a site is measured against that site's own average and
   spread across all StayOdds hotels (some sites are kinder than others), then the sites are combined, weighted by
   their review counts, and put back on Google's scale.
3. More reviews, more trust: the result is pulled toward the average by the weight of 2,000 reviews, so a perfect
   score from a couple of thousand guests can't beat a near-perfect one from tens of thousands.
4. Critics count 35% of the outside score where there are published critic scores; our own filmed stay counts 70%
   where we've stayed (the same weights as the StayOdds %).
5. Ties: more reviews first.
The page shows each hotel's normal StayOdds % so the numbers match every other page.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from build_award_lists import PAGE_CSS, _shell
from build_collections import CSS, SITE, _img_tag, _logo_for, _logos, _meta, _photos, esc

MIN_SITES = 3
MIN_REVIEWS = 1000
# Oliver 11 Dec: a small hotel with 1,679 reviews shouldn't top hotels with tens of thousands, so the review weight is strong
TRUST_WEIGHT = 2000
TOP_N = 100


def _closed(h: dict[str, Any]) -> bool:
    st = json.dumps(h.get("propertyStatus") or {}).lower()
    return "closed" in st


def _sources(h: dict[str, Any]) -> list[dict[str, Any]]:
    lic = (h.get("verifiedGuest") or {}).get("licensed") or {}
    out = []
    for s in lic.get("sources") or []:
        try:
            if s.get("name") and float(s["rating"]) > 0 and float(s["scale"]) > 0 and int(s["reviewCount"]) > 0:
                out.append(s)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def rank_top(hotels: list[dict[str, Any]], compute: Callable) -> list[dict[str, Any]]:
    by_site: dict[str, list[float]] = defaultdict(list)
    for h in hotels:
        for s in _sources(h):
            by_site[s["name"]].append(100 * float(s["rating"]) / float(s["scale"]))
    stats = {k: (statistics.mean(v), statistics.pstdev(v) or 1.0) for k, v in by_site.items() if len(v) >= 20}
    if "Google" not in stats:
        return []
    g_mean, g_sd = stats["Google"]
    rows = []
    for h in hotels:
        if _closed(h):
            continue
        srcs = [s for s in _sources(h) if s["name"] in stats]
        n = sum(int(s["reviewCount"]) for s in srcs)
        if len(srcs) < MIN_SITES or n < MIN_REVIEWS:
            continue
        try:
            c = compute(h)
        except Exception:
            continue
        if c.get("guest100") is None or c.get("greatStayOdds") is None:
            continue  # the exact-listing rules left this hotel without a guest score
        z = sum((100 * float(s["rating"]) / float(s["scale"]) - stats[s["name"]][0]) / stats[s["name"]][1] * int(s["reviewCount"])
                for s in srcs) / n
        guest = ((g_mean + z * g_sd) * n + g_mean * TRUST_WEIGHT) / (n + TRUST_WEIGHT)
        critic = c.get("critic100")
        market = critic * 0.35 + guest * 0.65 if critic is not None else guest
        ours = c.get("ours100") if c.get("firstHand") else None
        score = ours * 0.7 + market * 0.3 if ours is not None else market
        rows.append({"h": h, "score": score, "reviews": n, "sites": [s["name"] for s in srcs], "pct": c["greatStayOdds"],
                     "critic": critic})
    rows.sort(key=lambda r: (-r["score"], -r["reviews"], r["h"]["name"].lower()))
    return rows[:TOP_N]


def _card(i: int, r: dict[str, Any], photos: dict[str, list[str]], logos: dict[str, str]) -> str:
    h = r["h"]
    logo = _logo_for(h, logos)
    sites = r["sites"]
    site_txt = ", ".join(sites[:-1]) + " and " + sites[-1] if len(sites) > 1 else sites[0]
    return (
        f'<li class="co-card"><a href="/stayodds/{esc(h["id"])}/">'
        + _img_tag(h, photos, h["name"])
        + '<span class="co-shade"></span>'
        f'<span class="co-rank">{i}</span><span class="co-pct">{r["pct"]}%</span>'
        + '<span class="co-txt">'
        + (f'<span class="co-logo"><img src="{esc(logo)}" alt="{esc(h.get("brand"))}" loading="lazy"></span>' if logo else "")
        + f'<div class="co-name">{esc(h["name"])}</div>'
        f'<div class="co-loc">{esc(", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip()))}</div>'
        f'<div class="co-loc" style="opacity:.85">{r["reviews"]:,} reviews on {esc(site_txt)}</div>'
        + ('<span class="co-film">&#9654; We filmed it</span>' if h.get("visitedByUs") else "")
        + "</span></a></li>"
    )


def write_top100(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    rows = rank_top(hotels, compute)
    if len(rows) < 20:
        return []
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    photos, logos = _photos(), _logos()
    url = f"{SITE}/top-100/"
    countries = defaultdict(int)
    for r in rows:
        countries[r["h"].get("country") or ""] += 1
    top_c = sorted(((n, c) for c, n in countries.items() if c), reverse=True)[:3]
    total_rev = sum(r["reviews"] for r in rows)
    title = f"StayOdds Top {len(rows)}: the best hotels in the world"
    desc = (f"The {len(rows)} best-rated hotels in the world, ranked from {total_rev:,} guest reviews across Google, "
            "Tripadvisor, Booking.com, Expedia and more, plus published critics.")
    ld = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","name":%s,"url":%s,'
          '"numberOfItems":%d,"itemListElement":[%s]}</script>' % (
              json.dumps(title), json.dumps(url), len(rows),
              ",".join('{"@type":"ListItem","position":%d,"name":%s,"url":%s}' % (
                  i, json.dumps(r["h"]["name"], ensure_ascii=False), json.dumps(f"{SITE}/stayodds/{r['h']['id']}/"))
                  for i, r in enumerate(rows, 1))))
    lead = (f"These are the {len(rows)} hotels guests rate most highly, worldwide. The list is built from "
            f"{total_rev:,} reviews of the exact hotels you can book, from at least three review sites each. "
            + (f"{top_c[0][1]} has the most entries ({top_c[0][0]})"
               + (f", then {top_c[1][1]} ({top_c[1][0]})" if len(top_c) > 1 else "")
               + (f" and {top_c[2][1]} ({top_c[2][0]})" if len(top_c) > 2 else "") + "." if top_c else ""))
    method = (
        '<section class="co-guide" style="margin:26px 0 8px;max-width:780px;font-size:15.5px;line-height:1.6">'
        '<h2 style="font-size:18px;margin:0 0 6px">How the Top 100 is ranked</h2>'
        '<p>The StayOdds % on each card is the same score you see everywhere on StayOdds. Many hotels share the same %, '
        'so the order comes from a finer ranking:</p><ol style="padding-left:20px;margin:6px 0">'
        f'<li><b>Who qualifies.</b> The hotel is open, has guest scores from at least {MIN_SITES} review sites and at least '
        f'{MIN_REVIEWS} reviews in total, and every score comes from a listing for that exact hotel.</li>'
        '<li><b>Each site is compared with itself.</b> Some review sites score every hotel higher than others do. A hotel\'s '
        'score on each site is measured against that site\'s own average, and the sites are then combined by their number '
        'of reviews.</li>'
        '<li><b>More reviews, more trust.</b> Every score is pulled toward the average as if it had 2,000 extra average reviews, so a '
        'perfect score from 1,500 guests does not outrank a near-perfect one from 30,000.</li>'
        '<li><b>Critics and our own stays.</b> Published critic scores make up 35% of the outside score where they exist, '
        'and where we have stayed and filmed, our own score counts for 70%, as in every StayOdds %.</li>'
        '<li><b>Ties.</b> When two hotels end up level, the one with more reviews goes first.</li></ol>'
        '<p>The list updates whenever the review data does. <a href="/methodology/">More on how StayOdds scores hotels &rarr;</a></p>'
        '</section>'
    )
    body = (
        f'<main><div class="al-wrap"><div class="al-eyebrow">StayOdds Top {len(rows)}</div><h1>The best hotels in the world</h1>'
        f'<p class="al-sub">{esc(lead)}</p>'
        f'<ol class="co-grid">{"".join(_card(i, r, photos, logos) for i, r in enumerate(rows, 1))}</ol>'
        f'{method}'
        '<p class="al-actions" style="margin-top:18px"><a class="al-btn ghost" href="/collections/">Collections &rarr;</a> '
        '<a class="al-btn ghost" href="/lists/">Award lists &rarr;</a> <a class="al-btn ghost" href="/best/">Best by destination &rarr;</a></p>'
        "</div></main>"
    )
    out = dist / "top-100"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        _meta(head, title, desc, url).replace("</head>", PAGE_CSS + CSS + ld + "</head>", 1) + body + foot + "</body>\n</html>\n",
        encoding="utf-8")
    # the apps: the Top 100 as the first collection (lib/collections.ts reads this file)
    cols_file = dist / "data" / "stayodds-collections.json"
    try:
        cols = json.loads(cols_file.read_text(encoding="utf-8"))
        cols["collections"] = [c for c in cols.get("collections", []) if c.get("slug") != "top-100"]
        cols["collections"].insert(0, {
            "slug": "top-100", "title": f"StayOdds Top {len(rows)}", "short": f"Top {len(rows)}",
            "sub": "The best-rated hotels in the world, from guest reviews on at least three sites, critics and our own stays.",
            "ids": [r["h"]["id"] for r in rows]})
        cols_file.write_text(json.dumps(cols, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass
    # a link to it at the top of the collections index
    idx = dist / "collections" / "index.html"
    if idx.is_file():
        t = idx.read_text(encoding="utf-8")
        if 'href="/top-100/"' not in t and '<ol class="co-grid">' in t:
            t = t.replace('<ol class="co-grid">',
                          f'<p class="al-actions" style="margin:0 0 16px"><a class="al-btn" href="/top-100/">StayOdds Top {len(rows)}: '
                          'the best hotels in the world &rarr;</a></p><ol class="co-grid">', 1)
            idx.write_text(t, encoding="utf-8")
    return ["/top-100/"]
