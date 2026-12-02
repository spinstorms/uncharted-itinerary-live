#!/usr/bin/env python3
"""Add the approved budget / mid-scale Asia hotels (data/expansion-batch2-budget-asia.json) to Supabase `properties`.

Additive only. Only name, brand, city and country are written here. Pins, photos, LiteAPI ids and guest scores are
filled afterwards by complete_hotels.py (LiteAPI), add_award_hotels.py coords (OpenStreetMap) and
fetch_tripadvisor.py, exactly as for every other hotel; nothing is estimated and no images are uploaded.
A hotel is skipped if its slug is already used.
  --dry-run   print what would be written, write nothing
  --ids       print the slugs (one comma-separated line) and exit
Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_expansion_batch import slugify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BATCH = ROOT / "data" / "expansion-batch2-budget-asia.json"


def main() -> int:
    batch = json.loads(BATCH.read_text(encoding="utf-8"))["hotels"]
    if "--ids" in sys.argv:
        print(",".join(slugify(h["name"]) for h in batch))
        return 0
    from add_award_hotels import sb_all, upsert  # noqa: E402
    from normalize_regions_and_prices import resolve_macro_region  # noqa: E402
    dry = "--dry-run" in sys.argv
    ids = {p["id"] for p in sb_all("properties", "id")}
    rows, skipped = [], []
    for h in batch:
        pid = slugify(h["name"])
        if pid in ids:
            skipped.append((h["name"], f"id {pid} already in StayOdds"))
            continue
        rows.append({
            "id": pid,
            "name": h["name"],
            "brand": h["brand"],
            "city": h["city"],
            "country": h["country"],
            "region": resolve_macro_region(h["country"], ""),
            "tier": "global_directory",
            "visited_by_founder": False,
            "price_tier": "",
            "hero_image_url": "",
            "image_license_source": "",
        })
    print(f"{len(rows)} to add, {len(skipped)} skipped")
    for n, why in skipped:
        print(f"  skip {n}: {why}")
    for r in rows:
        print("  ", json.dumps(r, ensure_ascii=False))
    if not dry and rows:
        upsert("properties", rows, "id")
        print(f"Added {len(rows)} properties")
    return 0


if __name__ == "__main__":
    sys.exit(main())
