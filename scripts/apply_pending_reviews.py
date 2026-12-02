#!/usr/bin/env python3
"""Put Oliver's own scores from data/pending-reviews.json live before the video is out (entries with "liveNow": true).

Upserts the first_hand_reviews row and marks the property as visited, so the StayOdds score, our score and the
"we stayed" badge show on the site and in the apps. scripts/sync.py attaches the YouTube video when it's published.
Free: Supabase only. Env: SUPABASE_URL, SUPABASE_SECRET_KEY.
"""
from __future__ import annotations

import json
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    pending = json.loads((ROOT / "data" / "pending-reviews.json").read_text(encoding="utf-8")).get("reviews", {})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = 0
    for pid, pr in pending.items():
        if not pr.get("liveNow"):
            continue
        s = pr["scores"]
        row = {
            "property_id": pid,
            "contributor_name": "The Uncharted Itinerary",
            "coverage_type": "Full Review",
            "youtube_video_id": pr.get("appliedVideoId") or "",
            "in_live_feed": bool(pr.get("appliedVideoId")),
            "rooms_score": s.get("rooms"),
            "grounds_score": s.get("grounds"),
            "food_score": s.get("food"),
            "service_score": s.get("service"),
            "value_score": s.get("value"),
            "overall_score": pr["overall"],
            "verdict": pr.get("verdict", ""),
            "where_we_differ": pr.get("verdict", ""),
            "reviewed_date": pr.get("reviewedDate") or now[:10],
            "shorts": [],
            "updated_at": now,
        }
        sb("POST", "/rest/v1/first_hand_reviews?on_conflict=property_id", [row],
           {"Prefer": "resolution=merge-duplicates,return=minimal"})
        sb("PATCH", f"/rest/v1/properties?id=eq.{urllib.parse.quote(pid)}",
           {"visited_by_founder": True, "tier": "first_hand_verified", "price_tier": pr.get("priceRange", ""), "updated_at": now},
           {"Prefer": "return=minimal"})
        facts = {"standout": pr["standout"]} if pr.get("standout") else {}
        if facts:
            try:
                sb("PATCH", f"/rest/v1/property_facts?property_id=eq.{urllib.parse.quote(pid)}", facts, {"Prefer": "return=minimal"})
            except Exception as e:  # noqa: BLE001
                print(f"  facts {pid}: skipped ({e})")
        n += 1
        print(f"  {pid}: our score {pr['overall']} live")
    print(f"Pending reviews made live: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
