"""/perks/ on stayodds.com: hotels you can book with free VIP perks through a travel-agent partner (Dec 2026).

Oliver: one clear place that says what hotel perks are and lists the hotels that have them, with one section per
partner. Today: WhataHotel! (Lorraine Travel, data/whatahotel-ids.json). Stars Desk, Fora and others get their own
section in PARTNERS when they send a link format. Hotels are grouped by region and ranked by StayOdds score; each
card opens the scorecard, where the perks button sits next to the normal price button (the perks rate can cost more
than Booking.com, so both are shown).
"""
from __future__ import annotations

import html
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from build_award_lists import PAGE_CSS, _shell
from build_collections import CSS as CO_CSS, SITE, _card, _logos, _meta, _photos

esc = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731
ROOT = Path(__file__).resolve().parent.parent

# one entry per travel-agent partner; add Stars Desk / Fora here when they are live
PARTNERS = [
    {
        "key": "whatahotel",
        "name": "WhataHotel!",
        "by": "by Lorraine Travel, part of the Signature Travel Network",
        "ids_file": "data/whatahotel-ids.json",
        "perks": "Usually breakfast for two every day, a hotel credit, an upgrade and early "
                 "check-in or late check-out when available. The exact perks show on each rate before you book.",
    },
]

REGION_ORDER = ["Europe", "Asia", "Maldives & Indian Ocean", "Caribbean & Mexico", "Americas", "Middle East", "Africa", "Australia & Pacific"]

EXTRA_CSS = """
<style>
.pk-how{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin:8px 0 22px}
.pk-how div{background:#fff;border-radius:24px;padding:20px 22px}.pk-how div:nth-child(2){background:#E2F3EA}.pk-how div:nth-child(3){background:#FFE3B8}
.pk-how strong{display:block;font-size:20px;font-weight:800;letter-spacing:-.02em;line-height:1.2;margin-bottom:6px;color:#0F2B33}
.pk-how p{margin:0;font-size:16px;line-height:1.5;color:#3B352E}
.pk-partner{border-radius:24px;padding:22px 24px;margin:0 0 18px;background:#fff}
.pk-partner h2{margin:0 0 2px;font-size:28px;font-weight:800;letter-spacing:-.03em}
.pk-partner .pk-by{font-size:15px;color:#4A443C;margin:0 0 8px}
.pk-partner p{margin:6px 0 0;font-size:16px;line-height:1.5;color:#3B352E}.pk-region h3{font-size:26px;font-weight:800;letter-spacing:-.03em;margin:26px 0 12px}
.pk-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.pk-tabs a{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:7px 16px;border-radius:999px;font-size:15px;font-weight:700;text-decoration:none;color:#0F2B33;background:#fff}
.pk-region{scroll-margin-top:90px}
.pk-soon{font-size:16px;line-height:1.5;color:#4A443C;border-radius:24px;padding:18px 22px;margin:26px 0 0;background:#fff}
</style>
"""


def write_perks_page(dist: Path, hotels: list[dict[str, Any]], template: str, compute: Callable) -> list[str]:
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    by_id = {h["id"]: h for h in hotels}
    photos, logos = _photos(), _logos()
    cache: dict[str, int] = {}

    def score(h: dict[str, Any]) -> int:
        if h["id"] not in cache:
            try:
                cache[h["id"]] = int(compute(h).get("greatStayOdds") or 0)
            except Exception:
                cache[h["id"]] = 0
        return cache[h["id"]]

    sections, total = [], 0
    for p in PARTNERS:
        try:
            ids = json.loads((ROOT / p["ids_file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rows = [by_id[i] for i in ids if i in by_id
                and "closed" not in str((by_id[i].get("propertyStatus") or {}).get("operatingStatus", "open")).lower()]
        if not rows:
            continue
        total += len(rows)
        regions: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for h in rows:
            regions[(h.get("region") or "Other").strip() or "Other"].append(h)
        order = [r for r in REGION_ORDER if r in regions] + sorted(r for r in regions if r not in REGION_ORDER)
        tabs = "".join(f'<a href="#{p["key"]}-{esc(re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-"))}">{esc(r)} · {len(regions[r])}</a>' for r in order)
        blocks = []
        for r in order:
            rr = sorted(regions[r], key=lambda h: (-score(h), h["name"].lower()))
            blocks.append(
                f'<section class="pk-region" id="{p["key"]}-{esc(re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-"))}"><h3>{esc(r)}</h3>'
                f'<ol class="co-grid">{"".join(_card(i, h, score(h), photos, logos) for i, h in enumerate(rr, 1))}</ol></section>')
        sections.append(
            f'<div class="pk-partner" id="{p["key"]}"><h2>{esc(p["name"])}</h2><p class="pk-by">{esc(p["by"])} · '
            f'{len(rows):,} hotels</p><p>{esc(p["perks"])}</p></div>'
            f'<nav class="pk-tabs" aria-label="Regions">{tabs}</nav>' + "".join(blocks))

    url = f"{SITE}/perks/"
    title = "Hotels with free VIP perks"
    desc = (f"{total:,} luxury hotels you can book with free extras such as daily breakfast, a hotel credit and an upgrade, "
            "through our travel-agent partners. Ranked by StayOdds score.")
    body = (
        '<main><div class="al-wrap"><div class="al-eyebrow">VIP perks</div>'
        f"<h1>{esc(title)}</h1>"
        f'<p class="al-sub">{total:,} hotels where booking through one of our travel-agent partners adds free extras to your stay. '
        "Open any hotel to see both prices side by side.</p>"
        '<div class="pk-how">'
        "<div><strong>What are hotel perks?</strong><p>Luxury hotel groups give travel agents in their partner programmes "
        "extras for their guests: breakfast, a credit to spend at the hotel, an upgrade or a later check-out. "
        "You book the same rooms; the perks are added on top.</p></div>"
        "<div><strong>Is it more expensive?</strong><p>Sometimes. Perks rates are usually the hotel's own flexible rate, "
        "which can cost more than a non-refundable deal on Booking.com. Breakfast and a credit often make up the difference, "
        "so compare both on the hotel page.</p></div>"
        "<div><strong>Do I keep my points?</strong><p>Yes, in most cases you still earn hotel loyalty points and elite "
        "benefits, because the booking goes straight to the hotel.</p></div>"
        "</div>"
        + "".join(sections)
        + '<p class="pk-soon">More partners are on the way. Each one will get its own section here, so you can see '
        "which agency gives which perks at each hotel.</p>"
        '<p class="al-note" style="margin-top:18px">Bookings made through these links can earn StayOdds a commission from '
        "the agency, at no extra cost to you. Perks depend on the hotel and the rate, and are shown before you pay.</p>"
        '<p class="al-note">Hotels, booking partners and travel agencies, including WhataHotel!, have no say in our scores or rankings.</p>'
        "</div></main>"
    )
    ld = ('<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "StayOdds", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": title, "item": url}]}, ensure_ascii=False) + "</script>")
    out = dist / "perks"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        _meta(head, f"{title} at {total:,} luxury hotels", desc, url).replace("</head>", PAGE_CSS + CO_CSS + EXTRA_CSS + ld + "</head>", 1)
        + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return ["/perks/"]
