#!/usr/bin/env python3
"""Name, address and pin LiteAPI holds for hotels we linked by eye (free lookup), to prove each is the right hotel.
  NUITEE_API_KEY=... python3 scripts/check_liteapi_links.py slug,slug"""
import json, os, sys
from pathlib import Path
from sync_250_hotels import nuitee_get

ROOT = Path(__file__).resolve().parent.parent
fixes = json.loads((ROOT / "data/property-corrections.json").read_text(encoding="utf-8"))["properties"]
for slug in sys.argv[1].split(","):
    nid = (fixes.get(slug) or {}).get("nuitee_hotel_id")
    d = (nuitee_get(f"/v3.0/data/hotel?hotelId={nid}", os.environ["NUITEE_API_KEY"]) or {}).get("data") or {}
    loc = d.get("location") or {}
    print("CHECK", slug, nid, d.get("name"), d.get("address"), d.get("city"), d.get("country"), loc.get("latitude"), loc.get("longitude"), sep=" | ")
