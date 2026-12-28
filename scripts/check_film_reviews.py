#!/usr/bin/env python3
"""Which hotel films have no written review yet? (Oliver, 28 Dec 2026: every hotel film needs one, in the same format.)

A hotel film is a long video in data/videos.json that is in the "Hotel Reviews" category or is linked to a hotel in
data/hotels.json. It counts as written up when a post in reviews/posts/ carries its youtube_video_id, or reviews the
same hotel. Shorts don't count. How to write one: reviews/REVIEW_WORKFLOW.md.

Only reads files in the repo. Always exits 0, so it warns in the workflow log and summary and never stops a publish.
build_home_content.py uses missing_reviews() to show these films on the home page until the review is written.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_reviews import parse_frontmatter  # noqa: E402


def missing_reviews() -> list[dict]:
    """Hotel films with no written review, newest first: {video, hotel} (hotel is None when none is linked)."""
    done: set[str] = set()
    for md in (ROOT / "reviews" / "posts").glob("*.md"):
        raw = md.read_text(encoding="utf-8")
        if "[CONFIRM" in raw:  # still a draft: build_reviews.py won't publish it
            continue
        fm, _ = parse_frontmatter(raw)
        done.update(str(fm.get(k) or "").strip() for k in ("youtube_video_id", "stayodds_slug", "slug"))
    done.discard("")
    hotels = json.loads((ROOT / "data" / "hotels.json").read_text(encoding="utf-8")).get("hotels", [])
    by_video = {h["videoId"]: h for h in hotels if h.get("videoId")}
    out = []
    for v in json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8")).get("videos", []):
        hotel = by_video.get(v.get("id"))
        if v.get("isShort") or not (hotel or v.get("category") == "Hotel Reviews"):
            continue
        if v["id"] in done or (hotel and hotel.get("id") in done):
            continue
        out.append({"video": v, "hotel": hotel})
    out.sort(key=lambda r: str(r["video"].get("publishedDate") or ""), reverse=True)
    return out


def main() -> int:
    rows = missing_reviews()
    lines = []
    for r in rows:
        v, name = r["video"], (r["hotel"] or {}).get("name") or "no hotel linked"
        title = re.sub(r"\s+", " ", str(v.get("title") or ""))
        lines.append(f"{name}: \"{title}\" ({v.get('publishedDate')}, https://www.youtube.com/watch?v={v['id']})")
    if not rows:
        print("Written reviews: every hotel film has one.")
    for line in lines:
        prefix = "::warning title=Hotel film with no written review::" if os.environ.get("GITHUB_ACTIONS") else "NO WRITTEN REVIEW  "
        print(prefix + line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Hotel films with no written review\n\n")
            f.write("".join(f"- {x}\n" for x in lines) or "None: every hotel film has one.\n")
            if lines:
                f.write("\nWrite each one in the usual format: reviews/REVIEW_WORKFLOW.md\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
