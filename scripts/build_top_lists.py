"""StayOdds ranked lists (Oliver, 11 Dec 2026):

* /top-10/                The StayOdds Top 10: the world's best hotels. Only hotels with an independent award qualify
                          (a MICHELIN Key, Forbes Five-Star or World's 50 Best 1-100; price plays no part, Oliver 11 Dec); then guest scores alone set the order. Awards only let a hotel in.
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
from logo_plates import plate as logo_plate
from score_logo import GUIDE as LOGO_GUIDE, mark as score_mark, tier as score_tier
from build_collections import CSS, SITE, _img_tag, _logo_for, _logos, _meta, _photos, esc
from build_collections import _imgs as _gallery_imgs
from pathlib import Path as _P

try:  # hand-picked lead photos for listed hotels (data/list-photos.json)
    _LIST_PHOTOS = json.loads((_P(__file__).resolve().parent.parent / "data" / "list-photos.json").read_text(encoding="utf-8")).get("hotels", {})
except (OSError, ValueError):
    _LIST_PHOTOS = {}


def _imgs(h: dict, photos: dict) -> list:
    picked = _LIST_PHOTOS.get(h.get("id"), [])
    return picked + [u for u in _gallery_imgs(h, photos) if u not in picked]


def _lead_img(h: dict, photos: dict, alt: str, eager: bool = False, skip: int = 0) -> str:
    l = _imgs(h, photos)
    l = l[skip:] + l[:skip]
    if not l:
        return ""
    rest = "|".join(l[1:])
    onerr = "var n=(this.dataset.next||'').split('|').filter(Boolean);if(n.length){this.dataset.next=n.slice(1).join('|');this.src=n[0];}else{this.remove();}"
    return (f'<img class="co-ph" src="{esc(l[0])}" data-next="{esc(rest)}" onerror="{esc(onerr)}" alt="{esc(alt)}" '
            f'loading="{"eager" if eager else "lazy"}" referrerpolicy="no-referrer">')

TRUST_WEIGHT = 2000
WORLD = {"sites": 3, "reviews": 1000}
COUNTRY = {"sites": 2, "reviews": 500}
TOP_N = 10
FAV_N = 50
COUNTRY_MIN = 10  # a country gets its own Top 10 page when at least this many hotels qualify
# countries whose list is held back until every hotel there is in StayOdds (Oliver 11 Dec: the Maldives list must be complete;
# 144 resorts were added that day and are still getting their scores). Remove "Maldives" once they have them.
HOLD_COUNTRIES: set[str] = set()  # Maldives released 11 Dec once every resort had its scores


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
            tl = "travelandleisure" in str(a.get("sourceUrl", ""))
            out.append(f"Travel + Leisure World's Best #{m.group(1)}" if tl else f"World's 50 Best #{m.group(1)}")
        if lab.startswith("LaListe") and "La Liste Top 1000" not in out:
            out.append("La Liste Top 1000")
    return out


def is_top_class(h: dict[str, Any]) -> bool:
    # Oliver 11 Dec: price is not a fair test of a great hotel (Bali, Thailand, Vietnam). Entry needs an independent award only.
    # Oliver chose option B: inspector or expert-panel awards only. La Liste and Travel + Leisure are built from reviews and
    # reader votes, so letting them in would count guest opinion twice. They still show on each hotel's write-up.
    return any(a.startswith(("3 MICHELIN", "2 MICHELIN", "1 MICHELIN", "Forbes Five", "World's 50 Best")) for a in _awards(h))


# Page artwork (Oliver 11 Dec, second pass): the laurel badge looked machine-made and text over photos was hard to read.
# Now: a clean editorial header with the No. 1 hotel's best photo full width, and its caption underneath, not on top.
HERO_CSS = """<style>
.tl-kicker{display:inline-flex;align-items:center;gap:10px;font-size:12px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#C2410C;margin:2px 0 6px}
.tl-kicker:before{content:"";width:28px;height:2px;background:#E8501A;display:inline-block}
.tl-title{font-family:Georgia,"Times New Roman",serif;font-weight:700;font-size:clamp(34px,5.2vw,56px);line-height:1.04;letter-spacing:-.01em;margin:0 0 10px}
.tl-fig{margin:14px 0 6px}
.tl-fig .tl-img{position:relative;border-radius:20px;overflow:hidden;aspect-ratio:21/9;background:#F3E5D7}
.tl-fig img.co-ph{width:100%;height:100%;object-fit:cover;display:block}
.tl-fig figcaption{font-size:13px;color:#64748b;margin-top:8px}
.tl-fig figcaption b{color:inherit}
@media (max-width:640px){.tl-fig .tl-img{aspect-ratio:4/3}}
</style>"""


def _hero(rows: list[dict[str, Any]], photos: dict[str, list[str]], kicker: str, title: str) -> str:
    if not rows:
        return ""
    h = rows[0]["h"]
    where = ", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip())
    return (f'<header class="pt tl-hero">{_lead_img(h, photos, h["name"], eager=True).replace("co-ph", "pt-ph", 1)}'
            f'<div class="pt-in ht-row"><b class="ht-10" aria-hidden="true">{len(rows)}</b><span><span class="pt-k">{esc(kicker)}</span>'
            f'<h1 class="pt-t">{esc(title)}</h1><span class="pt-s">No. 1: <b>{esc(h["name"])}</b>, {esc(where)}</span></span></div></header>')


from site_weights import SITE_CAP, _capped  # noqa: E402,F401

SITE_MIN_REVIEWS = 100  # a review site only counts towards the 3 (or 2) sites a list needs if it has 100+ reviews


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
        if sum(1 for s in srcs if int(s["reviewCount"]) >= SITE_MIN_REVIEWS) < min_sites or n < min_reviews:
            continue
        try:
            c = compute(h)
        except Exception:
            continue
        if c.get("guest100") is None or c.get("greatStayOdds") is None:
            continue
        w = _capped([int(s["reviewCount"]) for s in srcs])
        wn = sum(w)
        z = sum((100 * float(s["rating"]) / float(s["scale"]) - stats[s["name"]][0]) / stats[s["name"]][1] * wi
                for s, wi in zip(srcs, w)) / wn
        guest = ((g_mean + z * g_sd) * n + g_mean * TRUST_WEIGHT) / (n + TRUST_WEIGHT)
        critic = c.get("critic100")
        market = critic * 0.35 + guest * 0.65 if critic is not None else guest
        ours = c.get("ours100") if c.get("firstHand") else None
        score = ours * 0.7 + market * 0.3 if ours is not None else market
        rows.append({"h": h, "score": score, "reviews": n, "sites": [s["name"] for s in srcs], "pct": c["greatStayOdds"],
                     "guest": int(round(c["guest100"]))})
    rows.sort(key=lambda r: (-r["score"], -r["reviews"], r["h"]["name"].lower()))
    return rows


def by_guest(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A chosen list in the order of the number it shows: the guest score, highest first, the full ranking above breaking
    ties. Same as the apps (stayscore-app app/collections.tsx, 12 Dec 2026): showing the StayOdds % while ranking by
    guests put 98% above 99%."""
    return [r for _, r in sorted(enumerate(rows), key=lambda x: (-x[1]["guest"], x[0]))]


# people icon beside the guest score (the apps use Ionicons "people"), so it never reads as the StayOdds %
PEOPLE = ('<svg class="g-ico" viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="currentColor">'
          '<circle cx="9" cy="8" r="3.6"/><path d="M2.5 19.5c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6z"/>'
          '<circle cx="16.8" cy="9" r="2.9"/><path d="M15.4 13.7c3.3-.5 6.1 1.6 6.1 5.8h-4.6c0-2.3-.5-4.2-1.5-5.8z"/></svg>')


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _card_awards(h: dict[str, Any]) -> list[str]:
    """Card wording: ranks say whose list ("No. 6 · T+L World's Best 2026"), like the hotel pages and apps (Oliver 21 Dec)."""
    from award_labels import award_list_id, award_short_label
    names = {}
    for a in h.get("officialAwards") or []:
        lid = award_list_id(a)
        m = re.search(r"No\. (\d+)", str(a.get("label") or ""))
        if lid in ("tl100", "w50") and m:
            old = f"Travel + Leisure World's Best #{m.group(1)}" if lid == "tl100" else f"World's 50 Best #{m.group(1)}"
            names[old] = award_short_label(a)
    return [names.get(x, x) for x in _awards(h)]


def _card(i: int, r: dict[str, Any], photos: dict[str, list[str]], logos: dict[str, str], show_awards: bool) -> str:
    h = r["h"]
    logo = _logo_for(h, logos)
    sites = r["sites"]
    site_txt = ", ".join(sites[:-1]) + " and " + sites[-1] if len(sites) > 1 else sites[0]
    aw = _card_awards(h)[:2] if show_awards else []
    return (
        f'<li class="co-card"><a href="/stayodds/{esc(h["id"])}/">'
        + _lead_img(h, photos, h["name"], skip=1 if i == 1 else 0)  # No. 1's own photo is at the top of the page
        + '<span class="co-shade"></span>'
        f'<span class="co-rank">{i}</span><span class="co-pct g-pct" title="Guest score" aria-label="Guest score {r["guest"]}%">{PEOPLE}{r["guest"]}%</span>'
        + '<span class="co-txt">'
        + (f'<span class="co-logo"><img src="{esc(logo)}" alt="{esc(h.get("brand"))}" loading="lazy"></span>' if logo else "")
        + f'<div class="co-name">{esc(h["name"])}</div>'
        f'<div class="co-loc">{esc(", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip()))}</div>'
        f'<div class="co-loc" style="opacity:.85">{r["reviews"]:,} guest reviews on {esc(site_txt)}</div>'
        + (f'<div class="co-loc" style="opacity:.85">{esc(" · ".join(aw))}</div>' if aw else "")
        + ('<span class="co-film">&#9654; We filmed it</span>' if h.get("visitedByUs") else "")
        + f'</span><span class="co-tier">{score_mark(score_tier(h, r["pct"]), 44)}</span></a></li>'
    )


# Top 10 entries as short write-ups, not just names and numbers (Oliver 11 Dec 2026: "we want to know why it's done well
# and what's key about it"). Every line comes from the hotel's own data: guest scores per site, guest themes, a real
# guest comment, awards, Michelin-starred dining, press mentions and our latest price check. Nothing is made up.
FEAT_CSS = """<style>
.tf-list{list-style:none;margin:0;padding:0;display:grid;gap:22px}
.tf{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:0;border-radius:22px;overflow:hidden;background:#fff;border:1px solid #ece0d3;box-shadow:0 10px 28px rgba(31,26,22,.07)}
.tf-ph{position:relative;display:grid;grid-template-rows:1fr 92px;gap:4px;min-height:360px;background:#fff}
.tf-ph .tf-main{position:relative;overflow:hidden}.tf-ph img.co-ph{width:100%;height:100%;object-fit:cover;display:block}
.tf-ph .tf-thumbs{display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px}.tf-ph .tf-thumbs div{position:relative;overflow:hidden}
.tf-head{display:flex;align-items:center;justify-content:space-between;gap:10px}
.tf-no{font:700 46px/1 Georgia,"Times New Roman",serif;color:#E8501A}
.tf-pct{display:flex;flex-direction:column;align-items:flex-end;font-weight:900;font-size:24px;line-height:1;color:#1f1a16}
.tf-pct small{font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#64748b;margin-top:3px}
.g-num{display:inline-flex;align-items:center;gap:6px}.g-num .g-ico{width:20px;height:20px;color:#E8501A}
.g-pct{display:inline-flex;align-items:center;gap:5px}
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
    first = 1 if i == 1 and len(imgs) > 1 else 0  # No. 1's own photo is already the big one at the top of the page
    imgs = imgs[first:] + imgs[:first]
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
        rec.append(_join([re.sub(r"Travel \+ Leisure World's Best #(\d+)", r"No. \1 in Travel + Leisure's World's Best Hotels",
                            re.sub(r"World's 50 Best #(\d+)", r"No. \1 in the World's 50 Best Hotels", a)) for a in aw[:3]]))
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
        f'<li class="tf"><div class="tf-ph"><div class="tf-main">{_lead_img(h, photos, name, skip=first)}<span class="tf-no">{i}</span>'
        + (f'<span class="tf-logo{" is-pale" if "is-pale" in logo_plate(logo) else ""}"><img src="{esc(logo)}" alt="{esc(h.get("brand") or name)}" loading="lazy"></span>' if logo else "")
        + f'</div><div class="tf-thumbs">{thumbs}</div></div>',
        f'<div class="tf-tx"><h2><a href="/stayodds/{esc(h["id"])}/">{esc(name)}</a></h2>'
        f'<span class="tf-where">{esc(where)}</span>'
        f'<div class="tf-head"><span class="tf-pct"><span class="g-num">{r["guest"]}%</span><small>Guest score</small></span>{score_mark(score_tier(h, r["pct"]), 60)}</div>',
        (f'<blockquote class="tf-q">“{esc(q["text"])}”<small>A verified {esc(q["who"])} guest, {esc(q["date"])}</small></blockquote>' if q else ""),
        '<details class="tf-more"><summary>Why it is on the list</summary>',
        f'<p class="tf-why">{esc(why)}'
        + (f' {esc("It also holds " + rec[0] + ".")}' if rec else "")
        + (f' {esc(rec[1][0].upper() + rec[1][1:] + ".")}' if len(rec) > 1 else "")
        + "</p>",
        f'<div class="tf-chips">{"".join(f"<span class=tf-chip>{esc(c)}</span>" for c in _site_chips(h))}</div>',
    ]
    if loves:
        parts.append(f'<p class="tf-k">What guests mention most</p><p class="tf-why">{esc(_join(loves)[0].upper() + _join(loves)[1:])}.</p>')
    if watch:
        parts.append(f'<p class="tf-k">Worth knowing</p><p class="tf-why">Some guests mention {esc(_join(watch))}.</p>')
    if press:
        parts.append(f'<p class="tf-why" style="font-size:13.5px;color:#64748b">Written up by {esc(_join(press[:3]))}.</p>')
    parts.append("</details>")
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
        "<li><b>Recognised hotels only.</b> To be considered, a hotel needs at least one independent award: a MICHELIN Key, "
        "a Forbes Five-Star rating or a place in the World's 50 Best Hotels (1 to 100). All three are judged by inspectors or "
        "expert panels. Price plays no part.</li>"
        f'<li><b>Enough guests.</b> Guest scores from at least {min_sites} review sites with 100+ reviews each, and {min_reviews:,} reviews in all, '
        "for the exact hotel you can book.</li>"
        "<li><b>Who makes the ten.</b> Guest scores lead, with each site compared with its own average, no one site over 40% "
        "of a hotel's guest score, and small review counts pulled toward the average. Published critic scores (35% of the "
        "outside score) and our own filmed stays (70% where we have stayed) count here too.</li>"
        "<li><b>The order is by guest score.</b> The number beside each hotel is its guest score, highest first. Where two are "
        "level, the step above decides. It is not the hotel's StayOdds %, which you'll find on its own page.</li></ol>"
        '<p><b>All ten come from <a href="/lists/stayodds-gold/">StayOdds Gold</a></b>: hotels with an expert award, lots of reviews and '
        'a StayOdds score of 97% or more.</p>'
        '<p><a href="/methodology/">How StayOdds scores hotels &rarr;</a></p></section>'
    )


_METHOD_FAV = (
    '<section class="co-guide" style="margin:26px 0 8px;max-width:780px;font-size:15.5px;line-height:1.6">'
    '<h2 style="font-size:18px;margin:0 0 6px">How Guest Favourites is ranked</h2>'
    '<p>This list is about one thing: how much guests loved their stay. Any open hotel can be on it, at any price, '
    f'with guest scores from at least {WORLD["sites"]} review sites and {WORLD["reviews"]:,} reviews in total. Each site is compared '
    'with its own average, more reviews count for more, and ties go to the hotel with more reviews. It is not a list of the '
    'most luxurious hotels: for that, see the <a href="/top-10/">StayOdds Top 10</a>.</p>'
    '<p>The number on each photo is the hotel\'s guest score, and the list runs from highest to lowest. '
    'It is not the hotel\'s StayOdds %, which you\'ll find on its own page.</p></section>'
)


def write_top_lists(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    photos, logos = _photos(), _logos()
    world_top = by_guest(rank(hotels, compute, WORLD["sites"], WORLD["reviews"], is_top_class)[:TOP_N])
    favs = by_guest(rank(hotels, compute, WORLD["sites"], WORLD["reviews"])[:FAV_N])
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
            f'<main><div class="al-wrap">'
            + _hero(rows, photos, eyebrow, h1)
            + f'<p class="al-sub">{esc(lead)}</p>'
            + nav.replace(f'href="{path}"', f'href="{path}" class=on', 1)
            + (f'<ol class="tf-list">{"".join(_feature(i, r, photos, logos) for i, r in enumerate(rows, 1))}</ol>' if features
               else f'<ol class="co-grid">{"".join(_card(i, r, photos, logos, show_awards) for i, r in enumerate(rows, 1))}</ol>')
            + f'{LOGO_GUIDE}{method}</div></main>'
        )
        out = dist / path.strip("/")
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            _meta(head, title, desc, url).replace("</head>", PAGE_CSS + CSS + HERO_CSS + FEAT_CSS + _ld(title, url, rows) + "</head>", 1) + body + foot
            + "</body>\n</html>\n", encoding="utf-8")

    paths = []
    page("/top-10/", "StayOdds Top 10: the best hotels in the world",
         "The world's 10 best hotels: award-winning hotels ranked by what guests say on Google, Tripadvisor, Booking.com and Expedia.",
         "StayOdds Top 10", "The best hotels in the world",
         f"Ten award-winning hotels that guests rate highest, from {sum(r['reviews'] for r in world_top):,} reviews. "
         "Awards only decide who is considered; guests decide the order.",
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
        scope = "the resorts of the Maldives" if c == "Maldives" else f"{len(by_country[c])} award-winning hotels in {c}"
        page(p, f"The 10 best hotels in {c} | StayOdds Top 10",
             f"The 10 best hotels in {c}, ranked by guest reviews on Google, Tripadvisor, Booking.com and Expedia.",
             f"StayOdds Top 10 · {c}", f"The 10 best hotels in {c}",
             f"Chosen from {scope} and ranked by what guests say on at least {COUNTRY['sites']} review sites.",
             by_guest(by_country[c][:TOP_N]), _method_top(COUNTRY["sites"], COUNTRY["reviews"]), True, ("STAYODDS TOP 10", c.upper() if len(c) <= 11 else "TOP 10", c.upper() if len(c) > 11 else "BEST HOTELS"))
        paths.append(p)
    # every list for the apps in one small file (ids only; the apps already have every hotel)
    (dist / "data").mkdir(parents=True, exist_ok=True)
    (dist / "data" / "stayodds-top-lists.json").write_text(json.dumps({
        "world": [r["h"]["id"] for r in world_top],
        "guestFavourites": [r["h"]["id"] for r in favs],
        "countries": {c: [r["h"]["id"] for r in by_guest(by_country[c][:TOP_N])] for c in countries},
    }, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    # the apps: both world lists as the first collections (lib/collections.ts reads this file)
    cols_file = dist / "data" / "stayodds-collections.json"
    try:
        cols = json.loads(cols_file.read_text(encoding="utf-8"))
        rest = [c for c in cols.get("collections", []) if c.get("slug") not in ("top-100", "top-10", "guest-favourites")]
        cols["collections"] = [
            {"slug": "top-10", "title": "StayOdds Top 10", "short": "Top 10",
             "sub": "The best hotels in the world: award-winning hotels ranked by what guests say.", "ids": [r["h"]["id"] for r in world_top]},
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
