#!/usr/bin/env python3
"""Static, ordered award list pages for stayodds.com.

  /lists/                              index
  /lists/worlds-50-best-hotels-2026/   ranks 1-100 in official order
  /lists/michelin-3-keys-2026/         every 3-Key hotel in the directory
  /lists/michelin-2-keys-2026/         every 2-Key hotel in the directory

Built only from data/stayodds-directory.json (officialAwards, verifiedGuest, editorialRatings, youtubeReviews), so a
hotel appears here exactly when it carries the award, and the page says how many of the official list are present.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from score_logo import CSS as LOGO_CSS, GUIDE as LOGO_GUIDE, mark as score_mark, one_per_award, tier as score_tier, without_award_repeats

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://stayodds.com"
W50B_URL = "https://www.the50.com/hotels/best-in-the-world/"
MICHELIN_URL = "https://guide.michelin.com/en/article/travel/all-the-key-hotels-in-the-world-michelin-guide"

LISTS = [
    {
        "slug": "worlds-50-best-hotels-2026",
        "title": "The World's 50 Best Hotels 2026 — Full Top 100 Ranked",
        "h1": "The World's 50 Best Hotels 2026",
        "sub": "The complete 1–100 ranking, in order, with guest scores, critic scores and video reviews for each hotel.",
        "short": "World's 50 Best 2026 (1–100)",
        "source": W50B_URL,
        "source_name": "The World's 50 Best Hotels",
        "official_total": 100,
    },
    {
        "slug": "travel-leisure-worlds-best-hotels-2026",
        "title": "Travel + Leisure World's Best Awards 2026 — Top 100 Hotels in the World",
        "h1": "Travel + Leisure World's Best 2026: Top 100 Hotels",
        "sub": "Travel + Leisure readers' top 100 hotels in the world, in published order, with guest scores and video reviews.",
        "short": "T+L World's Best 100",
        "source": "https://www.travelandleisure.com/worlds-best-awards-top-100-hotels-in-the-world-11952519",
        "source_name": "Travel + Leisure World's Best Awards",
        "official_total": 100,
    },
    {
        "slug": "laliste-top-1000-hotels-2026",
        "title": "LA LISTE Top 1000 Hotels 2026 — Ranked by LA LISTE Score",
        "h1": "LA LISTE Top 1000 Hotels 2026",
        "sub": "Hotels in LA LISTE's 2026 world ranking, ordered by their published LA LISTE score.",
        "short": "LA LISTE Top 1000",
        "source": "https://www.laliste.com/hotels/top-1000",
        "source_name": "LA LISTE",
        "official_total": 1477,
    },
    {
        "slug": "michelin-3-keys-2026",
        "title": "2026 MICHELIN 3 Keys Hotels — Every Three-Key Hotel Ranked by Guest Score",
        "h1": "2026 MICHELIN Guide: 3 Keys",
        "sub": "The highest MICHELIN Keys distinction. Ordered by StayOdds verified guest score, then name.",
        "short": "MICHELIN 3 Keys 2026",
        "source": MICHELIN_URL,
        "source_name": "MICHELIN Guide",
        "official_total": 155,
    },
    {
        "slug": "michelin-2-keys-2026",
        "title": "2026 MICHELIN 2 Keys Hotels — Ranked by Guest Score",
        "h1": "2026 MICHELIN Guide: 2 Keys",
        "sub": "Two-Key hotels in the StayOdds directory, ordered by verified guest score, then name.",
        "short": "MICHELIN 2 Keys 2026",
        "source": MICHELIN_URL,
        "source_name": "MICHELIN Guide",
        "official_total": 657,
    },
    {
        "slug": "michelin-1-key-2026",
        "title": "2026 MICHELIN 1 Key Hotels on StayOdds — Ranked by Guest Score",
        "h1": "2026 MICHELIN Guide: 1 Key",
        "sub": "One-Key hotels in the StayOdds directory, ordered by verified guest score, then name.",
        "short": "MICHELIN 1 Key 2026",
        "source": MICHELIN_URL,
        "source_name": "MICHELIN Guide",
        "official_total": 2017,
    },
]
MAP_SCOPE = {
    "worlds-50-best-hotels-2026": "w50",
    "travel-leisure-worlds-best-hotels-2026": "tl100",
    "laliste-top-1000-hotels-2026": "laliste",
    "michelin-3-keys-2026": "michelin3",
    "michelin-2-keys-2026": "michelin2",
    "michelin-1-key-2026": "michelin1",
}
MICHELIN_ABOUT = (
    "<h2>What is a MICHELIN Key?</h2>"
    "<p>The Key is the MICHELIN Guide's distinction for hotels, its equivalent of the Star for restaurants. "
    "Keys are awarded by MICHELIN inspectors after anonymous stays or visits, and recognise a unique hospitality concept, "
    "distinctive character, a warm welcome and a very high level of service.</p>"
    "<ul><li><strong>One Key</strong>: &ldquo;a very special stay&rdquo;</li>"
    "<li><strong>Two Keys</strong>: &ldquo;an exceptional stay&rdquo;</li>"
    "<li><strong>Three Keys</strong>: &ldquo;an extraordinary stay&rdquo;</li></ul>"
    "<p>The 2026 selection has 155 Three-Key, 657 Two-Key and 2,017 One-Key hotels worldwide. "
    'Sources: <a href="https://guide.michelin.com/us/en/article/travel/one-two-three-michelin-keys-hotels-have-own-distinction-michelin-guide" target="_blank" rel="noopener">MICHELIN Guide: what the Keys mean</a>, '
    f'<a href="{MICHELIN_URL}" target="_blank" rel="noopener">MICHELIN Guide 2026 selection</a>.</p>'
)
W50_ABOUT = (
    "<h2>How the World&rsquo;s 50 Best Hotels is ranked</h2>"
    "<p>The list is voted by The World&rsquo;s 50 Best Hotels Academy: travel experts in 13 regions, each panel split "
    "equally between travel journalists, hoteliers and seasoned luxury travellers, with a 50/50 gender balance. "
    "Each member votes for seven hotels in order of preference, must have stayed at every hotel they vote for in the last "
    "three years and upload proof of the stay, and cannot vote for hotels they own or have a financial interest in. "
    "Voting is confidential and independently adjudicated by Deloitte. Ranks 51&ndash;100 are published as the extended list.</p>"
    '<p>Source: <a href="https://www.the50.com/hotels/best-in-the-world/how-the-voting-works.html" target="_blank" rel="noopener">The World&rsquo;s 50 Best Hotels: how the voting works</a>.</p>'
)

TL_ABOUT = (
    "<h2>About the Travel + Leisure World&rsquo;s Best Awards</h2>"
    "<p>The World&rsquo;s Best Awards are voted by Travel + Leisure readers each year. Hotels are rated on their "
    "rooms and facilities, location, service, food and overall value. StayOdds shows the published 2026 top 100 "
    "hotels in the world in their published order; the photos and scores on StayOdds are our own sources, not T+L&rsquo;s.</p>"
    '<p>Source: <a href="https://www.travelandleisure.com/worlds-best-awards-top-100-hotels-in-the-world-11952519" target="_blank" rel="noopener">Travel + Leisure: The 100 best hotels in the world (2026)</a>.</p>'
)
LL_ABOUT = (
    "<h2>About LA LISTE</h2>"
    "<p>LA LISTE ranks hotels by combining hundreds of guidebooks and publications with millions of online reviews into "
    "one score out of 100. Its 2026 hotel ranking covers the top 1,000 positions, with ties. StayOdds shows each hotel&rsquo;s "
    "published LA LISTE score as an award, linked to its LA LISTE page.</p>"
    '<p>Source: <a href="https://www.laliste.com/hotels/top-1000" target="_blank" rel="noopener">LA LISTE Top 1000 Hotels 2026</a>.</p>'
)


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def _awards(h: dict[str, Any]) -> list[dict[str, Any]]:
    return h.get("officialAwards") or []


def w50_rank(h: dict[str, Any]) -> int | None:
    for a in _awards(h):
        m = re.search(r"No\.\s*(\d+)\s+in the World", a.get("label", ""))
        if m and "50 Best" in a.get("awardBody", ""):
            return int(m.group(1))
    return None


def michelin_keys(h: dict[str, Any]) -> int | None:
    for a in _awards(h):
        if "MICHELIN" in a.get("awardBody", "").upper():
            m = re.search(r"([123])\s*MICHELIN\s*Key", a.get("label", ""), re.I)
            if m:
                return int(m.group(1))
    return None


def tl_rank(h: dict[str, Any]) -> int | None:
    for a in _awards(h):
        if "LEISURE" in a.get("awardBody", "").upper():
            m = re.search(r"No\.\s*(\d+)\s+Hotel in the World", a.get("label", ""))
            if m:
                return int(m.group(1))
    return None


def laliste_score(h: dict[str, Any]) -> float | None:
    for a in _awards(h):
        if "LISTE" in a.get("awardBody", "").upper():
            m = re.search(r"(\d+(?:\.\d+)?)\s*/\s*100", a.get("label", ""))
            return float(m.group(1)) if m else 0.0
    return None


def guest100(h: dict[str, Any]) -> int | None:
    g = ((h.get("verifiedGuest") or {}).get("licensed") or {}).get("normalized100")
    return int(g) if g is not None else None


def critic_summary(h: dict[str, Any]) -> str:
    eds = without_award_repeats(h.get("editorialRatings") or [], _awards(h))
    parts = [f"{e.get('sourceName')} {e.get('rawScore')}" for e in eds if e.get("rawScore")]
    return " · ".join(parts[:2])


def select(lst: dict[str, Any], hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    slug = lst["slug"]
    if slug.startswith("worlds"):
        rows = [(w50_rank(h), h) for h in hotels]
        return [h for r, h in sorted((r for r in rows if r[0] is not None), key=lambda r: r[0])]
    if slug.startswith("travel-leisure"):
        rows = [(tl_rank(h), h) for h in hotels]
        return [h for r, h in sorted((r for r in rows if r[0] is not None), key=lambda r: r[0])]
    if slug.startswith("laliste"):
        rows = [h for h in hotels if laliste_score(h) is not None]
        return sorted(rows, key=lambda h: (-(laliste_score(h) or 0), -(guest100(h) or -1), h["name"].lower()))
    want = 3 if "3-keys" in slug else 2 if "2-keys" in slug else 1
    rows = [h for h in hotels if michelin_keys(h) == want]
    return sorted(rows, key=lambda h: (-(guest100(h) or -1), h["name"].lower()))


def _shell(src_template: str) -> tuple[str, str]:
    """Header (up to <main>) and footer (from <footer>) of the StayOdds hotels page, re-pointed for depth 2."""
    head, _, rest = src_template.partition("<main>")
    foot = rest[rest.index('<footer class="site-footer">') : rest.index("<script src=\"https://unpkg.com/leaflet")]
    for part in (head, foot):
        pass
    fix = lambda s: re.sub(r'((?:href|src)=["\'])\.\./', r"\1../../", s)  # noqa: E731
    head, foot = fix(head), fix(foot)
    foot = foot.replace('href="./"', 'href="../../hotels/"')
    head = head.replace('href="./"', 'href="../../hotels/"')
    head = head.replace('<a href="../../hotels/" class="active">', '<a href="../../hotels/">')
    return head, foot


PAGE_CSS = """
<style>
.al-wrap{max-width:1180px;margin:0 auto;padding:28px 16px 56px}
.al-eyebrow{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--accent,#0f766e)}
.al-wrap h1{font-size:clamp(26px,5vw,40px);line-height:1.15;margin:6px 0 10px}
.al-sub{color:var(--muted,#5b6472);max-width:70ch;margin:0 0 14px}
.al-note{font-size:13.5px;background:rgba(15,118,110,.08);border:1px solid rgba(15,118,110,.25);border-radius:12px;padding:10px 14px;margin:0 0 18px}
.al-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
.al-tabs a{padding:7px 14px;border-radius:999px;border:1px solid rgba(100,110,130,.35);font-size:13px;font-weight:600;text-decoration:none;color:inherit}
.al-tabs a.on{background:#E8501A;color:#fff;border-color:#E8501A}
.al-list{list-style:none;margin:0;padding:0;border-top:1px solid rgba(100,110,130,.25)}
.al-row{display:grid;grid-template-columns:54px 1fr auto;gap:12px;align-items:center;padding:12px 4px;border-bottom:1px solid rgba(100,110,130,.25)}
.al-rank{font-weight:800;font-size:20px;text-align:center;font-variant-numeric:tabular-nums}
.al-name{font-weight:700;font-size:16px;text-decoration:none;color:inherit}
.al-name:hover{text-decoration:underline}
.al-meta{font-size:12.5px;color:var(--muted,#5b6472);margin-top:2px}
.al-badges{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.al-badge{font-size:11.5px;font-weight:600;padding:2px 8px;border-radius:999px;background:rgba(100,110,130,.14)}
.al-score{text-align:right;font-size:12px;color:var(--muted,#5b6472);white-space:nowrap}
.al-score strong{display:block;font-size:20px;color:inherit}
.al-missing{margin-top:22px;font-size:13.5px}
.al-actions{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 18px}
.al-btn{display:inline-flex;align-items:center;gap:6px;padding:9px 16px;border-radius:999px;background:#ff5d22;color:#fff;font-weight:700;font-size:14px;text-decoration:none}
.al-btn:hover{background:#e44b12}
.al-btn.ghost{background:transparent;color:inherit;border:1px solid rgba(100,110,130,.4)}
@media (max-width:640px){.al-tabs{flex-wrap:nowrap;overflow-x:auto;margin-inline:-16px;padding-inline:16px;scrollbar-width:none}.al-tabs::-webkit-scrollbar{display:none}.al-tabs a{flex:none;min-height:44px;display:inline-flex;align-items:center;box-sizing:border-box;font-size:15px}}
.al-about{margin:30px 0 0;padding:18px 20px;border-radius:14px;background:rgba(100,110,130,.08);font-size:14.5px;line-height:1.6}
.al-about h2{font-size:19px;margin:0 0 8px}.al-about h2+p{margin-top:0}.al-about ul{margin:6px 0 10px 18px;padding:0}
.al-about + .al-about{margin-top:14px}
@media (max-width:560px){.al-row{grid-template-columns:40px 1fr}.al-score{grid-column:2;text-align:left}}
</style>
"""


PAGE_CSS += LOGO_CSS


KEY = '<img src="/assets/awards/michelin-key.webp" alt="" width="46" height="50">'


def _kind(slug: str) -> str:
    return "fifty" if slug.startswith("worlds") else "tl" if slug.startswith("travel") else "laliste" if slug.startswith("laliste") else "michelin"


def banner(slug: str, h1: str, sub: str) -> str:
    """the top of a list: the award's own logo on its own colour, as in the app (components/AwardMark.tsx)"""
    k = _kind(slug)
    f, w, ht, name = {"fifty": ("fifty-best", 143, 84, "The World's 50 Best"), "tl": ("travel-leisure", 222, 52, "Travel + Leisure"),
                      "laliste": ("laliste", 189, 34, "La Liste"), "michelin": ("michelin", 242, 20, "MICHELIN Guide")}[k]
    n = re.match(r"michelin-(\d)", slug)
    if not h1:  # the small plate on the page that lists the lists
        small = '<img src="/assets/awards/michelin-key.webp" alt="" width="22" height="24">' * int(n[1]) if n else ""
        return f'<span class="al-lg al-banner is-{k}"><img src="/assets/awards/{f}.webp" alt="{esc(name)}" width="{round(w * .55)}" height="{round(ht * .55)}">{small}</span>'
    keys = f'<span class="al-keys">{KEY * int(n[1])}</span>' if n else ""
    return (f'<div class="al-banner is-{k}"><img src="/assets/awards/{f}.webp" alt="{esc(name)}" width="{w}" height="{ht}">{keys}'
            f'<h1>{esc(h1)}</h1><p>{esc(sub)}</p></div>')


_LOOKS: dict[str, Any] = {}


def _look(h: dict[str, Any], big: bool) -> tuple[str, str, str]:
    """a list tile's photo, the copy to fall back on, and the brand's logo; the sharp big photo for the first ones only"""
    from build_collections import _logo_for, _logos
    from build_home import _saved, _sharp_photos
    if not _LOOKS:
        _LOOKS.update(sharp=_sharp_photos(), logos=_logos(),
                      whole=json.loads((ROOT / "assets" / "card-photos" / "sources.json").read_text(encoding="utf-8")))
    card = ROOT / "assets" / "card-photos" / f"{h['id']}.webp"
    back = f"/assets/card-photos/{h['id']}.webp" if card.exists() else _saved(h)
    # the hotel's own chosen cover, full size. Never just the first picture in its gallery: that was a bank card for Element Bali
    # Ubud and a New Year party for Cocana (Oliver, 28 Dec 2026)
    whole = str(_LOOKS["whole"].get(h["id"]) or "")
    lead = (_LOOKS["sharp"].get(h["id"]) or (whole if whole.startswith("http") else back)) if big or not card.exists() else back
    return lead, back, _logo_for(h, _LOOKS["logos"])


def _row(rank_label: str, h: dict[str, Any], kind: str = "", odds: int | None = None, of: str = "", big: bool = False) -> str:
    from award_labels import award_short_label
    from build_home import list_tile
    g = guest100(h)
    # what else it has won, never this list's own award again (every hotel here has that one)
    own = {"fifty": "50 BEST", "tl": "LEISURE", "laliste": "LISTE", "michelin": "MICHELIN"}.get(kind, "-")
    won = [award_short_label(a) for a in one_per_award(_awards(h)) if own not in str(a.get("awardBody") or "").upper()][:2]
    more = " · ".join(f"<span>{esc(x)}</span>" for x in won if x)
    rank = f'<span class="al-chip is-{kind}">{esc(rank_label)}</span>'
    if of:
        return list_tile(rank, h, *_look(h, True), f"{odds}%", of, more)
    return list_tile(rank, h, *_look(h, big), str(g) if g is not None else "–", "guest score" if g is not None else "no guest score yet", more,
                     score_mark(score_tier(h, odds), 40))


def _odds(h: dict[str, Any]) -> int | None:
    from build_stayodds_site import compute_stayodds_py
    try:
        return compute_stayodds_py(h).get("greatStayOdds")
    except Exception:
        return None


def render(lst: dict[str, Any], hotels: list[dict[str, Any]], head: str, foot: str) -> str:
    rows = select(lst, hotels)
    is_rank = lst["slug"].startswith("worlds")
    is_tl = lst["slug"].startswith("travel-leisure")
    is_ll = lst["slug"].startswith("laliste")
    items = []
    for i, h in enumerate(rows, 1):
        lab = str(w50_rank(h)) if is_rank else str(tl_rank(h)) if is_tl else (f"{laliste_score(h):g}" if is_ll and laliste_score(h) else str(i))
        items.append(_row(lab, h, _kind(lst["slug"]), _odds(h), big=i <= 12))
    present = len(rows)
    total = lst["official_total"]
    if is_rank:
        have = {w50_rank(h) for h in rows}
        gaps = [str(n) for n in range(1, 101) if n not in have]
        note = (
            f"All {present} of {total} ranked hotels are listed."
            if not gaps
            else f"{present} of {total} ranked hotels are listed so far; still to add: No. {', '.join(gaps)}."
        )
    elif is_tl:
        note = f"{present} of {total} hotels on the Travel + Leisure list are in StayOdds, in published order."
    elif is_ll:
        note = (f"{present} hotels from LA LISTE's 2026 hotel ranking ({total:,} hotels including ties), "
                "ordered by their published LA LISTE score out of 100.")
    elif total == 657:
        note = (
            f"{present} of the {total} two-Key hotels in the 2026 selection."
        )
    elif total == 2017:
        note = (
            f"{present} of the {total:,} one-Key hotels in the 2026 selection."
        )
    else:
        note = (f"All {total} three-Key hotels in the 2026 selection are listed ({present} entries, as some groups list each property)."
                if present >= total else f"{present} of {total} three-Key hotels are listed.")
    tabs = '<a href="/top-10/">StayOdds Top 10</a><a href="/lists/stayodds-gold/">StayOdds Gold</a><a href="/lists/recommended/">Recommended</a>' + "".join(
        f'<a href="/lists/{x["slug"]}/"{" class=on" if x["slug"] == lst["slug"] else ""}>{esc(x["short"])}</a>' for x in LISTS
    )
    url = f"{SITE}/lists/{lst['slug']}/"
    desc = f"{lst['sub']} {note}"[:300]
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(lst['title'])} | StayOdds</title>", head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(lst["title"]) + m.group(2), head)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>', "", head, count=1, flags=re.S)
    ld = (
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","name":%s,"url":%s,'
        '"numberOfItems":%d,"itemListElement":[%s]}</script>'
        % (
            _js(lst["h1"]),
            _js(url),
            present,
            ",".join(
                '{"@type":"ListItem","position":%d,"name":%s,"url":%s}'
                % (i, _js(h["name"]), _js(f"{SITE}/stayodds/{h['id']}/"))
                for i, h in enumerate(rows, 1)
            ),
        )
    )
    body = (
        f'<main><div class="al-wrap">{banner(lst["slug"], lst["h1"], lst["sub"])}'
        f'<p class="al-note">{esc(note)} Source: <a href="{esc(lst["source"])}" target="_blank" rel="noopener">{esc(lst["source_name"])}</a>. '
        "Guest scores are verified licensed guest ratings; nothing on this page is estimated.</p>"
        f'<nav class="al-tabs" aria-label="Award lists">{tabs}</nav>'
        f'<div class="al-actions"><a class="al-btn" href="/hotels/?scope={MAP_SCOPE[lst["slug"]]}">View these hotels on the map &rarr;</a></div>'
        f'<ol class="lt is-guests">{"".join(items)}</ol>'
        f'<section class="al-about">{W50_ABOUT if is_rank else (TL_ABOUT if is_tl else (LL_ABOUT if is_ll else MICHELIN_ABOUT))}</section></div></main>'
    )
    return head.replace("</head>", PAGE_CSS + ld + "\n</head>", 1) + body + foot + "</body>\n</html>\n"


def _js(s: str) -> str:
    import json

    return json.dumps(s, ensure_ascii=False).replace("</", "<\\/")


def write_gold(dist: Path, hotels: list[dict[str, Any]], head: str, foot: str, ours: bool = False) -> str:
    """StayOdds Gold, or StayOdds Recommended (ours=True): one list each, so a hotel we stayed at never sits under the word Gold (Oliver, 28 Dec 2026:
    "this is confusing, right?"). A hotel that is both is in both. The rule is in score_logo.py"""
    rows = [(h, _odds(h)) for h in hotels if "closed" not in str((h.get("propertyStatus") or {}).get("status") or "").lower()]
    rows = [(h, o) for h, o in rows if score_tier(h, o) in (("ours", "goldours") if ours else ("gold", "goldours"))]
    n_of = lambda h: ((h.get("verifiedGuest") or {}).get("licensed") or {}).get("reviewCount") or 0
    rows.sort(key=lambda r: (-r[1], -n_of(r[0]), r[0]["name"]))
    slug, name = ("recommended", "StayOdds Recommended") if ours else ("stayodds-gold", "StayOdds Gold")
    url = f"{SITE}/lists/{slug}/"
    title, desc = "StayOdds Gold: the best hotels in the world", "Hotels with an expert award, over 1,000 guest reviews and a StayOdds score of 97% or more."
    if ours:
        title, desc = "StayOdds Recommended: hotels we stayed in ourselves", "Hotels we stayed in ourselves that score 90% or more on StayOdds."
    h2 = re.sub(r"<title>.*?</title>", f"<title>{title} | StayOdds</title>", head, flags=re.S)
    for a, v in ((r'(<meta name="description" content=")[^"]*(")', desc), (r'(<link rel="canonical" href=")[^"]*(")', url), (r'(<meta property="og:title" content=")[^"]*(")', title),
                 (r'(<meta property="og:description" content=")[^"]*(")', desc), (r'(<meta property="og:url" content=")[^"]*(")', url)):
        h2 = re.sub(a, lambda m, v=v: m.group(1) + esc(v) + m.group(2), h2)
    h2 = re.sub(r'<script type="application/ld\+json">.*?</script>', "", h2, count=1, flags=re.S)
    tabs = '<a href="/top-10/">StayOdds Top 10</a><a href="/lists/stayodds-gold/">StayOdds Gold</a><a href="/lists/recommended/">Recommended</a>'.replace(f'href="/lists/{slug}/"', f'href="/lists/{slug}/" class=on') + "".join(f'<a href="/lists/{x["slug"]}/">{esc(x["short"])}</a>' for x in LISTS)
    items = "".join(_row(str(i), h, "ours" if ours else "gold", o, "StayOdds") for i, (h, o) in enumerate(rows, 1))
    body = (f'<main><div class="al-wrap"><div class="al-banner {"is-ours" if ours else "is-gold"}">{score_mark("ours" if ours else "gold", 96)}<h1>{name}</h1><p>{len(rows)} {"hotels we stayed in ourselves and recommend" if ours else "hotels have earned it"}</p></div>'
            f'<nav class="al-tabs" aria-label="Award lists">{tabs}</nav><ol class="lt">{items}</ol>{LOGO_GUIDE}</div></main>')
    out = dist / "lists" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(h2.replace("</head>", PAGE_CSS + "</head>", 1) + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return f"/lists/{slug}/"


def write_award_lists(dist: Path, hotels: list[dict[str, Any]], template: str) -> list[str]:
    """Write /lists/** into dist. Returns the site paths written (for the sitemap)."""
    head, foot = _shell(template)
    paths = []
    for lst in LISTS:
        out = dist / "lists" / lst["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(render(lst, hotels, head, foot), encoding="utf-8")
        paths.append(f"/lists/{lst['slug']}/")
    paths.append(write_gold(dist, hotels, head, foot))
    paths.append(write_gold(dist, hotels, head, foot, ours=True))
    # its first address, for a few hours on 28 Dec 2026
    old = dist / "lists" / "our-picks"
    old.mkdir(parents=True, exist_ok=True)
    (old / "index.html").write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="' + SITE + '/lists/recommended/"><meta http-equiv="refresh" content="0; url=/lists/recommended/"><meta name="robots" content="noindex"></head><body><a href="/lists/recommended/">This page has moved here</a></body></html>\n', encoding="utf-8")
    # index page
    idx = dist / "lists"
    # each award: its logo on a photo of one of its hotels, never the same hotel twice
    from site_look import small_photo, tile
    shown: set[str] = set()
    cards = ""
    for x in LISTS:
        rows = select(x, hotels)
        face = next((h for h in rows if h["id"] not in shown and small_photo(h)), rows[0])
        shown.add(face["id"])
        cards += tile(f'/lists/{x["slug"]}/', small_photo(face, sharp=True), x["h1"], f"{len(rows):,} hotels", mark=banner(x["slug"], "", ""), cls="is-award")
    h2 = re.sub(r"<title>.*?</title>", "<title>Hotel Award Lists | StayOdds</title>", head, flags=re.S)
    h2 = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + f"{SITE}/lists/" + m.group(2), h2)
    page = (
        h2.replace("</head>", PAGE_CSS + "</head>", 1)
        + '<main><div class="al-wrap"><div class="al-eyebrow">Award lists</div><h1>Hotel award lists</h1>'
        '<p class="al-sub">Every hotel in the big awards, with what guests say about it.</p>'
        # recognised awards first, ours last (Oliver, 28 Dec 2026)
        f'<div class="pg-tiles">{cards}</div><h2>Our own lists</h2><div class="ht-awards pg-ours">'
        f'<a class="pt" href="/top-10/">{score_mark("", 84, always=True)}<span class="pt-in"><span class="pt-t">StayOdds Top 10</span><span class="pt-s">The ten best of StayOdds Gold</span></span></a>'
        f'<a class="pt is-gold" href="/lists/stayodds-gold/">{score_mark("gold", 84)}<span class="pt-in"><span class="pt-t">StayOdds Gold</span><span class="pt-s">97% or more, with an expert award and lots of reviews</span></span></a>'
        f'<a class="pt is-ours" href="/lists/recommended/">{score_mark("ours", 84)}<span class="pt-in"><span class="pt-t">StayOdds Recommended</span><span class="pt-s">We stayed there ourselves, and it scores 90% or more</span></span></a></div>'
        '<p class="al-actions" style="margin-top:18px"><a class="al-btn" href="/insights/">How guests rate award winners →</a></p>'
        f'<section class="al-about">{MICHELIN_ABOUT}</section>'
        f'<section class="al-about">{W50_ABOUT}</section></div></main>' + foot + "</body>\n</html>\n"
    )
    (idx / "index.html").write_text(page, encoding="utf-8")
    return ["/lists/"] + paths
