#!/usr/bin/env python3
"""/higher-or-lower/ : the app's Higher or Lower game on the website.

The deck is chosen by the same rule as the app (lib/higherLower.ts): hotels with a StayOdds score and a real photo of
their own, the best known first (a brand logo, awards, critics, plenty of guest reviews), 220 at most.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from brand_logo_map import logo_for_hotel
from build_award_lists import PAGE_CSS, _shell
from build_collections import _meta

SITE = "https://stayodds.com"
TITLE = "Higher or Lower: which hotel scores more?"
DESC = "Two hotels, one question: does the next one score higher or lower? Play the free StayOdds game with real scores from guests and critics."


def deck(hotels: list[dict[str, Any]], facts: dict[str, Any]) -> list[list[Any]]:
    out = []
    for h in hotels:
        f = facts.get(h["id"]) or {}
        photo, score = f.get("p") or "", f.get("s")
        closed = "closed" in str((h.get("propertyStatus") or {}).get("operatingStatus", "")).lower()
        if not score or "card-photos/" not in photo or closed:
            continue
        logo = logo_for_hotel(h.get("brand"), h["id"], h.get("name") or "")
        reviews = sum(int(s[3] or 0) for s in f.get("g") or [])
        fame = (3 if logo else 0) + 2 + (2 if h.get("visitedByUs") else 0)
        fame += min(6, 2 * len(h.get("officialAwards") or [])) + min(3, len(h.get("editorialRatings") or []))
        fame += min(2, 0.7 * len(f.get("g") or [])) + (min(4, math.log10(reviews)) if reviews else 0)
        last = [x.strip() for x in str(h.get("location") or "").replace("/", ",").split(",") if x.strip()][-1:] or [""]
        country = (h.get("country") or "").strip()
        place = country if not last[0] or last[0].lower() == country.lower() else f"{last[0]}, {country}"
        out.append((fame, [h["id"], h["name"], place, country, int(round(score)), "/" + photo.lstrip("/"), logo[0] if logo else ""]))
    out.sort(key=lambda x: -x[0])
    keep = len(out) if len(out) <= 60 else max(60, min(220, round(len(out) * 0.6)))
    return [r for _, r in out[:keep]]


def write_higher_lower(dist: Path, hotels: list[dict[str, Any]], template: str, facts: dict[str, Any]) -> list[str]:
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    (dist / "data" / "higher-lower.json").write_text(json.dumps(deck(hotels, facts), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    body = ('<main><div class="al-wrap hl-wrap"><h1 id="hlTitle">Higher or Lower</h1>'
            '<p class="al-sub" id="hlSub">Which hotel do guests and critics love more? Guess higher or lower and see how long your streak lasts.</p>'
            '<div id="hlGame" class="hl-game" aria-live="polite"></div></div></main>')
    out = dist / "higher-or-lower"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        _meta(head, TITLE, DESC, f"{SITE}/higher-or-lower/").replace("</head>", PAGE_CSS + "</head>", 1)
        + body + foot + '<script type="module" src="/assets/stayodds-higher-lower.js?v=1"></script></body>\n</html>\n', encoding="utf-8")
    return ["/higher-or-lower/"]
