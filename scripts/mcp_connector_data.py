#!/usr/bin/env python3
"""Three small lists for the StayOdds connector, from files already in this repo (free, nothing online):
  assets/connector/films.json   our own film of each hotel we stayed at: YouTube address, title and the day it went out
  assets/connector/sharp.json   the full-size original of a hotel's card photo, where our booking photo partner holds it
  assets/connector/lookups.json the new page address of a renamed hotel, and which brand account each way of writing a brand means
Run daily by .github/workflows/mcp-connector-data.yml. Usage: python3 scripts/mcp_connector_data.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_insights import canonical_brand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "connector"
load = lambda n: json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
live = {h["id"]: h for h in load("stayodds-index.json")["hotels"]}
yt = load("videos.json")
long, short = {v["id"]: v for v in yt["videos"]}, {v["id"]: v for v in yt["shorts"]}

films = {}
for h in load("hotels.json")["hotels"]:
    v, i = h.get("videoId"), h["id"]
    if not v or i not in live or not live[i].get("visitedByUs"):
        continue
    x = long.get(v) or short.get(v) or {}
    clip = v not in long and (v in short or h.get("coverageType") == "Short Tour")
    films[i] = {"url": f"https://www.youtube.com/shorts/{v}" if clip else f"https://www.youtube.com/watch?v={v}",
                "kind": "short clip" if clip else "full review film", "title": x.get("title"), "published": x.get("publishedDate")}
    films[i] = {k: a for k, a in films[i].items() if a}

start = "https://static.cupid.travel/hotels/"
sharp = {i: u[len(start):] for i, u in load("sharp-photos.json")["same"].items() if i in live and u.startswith(start)}

social = json.loads((OUT / "social.json").read_text(encoding="utf-8"))["brands"] if (OUT / "social.json").exists() else {}
raw = {h.get("brand") for h in live.values() if h.get("brand")}
lookups = {"pages": {k: v for k, v in (load("property-corrections.json").get("page_slug") or {}).items() if k in live and v and v != k},
           "brands": {b: canonical_brand(b) for b in sorted(raw) if canonical_brand(b) in social}}

OUT.mkdir(parents=True, exist_ok=True)
for name, d in (("films", films), ("sharp", sharp), ("lookups", lookups)):
    text = "{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(d.items())) + "\n}\n"
    (OUT / f"{name}.json").write_text(text, encoding="utf-8")
    print(name, len(d))
