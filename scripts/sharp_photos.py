#!/usr/bin/env python3
"""Make data/sharp-photos.json: one photo of each hotel sharp enough to be big, by the app's own rule (stayscore-app
lib/photoSharp.ts, lib/widePhotos.ts; Oliver, 28 Dec 2026: "these blurry photos have to be fixed").

  same   the full-size original of the hotel's card photo
  other  no full-size cover: another sharp photo from the hotel's own gallery

Photos known to be under 1,000 px wide and party or offer banners are left out. Reads only files, nothing online.
Usage: python3 scripts/sharp_photos.py <stayscore-app folder>    (run it again when the app's photo files change)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
OCCASION = re.compile(r"festive|countdown|xmas|christmas|new-?years?-|halloween|parade|[-_]offers?[-_.]|voucher|gift-?card|brochure", re.I)


def photo_key(url: str) -> str:
    """lib/heroPhotos.ts photoKey"""
    raw = url.strip()
    inner = re.search(r"[?&]url=([^&#]+)", raw, re.I)
    if inner:
        raw = unquote(inner[1])
    whole = re.sub(r"([?&])(w|h|width|height|q|quality|format|fm|fit|auto|dpr|rect|crop)=[^&#]*", r"\1", re.sub(r"^[a-z]+://", "", raw.lower()))
    s = re.sub(r"^[a-z]+://[^/]+", "", raw.lower()).split("?")[0].split("#")[0]
    s = re.sub(r"/m(/[^/]*)?$", "", s)
    s = re.sub(r"/(max|square|sq)?\d{2,4}(x\d{2,4})?/", "/", s)
    s = re.sub(r"/(large|medium|small|thumb|thumbnail|original|orig)/", "/", s)
    s = re.sub(r"\.(jpe?g|png|webp|avif|gif)$", "", s)
    s = re.sub(r"(_w_\d+_\d+(_r\d+)?(_q\d+)?)$", "", s)
    s = re.sub(r"[-_]\d{2,4}x\d{2,4}$", "", s)
    s = re.sub(r"_(z|b|t|s|m|l|y|o|n)$", "", s)
    s = s.rsplit("/", 1)[-1]
    return s if s and s not in ("image", "index") else whole


def main(app: Path) -> None:
    data = app / "assets" / "data"
    read = lambda name: json.loads((data / f"{name}.json").read_text(encoding="utf-8"))
    soft = {k: int(w) * 100 for w, keys in read("soft-photos")["widths"].items() for k in keys.split("|")}

    skip = read("people-photos")  # people posing, logos, bank cards: checked by eye (the app's scripts/people-photos.py)
    not_hotel = set((skip["people"] + "|" + skip["other"]).split("|"))

    def good(u: str) -> bool:
        named = re.search(r"_[RW]_(\d{3,4})_\d{3,4}", u, re.I)
        width = int(named[1]) if named else soft.get(photo_key(u))
        return (not width or width >= 1000) and not OCCASION.search(u.split("/")[-1]) and photo_key(u) not in not_hotel

    same: dict[str, str] = {}
    for name in ("hero-photos", "collection-photos", "gallery-sharp"):
        for hid, u in read(name)["photos"].items():
            if hid not in same and good(u):
                same[hid] = u
    other = {}
    for hid, u in read("wide-photos")["photos"].items():
        u = f"https://static.cupid.travel/hotels/{u}.jpg" if u.isdigit() else u
        if hid not in same and good(u):
            other[hid] = u
    out = {"note": "a sharp photo of each hotel for its page: scripts/sharp_photos.py, never by hand",
           "same": dict(sorted(same.items())), "other": dict(sorted(other.items()))}
    (ROOT / "data" / "sharp-photos.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(len(same), "full-size covers,", len(other), "other sharp photos")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
