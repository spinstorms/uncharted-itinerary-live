"""The app's look for the pages of stayodds.com that still had the old one (Oliver, 29 Dec 2026: "look at every single page
of the website and look for anything which can be improved in terms of design to match the apps").

Same rules as build_home.py and the app's DESIGN.md: a photo first with the words on it, few words, white cards without
lines around them, one orange. The looks are at the end of assets/stayodds-tiles.css ("Pages").

  photo_header()  the plain box with a small label and a title becomes a photo with the same words on it. On a ranked list
                  the photo is the No. 1 hotel, which then leaves the grid below, so nothing is shown twice
  pair()          a matchup: the two hotels side by side with their scores
  tile()          any link as a photo tile
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
esc = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731

# our own copy of one sharp hotel photo for each page that is not about one hotel: (file, hotel, where)
PAGES = {
    "collections": ("Nayara Tented Camp", "Costa Rica"), "destinations": ("Grace Hotel", "Santorini"), "best": ("Soneva Jani", "Maldives"),
    "lists": ("Passalacqua", "Lake Como"), "matchups": ("Marina Bay Sands", "Singapore"), "holidays": ("Kakslauttanen Arctic Resort", "Finland"),
    "perks": ("Amanpuri", "Phuket"), "credits": ("Nihi Sumba", "Indonesia"), "about": ("The Reykjavik EDITION", "Iceland"),
    "methodology": ("Aman Tokyo", "Japan"), "contact": ("COMO Point Yamu", "Phuket"), "privacy": ("Fogo Island Inn", "Canada"),
    "terms": ("Claridge’s", "London"), "brands": ("The Ritz", "London"), "rate-scout": ("The Brando", "French Polynesia"),
    "join": ("Four Seasons Bora Bora", "French Polynesia"), "connect": ("Fairmont Chateau Lake Louise", "Canada"), "lost": ("Soneva Fushi", "Maldives"),
}
_SHARP: dict[str, str] = {}


def _sharp() -> dict[str, str]:
    if not _SHARP:
        d = json.loads((ROOT / "data" / "sharp-photos.json").read_text(encoding="utf-8"))
        _SHARP.update({**d.get("other", {}), **d.get("same", {})})
    return _SHARP


def page_photo(name: str) -> tuple[str, str]:
    """(img tag, "hotel, place") for a page's header"""
    hotel, where = PAGES[name]
    return (f'<img class="pt-ph" src="/assets/pages/{name}.webp" alt="{esc(hotel)}, {esc(where)}" fetchpriority="high" decoding="async" onerror="this.remove()">',
            f"{hotel}, {where}")


def hero(img: str, kicker: str, title: str, sub: str = "", foot: str = "", cls: str = "", credit: str = "") -> str:
    """kicker, title, sub and foot are HTML"""
    return (f'<div class="pt pg-hero {cls}">{img}<div class="pt-in">'
            + (f'<span class="pg-k">{kicker}</span>' if kicker else "") + f'<h1 class="pt-t">{title}</h1>'
            + (f'<p class="pg-s">{sub}</p>' if sub else "") + foot + "</div>"
            + (f'<span class="pg-credit" translate="no">{esc(credit)}</span>' if credit else "") + "</div>")


_BOX = re.compile(r'<div class="al-eyebrow">(?P<k>.*?)</div>\s*<h1>(?P<t>.*?)</h1>\s*(?:<p class="al-sub">(?P<s>.*?)</p>)?', re.S)
_CARD = re.compile(r'<ol class="co-grid"><li class="co-card"><a href="(?P<href>/stayodds/(?P<id>[^/"]+)/)">(?P<in>.*?)</a></li>', re.S)


def photo_header(page: str, path: str) -> str:
    """page: the finished HTML; path: "/best/maldives-overwater-villas/" """
    main = page.find("<main")
    m = _BOX.search(page, main)
    if main < 0 or not m:
        return page
    parts = path.strip("/").split("/")
    k, t, s = m["k"], m["t"], m["s"] or ""
    if parts[0] == "compare":  # two hotels: their two photos are right below, so the words stay words
        new = f'<div class="pg-plain"><span class="pg-k">{k}</span><h1>{t}</h1></div>'
        return page[: m.start()] + new + page[m.end():]
    if parts[0] == "press":  # its own picture is right below
        return page[: m.start()] + f'<div class="pg-plain"><span class="pg-k">{k}</span><h1>{t}</h1></div>' + (f'<p class="al-sub">{s}</p>' if s else "") + page[m.end():]
    if len(parts) == 1:
        if parts[0] not in PAGES:
            return page
        img, credit = page_photo(parts[0])
        return page[: m.start()] + hero(img, k, t, s, credit=credit) + page[m.end():]
    c = _CARD.search(page, m.end())
    if parts[0] not in ("best", "collections") or not c:
        return page
    card, hid = c["in"], c["id"]
    first = re.search(r'<img class="co-ph" src="([^"]*)" data-next="([^"]*)"', card)
    name = re.search(r'<div class="co-name">(.*?)</div>', card, re.S)[1]
    loc = re.search(r'<div class="co-loc">(.*?)</div>', card, re.S)[1]
    pct = re.search(r'<span class="co-pct">(.*?)</span>', card)[1]
    logo = re.search(r'<span class="co-logo">(<img src="([^"]*)"[^>]*>)</span>', card)
    own = [esc(_sharp()[hid])] if hid in _sharp() else []
    urls = list(dict.fromkeys(own + ([first[1]] + [u for u in first[2].split("|") if u] if first else [])))
    err = "var n=(this.dataset.next||'').split('|').filter(Boolean);if(n.length){this.dataset.next=n.slice(1).join('|');this.src=n[0];}else{this.remove();}"
    img = (f'<img class="pt-ph" src="{urls[0]}" data-next="{"|".join(urls[1:])}" onerror="{esc(err)}" alt="{name}" fetchpriority="high" decoding="async" '
           'referrerpolicy="no-referrer">') if urls else ""
    from logo_plates import plate
    brand = f'<span class="{plate(html.unescape(logo[2]))}">{logo[1]}</span>' if logo else ""
    # "181 hotels, ranked by StayOdds score. X leads with 99%; scores run from ..." : the first sentence is enough on a photo
    if parts[0] == "best":
        s = re.split(r"(?<=score\.)\s", s)[0]
    foot = (f'<a class="pg-one" href="{c["href"]}"><span class="pt-plate"><b>{pct}</b></span><span class="pg-one-t">{brand}<small>No. 1</small><b>{name}</b><span>{loc}</span></span></a>')
    page = page[: c.start()] + '<ol class="co-grid" start="2">' + page[c.end():]
    return page[: m.start()] + hero(img, k, t, s, foot, "is-list") + page[m.end():]


def small_photo(h: dict[str, Any], cls: str = "pt-ph", sharp: bool = False) -> str:
    """a hotel's own saved photo for a small tile; sharp: its full-size photo first, for the few big tiles of an index"""
    card = ROOT / "assets" / "card-photos" / f"{h['id']}.webp"
    t = str(h.get("cardPhoto") or h.get("thumbnail") or "")
    saved = f"/assets/card-photos/{h['id']}.webp" if card.exists() else (t if t.startswith("http") else "/" + t.lstrip("./") if t else "")
    src, back = saved or _sharp().get(h["id"], ""), _sharp().get(h["id"], "")
    if sharp and back:
        src, back = back, saved
    if not src:
        return ""
    err = f"this.onerror=function(){{this.remove()}};this.src='{back}'" if back and back != src else "this.remove()"
    return f'<img class="{cls}" src="{esc(src)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="{esc(err)}">'


def tile(href: str, img: str, title: str, small: str = "", kicker: str = "", mark: str = "", cls: str = "") -> str:
    """title, small, kicker are plain words; mark is HTML (an award's logo)"""
    return (f'<a class="pt {cls}" href="{esc(href)}">{img}{mark}<span class="pt-in">' + (f'<span class="pt-k">{esc(kicker)}</span>' if kicker else "")
            + f'<span class="pt-t">{esc(title)}</span>' + (f'<span class="pt-s">{esc(small)}</span>' if small else "") + "</span></a>")


def pair(href: str, a: dict[str, Any], b: dict[str, Any], pa: Any, pb: Any) -> str:
    side = lambda h, p, q: (f'<span class="pr-h">{small_photo(h)}<b{" class=up" if (p or 0) > (q or 0) else ""}>{p}%</b></span>' if p is not None  # noqa: E731
                            else f'<span class="pr-h">{small_photo(h)}</span>')
    return (f'<li><a class="pr so-press" href="{esc(href)}"><span class="pr-ph">{side(a, pa, pb)}{side(b, pb, pa)}<i aria-hidden="true">vs</i></span>'
            f'<span class="pr-t"><b>{esc(a["name"])}</b> <span>vs</span> <b>{esc(b["name"])}</b></span></a></li>')


# a destination guide's header photo, where the best-scored hotel's own photo is not one of the place
FACES: dict[str, str] = {}


def destination_page(page: str, slug: str, by: dict[str, dict[str, Any]], score: Any) -> str:
    """a destination guide: a photo with the title, the places as pills, and photo cards with two buttons instead of five"""
    m = re.search(r'<section class="page-intro">.*?</section>', page, re.S)
    pills = re.search(r'<nav class="dest-pills-bar".*?</nav>', page, re.S)
    if not m or not pills or "hero-banner-card" not in m[0]:
        return page
    title = re.search(r'<h1 class="page-title">(.*?)</h1>', m[0], re.S)[1]
    links = re.findall(r'<a class="btn btn-outline" href="([^"]+)"', m[0])
    ids = re.findall(r'<a class="dest-card-media" href="/stayodds/([^/"]+)/">', page)
    known = [i for i in ids if i in by]
    ranked = sorted((i for i in known[3:] or known if i in _sharp()), key=lambda i: -(score(by[i]) or 0))
    face = FACES.get(slug) or (ranked[0] if ranked else "")
    img = credit = ""
    if face in by:
        h = by[face]
        saved = small_photo(h)
        back = re.search(r'src="([^"]*)"', saved)
        err = f"this.onerror=function(){{this.remove()}};this.src='{html.unescape(back[1])}'" if back else "this.remove()"
        img = f'<img class="pt-ph" src="{esc(_sharp()[face])}" alt="{esc(h["name"])}" fetchpriority="high" decoding="async" referrerpolicy="no-referrer" onerror="{esc(err)}">'
        credit = h["name"]
    n = len(ids)
    foot = "".join(f'<a class="pt-btn{" is-soft" if i else ""}" href="{u}">{w}</a>' for i, (u, w) in enumerate(zip(links[1:] + links[:1], ("See them on the map", "Compare hotels"))))
    top = ('<section class="pg-dest"><div class="container">'
           + hero(img, '<a href="/destinations/">Destinations</a>', title, f"{n} hotels, with what guests and critics say.", f'<div class="pg-btns">{foot}</div>', credit=credit)
           + pills[0] + "</div></section>")
    page = page[: m.start()] + top + page[m.end():]
    page = re.sub(r'<div class="detail-top-band"[^>]*></div>\s*', "", page, count=1)
    # the long line above the cards, and the matchups as photos
    page = re.sub(r'<h2 class="section-title">(.*?) Luxury Hotel Directory \((\d+)\)</h2>\s*<p class="section-subtitle">.*?</p>',
                  r'<h2 class="section-title">Every hotel in \1</h2><p class="section-subtitle">Our own filmed stays first, then the ones guests like best.</p>', page, count=1, flags=re.S)
    box = re.search(r'<div class="rival-matchups-box">.*?</a></div></div>', page, re.S)
    if box:
        prs = "".join(pair(html.unescape(u), by[a], by[b], score(by[a]), score(by[b]))
                      for u, a, b in re.findall(r'<a class="rival-matchup-card" href="(/\?a=([^&"]+)&amp;b=([^&"]+))"', box[0]) if a in by and b in by)
        page = page.replace(box[0], "", 1)
        if prs:  # above the hotels, with its own heading
            page = page.replace('<section class="dest-list-section">', f'<section class="pg-dest"><div class="container pg-sec"><h2>Which one is better?</h2><ul class="prs">{prs}</ul></div></section><section class="dest-list-section">', 1)

    def card(c: re.Match) -> str:
        t = c[0]
        name = re.search(r"<h3><a [^>]*>(.*?)</a></h3>", t, re.S)[1]
        loc, _, price = re.search(r'<div class="dest-card-loc">(.*?)</div>', t, re.S)[1].partition(" &bull; ")
        loc = loc.strip(" ,")
        t = re.sub(r'<div class="meta-line">.*?</div>\s*', "", t, count=1, flags=re.S)
        t = re.sub(r"<h3><a [^>]*>.*?</a></h3>\s*", "", t, count=1, flags=re.S)
        t = re.sub(r'<div class="dest-card-loc">.*?</div>', f'<div class="dest-card-loc">{price}</div>' if price else "", t, count=1, flags=re.S)
        t = re.sub(r'<span class="dest-card-rank">#(\d+)</span>', "", t, count=1)
        t = re.sub(r"</small></span>\s*</a>", lambda _: f'</small></span><span class="dc-t"><b>{name}</b><small>{loc}</small></span></a>', t, count=1)
        t = re.sub(r'<a class="source-chip" href="(?!/)[^"]*"[^>]*>.*?</a>', "", t, flags=re.S)  # awards stay, press links are on the hotel's page
        t = re.sub(r'<div class="dest-card-sources">\s*</div>', "", t)
        t = re.sub(r'<a class="btn btn-primary" href="[^"]*">Full Breakdown &rarr;</a>\s*', "", t, count=1)
        if "from &pound;" in t or "from £" in t:  # the button has the real price: never two prices on one card
            t = re.sub(r'<div class="dest-card-loc">.*?</div>', "", t, count=1, flags=re.S)
        t = t.replace(">Compare VS</a>", ">Compare</a>", 1)
        return re.sub(r'<button type="button" class="btn btn-outline shortlist-btn".*?</button>\s*', "", t, count=1, flags=re.S)

    return re.sub(r'<article class="dest-card".*?</article>', card, page, flags=re.S)
