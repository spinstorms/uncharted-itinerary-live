#!/usr/bin/env python3
"""Travel + Leisure World's Best Awards 2026 (top 100 hotels in the world) - additive.

data/awards-tl-2026.json holds the published list exactly as T+L printed it (rank, name, location, honours).
  1. Hotels not yet in StayOdds are added to `properties` with only the published name and place (city, country,
     region) and an obvious brand where the name carries it; price band empty. Their LiteAPI id, photo, pin, guest
     score and facts are then filled by complete_hotels.py from the LiteAPI record. Nothing is estimated.
  2. Every hotel gets an official_awards tag: "No. N Hotel in the World (2026)", linked to the T+L page.
     Awards are shown by name and never turned into points.
No photos are taken from T+L.
  --dry-run   print, write nothing
Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb_all, upsert  # noqa: E402
from add_expansion_batch import slugify  # noqa: E402
from normalize_regions_and_prices import resolve_macro_region  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    dry = "--dry-run" in sys.argv
    data = json.loads((ROOT / "data" / "awards-tl-2026.json").read_text(encoding="utf-8"))
    props = sb_all("properties", "id,nuitee_hotel_id")
    ids = {p["id"] for p in props}
    by_lite = {str(p["nuitee_hotel_id"]): p["id"] for p in props if p.get("nuitee_hotel_id")}
    new_rows, award_rows, problems = [], [], []
    for h in data["hotels"]:
        pid = None
        if "property" in h:
            ref = h["property"]
            pid = by_lite.get(ref[5:]) if ref.startswith("lite:") else (ref if ref in ids else None)
            if not pid:
                problems.append(f"{h['name']}: {ref} not found")
                continue
        else:
            n = h["new"]
            pid = slugify(h["name"])
            if pid in ids:
                problems.append(f"{h['name']}: id {pid} already exists - tagging that hotel")
            else:
                ids.add(pid)
                new_rows.append({
                    "id": pid, "name": h["name"], "brand": n.get("brand") or "", "city": n["city"],
                    "country": n["country"], "region": resolve_macro_region(n["country"], ""),
                    "tier": "global_directory", "visited_by_founder": False, "price_tier": "",
                    "hero_image_url": "", "image_license_source": "",
                })
        award_rows.append({
            "property_id": pid, "award_body": data["award_body"], "label": f"No. {h['rank']} Hotel in the World ({data['year']})",
            "award_year": data["year"], "source_url": data["source"],
        })
    print(f"{len(new_rows)} hotels to add, {len(award_rows)} award tags")
    for p in problems:
        print("  note:", p)
    if dry:
        for r in new_rows:
            print("  +", json.dumps(r, ensure_ascii=False))
        return 0
    if new_rows:
        upsert("properties", new_rows, "id")
    upsert("official_awards", award_rows, "property_id,award_body,label")
    print(f"Added {len(new_rows)} hotels and {len(award_rows)} award tags")
    return 0


if __name__ == "__main__":
    sys.exit(main())
