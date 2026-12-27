#!/usr/bin/env python3
"""The usual sea temperature by month for every hotel on or near the sea (Oliver, 27 Dec 2026: "Just looking at Maldives
resorts on the app, and there's no sea temperatures there"). Adds a third list to each hotel in data/climate-year.json:
[afternoon high C, rain mm, sea C]; hotels away from the sea keep two.

  python3 scripts/sea_by_hotel.py RAW COAST

RAW: {"sea": {id: [km to the reading, twelve temperatures]}}, NOAA OISST V2 High Resolution, 1991-2020 means, the nearest
square of sea within 32 km of the hotel (~/stayodds-builds/climate-data/more/read.py). COAST: {id: km to the sea}
(~/stayodds-builds/hotel-kinds/coast.py). climate_year.py keeps the third list when it is run again with --only."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "climate-year.json"
NEAR = 12  # km on a coarse map: hotels right on the beach can measure 11 (Costa Mujeres, Camps Bay), Ubud and Rome 17 and more.
# The map leaves out small islands, so beach resorts and these countries count as by the sea too
ISLANDS = {"Maldives", "Seychelles", "French Polynesia", "Bermuda", "Turks and Caicos Islands", "British Virgin Islands", "Anguilla", "Bahamas", "The Bahamas"}
SOURCE = "; sea: NOAA OISST V2 High Resolution, 1991-2020 means"


def lake(h):
    """the Great Lakes and the river at Buenos Aires are in the sea records, and neither is the sea"""
    return (41 <= h["lat"] <= 49.5 and -93 <= h["lng"] <= -76) or (-35 <= h["lat"] <= -34 and -59.5 <= h["lng"] <= -57)


def main():
    raw = json.loads(Path(sys.argv[1]).read_text())["sea"]
    coast = json.loads(Path(sys.argv[2]).read_text())
    kinds = json.loads(re.search(r"KINDS = (\{.*?\});?\s", (ROOT / "assets" / "stayodds-kinds.js").read_text()).group(1))
    beach = set((kinds["b"] + " " + kinds.get("s", "")).split())
    d = json.loads((ROOT / "data" / "stayodds-directory.json").read_text())
    f = json.loads(OUT.read_text())
    n = 0
    for h in d.get("hotels") or d:
        i, row = h["id"], f["h"].get(h["id"])
        if not row:
            continue
        sea = raw.get(i)
        by = coast.get(i, 99) <= NEAR or i in beach or h.get("country") in ISLANDS
        del row[2:]
        if sea and by and not lake(h) and all(-3 < t < 40 for t in sea[1]):
            row.append([round(t) for t in sea[1]])
            n += 1
    if SOURCE not in f["source"]:
        f["source"] += SOURCE
    OUT.write_text(json.dumps(f, separators=(",", ":"), ensure_ascii=False))
    print(n, "hotels with the sea,", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
