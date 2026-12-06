#!/usr/bin/env python3
"""Upsert the hand-added creator videos in data/creator-videos.json into Supabase youtube_reviews
(conflict key property_id,source_url). Free: no API calls besides Supabase. Env: SUPABASE_URL, SUPABASE_SECRET_KEY."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import upsert  # noqa: E402

rows = json.loads((Path(__file__).resolve().parent.parent / "data" / "creator-videos.json").read_text(encoding="utf-8")).get("rows", [])
if rows:
    upsert("youtube_reviews", rows, "property_id,source_url")
print(f"creator videos -> youtube_reviews: {len(rows)}")
