"""Programmatic "Hotel A vs Hotel B" pages for stayodds.com (Dec 2026, Oliver's SEO plan, part 2).

- /compare/<a>-vs-<b>/ for the top same-destination pairs (hotel ids in alphabetical order, so each pair has one URL).
  The reversed address (/compare/<b>-vs-<a>/) is a tiny page that sends visitors and search engines on to the
  canonical one (GitHub Pages can't send a real 301, so it uses a canonical link + instant redirect + noindex).
- Pairs only hotels in the same destination with a StayOdds score from two or more sources, guest scores from
  enough reviews, and favours well-reviewed, award-winning and filmed hotels. Easy to grow: raise MAX_PAIRS.
- Each page: verdict card, side-by-side table, where each hotel wins, links to both scorecards, related matchups,
  title/description/OG, canonical, BreadcrumbList + FAQPage JSON-LD. /matchups/ lists them all.
- Built from data/stayodds-directory.json on every publish, so scores and counts follow the data.
"""
from __future__ import annotations

import html
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any, Callable

from award_labels import award_list_href, award_short_label
from build_award_lists import PAGE_CSS, _shell
from build_collections import SITE, _logos, _meta, _photos, _img_tag
from site_look import pair

ROOT = Path(__file__).resolve().parent.parent
MAX_PAIRS = 250
PER_AREA_TOP = 6          # best hotels per destination that get paired
MIN_GUEST_REVIEWS = 150

esc = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731

# Countries with more hotels than this are split by town/area (from the hotel's location)
SPLIT_COUNTRY_OVER = 50
AREA_ALIASES = {
    "ubud": "Bali", "canggu": "Bali", "seminyak": "Bali", "uluwatu": "Bali", "nusa dua": "Bali", "jimbaran": "Bali",
    "sanur": "Bali", "kuta": "Bali", "legian": "Bali", "tabanan": "Bali", "pecatu": "Bali", "nusa penida": "Bali",
    "new york city": "New York", "manhattan": "New York", "brooklyn": "New York", "nyc": "New York",
    "los angeles area": "Los Angeles", "beverly hills": "Los Angeles", "santa monica": "Los Angeles",
    "west hollywood": "Los Angeles", "firenze": "Florence", "roma": "Rome", "venezia": "Venice", "milano": "Milan",
    "positano": "Amalfi Coast", "ravello": "Amalfi Coast", "amalfi": "Amalfi Coast", "praiano": "Amalfi Coast",
    "tokyo metropolis": "Tokyo", "kyoto prefecture": "Kyoto", "paris 8e": "Paris", "bangkok metropolis": "Bangkok",
    "phuket province": "Phuket", "koh samui": "Koh Samui", "ko samui": "Koh Samui", "london borough": "London",
}


COMPACT = {"Maldives", "Mauritius", "Seychelles", "Singapore", "Hong Kong", "Macau", "French Polynesia", "Bahamas",
           "Barbados", "Saint Lucia", "St Lucia", "Antigua and Barbuda", "Anguilla", "Turks and Caicos Islands",
           "Cayman Islands", "British Virgin Islands", "Saint Barthélemy", "St Barts", "Monaco", "Qatar", "Bahrain",
           "Fiji", "Bora Bora", "Malta", "Cyprus", "Luxembourg", "Montenegro", "Zanzibar", "Bermuda", "Aruba", "Jamaica",
           "Grenada", "Curaçao", "Puerto Rico", "Andorra", "Liechtenstein", "Iceland"}
NOT_AN_AREA = {"uae", "usa", "us", "uk", "united states", "united kingdom", "england", "scotland", "wales", "italy",
               "france", "spain", "japan", "china", "india", "mexico", "germany", "thailand", "indonesia"}
AREA_ALIASES.update({"cancun": "Cancún", "las vegas": "Las Vegas", "nevada": "Las Vegas", "dubai marina": "Dubai",
                     "palm jumeirah": "Dubai", "jumeirah": "Dubai", "downtown dubai": "Dubai", "rio de janeiro": "Rio de Janeiro",
                     "são paulo": "São Paulo", "sao paulo": "São Paulo", "marrakesh": "Marrakech"})


def area_of(h: dict[str, Any], big: set[str] | None = None) -> str:
    """Same destination = same town/area from the hotel's location ("Jimbaran, Bali" -> Bali), or the whole country
    for small island and city nations (Maldives, Singapore...)."""
    country = (h.get("country") or "").strip()
    if not country:
        return ""
    if country in COMPACT:
        return country
    parts = [p.strip() for p in re.split(r",", h.get("location") or "") if p.strip()]
    for p in reversed(parts):
        a = AREA_ALIASES.get(p.lower())
        if a:
            return a
    parts = [p for p in parts if p.lower() not in NOT_AN_AREA and p.lower() != country.lower()]
    if not parts:
        return ""
    last = parts[-1]
    return AREA_ALIASES.get(last.lower(), last)


def _guest(h: dict[str, Any]) -> tuple[int | None, int]:
    g = ((h.get("verifiedGuest") or {}).get("licensed") or {})
    n = g.get("normalized100")
    return (n if isinstance(n, (int, float)) and 0 < n <= 100 else None), int(g.get("reviewCount") or 0)


def _ta(h: dict[str, Any]) -> tuple[float | None, int]:
    t = h.get("tripadvisor") or {}
    r = t.get("rating")
    try:
        r = float(r) if r is not None else None
    except (TypeError, ValueError):
        r = None
    return r, int(t.get("reviewCount") or 0)


def _awards(h: dict[str, Any]) -> list[str]:
    out = []
    for a in h.get("officialAwards") or []:
        name = a.get("name") or a.get("label") or a.get("award") if isinstance(a, dict) else a
        if name and str(name) not in out:
            out.append(str(name))
    return out


def _awards_html(h: dict[str, Any], n: int = 4) -> str:
    """Awards for the table: each says whose list it is and links to that list on StayOdds (Oliver 21 Dec)."""
    out, seen = [], set()
    for a in h.get("officialAwards") or []:
        if not isinstance(a, dict) or not a.get("label") or a["label"] in seen:
            continue
        seen.add(a["label"])
        t, href = esc(award_short_label(a)), award_list_href(a)
        out.append(f'<a href="{esc(href)}">{t}</a>' if href else t)
    return ", ".join(out[:n]) or "—"


def _price_band(h: dict[str, Any]) -> tuple[str, int | None]:
    pr = (h.get("priceRange") or "").strip()
    m = re.findall(r"£([\d,]+)", pr)
    low = int(m[0].replace(",", "")) if m else None
    if not pr:
        snap = h.get("priceSnapshot") or {}
        v = snap.get("medianNightlyGbp") or snap.get("gbp") or snap.get("price")
        if isinstance(v, (int, float)) and v > 0:
            return f"from £{int(v):,}/night", int(v)
    return pr, low


def _loc(h: dict[str, Any]) -> str:
    return ", ".join(x for x in (h.get("location"), h.get("country")) if x and str(x).strip())


def select_pairs(hotels: list[dict[str, Any]], score: Callable[[dict[str, Any]], dict[str, Any] | None]) -> tuple[list[tuple[dict, dict, str]], dict[str, str]]:
    live = [h for h in hotels if "closed" not in str((h.get("propertyStatus") or {}).get("operatingStatus", "open")).lower()]
    per_country = Counter(h.get("country") for h in live)
    big = {c for c, n in per_country.items() if n > SPLIT_COUNTRY_OVER}
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    area: dict[str, str] = {}
    for h in live:
        s = score(h)
        g, rc = _guest(h)
        if not s or s.get("greatStayOdds") is None or (s.get("sourceCount") or 0) < 2 or g is None or rc < MIN_GUEST_REVIEWS:
            continue
        a = area_of(h, big)
        if not a:
            continue
        area[h["id"]] = a
        groups[a].append(h)

    def prominence(h: dict[str, Any]) -> float:
        s = score(h) or {}
        _, rc = _guest(h)
        _, trc = _ta(h)
        return ((s.get("greatStayOdds") or 0) / 100) * math.log10(10 + rc + trc) + 0.6 * bool(h.get("visitedByUs")) + 0.15 * len(_awards(h))

    cands: list[tuple[float, dict, dict, str]] = []
    for a, rows in groups.items():
        if len(rows) < 2:
            continue
        rows.sort(key=lambda h: -prominence(h))
        top = rows[:PER_AREA_TOP]
        for x, y in combinations(top, 2):
            sx, sy = (score(x) or {}).get("greatStayOdds") or 0, (score(y) or {}).get("greatStayOdds") or 0
            closeness = 1 - min(abs(sx - sy), 20) / 40  # close scores are the searches people actually make
            cands.append((prominence(x) + prominence(y) + closeness, x, y, a))
    cands.sort(key=lambda t: -t[0])
    per_area = Counter()
    pairs: list[tuple[dict, dict, str]] = []
    for _, x, y, a in cands:
        if per_area[a] >= 10:  # keep a spread of destinations
            continue
        a_, b_ = sorted([x, y], key=lambda h: h["id"])
        pairs.append((a_, b_, a))
        per_area[a] += 1
        if len(pairs) >= MAX_PAIRS:
            break
    return pairs, area


def _og_image(head: str, h: dict[str, Any], photos: dict[str, list[str]]) -> str:
    """Social preview image = the hotel's own photo (absolute URL)."""
    from build_collections import _imgs
    l = _imgs(h, photos)
    l = [x for x in l if "/assets/thumbs/" not in x] + [x for x in l if "/assets/thumbs/" in x]
    if not l:
        return head
    u = l[0] if l[0].startswith("http") else SITE + l[0]
    head = re.sub(r'(<meta property="og:image" content=")[^"]*(")', lambda m: m.group(1) + esc(u) + m.group(2), head)
    return re.sub(r'(<meta name="twitter:image" content=")[^"]*(")', lambda m: m.group(1) + esc(u) + m.group(2), head)


def _photo_tag(h: dict[str, Any], photos: dict[str, list[str]]) -> str:
    """The big matchup cards want a clean hotel photo: video thumbnails (text on them) go last."""
    from build_collections import _imgs
    l = _imgs(h, photos)
    l = [u for u in l if "/assets/thumbs/" not in u] + [u for u in l if "/assets/thumbs/" in u]
    if not l:
        return ""
    onerr = "var n=(this.dataset.next||'').split('|').filter(Boolean);if(n.length){this.dataset.next=n.slice(1).join('|');this.src=n[0];}else{this.remove();}"
    return (f'<img class="co-ph" src="{esc(l[0])}" data-next="{esc("|".join(l[1:]))}" onerror="{esc(onerr)}" alt="{esc(h["name"])}" '
            'referrerpolicy="no-referrer">')


def pair_slug(a: dict[str, Any], b: dict[str, Any]) -> str:
    x, y = sorted([a["id"], b["id"]])
    return f"{x}-vs-{y}"


CSS = """
<style>
.mu-vs{display:grid;grid-template-columns:1fr auto 1fr;gap:14px;align-items:stretch;margin:18px 0}
.mu-h{position:relative;border-radius:18px;overflow:hidden;background:#3A342F;min-height:220px;color:#fff;text-decoration:none;display:block;box-shadow:0 6px 22px rgba(15,23,42,.14)}
.mu-h .co-ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mu-h:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.05) 30%,rgba(0,0,0,.8))}
.mu-h .mu-t{position:absolute;left:14px;right:14px;bottom:12px;z-index:1}
.mu-h .mu-n{font-weight:800;font-size:19px;line-height:1.2}
.mu-h .mu-l{font-size:13px;opacity:.9;margin-top:2px}
.mu-h .mu-p{position:absolute;top:12px;right:12px;z-index:1;background:#ff5d22;color:#fff;font-weight:800;font-size:17px;padding:6px 12px;border-radius:999px}
.mu-h .mu-win{position:absolute;top:12px;left:12px;z-index:1;background:#fff;color:#0f172a;font-weight:800;font-size:12.5px;padding:5px 10px;border-radius:999px}
.mu-mid{display:flex;align-items:center;justify-content:center;font-weight:900;font-size:22px;color:#9A3412}
.mu-verdict{background:#FFF7ED;border:1px solid #FDBA74;border-radius:18px;padding:16px 18px;margin:6px 0 20px}
.mu-verdict b{color:#9A3412}
.mu-verdict p{margin:6px 0 0;line-height:1.6}
.mu-tab{width:100%;border-collapse:collapse;margin:8px 0 18px;font-size:14.5px}
.mu-tab th,.mu-tab td{padding:10px 12px;border-bottom:1px solid #EDE7DF;text-align:left;vertical-align:top}
.mu-tab th{font-weight:700;color:#6B6258;width:30%}
.mu-tab td.w{font-weight:800;color:#0f766e}
.mu-wins{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:6px 0 18px}
.mu-wins div{background:#fff;border:1px solid #EDE7DF;border-radius:14px;padding:12px 14px}
.mu-wins h3{margin:0 0 6px;font-size:15.5px}
.mu-wins ul{margin:0;padding-left:18px;line-height:1.6}
.mu-rel{list-style:none;padding:0;margin:8px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.mu-rel a{display:block;padding:12px 14px;border:1px solid #EDE7DF;border-radius:14px;text-decoration:none;color:#1D1916;font-weight:700;background:#fff}
.mu-faq dt{font-weight:800;margin-top:12px}.mu-faq dd{margin:4px 0 0}
@media (max-width:640px){.mu-vs{grid-template-columns:1fr}.mu-mid{padding:2px 0}.mu-wins{grid-template-columns:1fr}.mu-h{min-height:190px}}
/* The page stays light in Dark Mode (like the rest of stayodds.com), so these boxes do too: a dark box with
   dark text was unreadable on iPad (Oliver, 8 Dec 2026). */
.mu-verdict p{color:#3b302a}.mu-tab td{color:#1D1916}
</style>
"""


def _row(label: str, va: str, vb: str, win: int = 0) -> str:
    return (f"<tr><th>{esc(label)}</th><td{' class=w' if win == 1 else ''}>{va}</td>"
            f"<td{' class=w' if win == 2 else ''}>{vb}</td></tr>")


def _cmp(x: float | None, y: float | None) -> int:
    if x is None or y is None or x == y:
        return 0
    return 1 if x > y else 2


def write_matchups(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    # tidy names scraped with a site suffix ("Hyatt Zilara Cancun - Google Hoteles")
    hotels = [dict(h, name=re.sub(r"\s+[-–|]\s+Google\s+Hot\w*$", "", h.get("name") or "").strip() or h.get("name"))
              if re.search(r"Google\s+Hot\w*$", h.get("name") or "") else h for h in hotels]
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    cache: dict[str, dict[str, Any] | None] = {}

    def score(h: dict[str, Any]) -> dict[str, Any] | None:
        if h["id"] not in cache:
            try:
                cache[h["id"]] = compute(h)
            except Exception:
                cache[h["id"]] = None
        return cache[h["id"]]

    pairs, area = select_pairs(hotels, score)
    photos, logos = _photos(), _logos()
    by_area: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
    for a, b, ar in pairs:
        by_area[ar].append((a, b))
    paths: list[str] = []

    def card_of(x: dict[str, Any], y: dict[str, Any]) -> str:
        return pair(f"/compare/{pair_slug(x, y)}/", x, y, (score(x) or {}).get("greatStayOdds"), (score(y) or {}).get("greatStayOdds"))

    for a, b, ar in pairs:
        slug = pair_slug(a, b)
        sa, sb = score(a) or {}, score(b) or {}
        pa, pb = sa.get("greatStayOdds"), sb.get("greatStayOdds")
        ga, gca = _guest(a)
        gb, gcb = _guest(b)
        ta, tca = _ta(a)
        tb, tcb = _ta(b)
        pra, pla = _price_band(a)
        prb, plb = _price_band(b)
        aw_a, aw_b = _awards(a), _awards(b)
        if pa == pb:
            winner, loser, diff = None, None, 0
        else:
            winner, loser = (a, b) if pa > pb else (b, a)
            diff = abs(pa - pb)
        title = f"{a['name']} vs {b['name']}: Which Luxury Hotel Is Better?"
        url = f"{SITE}/compare/{slug}/"
        if winner:
            sw, sl = (pa, pb) if winner is a else (pb, pa)
            verdict_head = f"{winner['name']} wins by {diff} point{'' if diff == 1 else 's'}"
            verdict_line = f"StayOdds score {sw}% against {sl}% for {loser['name']}."
        else:
            verdict_head = "It's a tie"
            verdict_line = f"Both hotels have a StayOdds score of {pa}%. Choose on location, style and price."
        # where each wins
        wins_a: list[str] = []
        wins_b: list[str] = []

        def add(who: int, txt_a: str, txt_b: str) -> None:
            if who == 1:
                wins_a.append(txt_a)
            elif who == 2:
                wins_b.append(txt_b)

        add(_cmp(pa, pb), "Higher StayOdds score", "Higher StayOdds score")
        add(_cmp(ga, gb), f"Guests rate it higher ({ga}/100)", f"Guests rate it higher ({gb}/100)")
        add(_cmp(gca, gcb), f"More guest reviews ({gca:,})", f"More guest reviews ({gcb:,})")
        add(_cmp(sa.get("critic100"), sb.get("critic100")), f"Critics score it higher ({sa.get('critic100')}/100)",
            f"Critics score it higher ({sb.get('critic100')}/100)")
        add(_cmp(ta, tb), f"Higher Tripadvisor rating ({ta}/5)", f"Higher Tripadvisor rating ({tb}/5)")
        add(_cmp(len(aw_a), len(aw_b)), f"More awards ({len(aw_a)})", f"More awards ({len(aw_b)})")
        if pla and plb and pla != plb:
            add(1 if pla < plb else 2, "Lower starting price", "Lower starting price")
        if a.get("visitedByUs") and not b.get("visitedByUs"):
            wins_a.append("We filmed a full stay here")
        if b.get("visitedByUs") and not a.get("visitedByUs"):
            wins_b.append("We filmed a full stay here")
        summary_bits = []
        if ga is not None and gb is not None:
            summary_bits.append(f"Guests rate {a['name']} {ga}/100 from {gca:,} reviews and {b['name']} {gb}/100 from {gcb:,}.")
        if sa.get("critic100") and sb.get("critic100"):
            summary_bits.append(f"Published critics give {sa.get('critic100')}/100 and {sb.get('critic100')}/100.")
        desc = (f"{a['name']} vs {b['name']} in {ar}: StayOdds score {pa}% vs {pb}%"
                + (f", guest score {ga} vs {gb}" if ga is not None and gb is not None else "")
                + ". Side-by-side scores, prices, awards and which hotel wins where.")
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "StayOdds", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Hotel matchups", "item": SITE + "/matchups/"},
            {"@type": "ListItem", "position": 3, "name": f"{a['name']} vs {b['name']}", "item": url}]}
        faq_items = [
            (f"Which is better, {a['name']} or {b['name']}?",
             (f"{winner['name']} has the higher StayOdds score ({max(pa, pb)}% against {min(pa, pb)}%), "
              "which combines verified guest reviews, published critics and our own filmed stays where we have one."
              if winner else f"They are level on StayOdds score ({pa}%), so location, style and price decide it.")),
        ]
        if ga is not None and gb is not None:
            better_g = a if ga > gb else b if gb > ga else None
            faq_items.append((f"Which has better guest reviews, {a['name']} or {b['name']}?",
                              (f"{better_g['name']}: {max(ga, gb)}/100 against {min(ga, gb)}/100 "
                               f"({gca:,} and {gcb:,} reviews)." if better_g else
                               f"Both score {ga}/100 with guests ({gca:,} and {gcb:,} reviews).")))
        if pla and plb and pla != plb:
            cheaper = a if pla < plb else b
            faq_items.append((f"Which is cheaper, {a['name']} or {b['name']}?",
                              f"{cheaper['name']} usually starts lower: {pra if cheaper is a else prb} against {prb if cheaper is a else pra}. Prices change with dates, so check yours."))
        faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": t}} for q, t in faq_items]}
        ld = ("<script type=\"application/ld+json\">" + json.dumps(crumbs, ensure_ascii=False) + "</script>"
              + "<script type=\"application/ld+json\">" + json.dumps(faq, ensure_ascii=False) + "</script>")

        def card(h: dict[str, Any], pct: Any, is_win: bool) -> str:
            return (f'<a class="mu-h" href="/stayodds/{esc(h["id"])}/">' + _photo_tag(h, photos)
                    + ('<span class="mu-win">Winner</span>' if is_win else "")
                    + f'<span class="mu-p">{pct}%</span><span class="mu-t"><div class="mu-n">{esc(h["name"])}</div>'
                    f'<div class="mu-l">{esc(_loc(h))}</div></span></a>')

        fmt_g = lambda g, c: f"{g}/100 · {c:,} reviews" if g is not None else "—"  # noqa: E731
        fmt_t = lambda r, c: f"{r}/5 · {c:,} reviews" if r is not None else "—"  # noqa: E731
        rows = (
            _row("StayOdds score", f"{pa}%", f"{pb}%", _cmp(pa, pb))
            + _row("Score basis", esc(sa.get("formula") or ""), esc(sb.get("formula") or ""))
            + _row("Uncharted Stay", f"{sa['ours100'] / 4:g}/25" if sa.get("ours100") else "—",
                   f"{sb['ours100'] / 4:g}/25" if sb.get("ours100") else "—", _cmp(sa.get("ours100"), sb.get("ours100")))
            + _row("Consensus", f"{sa.get('marketOdds')}%" if sa.get("marketOdds") is not None else "—",
                   f"{sb.get('marketOdds')}%" if sb.get("marketOdds") is not None else "—", _cmp(sa.get("marketOdds"), sb.get("marketOdds")))
            + _row("Verified guests", fmt_g(ga, gca), fmt_g(gb, gcb), _cmp(ga, gb))
            + _row("Critics", f"{sa.get('critic100')}/100" if sa.get("critic100") else "—",
                   f"{sb.get('critic100')}/100" if sb.get("critic100") else "—", _cmp(sa.get("critic100"), sb.get("critic100")))
            + _row("Tripadvisor", fmt_t(ta, tca), fmt_t(tb, tcb), _cmp(ta, tb))
            + _row("Location", esc(_loc(a)), esc(_loc(b)))
            + _row("Price", esc(pra or "—"), esc(prb or "—"))
            + _row("Brand", esc(a.get("brand") or "Independent"), esc(b.get("brand") or "Independent"))
            + _row("Awards", _awards_html(a), _awards_html(b), _cmp(len(aw_a), len(aw_b)))
        )
        related = [p for p in by_area[ar] if pair_slug(*p) != slug][:6]
        rel_html = "".join(card_of(x, y) for x, y in related)
        win_html = (
            f'<div><h3>Where {esc(a["name"])} wins</h3><ul>' + ("".join(f"<li>{esc(w)}</li>" for w in wins_a) or "<li>Level or behind on every measure</li>") + "</ul></div>"
            f'<div><h3>Where {esc(b["name"])} wins</h3><ul>' + ("".join(f"<li>{esc(w)}</li>" for w in wins_b) or "<li>Level or behind on every measure</li>") + "</ul></div>"
        )
        body = (
            '<main><div class="al-wrap">'
            f'<div class="al-eyebrow"><a href="/matchups/">Hotel matchups</a> · {esc(ar)}</div>'
            f"<h1>{esc(title)}</h1>"
            f'<div class="mu-vs">{card(a, pa, winner is a)}<div class="mu-mid">vs</div>{card(b, pb, winner is b)}</div>'
            f'<div class="mu-verdict"><b>{esc(verdict_head)}</b><p>{esc(verdict_line)}</p>'
            + "".join(f"<p>{esc(x)}</p>" for x in summary_bits) + "</div>"
            f'<table class="mu-tab"><thead><tr><th></th><th>{esc(a["name"])}</th><th>{esc(b["name"])}</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<div class="mu-wins">{win_html}</div>'
            '<p class="al-actions">'
            f'<a class="al-btn" href="/stayodds/{esc(a["id"])}/">{esc(a["name"])} scorecard &rarr;</a> '
            f'<a class="al-btn" href="/stayodds/{esc(b["id"])}/">{esc(b["name"])} scorecard &rarr;</a> '
            f'<a class="al-btn ghost" href="/?a={esc(a["id"])}&amp;b={esc(b["id"])}">Compare live &rarr;</a></p>'
            + (f"<h2>More {esc(ar)} matchups</h2><ul class=\"prs\">{rel_html}</ul>" if rel_html else "")
            + '<h2>Questions</h2><dl class="mu-faq">' + "".join(f"<dt>{esc(q)}</dt><dd>{esc(t)}</dd>" for q, t in faq_items) + "</dl>"
            '<p class="al-note" style="margin-top:22px">StayOdds score: 70% Uncharted Stay + 30% Consensus where we filmed a stay; '
            'otherwise verified guest reviews and published critics combined. <a href="/methodology/">How StayOdds scores hotels &rarr;</a></p>'
            "</div></main>"
        )
        out = dist / "compare" / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            _og_image(_meta(head, title.replace(": Which Luxury Hotel Is Better?", ""), desc, url), winner or a, photos).replace("</head>", PAGE_CSS + CSS + ld + "</head>", 1)
            + body + foot + "</body>\n</html>\n", encoding="utf-8")
        # reversed order -> canonical page
        rev = dist / "compare" / f"{b['id']}-vs-{a['id']}"
        rev.mkdir(parents=True, exist_ok=True)
        (rev / "index.html").write_text(
            f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{esc(a["name"])} vs {esc(b["name"])} | StayOdds</title>'
            f'<link rel="canonical" href="{url}"><meta name="robots" content="noindex, follow">'
            f'<meta http-equiv="refresh" content="0; url=/compare/{slug}/"><script>location.replace("/compare/{slug}/"+location.search+location.hash)</script>'
            f'</head><body><a href="/compare/{slug}/">{esc(a["name"])} vs {esc(b["name"])}</a></body></html>\n', encoding="utf-8")
        paths.append(f"/compare/{slug}/")
    # index of every matchup, grouped by destination
    groups = sorted(by_area.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    anchor = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")  # noqa: E731
    # every place as a pill, then its matchups; a place with many shows six and keeps the rest behind a tap
    idx_body = '<nav class="al-tabs" aria-label="Places">' + "".join(f'<a href="#{anchor(ar)}">{esc(ar)}</a>' for ar, _ in groups) + "</nav>"
    for ar, ps in groups:
        first, rest = (ps[:6], ps[6:]) if len(ps) > 7 else (ps, [])
        idx_body += (f'<section id="{anchor(ar)}" class="pg-sec"><h2>{esc(ar)}</h2><ul class="prs">{"".join(card_of(x, y) for x, y in first)}</ul>'
                     + (f'<details class="pg-more"><summary>Show {len(rest)} more</summary><ul class="prs">{"".join(card_of(x, y) for x, y in rest)}</ul></details>' if rest else "")
                     + "</section>")
    page = (
        _meta(head, "Luxury hotel matchups: head-to-head comparisons",
              f"{len(pairs)} head-to-head comparisons of luxury hotels in the same destination, with StayOdds, guest and critic scores side by side.",
              f"{SITE}/matchups/").replace("</head>", PAGE_CSS + CSS + "</head>", 1)
        + '<main><div class="al-wrap"><div class="al-eyebrow">Hotel matchups</div><h1>Which luxury hotel is better?</h1>'
        f'<p class="al-sub">{len(pairs)} head-to-head comparisons of hotels in the same destination, each scored on verified guests, published critics and our own stays.</p>'
        + idx_body + "</div></main>" + foot + "</body>\n</html>\n")
    (dist / "matchups").mkdir(parents=True, exist_ok=True)
    (dist / "matchups" / "index.html").write_text(page, encoding="utf-8")
    (dist / "data").mkdir(parents=True, exist_ok=True)
    (dist / "data" / "stayodds-matchups.json").write_text(json.dumps(
        {"pairs": [{"a": a["id"], "b": b["id"], "area": ar, "slug": pair_slug(a, b)} for a, b, ar in pairs]},
        separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return ["/matchups/"] + paths
