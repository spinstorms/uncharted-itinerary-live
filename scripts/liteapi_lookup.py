#!/usr/bin/env python3
"""Free, read only: name, address, map position and next month's price for booking feed ids, to settle which id is ours.
  IDS=lp1,lp2 NUITEE_API_KEY=... python3 scripts/liteapi_lookup.py        Never prints the key."""
import json, os, urllib.parse, urllib.request
from datetime import date, timedelta
from normalize_regions_and_prices import fetch_liteapi_batch

key = os.environ["NUITEE_API_KEY"]
ids = [x.strip() for x in os.environ["IDS"].split(",") if x.strip()]
prices = {}
for days in (30, 75, 150):
    d = date.today() + timedelta(days)
    for k, v in fetch_liteapi_batch(ids, d.isoformat(), (d + timedelta(2)).isoformat(), key).items():
        prices.setdefault(k, []).append(v)
for i in ids:
    try:
        u = "https://api.liteapi.travel/v3.0/data/hotel?" + urllib.parse.urlencode({"hotelId": i})
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"X-API-Key": key, "Accept": "application/json"}), timeout=30)).get("data") or {}
        print(i, "|", d.get("name"), "|", d.get("address"), d.get("city"), d.get("country"), "|", json.dumps(d.get("location")), "| £", prices.get(i), flush=True)
        print("  rating", d.get("rating"), "from", d.get("reviewCount"), "| stars", d.get("starRating"), "| photos",
              json.dumps([[x.get("url"), x.get("caption")] for x in (d.get("hotelImages") or [])[:30]], ensure_ascii=False), flush=True)
    except Exception as e:
        print(i, "failed", type(e).__name__)
# NAMES="Sher Bagh:IN;The Serai:IN" lists what the feed calls by that name in that country
for q in [x for x in os.environ.get("NAMES", "").split(";") if ":" in x]:
    name, cc = q.rsplit(":", 1)
    try:
        u = "https://api.liteapi.travel/v3.0/data/hotels?" + urllib.parse.urlencode({"hotelName": name.strip(), "countryCode": cc.strip(), "limit": 8})
        r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"X-API-Key": key, "Accept": "application/json"}), timeout=30)).get("data") or []
        print("?", q, len(r))
        for h in r:
            print("  ", h.get("id"), "|", h.get("name"), "|", h.get("address"), h.get("city"), "|", h.get("latitude"), h.get("longitude"), flush=True)
    except Exception as e:
        print("?", q, "failed", type(e).__name__)
