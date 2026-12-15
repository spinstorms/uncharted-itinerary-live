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
    # what Supabase already holds, from the copy the site build saves (data/app-tables.json): a review that is
    # already live is skipped, so the same writes aren't sent (or queued while writes are held) on every run.
    # Oliver, 15 Dec 2026: the same two reviews had been queued 31 times in a day.
    have_fh, have_props, have_facts = {}, {}, {}
    try:
        t = json.loads((ROOT / "data" / "app-tables.json").read_text(encoding="utf-8"))
        have_fh = {r.get("property_id"): r for r in t.get("first_hand_reviews") or []}
        have_props = {r.get("id"): r for r in t.get("properties") or []}
        have_facts = {r.get("property_id"): r for r in t.get("property_facts") or []}
    except Exception as e:  # noqa: BLE001
        print(f"  no saved tables ({e}): applying everything")

    def _same(a, b) -> bool:
        try:
            return a is None and b is None or (a is not None and b is not None and float(a) == float(b))
        except (TypeError, ValueError):
            return str(a or "") == str(b or "")

    def already_live(pid: str, pr: dict) -> bool:
        r, p, f = have_fh.get(pid), have_props.get(pid), have_facts.get(pid) or {}
        if not r or not p:
            return False
        s = pr["scores"]
        return (
            all(_same(r.get(f"{k}_score"), s.get(k)) for k in ("rooms", "grounds", "food", "service", "value"))
            and _same(r.get("overall_score"), pr["overall"])
            and str(r.get("verdict") or "") == str(pr.get("verdict", ""))
            and str(r.get("youtube_video_id") or "") == str(pr.get("appliedVideoId") or "")
            and p.get("visited_by_founder") is True
            and p.get("tier") == "first_hand_verified"
            and (not pr.get("standout") or f.get("standout") == pr["standout"])
        )

    n = skipped = 0
    for pid, pr in pending.items():
        if not pr.get("liveNow"):
            continue
        if already_live(pid, pr):
            skipped += 1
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
    print(f"Pending reviews made live: {n} (already live, skipped: {skipped})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
