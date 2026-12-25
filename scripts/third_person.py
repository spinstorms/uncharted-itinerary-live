"""Hotel text is never in the first person (Oliver, 24 Dec 2026).

Reviewers' own words ("dated to me", "one of my favorites") read as if StayOdds said them. The checked rewording is in
data/third-person.json. Text inside quotation marks (a creator's quote, a video title) is left as it was said.
The same file also holds guests' notes that arrived in another language, put into English (25 Dec 2026).
Oliver's own reviews (first_hand_reviews) are not touched.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_MAP = json.loads((Path(__file__).resolve().parent.parent / "data" / "third-person.json").read_text(encoding="utf-8"))
_FIRST = re.compile(r"\b(?:I|I['\u2019](?:m|ve|d|ll)|me|my|mine|myself)\b")
_QUOTED = re.compile(r'"[^"]*"?|\u201c[^\u201d]*\u201d?')
FIELDS = {
    "property_facts": ("standout", "watch_out", "renovations_extensions"),
    "editorial_ratings": ("takeaway",),
    "youtube_reviews": ("takeaway",),
}


def is_first_person(v: Any) -> bool:
    return isinstance(v, str) and bool(_FIRST.search(_QUOTED.sub("", v)))


def third_person(v: Any) -> Any:
    if not isinstance(v, str):
        return v
    text = _MAP["text"]
    return " \u2022 ".join(text.get(s.strip(), s) for s in v.split(" \u2022 "))


def fix_rows(table: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    fields = FIELDS.get(table)
    if not fields:
        return rows
    not_works = set(_MAP["not_works"])
    out = []
    for r in rows:
        new = {f: third_person(r[f]) for f in fields if r.get(f)}
        if table == "property_facts" and r.get("property_id") in not_works and is_first_person(r.get("renovations_extensions")):
            new["renovations_extensions"] = None
        for f, v in new.items():
            if is_first_person(v):  # a new line nobody has reworded yet: say so in the build log
                print(f"WARNING first person: {table}.{f} {r.get('property_id')}: {v[:160]}")
        out.append({**r, **new})
    return out
