#!/usr/bin/env python3
"""Add an approved expansion batch (data/expansion-batch1.json) to Supabase `properties`. Additive only.

Every value comes from the approved LiteAPI list (name, city, country, map pin, LiteAPI id) plus the StayOdds brand
label. Nothing is estimated: price_tier stays empty (prices come only from live checks), and the photo, guest score
and facts are filled afterwards from the LiteAPI hotel record by complete_hotels.py. No images are uploaded anywhere.
A hotel is skipped if its LiteAPI id or its slug is already in the database.
  --dry-run   print what would be written, write nothing
Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb_all, upsert  # noqa: E402
from normalize_regions_and_prices import resolve_macro_region  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r",?\s*(a hyatt brand|by hyatt)\b", "", s)
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s)).strip("-")[:70].strip("-")


def main() -> int:
    dry = "--dry-run" in sys.argv
    batch = json.loads((ROOT / "data" / "expansion-batch1.json").read_text(encoding="utf-8"))["hotels"]
    props = sb_all("properties", "id,nuitee_hotel_id")
    ids = {p["id"] for p in props}
    lite = {str(p["nuitee_hotel_id"]) for p in props if p.get("nuitee_hotel_id")}
    rows, skipped = [], []
    for h in batch:
        if str(h["liteapiId"]) in lite:
            skipped.append((h["name"], "LiteAPI id already in StayOdds"))
            continue
        pid = slugify(h["name"])
        if pid in ids:
            pid = slugify(f"{h['name']} {h['city']}")
        if pid in ids:
            skipped.append((h["name"], f"id {pid} already used"))
            continue
        ids.add(pid)
        rows.append({
            "id": pid,
            "name": h["name"],
            "brand": h["brand"],
            "city": h["city"] or "",
            "country": h["country"],
            "region": resolve_macro_region(h["country"], ""),
            "lat": h.get("lat"),
            "lng": h.get("lng"),
            "tier": "global_directory",
            "visited_by_founder": False,
            "nuitee_hotel_id": str(h["liteapiId"]),
            "price_tier": "",
            "hero_image_url": "",
            "image_license_source": "",
        })
    print(f"{len(rows)} to add, {len(skipped)} skipped")
    for n, why in skipped:
        print(f"  skip {n}: {why}")
    if dry:
        for r in rows[:10]:
            print("  ", json.dumps(r, ensure_ascii=False))
        return 0
    if rows:
        upsert("properties", rows, "id")
    print(f"Added {len(rows)} properties")
    return 0


if __name__ == "__main__":
    sys.exit(main())
