"""Our logo beside a StayOdds score, and one tile per award: the same rules as the app (lib/scoreLogo.ts, lib/awardTiles.ts).

  gold      98% and up, and the review sites agree: two sites with 50+ reviews each (Trip.com is not one of the two), 300+ in all,
            and every site with 20+ reviews gives 95% or more by itself
  ours      95% and up where we stayed and filmed (orange)
  goldours  98% and up AND we stayed there (gold with an orange ring)
"""
from __future__ import annotations

import re
from typing import Any

GOLD_FROM, OURS_FROM, EACH, IN_ALL, EVERY_SITE = 98, 95, 50, 300, 95
NAMES = {"gold": "StayOdds Gold", "ours": "Our pick", "goldours": "Gold and our pick"}
LOGO = "/assets/stayodds-logo.png?v=5"


def sites_agree(h: dict[str, Any]) -> bool:
    lic = (h.get("verifiedGuest") or {}).get("licensed") or {}
    s = [x for x in lic.get("sources") or [] if (x.get("reviewCount") or 0) >= 20]
    return (
        sum(1 for x in s if x["reviewCount"] >= EACH and "trip.com" not in str(x.get("name")).lower()) >= 2
        and sum(x["reviewCount"] for x in s) >= IN_ALL
        and all((x.get("normalized100") or 0) >= EVERY_SITE for x in s)
    )


def tier(h: dict[str, Any], score: float | None) -> str:
    if score is None:
        return ""
    if h.get("visitedByUs"):
        return "goldours" if score >= GOLD_FROM else "ours" if score >= OURS_FROM else ""
    return "gold" if score >= GOLD_FROM and sites_agree(h) else ""


def mark(t: str, size: int, always: bool = False) -> str:
    """the logo as a picture; nothing for an everyday score unless `always`"""
    if not t and not always:
        return ""
    src = {"": LOGO, "ours": "/assets/stayodds-logo-ours.png?v=1"}.get(t, "/assets/stayodds-logo-gold.png?v=1")
    ring = max(2, round(size * 0.09)) if t == "goldours" else 0
    style = f"border-radius:{round(size * .24)}px" + (f";border:{ring}px solid #E8501A;box-sizing:border-box" if ring else "")
    return f'<img class="so-tier" src="{src}" alt="{NAMES.get(t, "")}" title="{NAMES.get(t, "")}" width="{size}" height="{size}" style="{style}">'


def body_of(s: str | None) -> str:
    for k, r in (("laliste", r"la ?liste"), ("forbes", r"forbes travel"), ("michelin", r"michelin"), ("fifty", r"50 best"), ("tl", r"travel ?(\+|&|and) ?leisure")):
        if re.search(r, s or "", re.I):
            return k
    return ""


def one_per_award(awards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def kind(a):
        b = body_of(a.get("awardBody"))
        return "michelin-star" if b == "michelin" and re.search("star", a.get("label") or "", re.I) else b

    def worth(a):
        y = re.search(r"20\d\d", str(a.get("year") or a.get("label") or ""))
        return (bool(re.search(r"no\.\s*\d|[123] michelin key|\d/100", a.get("label") or "", re.I)), int(y[0]) if y else 0)
    best: dict[str, dict[str, Any]] = {}
    for a in awards:
        k = kind(a)
        if k and (k not in best or worth(a) > worth(best[k])):
            best[k] = a
    return [a for a in awards if not kind(a) or best[kind(a)] is a]


def without_award_repeats(eds: list[dict[str, Any]], awards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    page = lambda u: re.sub(r"^https?://(www\.)?", "", u or "", flags=re.I).rstrip("/").lower()
    out = []
    for e in eds:
        b = body_of(e.get("sourceName"))
        same = [a for a in awards if b and body_of(a.get("awardBody")) == b]
        if not same or (e.get("normalized100") is None and page(e.get("sourceUrl")) not in {page(a.get("sourceUrl")) for a in same}):
            out.append(e)
    return out


GUIDE = f"""<section class="so-goldguide"><h2>What our logos mean</h2>
<div class="so-gg-row">{mark("gold", 60)}<div><b>StayOdds Gold</b><span>98% and up, and every review site agrees</span></div></div>
<div class="so-gg-row">{mark("ours", 60)}<div><b>Our pick</b><span>95% and up, and we stayed there ourselves</span></div></div>
<div class="so-gg-row">{mark("goldours", 60)}<div><b>Gold and our pick</b><span>98% and up, and we stayed there ourselves</span></div></div>
<div class="so-gg-how"><h3>How a hotel earns gold</h3>
<p><b>98%</b><span>A StayOdds score of 98% or more</span></p>
<p><b>300</b><span>reviews or more, on at least two sites with 50 each</span></p>
<p><b>95%</b><span>or more on every review site, so one site alone cannot win it</span></p>
<p class="so-gg-last">Where we stayed and filmed, our own score decides.</p></div></section>"""

CSS = """<style>.so-goldguide{margin:26px 0;padding:24px;border-radius:22px;background:#FFFFFF;display:grid;gap:18px;max-width:780px}.so-goldguide h2{margin:0;font-size:22px}
.so-gg-row{display:flex;align-items:center;gap:16px}.so-gg-row b{display:block;font-size:19px;line-height:1.3}.so-gg-row span{font-size:16px;line-height:1.35;color:#4A443C}
.so-gg-how{padding:20px;border-radius:18px;background:#FFFFFF;border:1px solid #DFCFC0;color:#1B1A17;display:grid;gap:12px}.so-gg-how h3{margin:0;font-size:20px;color:#1B2A5E}.so-gg-how p{margin:0;display:flex;align-items:center;gap:16px;font-size:16px;line-height:1.35}.so-gg-how p b{flex:none;width:68px;font-size:27px;line-height:1;color:#1B2A5E;letter-spacing:-.8px}.so-gg-last{font-weight:700}
.co-tier{position:absolute;right:12px;top:50px;z-index:2;line-height:0}
.al-banner{border-radius:24px;padding:26px;margin:0 0 18px}.al-banner img{display:block;max-width:100%;height:auto}.al-banner h1{margin:18px 0 6px!important;color:inherit}.al-banner p{margin:0;font-size:17px;line-height:1.45;max-width:62ch}.al-banner .al-keys{display:flex;gap:10px;margin-top:14px}
.al-banner.is-ours{background:#E8501A;color:#FFFFFF}.al-banner.is-ours img{border:2px solid #FFFFFF;box-sizing:border-box}.al-banner.is-fifty{background:linear-gradient(to bottom right,#45454F,#1B1B21);color:#FFFFFF}.al-banner.is-laliste{background:linear-gradient(to bottom right,#D3DBF9,#A4AFE4);color:#14110E}.al-banner.is-michelin,.al-banner.is-tl{background:#FFFFFF;color:#14110E}.al-banner.is-gold{background:#1B2A5E;color:#FFFFFF}.al-banner.is-gold h1{color:#F2D492}
.al-chip{display:inline-flex;align-items:center;justify-content:center;min-width:44px;height:40px;padding:0 8px;border-radius:12px;font-size:17px;font-weight:800;box-sizing:border-box}.al-chip.is-fifty{background:#24242B;color:#FFFFFF}.al-chip.is-laliste{background:#B9C4F0;color:#14110E}.al-chip.is-michelin{background:#C8102E;color:#FFFFFF}.al-chip.is-tl{background:#14110E;color:#FFFFFF}.al-chip.is-gold{background:#1B2A5E;color:#F2D492}
.al-row.has-ph{grid-template-columns:52px 92px 1fr auto}.al-ph{width:92px;height:74px;border-radius:14px;object-fit:cover;display:block;background:#E3D8C6}@media (max-width:560px){.al-row.has-ph{grid-template-columns:48px 78px 1fr}.al-ph{width:78px;height:70px}.al-row.has-ph .al-score{grid-column:3}}.al-row.is-list{grid-template-columns:1fr auto}.al-lg.al-banner{display:inline-flex;align-items:center;gap:8px;padding:10px 14px;border-radius:14px;margin:0 0 10px}@media (max-width:560px){.al-row.is-list .al-score{grid-column:1}}</style>"""
