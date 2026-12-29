#!/usr/bin/env python3
"""What changed on StayOdds, day by day, for the connector's whats_new tool: assets/connector/whats-new.json.

It compares the public data files of one commit with the next, so every line has the real day it appeared on StayOdds:
  hotel_added    a hotel that was not there before (a renamed or merged one is not new)
  score_change   the StayOdds score moved because the facts behind it moved. Days when the way of scoring changed (many hotels
                 at once, or a hotel whose facts are the same) are left out, and so are hotels whose booking listing was corrected
  award_added    an award, MICHELIN Key or list place that was not on the hotel before. The day is when StayOdds added it, not the ceremony
  video_added    a creator's YouTube video of the hotel, by the day StayOdds added it
  our_video      The Uncharted Itinerary's own film, by its YouTube date
  price_drop     the same hotel and the same check-in date, looked up on two days: 25% or more cheaper, £50 or more, and well below
                 the weeks around it
Free: reads git and files only. Usage:
  python3 scripts/mcp_whats_new.py             from the last commit it has seen to HEAD (the daily job)
  python3 scripts/mcp_whats_new.py --rebuild   every day in this clone's history
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "connector" / "whats-new.json"
KEEP_DAYS, MANY = 120, 0.02
INDEX, CHECKS = "data/stayodds-index.json", "data/price-checks.json"


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout


def at(commit: str, path: str) -> dict | None:
    try:
        return json.loads(git("show", f"{commit}:{path}"))
    except subprocess.CalledProcessError:
        return None


def facts(h: dict) -> dict:
    """what the score is made of, to say why it moved"""
    lic = (h.get("verifiedGuest") or {}).get("licensed") or {}
    return {"guestScore": lic.get("normalized100"), "guestReviews": lic.get("reviewCount"), "ourOwnScore": h.get("overall"),
            "criticScores": sum(e.get("normalized100") is not None for e in h.get("editorialRatings") or []), "awards": len(h.get("officialAwards") or [])}


def changes(old: dict, new: dict) -> tuple[list[dict], bool]:
    day = new["updatedAt"][:10]
    was, now = {h["id"]: h for h in old["hotels"]}, {h["id"]: h for h in new["hotels"]}
    places = {h.get("googlePlaceId") for h in was.values() if h.get("googlePlaceId")}
    row = lambda kind, i, **x: {"date": day, "kind": kind, "id": i, **x}
    out, moved = [], []
    for i, h in now.items():
        b = was.get(i)
        if b is None:
            if h.get("googlePlaceId") not in places:
                out.append(row("hotel_added", i))
            continue
        relinked = b.get("nuiteeHotelId") != h.get("nuiteeHotelId")
        had = {(a.get("awardBody"), a.get("label")) for a in b.get("officialAwards") or []}
        for a in h.get("officialAwards") or []:
            if (a.get("awardBody"), a.get("label")) not in had:
                out.append(row("award_added", i, awardBody=a.get("awardBody"), award=a.get("label"), year=a.get("year"), url=a.get("sourceUrl")))
        seen = {y.get("sourceUrl") for y in b.get("youtubeReviews") or []}
        for y in h.get("youtubeReviews") or []:
            if y.get("sourceUrl") not in seen:
                out.append(row("video_added", i, creator=y.get("creatorName"), verdict=y.get("sentiment"), takeaway=y.get("takeaway"), url=y.get("sourceUrl")))
        if b.get("stayOdds") != h.get("stayOdds") and None not in (b.get("stayOdds"), h.get("stayOdds")):
            f, g = facts(b), facts(h)
            why = {k: {"from": f[k], "to": g[k]} for k in g if f[k] != g[k]}
            moved.append((relinked, row("score_change", i, **{"from": b["stayOdds"], "to": h["stayOdds"]}, because=why)))
    recalculated = len(moved) > MANY * len(now)
    if not recalculated:
        out += [m for relinked, m in moved if m["because"] and not relinked]
    return out, recalculated


def drops(old: dict, new: dict, hotels: dict[str, dict], before: dict[str, dict]) -> list[dict]:
    best: dict[str, dict] = {}
    for i, weeks in new["hotels"].items():
        h = hotels.get(i)
        if not h or (before.get(i) or {}).get("nuiteeHotelId") != h.get("nuiteeHotelId"):
            continue
        for night, (gbp, day) in weeks.items():
            b = (old["hotels"].get(i) or {}).get(night)
            if not b or b[1] >= day or night <= day or not (gbp <= b[0] * 0.75 and gbp >= b[0] * 0.3 and b[0] - gbp >= 50):
                continue
            usual = sorted(v[0] for v in weeks.values())[len(weeks) // 2]
            if len(weeks) < 10 or b[0] > usual * 2 or gbp < usual * 0.4:  # one odd reading is not a price drop
                continue
            # the old price was normal for that time of year and the new one is really below the weeks around it. Without this
            # most "drops" were a hotel whose prices jump up and down from week to week (29 Dec 2026)
            near = sorted(v[0] for n, v in weeks.items() if n != night and abs((datetime.fromisoformat(n) - datetime.fromisoformat(night)).days) <= 28)
            mid = near[len(near) // 2] if len(near) >= 4 else 0
            if not mid or not 0.75 * mid <= b[0] <= 1.3 * mid or gbp > 0.8 * mid or sum(1 for v in near if v <= gbp * 1.1):
                continue
            r = {"date": day, "kind": "price_drop", "id": i, "checkIn": night, "fromGbp": b[0], "fromChecked": b[1], "toGbp": gbp, "toChecked": day,
                 "percent": round((gbp / b[0] - 1) * 100)}
            if i not in best or r["percent"] < best[i]["percent"]:
                best[i] = r
    return list(best.values())


def main() -> None:
    had = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() and "--rebuild" not in sys.argv else None
    if had:
        if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", had["upTo"]], capture_output=True).returncode:
            git("fetch", "-q", "--depth", "1", "origin", had["upTo"])
        steps = [had["upTo"], git("rev-parse", "HEAD").strip()]
        rows, recalcs, since = had["changes"], had["scoringChanged"], had["recordsFrom"]
    else:
        last: dict[str, str] = {}
        for line in git("log", "--first-parent", "--reverse", "--format=%H %cI", "--", INDEX, CHECKS).split("\n"):
            if line:
                sha, t = line.split()
                last[datetime.fromisoformat(t).astimezone(timezone.utc).strftime("%Y-%m-%d")] = sha
        steps, rows, recalcs, since = list(last.values()), [], [], min(last)
    prev = prev_checks = None
    for sha in steps:
        idx, checks = at(sha, INDEX), at(sha, CHECKS)
        if prev and idx:
            got, recalculated = changes(prev, idx) if idx["updatedAt"] != prev["updatedAt"] else ([], False)
            rows += got
            if recalculated:
                recalcs.append(idx["updatedAt"][:10])
            if prev_checks and checks:
                rows += drops(prev_checks, checks, {h["id"]: h for h in idx["hotels"]}, {h["id"]: h for h in prev["hotels"]})
        prev, prev_checks = idx or prev, checks or prev_checks
    live = {h["id"]: h for h in prev["hotels"]}
    # our own films, by the day YouTube says they went out
    films = {v["id"]: v for v in json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))["videos"]}
    rows = [r for r in rows if r["kind"] != "our_video"]
    for h in json.loads((ROOT / "data" / "hotels.json").read_text(encoding="utf-8"))["hotels"]:
        v = films.get(h.get("videoId") or "")
        if v and v.get("publishedDate"):
            rows.append({"date": v["publishedDate"], "kind": "our_video", "id": h["id"], "title": v["title"], "url": v["url"]})
    floor = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    seen, keep = set(), []
    for r in rows:
        k = json.dumps(r, sort_keys=True)
        if r["date"] >= floor and r["id"] in live and k not in seen:
            seen.add(k)
            keep.append(r)
    keep.sort(key=lambda r: (r["date"], r["kind"], r["id"]), reverse=True)
    out = {"recordsFrom": max(since, floor), "upTo": steps[-1], "upToDate": prev["updatedAt"], "scoringChanged": sorted(set(recalcs)), "changes": keep}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = "{\n" + ",\n".join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in out.items() if k != "changes") + ',\n"changes": [\n'
    text += ",\n".join(json.dumps(r, ensure_ascii=False) for r in keep) + "\n]}\n"
    OUT.write_text(text, encoding="utf-8")
    kinds: dict[str, int] = {}
    for r in keep:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print(kinds, "scoring changed on", out["scoringChanged"])


if __name__ == "__main__":
    main()
