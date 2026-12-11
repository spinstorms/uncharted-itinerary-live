"""StayOdds ranked lists (Oliver, 11 Dec 2026):

* /top-10/                The StayOdds Top 10: the world's best hotels. Only top-class hotels qualify (a nightly
                          price of £400+ in our latest check, or 2-3 MICHELIN Keys, Forbes Five-Star or a World's
                          50 Best place); then guest scores alone set the order. Awards only let a hotel in.
* /top-10/<country>/      The same, within one country (top 10 for each country with enough qualifying hotels).
* /guest-favourites/      Guest Favourites: the 50 hotels guests rate highest, with no luxury test.

Guest ranking (shared by all lists):
1. Who qualifies: open, guest scores from enough review sites (3 for the world lists, 2 within a country), enough
   reviews (1,000 world, 500 country), and the usual exact-listing rules (no guest score unless the listing is the
   exact bookable hotel).
2. Each site is compared with itself: a hotel's score on a site is measured against that site's own average and
   spread across all StayOdds hotels, then the sites are combined by review count and put back on Google's scale.
3. More reviews, more trust: every score is pulled toward the average as if it had 2,000 extra average reviews.
4. Critics count 35% of the outside score where there are published critic scores; our own filmed stay counts 70%
   where we've stayed (the same weights as the StayOdds %).
5. Ties: more reviews first.
Cards show each hotel's normal StayOdds % so numbers match every other page.
"""
from __future__ import annotations

import json
import re
import statistics
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from build_award_lists import PAGE_CSS, _shell
from build_collections import CSS, SITE, _img_tag, _imgs, _logo_for, _logos, _meta, _photos, esc

TRUST_WEIGHT = 2000
WORLD = {"sites": 3, "reviews": 1000}
COUNTRY = {"sites": 2, "reviews": 500}
LUX_PRICE_GBP = 400
TOP_N = 10
FAV_N = 50
COUNTRY_MIN = 10  # a country gets its own Top 10 page when at least this many hotels qualify
# countries whose list is held back until every hotel there is in StayOdds (Oliver 11 Dec: the Maldives list must be complete;
# 144 resorts were added that day and are still getting their scores). Remove "Maldives" once they have them.
HOLD_COUNTRIES = {"Maldives"}


def _closed(h: dict[str, Any]) -> bool:
    return "closed" in json.dumps(h.get("propertyStatus") or {}).lower()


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


def _awards(h: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for a in h.get("officialAwards") or []:
        if not str(a.get("sourceUrl", "")).startswith("http"):
            continue
        lab = a.get("label", "")
        for k, v in (("3 MICHELIN", "3 MICHELIN Keys"), ("2 MICHELIN", "2 MICHELIN Keys"), ("1 MICHELIN", "1 MICHELIN Key"),
                     ("Five-Star", "Forbes Five-Star"), ("Four-Star", "Forbes Four-Star")):
            if k in lab and v not in out:
                out.append(v)
        m = re.search(r"No\. (\d+) (?:Hotel )?in the World", lab)
        if m:
            out.append(f"World's 50 Best #{m.group(1)}")
    return out


def is_top_class(h: dict[str, Any]) -> bool:
    p = (h.get("priceSnapshot") or {}).get("nightlyGbp")
    if isinstance(p, (int, float)) and p >= LUX_PRICE_GBP:
        return True
    return any(a.startswith(("2 MICHELIN", "3 MICHELIN", "Forbes Five", "World's 50 Best")) for a in _awards(h))


# Page artwork (Oliver 11 Dec: "cool artwork" for the lists): a mosaic of the list's own top three hotels (real photos),
# with a gold laurel emblem on top. Nothing stock; each page's art is made from the hotels it ranks.
HERO_CSS = """<style>
.tl-hero{position:relative;display:grid;grid-template-columns:2fr 1fr;grid-template-rows:1fr 1fr;gap:6px;height:340px;border-radius:24px;overflow:hidden;margin:8px 0 20px;background:#0b2540}
.tl-hero .tl-p{position:relative;overflow:hidden}.tl-hero .tl-p:first-child{grid-row:1/3}
.tl-hero img.co-ph{width:100%;height:100%;object-fit:cover;display:block}
.tl-hero:after{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 30% 60%,rgba(8,12,20,.15),rgba(8,12,20,.62));pointer-events:none}
.tl-emb{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:2;width:230px;height:230px;filter:drop-shadow(0 10px 28px rgba(0,0,0,.45))}
.tl-tag{position:absolute;left:16px;bottom:14px;z-index:2;color:#fff;font-size:12.5px;font-weight:700;letter-spacing:.02em;background:rgba(0,0,0,.38);padding:6px 11px;border-radius:999px;backdrop-filter:blur(6px)}
@media (max-width:640px){.tl-hero{height:240px;grid-template-columns:1fr;grid-template-rows:1fr}.tl-hero .tl-p:not(:first-child){display:none}.tl-hero .tl-p:first-child{grid-row:auto}.tl-emb{width:170px;height:170px}}
</style>"""


def _emblem(top: str, big: str, bottom: str) -> str:
    leaf = ('<path d="M0 0c-9-6-14-16-12-27 9 5 14 15 12 27z" fill="url(#tlg)"/>')
    import math
    left = "".join(
        f'<g transform="translate({115 + 92 * math.cos(math.pi * (0.62 + i * 0.075)):.1f},{118 + 92 * math.sin(math.pi * (0.62 + i * 0.075)):.1f}) '
        f'rotate({110 + i * 13.5:.0f})">{leaf}</g>' for i in range(10))
    leaves = left + f'<g transform="translate(230,0) scale(-1,1)">{left}</g>'
    big_size = 64 if len(big) <= 3 else (40 if len(big) <= 6 else 28)
    return (
        '<svg class="tl-emb" viewBox="0 0 230 230" aria-hidden="true"><defs>'
        '<linearGradient id="tlg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FCE7A6"/><stop offset=".5" stop-color="#E2B453"/>'
        '<stop offset="1" stop-color="#B07A24"/></linearGradient></defs>'
        '<circle cx="115" cy="115" r="74" fill="rgba(10,14,22,.72)" stroke="url(#tlg)" stroke-width="2.5"/>'
        + leaves
        + f'<text x="115" y="88" text-anchor="middle" fill="#FCE7A6" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="12" font-weight="800" letter-spacing="2.6">{esc(top)}</text>'
        f'<text x="115" y="{118 + big_size * 0.35:.0f}" text-anchor="middle" fill="url(#tlg)" font-family="Georgia,serif" font-size="{big_size}" font-weight="700">{esc(big)}</text>'
        f'<text x="115" y="160" text-anchor="middle" fill="#FCE7A6" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="11" font-weight="700" letter-spacing="2">{esc(bottom)}</text>'
        "</svg>")


def _hero(rows: list[dict[str, Any]], photos: dict[str, list[str]], top: str, big: str, bottom: str) -> str:
    cells = "".join(f'<div class="tl-p">{_img_tag(r["h"], photos, r["h"]["name"])}</div>' for r in rows[:3])
    tag = f'No. 1: {rows[0]["h"]["name"]}' if rows else ""
    return f'<div class="tl-hero">{cells}{_emblem(top, big, bottom)}<span class="tl-tag">{esc(tag)}</span></div>'


def rank(hotels: list[dict[str, Any]], compute: Callable, min_sites: int, min_reviews: int,
         keep: Callable[[dict[str, Any]], bool] = lambda h: True) -> list[dict[str, Any]]:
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
        if _closed(h) or not keep(h):
            continue
        srcs = [s for s in _sources(h) if s["name"] in stats]
        n = sum(int(s["reviewCount"]) for s in srcs)
        if len(srcs) < min_sites or n < min_reviews:
            continue
        try:
            c = compute(h)
        except Exception:
            continue
        if c.get("guest100") is None or c.get("greatStayOdds") is None:
            continue
        z = sum((100 * float(s["rating"]) / float(s["scale"]) - stats[s["name"]][0]) / stats[s["name"]][1] * int(s["reviewCount"])
                for s in srcs) / n
        guest = ((g_mean + z * g_sd) * n + g_mean * TRUST_WEIGHT) / (n + TRUST_WEIGHT)
        critic = c.get("critic100")
        market = critic * 0.35 + guest * 0.65 if critic is not None else guest
        ours = c.get("ours100") if c.get("firstHand") else None
        score = ours * 0.7 + market * 0.3 if ours is not None else market
        rows.append({"h": h, "score": score, "reviews": n, "sites": [s["name"] for s in srcs], "pct": c["greatStayOdds"]})
    rows.sort(key=lambda r: (-r["score"], -r["reviews"], r["h"]["name"].lower()))
    return rows


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _card(i: int, r: dict[str, Any], photos: dict[str, list[str]], logos: dict[str, str], show_awards: bool) -> str:
    h = r["h"]
    logo = _logo_for(h, logos)
    sites = r["sites"]
    site_txt = ", ".join(sites[:-1]) + " and " + sites[-1] if len(sites) > 1 else sites[0]
    aw = _awards(h)[:2] if show_awards else []
    return (
        f'<li class="co-card"><a href="/stayodds/{esc(h["id"])}/">'
        + _img_tag(h, photos, h["name"])
        + '<span class="co-shade"></span>'
        f'<span class="co-rank">{i}</span><span class="co-pct">{r["pct"]}%</span>'
        + '<span class="co-txt">'
        + (f'<span class="co-logo"><img src="{esc(logo)}" alt="{esc(h.get("brand"))}" loading="lazy"></span>' if logo else "")
        + f'<div class="co-name">{esc(h["name"])}</div>'
        f'<div class="co-loc">{esc(", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip()))}</div>'
        f'<div class="co-loc" style="opacity:.85">{r["reviews"]:,} guest reviews on {esc(site_txt)}</div>'
        + (f'<div class="co-loc" style="opacity:.85">{esc(" · ".join(aw))}</div>' if aw else "")
        + ('<span class="co-film">&#9654; We filmed it</span>' if h.get("visitedByUs") else "")
        + "</span></a></li>"
    )


# Top 10 entries as short write-ups, not just names and numbers (Oliver 11 Dec 2026: "we want to know why it's done well
# and what's key about it"). Every line comes from the hotel's own data: guest scores per site, guest themes, a real
# guest comment, awards, Michelin-starred dining, press mentions and our latest price check. Nothing is made up.
FEAT_CSS = """<style>
.tf-list{list-style:none;margin:0;padding:0;display:grid;gap:22px}
.tf{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:0;border-radius:22px;overflow:hidden;background:#fff;border:1px solid #ece0d3;box-shadow:0 10px 28px rgba(31,26,22,.07)}
.tf-ph{position:relative;display:grid;grid-template-rows:1fr 92px;gap:4px;min-height:360px;background:#0b2540}
.tf-ph .tf-main{position:relative;overflow:hidden}.tf-ph img.co-ph{width:100%;height:100%;object-fit:cover;display:block}
.tf-ph .tf-thumbs{display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px}.tf-ph .tf-thumbs div{position:relative;overflow:hidden}
.tf-rank{position:absolute;left:14px;top:12px;z-index:2;font:700 44px/1 Georgia,serif;color:#fff;text-shadow:0 3px 14px rgba(0,0,0,.55)}
.tf-pct{position:absolute;right:12px;top:12px;z-index:2;background:#E8501A;color:#fff;font-weight:900;font-size:15px;padding:6px 12px;border-radius:999px;box-shadow:0 4px 12px rgba(0,0,0,.25)}
.tf-logo{position:absolute;left:12px;bottom:12px;z-index:2;background:rgba(255,255,255,.94);border-radius:12px;padding:6px 10px;display:flex;align-items:center;height:40px}
.tf-logo img{max-height:28px;max-width:120px;object-fit:contain}
.tf-tx{padding:22px 24px 20px;display:flex;flex-direction:column;gap:10px;font-size:15px;line-height:1.6;color:#334155}
.tf-tx h2{margin:0;font-size:22px;line-height:1.2;color:#1f1a16}.tf-tx h2 a{color:inherit;text-decoration:none}
.tf-where{font-size:12.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#c2410c}
.tf-why{margin:0}.tf-chips{display:flex;flex-wrap:wrap;gap:6px}
.tf-chip{background:#faf6f0;border:1px solid #f2d7c3;border-radius:999px;padding:4px 10px;font-size:12.5px;font-weight:700;color:#7c2d12}
.tf-k{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#64748b;margin:2px 0 -4px}
.tf-q{margin:0;padding:10px 14px;border-left:3px solid #E8501A;background:#fff7f2;border-radius:0 12px 12px 0;font-size:14.5px}
.tf-q small{display:block;color:#64748b;font-size:12px;margin-top:4px}
.tf-go{margin-top:auto;font-weight:800;color:#E8501A;text-decoration:none}
@media (max-width:820px){.tf{grid-template-columns:1fr}.tf-ph{min-height:280px}}
@media (prefers-color-scheme:dark){.tf{background:#1d1916;border-color:#2e2823}.tf-tx{color:#d6ccc2}.tf-tx h2{color:#f3ece4}
.tf-chip{background:#2a221c;border-color:#3a2f27;color:#f4b48f}.tf-q{background:#2a1f19}}
</style>"""


def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else (items[0] if items else "")


def _themes(text: str) -> list[str]:
    out = []
    for t in (text or "").split("•"):
        t = re.sub(r"\s+", " ", t).strip(" .;")
        t = t.replace(";", ",")
        t = re.sub(r"^(some|a few|certain)\s+", "", t, flags=re.I)
        if t and len(t) < 90:
            words = t.split(" ")
            if all(w[:1].isupper() for w in words if w[:1].isalpha()):  # "Exceptional Service": Title Case, lower it all
                t = " ".join(w if (w.isupper() and len(w) > 1) else w.lower() for w in words)
            elif t[1:2].islower():
                t = t[0].lower() + t[1:]
            out.append(t)
    return out[:3]


def _quote(h: dict[str, Any]) -> dict[str, Any] | None:
    q = [x for x in ((h.get("guestQuotes") or {}).get("quotes") or [])
         if (x.get("language") in (None, "en")) and (x.get("score") or 0) >= 9 and len(x.get("liked") or "") >= 40]
    if not q:
        return None
    x = q[0]
    liked = re.sub(r"\s+", " ", x["liked"]).strip()
    if len(liked) > 210:
        cut = liked[:210]
        dot = max(cut.rfind(". "), cut.rfind("! "))
        liked = cut[: dot + 1] if dot > 60 else cut.rsplit(" ", 1)[0] + "…"
    return {"text": liked, "who": (x.get("travellerType") or "guest").replace("_", " "), "date": (x.get("date") or "")[:7]}


def _site_chips(h: dict[str, Any]) -> list[str]:
    out = []
    for s in _sources(h)[:5]:
        sc = float(s["rating"])
        nm = "Verified guests" if s["name"] == "Verified booking guests" else s["name"]
        out.append(f'{nm} {sc:g}/{float(s["scale"]):g} · {int(s["reviewCount"]):,} reviews')
    return out


def _feature(i: int, r: dict[str, Any], photos: dict[str, list[str]], logos: dict[str, str]) -> str:
    h = r["h"]
    name = h["name"]
    imgs = _imgs(h, photos)
    logo = _logo_for(h, logos)
    where = ", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip())
    g100 = None
    lic = (h.get("verifiedGuest") or {}).get("licensed") or {}
    if lic.get("normalized100"):
        g100 = int(lic["normalized100"])
    sites = r["sites"]
    sites = [("verified booking guests" if x == "Verified booking guests" else x) for x in sites]
    why = (f"Guests rate it {f'{g100 / 10:.1f}'.removesuffix('.0')} out of 10 on average, across {r['reviews']:,} reviews on {_join(sites)}."
           if g100 else f"It has {r['reviews']:,} guest reviews on {_join(sites)}, and they are among the strongest anywhere.")
    aw = _awards(h)
    rec = []
    if aw:
        rec.append(_join([re.sub(r"World's 50 Best #(\d+)", r"No. \1 in the World's 50 Best Hotels", a) for a in aw[:3]]))
    for dn in (h.get("dining") or [])[:1]:
        if dn.get("name") and dn.get("distinction"):
            rec.append(f'{dn["distinction"]} for its restaurant {dn["name"]}')
    press = [e.get("sourceName") for e in (h.get("editorialRatings") or []) if e.get("sourceName") and str(e.get("sourceUrl", "")).startswith("http")]
    loves = _themes(h.get("standout"))
    watch = _themes(h.get("watchOut"))
    q = _quote(h)
    price = (h.get("priceSnapshot") or {}).get("nightlyGbp")
    thumbs = "".join(
        f'<div><img class="co-ph" src="{esc(u)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"></div>'
        for u in imgs[1:4])
    parts = [
        f'<li class="tf"><div class="tf-ph"><div class="tf-main">{_img_tag(h, photos, name)}'
        f'<span class="tf-rank">{i}</span><span class="tf-pct">{r["pct"]}%</span>'
        + (f'<span class="tf-logo"><img src="{esc(logo)}" alt="{esc(h.get("brand") or name)}" loading="lazy"></span>' if logo else "")
        + f'</div><div class="tf-thumbs">{thumbs}</div></div>',
        f'<div class="tf-tx"><span class="tf-where">{esc(where)}</span>'
        f'<h2><a href="/stayodds/{esc(h["id"])}/">{esc(name)}</a></h2>',
        f'<p class="tf-why">{esc(why)}'
        + (f' {esc("It also holds " + rec[0] + ".")}' if rec else "")
        + (f' {esc(rec[1][0].upper() + rec[1][1:] + ".")}' if len(rec) > 1 else "")
        + "</p>",
        f'<div class="tf-chips">{"".join(f"<span class=tf-chip>{esc(c)}</span>" for c in _site_chips(h))}</div>',
    ]
    if loves:
        parts.append(f'<p class="tf-k">What guests mention most</p><p class="tf-why">{esc(_join(loves)[0].upper() + _join(loves)[1:])}.</p>')
    if q:
        parts.append(f'<blockquote class="tf-q">“{esc(q["text"])}”<small>A verified {esc(q["who"])} guest, {esc(q["date"])}</small></blockquote>')
    if watch:
        parts.append(f'<p class="tf-k">Worth knowing</p><p class="tf-why">Some guests mention {esc(_join(watch))}.</p>')
    if press:
        parts.append(f'<p class="tf-why" style="font-size:13.5px;color:#64748b">Written up by {esc(_join(press[:3]))}.</p>')
    parts.append(f'<a class="tf-go" href="/stayodds/{esc(h["id"])}/">'
                 + (f"From £{int(price):,} a night in our latest check · " if price else "")
                 + "Full StayOdds breakdown &rarr;</a></div></li>")
    return "".join(parts)


def _ld(title: str, url: str, rows: list[dict[str, Any]]) -> str:
    return ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","name":%s,"url":%s,'
            '"numberOfItems":%d,"itemListElement":[%s]}</script>' % (
                json.dumps(title), json.dumps(url), len(rows),
                ",".join('{"@type":"ListItem","position":%d,"name":%s,"url":%s}' % (
                    i, json.dumps(r["h"]["name"], ensure_ascii=False), json.dumps(f"{SITE}/stayodds/{r['h']['id']}/"))
                    for i, r in enumerate(rows, 1))))


def _method_top(min_sites: int, min_reviews: int) -> str:
    return (
        '<section class="co-guide" style="margin:26px 0 8px;max-width:780px;font-size:15.5px;line-height:1.6">'
        '<h2 style="font-size:18px;margin:0 0 6px">How the Top 10 is chosen</h2>'
        '<ol style="padding-left:20px;margin:6px 0">'
        f'<li><b>Top-class hotels only.</b> To be considered, a hotel needs a nightly price of £{LUX_PRICE_GBP}+ in our latest check, or '
        "2 or 3 MICHELIN Keys, a Forbes Five-Star rating or a place in the World's 50 Best Hotels. These only decide who gets in; "
        'they never move a hotel up or down.</li>'
        f'<li><b>Then guests decide the order.</b> We use guest scores from at least {min_sites} review sites and {min_reviews:,} reviews, '
        "for the exact hotel you can book. Each site is compared with its own average, because some sites score every hotel "
        "higher than others do.</li>"
        '<li><b>More reviews, more trust.</b> A score from a few hundred guests is pulled toward the average, so a near-perfect '
        'score from 30,000 guests is not beaten by a perfect one from 300.</li>'
        '<li><b>Critics and our own stays</b> count as they do in every StayOdds %: published critic scores are 35% of the outside '
        'score, and where we have stayed and filmed, our own score counts for 70%.</li>'
        '<li><b>Ties:</b> more reviews first.</li></ol>'
        "<p>The % on each card is the hotel's normal StayOdds score. <a href=\"/methodology/\">How StayOdds scores hotels &rarr;</a></p></section>"
    )


_METHOD_FAV = (
    '<section class="co-guide" style="margin:26px 0 8px;max-width:780px;font-size:15.5px;line-height:1.6">'
    '<h2 style="font-size:18px;margin:0 0 6px">How Guest Favourites is ranked</h2>'
    '<p>This list is about one thing: how much guests loved their stay. Any open hotel can be on it, at any price, '
    f'with guest scores from at least {WORLD["sites"]} review sites and {WORLD["reviews"]:,} reviews in total. Each site is compared '
    'with its own average, more reviews count for more, and ties go to the hotel with more reviews. It is not a list of the '
    'most luxurious hotels: for that, see the <a href="/top-10/">StayOdds Top 10</a>.</p></section>'
)


def write_top_lists(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    photos, logos = _photos(), _logos()
    world_top = rank(hotels, compute, WORLD["sites"], WORLD["reviews"], is_top_class)[:TOP_N]
    favs = rank(hotels, compute, WORLD["sites"], WORLD["reviews"])[:FAV_N]
    if len(world_top) < TOP_N or len(favs) < 20:
        return []
    by_country: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rank(hotels, compute, COUNTRY["sites"], COUNTRY["reviews"], is_top_class):
        c = (r["h"].get("country") or "").strip()
        if c:
            by_country[c].append(r)
    countries = sorted(c for c, rs in by_country.items() if len(rs) >= COUNTRY_MIN and c not in HOLD_COUNTRIES)
    nav = ('<nav class="co-tabs" aria-label="Top lists"><a href="/top-10/">World Top 10</a><a href="/guest-favourites/">Guest Favourites</a>'
           + "".join(f'<a href="/top-10/{_slug(c)}/">{esc(c)}</a>' for c in countries) + "</nav>")

    def page(path: str, title: str, desc: str, eyebrow: str, h1: str, lead: str, rows: list[dict[str, Any]], method: str,
             show_awards: bool, emb: tuple[str, str, str], features: bool = True) -> None:
        url = f"{SITE}{path}"
        body = (
            f'<main><div class="al-wrap"><div class="al-eyebrow">{esc(eyebrow)}</div><h1>{esc(h1)}</h1>'
            + _hero(rows, photos, *emb)
            + f'<p class="al-sub">{esc(lead)}</p>'
            + nav.replace(f'href="{path}"', f'href="{path}" class=on', 1)
            + (f'<ol class="tf-list">{"".join(_feature(i, r, photos, logos) for i, r in enumerate(rows, 1))}</ol>' if features
               else f'<ol class="co-grid">{"".join(_card(i, r, photos, logos, show_awards) for i, r in enumerate(rows, 1))}</ol>')
            + f'{method}</div></main>'
        )
        out = dist / path.strip("/")
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            _meta(head, title, desc, url).replace("</head>", PAGE_CSS + CSS + HERO_CSS + FEAT_CSS + _ld(title, url, rows) + "</head>", 1) + body + foot
            + "</body>\n</html>\n", encoding="utf-8")

    paths = []
    page("/top-10/", "StayOdds Top 10: the best hotels in the world",
         "The world's 10 best hotels: top-class hotels ranked by what guests say on Google, Tripadvisor, Booking.com and Expedia.",
         "StayOdds Top 10", "The best hotels in the world",
         f"Ten top-class hotels that guests rate highest, from {sum(r['reviews'] for r in world_top):,} reviews. "
         "Awards and price only decide who is considered; guests decide the order.",
         world_top, _method_top(WORLD["sites"], WORLD["reviews"]), True, ("STAYODDS", "TOP 10", "THE WORLD"))
    paths.append("/top-10/")
    page("/guest-favourites/", f"Guest Favourites: the {len(favs)} hotels guests love most",
         f"The {len(favs)} hotels with the highest guest scores in the world, at any price, from reviews on at least three sites.",
         "Guest Favourites", f"The {len(favs)} hotels guests love most",
         f"Any hotel, at any price: the {len(favs)} with the highest guest scores across at least three review sites, "
         f"from {sum(r['reviews'] for r in favs):,} reviews.",
         favs, _METHOD_FAV, False, ("GUEST", "♥", "FAVOURITES"), features=False)
    paths.append("/guest-favourites/")
    for c in countries:
        p = f"/top-10/{_slug(c)}/"
        scope = "the resorts of the Maldives" if c == "Maldives" else f"{len(by_country[c])} top-class hotels in {c}"
        page(p, f"The 10 best hotels in {c} | StayOdds Top 10",
             f"The 10 best hotels in {c}, ranked by guest reviews on Google, Tripadvisor, Booking.com and Expedia.",
             f"StayOdds Top 10 · {c}", f"The 10 best hotels in {c}",
             f"Chosen from {scope} and ranked by what guests say on at least {COUNTRY['sites']} review sites.",
             by_country[c][:TOP_N], _method_top(COUNTRY["sites"], COUNTRY["reviews"]), True, ("STAYODDS TOP 10", c.upper() if len(c) <= 11 else "TOP 10", c.upper() if len(c) > 11 else "BEST HOTELS"))
        paths.append(p)
    # every list for the apps in one small file (ids only; the apps already have every hotel)
    (dist / "data").mkdir(parents=True, exist_ok=True)
    (dist / "data" / "stayodds-top-lists.json").write_text(json.dumps({
        "world": [r["h"]["id"] for r in world_top],
        "guestFavourites": [r["h"]["id"] for r in favs],
        "countries": {c: [r["h"]["id"] for r in by_country[c][:TOP_N]] for c in countries},
    }, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    # the apps: both world lists as the first collections (lib/collections.ts reads this file)
    cols_file = dist / "data" / "stayodds-collections.json"
    try:
        cols = json.loads(cols_file.read_text(encoding="utf-8"))
        rest = [c for c in cols.get("collections", []) if c.get("slug") not in ("top-100", "top-10", "guest-favourites")]
        cols["collections"] = [
            {"slug": "top-10", "title": "StayOdds Top 10", "short": "Top 10",
             "sub": "The best hotels in the world: top-class hotels ranked by what guests say.", "ids": [r["h"]["id"] for r in world_top]},
            {"slug": "guest-favourites", "title": "Guest Favourites", "short": "Guest favourites",
             "sub": f"The {len(favs)} hotels guests rate highest, at any price.", "ids": [r["h"]["id"] for r in favs]},
        ] + rest
        cols_file.write_text(json.dumps(cols, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass
    idx = dist / "collections" / "index.html"
    if idx.is_file():
        t = idx.read_text(encoding="utf-8")
        if 'href="/top-10/"' not in t and '<ol class="co-grid">' in t:
            t = t.replace('<ol class="co-grid">',
                          '<p class="al-actions" style="margin:0 0 16px"><a class="al-btn" href="/top-10/">StayOdds Top 10 &rarr;</a> '
                          '<a class="al-btn ghost" href="/guest-favourites/">Guest Favourites &rarr;</a></p><ol class="co-grid">', 1)
            idx.write_text(t, encoding="utf-8")
    return paths
