"""Keep every "N hotels" style number in StayOdds page text true without ever pinning it (Oliver, 28 Dec 2026: "over 4,000").

Used by build_stayodds_domain.py (stayodds.com) and build_stayodds_site.py (hub), so the headline counts
follow data/stayodds-directory.json on every build instead of being hand-edited. 4,344 hotels reads "over 4,000 hotels"; a
number written without "over" in front gets a plus: "4,000+ hotels".
"""
from __future__ import annotations

import re

_WORDS = r"(?:Verified|verified|Luxury|luxury|Mapped|mapped|StayOdds|Hotels|hotels|Properties|properties|Property|property|pins|Pins|on\s+World\s+Map)"
_AFTER = re.compile(r"(?<![£$€\d.,])\b(?!(?:19|20)\d{2}\b)([1-9],\d{3}|[3-9]\d{2}|[1-9]\d{3})(\+?(?:\s|-|&nbsp;)" + _WORDS + r")")
_BEFORE = re.compile(r"((?:\bAll|\ball|\bacross|\bAcross)\s+)(?!(?:19|20)\d{2}\b)([1-9],\d{3}|[3-9]\d{2}|[1-9]\d{3})\b(?![.,]\d)")
_VISITED = re.compile(r"\b(\d{1,3})(\s+(?:Uncharted YouTube Stays|First-Hand stays|First-Hand Stays|Uncharted Verified))")


def round_down(total: int) -> str:
    return f"{total // 1000 * 1000:,}" if total >= 1000 else str(total)


def over_thousands(total: int) -> str:
    """4344 -> "over 4,000" """
    return f"over {round_down(total)}"


def _fmt(m: re.Match, group: int, total: int, after: str = "") -> str:
    said = re.search(r"\bover\s+$", m.string[: m.start(group)], re.I) or after.startswith("+")
    return round_down(total) + ("" if said or total < 1000 else "+")


def sync_counts(text: str, total: int, visited: int | None = None) -> str:
    text = _AFTER.sub(lambda m: f"{_fmt(m, 1, total, m.group(2))}{m.group(2)}", text)
    text = _BEFORE.sub(lambda m: f"{m.group(1)}{_fmt(m, 2, total, m.string[m.end(2):])}", text)
    if visited is not None:
        text = _VISITED.sub(lambda m: f"{visited}{m.group(2)}", text)
    return text
