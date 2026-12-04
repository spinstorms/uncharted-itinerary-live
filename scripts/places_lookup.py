#!/usr/bin/env python3
"""One-off Google Places text searches (Oliver approved Places use while on the free trial credit).
Usage: QUERIES='id|query;id|query' python3 scripts/places_lookup.py  -> prints and writes data/places-lookup.json"""
import json, os, urllib.request
KEY = os.environ["GOOGLE_PLACES_API_KEY"]
out = {}
for item in [q for q in os.environ.get("QUERIES", "").split(";") if "|" in q]:
    hid, query = item.split("|", 1)
    body = json.dumps({"textQuery": query, "maxResultCount": 3}).encode()
    req = urllib.request.Request("https://places.googleapis.com/v1/places:searchText", data=body, headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": KEY,
        "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.types"})
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.loads(r.read()).get("places") or []
    out[hid] = [{"id": p["id"], "name": (p.get("displayName") or {}).get("text"), "address": p.get("formattedAddress"),
                 "rating": p.get("rating"), "reviews": p.get("userRatingCount"), "types": p.get("types", [])[:4]} for p in res]
    print(hid, json.dumps(out[hid], ensure_ascii=False))
json.dump(out, open("data/places-lookup.json", "w"), ensure_ascii=False, indent=1)
