#!/usr/bin/env python3
"""Add The Flip-Flop Traveller's Master Hotel Map (data/flipflop-master-map-2026-12.json) to StayOdds.

Every value comes from Oliver's Google My Maps export: name, pin, score, breakfast score, best/worst, note.
  * action "add_property": a hotel StayOdds doesn't list yet -> new `properties` row (name, brand, city, country,
    region and the map's own pin). complete_hotels.py, fetch_tripadvisor.py etc. fill photos, guest scores and facts
    afterwards, exactly as for every other hotel. Nothing is estimated.
  * every entry except "already_listed" -> one `editorial_ratings` row (source "The Flip-Flop Traveller").
    Scored pins count in the critic score (x/100). "Unscored: Recommend / Do Not Recommend" pins are shown but
    carry no number, so they never count in any score.
Writes go through the Supabase hold (data/supabase-hold.json): they are queued and only sent after Oliver approves.
Usage: import_flipflop_map.py [--dry-run]     Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "flipflop-master-map-2026-12.json"
SOURCE = "The Flip-Flop Traveller"


def rating_row(e: dict) -> dict:
    parts: list[str] = []
    if e["score"] is not None:
        raw = f"{e['score']}/100" + (f" (Breakfast {e['breakfast']})" if e["breakfast"] else "")
        parts.append(f"Flip-Flop Traveller score: {e['score']}/100 (from his YouTube channel)")
        norm = int(e["score"])
    else:
        label = e["folder"]  # "Unscored: Recommend" / "Unscored: Do Not Recommend"
        # Oliver, 7 Dec 2026: never mention the map; say it is from his channel (and link his video when there is one)
        raw = "Recommended" if "Do Not" not in label else "Not recommended"
        parts.append(f"{raw} on The Flip-Flop Traveller's YouTube channel")
        norm = None
    if e["breakfast"]:
        parts.append(f"Breakfast Score: {e['breakfast']}")
    for k, lab in (("best", "Best"), ("worst", "Worst"), ("note", "Note")):
        if e.get(k):
            parts.append(f"{lab}: {e[k]}")
    if e.get("favorite"):
        parts.append(f"Verdict: {e['favorite']}")
    return {"property_id": e["property_id"], "source_name": SOURCE, "source_url": e.get("video_url") or "https://www.youtube.com/@tfft", "raw_score": raw,
            "normalized_100": norm, "takeaway": " • ".join(parts), "published_at": None}


def main() -> int:
    dry = "--dry-run" in sys.argv
    entries = json.loads(DATA.read_text(encoding="utf-8"))["entries"]
    from add_award_hotels import sb_all, upsert  # noqa: E402
    from normalize_regions_and_prices import resolve_macro_region  # noqa: E402

    have = {p["id"] for p in sb_all("properties", "id")}
    props, ratings, skipped = [], [], []
    for e in entries:
        if e["action"] == "already_listed":
            continue
        if e["action"] == "add_property":
            if e["property_id"] in have:
                skipped.append(e["property_id"])
            else:
                p = e["property"]
                row = {"id": e["property_id"], "name": p["name"], "brand": p["brand"], "city": p["city"],
                       "country": p["country"], "region": resolve_macro_region(p["country"], ""),
                       "tier": "global_directory", "visited_by_founder": False, "price_tier": "",
                       "hero_image_url": "", "image_license_source": ""}
                if isinstance(e.get("lat"), (int, float)) and isinstance(e.get("lng"), (int, float)):
                    row["lat"], row["lng"] = e["lat"], e["lng"]
                props.append(row)
        elif e["property_id"] not in have:
            print(f"  ! {e['property_id']} not in properties, rating skipped")
            continue
        ratings.append(rating_row(e))
    print(f"{len(props)} new hotels, {len(ratings)} Flip-Flop Traveller ratings"
          f" ({sum(r['normalized_100'] is not None for r in ratings)} scored)"
          + (f"; already there: {skipped}" if skipped else ""))
    if dry:
        for r in props[:5] + ratings[:5]:
            print("  ", json.dumps(r, ensure_ascii=False)[:220])
        return 0
    # all properties rows get the same keys (PostgREST bulk insert needs matching columns)
    with_pin = [r for r in props if "lat" in r]
    no_pin = [r for r in props if "lat" not in r]
    if with_pin:
        upsert("properties", with_pin, "id")
    if no_pin:
        upsert("properties", no_pin, "id")
    upsert("editorial_ratings", ratings, "property_id,source_name,source_url")
    print("Done (queued while data/supabase-hold.json holds writes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
