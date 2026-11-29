#!/usr/bin/env python3
"""Add hotels named on an official source to `properties` (additive; only name, place and brand).
complete_hotels.py then matches each to LiteAPI and fills photo, pin, guest score and facts. Nothing is estimated.
Usage: add_named_hotels.py data/<file>.json [--dry-run]   Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb_all, upsert  # noqa: E402
from add_expansion_batch import slugify  # noqa: E402
from normalize_regions_and_prices import resolve_macro_region  # noqa: E402


def main() -> int:
    path = Path(sys.argv[1])
    dry = "--dry-run" in sys.argv
    data = json.loads(path.read_text(encoding="utf-8"))
    have = {p["id"]: p["name"] for p in sb_all("properties", "id,name")}
    names = {n.lower() for n in have.values()}
    rows = []
    for h in data["hotels"]:
        pid = slugify(h["name"])
        if pid in have or h["name"].lower() in names:
            print(f"  already in StayOdds: {h['name']}")
            continue
        rows.append({"id": pid, "name": h["name"], "brand": h.get("brand", ""), "city": h["city"], "country": h["country"],
                     "region": resolve_macro_region(h["country"], ""), "tier": "global_directory", "visited_by_founder": False,
                     "price_tier": "", "hero_image_url": "", "image_license_source": ""})
    print(f"{len(rows)} to add: {[r['name'] for r in rows]}")
    if rows and not dry:
        upsert("properties", rows, "id")
        print("Added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
