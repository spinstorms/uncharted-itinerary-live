"""Strict "is this the same hotel?" name check for outside listings (Tripadvisor, Forbes, ...).

Looser checks matched e.g. "Halekulani" to "Halepuna Waikiki by Halekulani" (its sister hotel) and
"La Mirande" to "Glamping La Mirande". Rule: every word of our name must be in theirs, and the main part of
their name (before " - ", " – ", ", ", " | ", " by ") may only add generic words (hotel, resort, spa, Relais &
Châteaux...) or the hotel's own town/country words.
"""
from __future__ import annotations

import re
import unicodedata

GENERIC = {
    "the", "a", "an", "and", "at", "of", "by", "de", "du", "des", "la", "le", "les", "il", "el", "los", "las", "di", "del",
    "hotel", "hotels", "hôtel", "resort", "resorts", "spa", "and", "residences", "villas", "collection", "luxury",
    "relais", "chateaux", "restaurant", "maison", "boutique", "suites", "lodge",
    "s", "golf", "wellness", "5", "star", "en", "grand", "private",
}
SPLIT = re.compile(r"\s[-–—|]\s|,\s|\s\(|\sby\s", re.I)


def toks(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("bvlgari", "bulgari")
    return re.findall(r"[a-z0-9]+", s)


def main_part(name: str) -> str:
    return SPLIT.split(name or "", maxsplit=1)[0]


def same_hotel(ours: str, theirs: str, city: str = "", country: str = "") -> bool:
    """Every word of our name must appear in theirs, and the main part of theirs (before " - ", ", ", " by "...)
    may add nothing but generic words or the hotel's own town/country words."""
    place = set(toks(city)) | set(toks(country))
    mine = set(toks(ours)) - GENERIC
    if not mine or not mine <= set(toks(theirs)):
        return False
    extra = set(toks(main_part(theirs))) - GENERIC - mine - place
    return not extra


# words that only say what kind of place it is; two different ones ("Foyers Lodge", "Foyers House") are two hotels
KIND = {"lodge", "house", "inn", "palace", "castle", "manor", "villa", "villas", "camp", "ranch", "chalet", "cottage", "cottages", "riad"}
# words a listing adds or drops without it being another hotel
FILLER = {
    "autograph", "tribute", "portfolio", "curio", "tapestry", "unbound", "leading", "small", "world", "member", "members",
    "preferred", "design", "ihg", "accor", "adults", "only", "all", "inclusive", "beach", "island", "club", "retreat",
    "residence", "suite", "apartments", "formerly", "city", "centre", "center", "downtown", "in", "on", "with", "to", "d", "l",
    "estate", "garden", "gardens", "adult", "gran", "gh", "slh",
}


def _name_words(s: str) -> set[str]:
    return set(toks(re.sub(r"['’‘`´]", " ", s or "")))


def different_hotel(ours: str, theirs: str, *places: str) -> str:
    """Why a booking listing cannot be our hotel going by its name ("" = no objection). For new links only: a hotel that
    changed its name is refused here too, and then waits for a person to look.

    In Dec 2026 "FUFU Tokyo Ginza" was linked to "Millennium Mitsui Garden Hotel Tokyo - Ginza", "1 Hotel Mayfair" to "The
    Chesterfield Mayfair" and "W Bogota" to "Hotel Bogota Resort": near our pin, with only the name of the area shared.
    """
    place = {w for p in places for w in _name_words(p)}
    skip = (GENERIC | FILLER) - KIND
    a, b = _name_words(ours) - skip, _name_words(theirs) - skip
    a_own, b_own = a - b - place - KIND, b - a - place - KIND
    joined_a, joined_b = "".join(toks(ours)), "".join(toks(theirs))  # "Sea Side" and "Seaside" are the same word
    a_own = {w for w in a_own if w not in joined_b}
    b_own = {w for w in b_own if w not in joined_a}
    if a_own and b_own:
        return f"each has its own name: {' '.join(sorted(a_own))} / {' '.join(sorted(b_own))}"
    shared = (a & b) - place - KIND
    if a_own and not shared:
        return f"only the place is the same, {' '.join(sorted(a_own))} is missing"
    if not a_own and not shared and a & KIND and b & KIND and not a & b & KIND:
        return f"{' '.join(sorted(a & KIND))} / {' '.join(sorted(b & KIND))}"
    # a riad called after its town ("Riad Fes"): a listing with a name of its own there ("Riad La Clé De Fès") is another one
    more = {w for w in _name_words(main_part(theirs)) - skip - place - KIND if w not in joined_a}
    if not shared and "riad" in a and not a - place - KIND and more:
        return f"{' '.join(sorted(more))} is not in ours"
    return ""
