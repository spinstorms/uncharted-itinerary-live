"""Award badge wording and list links, shared by every page that shows a hotel award.

Oliver, 21 Dec 2026: "No. 6 Hotel in the World" didn't say whose list it was, and every award should open its list.
Same rules as the apps (stayscore-app lib/awards.ts awardListIdOf / awardShortLabel) and assets/stayodds-awards.js:
- Travel + Leisure ranks read "No. 6 · T+L World's Best 2026", World's 50 Best ranks "No. N · World's 50 Best Hotels 2026".
- LA LISTE and MICHELIN Keys keep their own labels.
- T+L top 100, World's 50 Best, LA LISTE and MICHELIN 1/2/3 Keys link to their /lists/<slug>/ page; other awards have no list.
"""
from __future__ import annotations

import re
from typing import Any

LIST_SLUGS = {
    "w50": "worlds-50-best-hotels-2026",
    "tl100": "travel-leisure-worlds-best-hotels-2026",
    "laliste": "laliste-top-1000-hotels-2026",
    "michelin3": "michelin-3-keys-2026",
    "michelin2": "michelin-2-keys-2026",
    "michelin1": "michelin-1-key-2026",
}


def award_list_id(a: dict[str, Any]) -> str | None:
    body = str(a.get("awardBody") or "")
    label = str(a.get("label") or "")
    text = f"{body} {label}"
    if re.search(r"50\s*best", body, re.I) and re.search(r"No\.\s*\d+\s+in the World", label, re.I):
        return "w50"
    if re.search(r"travel\s*\+\s*leisure", body, re.I) and re.search(r"No\.\s*\d+\s+Hotel in the World", label, re.I):
        return "tl100"
    if re.search(r"la\s*liste", text, re.I):
        return "laliste"
    k = re.search(r"([123])\s*michelin\s*key", label, re.I)
    if k and re.search(r"michelin", text, re.I):
        return f"michelin{k.group(1)}"
    return None


def award_short_label(a: dict[str, Any]) -> str:
    label = str(a.get("label") or "").strip()
    lid = award_list_id(a)
    if lid not in ("tl100", "w50"):
        return label
    y = re.search(r"\d{4}", str(a.get("year") or ""))
    yl = re.search(r"\((\d{4})\)", label)
    year = y.group(0) if y else (yl.group(1) if yl else "")
    nm = re.search(r"No\.\s*(\d+)", label, re.I)
    n = nm.group(1) if nm else ""
    name = "T+L World's Best" if lid == "tl100" else "World's 50 Best Hotels"
    return f"No. {n} · {name}{' ' + year if year else ''}"


def award_list_href(a: dict[str, Any]) -> str | None:
    """Site path of the award's list page, or None when the award has no list."""
    lid = award_list_id(a)
    return f"/lists/{LIST_SLUGS[lid]}/" if lid else None
