#!/usr/bin/env python3
"""Street View for each hotel (Oliver 21 Dec 2026: 'See the entrance' showed the back of the Four Seasons Bangkok,
and for The Sira Lombok Google Maps opened on the phone's own location because there is no view there).
Free Street View *metadata* requests only (Google does not charge for metadata; no images are downloaded).
For each hotel: the nearest OUTDOOR panorama within RADIUS m of its pin, and the compass heading from that panorama
to the hotel, so the app opens Street View already facing the building. No panorama -> 0, and the app hides the card.
Manual entrance picks in data/streetview-overrides.json ({id: {"lat":..,"lng":..}} = where to stand; optional look_lat/look_lng = what to face, when the hotel pin is off) win.
Writes data/streetview-points.json: {id: [pano_id, heading] | 0}."""
import json, math, os, sys, time, urllib.parse, urllib.request
KEY = os.environ["GOOGLE_PLACES_API_KEY"]
RADIUS = int(os.environ.get("RADIUS", "80"))
LIMIT = int(os.environ.get("LIMIT", "0") or 0)
props = json.load(open("data/app-tables.json"))["properties"]
try:
    overrides = json.load(open("data/streetview-overrides.json"))
except FileNotFoundError:
    overrides = {}
try:
    prev = json.load(open("data/streetview-points.json"))
except FileNotFoundError:
    prev = {}
only = set(filter(None, os.environ.get("IDS", "").split(",")))

def meta(lat, lng, radius):
    q = urllib.parse.urlencode({"location": f"{lat},{lng}", "radius": radius, "source": "outdoor", "key": KEY})
    with urllib.request.urlopen(f"https://maps.googleapis.com/maps/api/streetview/metadata?{q}", timeout=20) as r:
        return json.loads(r.read())

def bearing(a_lat, a_lng, b_lat, b_lng):
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dl = math.radians(b_lng - a_lng)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360

out = dict(prev)
n = found = 0
for p in props:
    hid, lat, lng = p["id"], p.get("lat"), p.get("lng")
    if only and hid not in only:
        continue
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or (lat == 0 and lng == 0):
        continue
    # visitors' own 360 photos (ids start CAoS) can be a kitchen or a bedroom tagged "outdoor": check those again
    if not only and hid in prev and hid not in overrides and not (prev[hid] and str(prev[hid][0]).startswith("CAoS")):
        continue
    stand = overrides.get(hid) or {}
    if stand.get("pano"):  # a view picked by hand: use it as it is
        out[hid] = [stand["pano"], int(stand.get("heading", 0))]
        found += 1
        n += 1
        continue
    s_lat, s_lng = stand.get("lat", lat), stand.get("lng", lng)
    try:
        m = meta(s_lat, s_lng, 40 if stand else RADIUS)
    except Exception as e:
        print("ERR", hid, e, file=sys.stderr)
        continue
    st = m.get("status")
    if st == "REQUEST_DENIED":
        sys.exit(f"REQUEST_DENIED: {m.get('error_message')}")
    if st == "OK" and m.get("pano_id") and "Google" not in str(m.get("copyright", "")):
        # only a visitor's photo here: leave the hotel out so the app opens Google Maps at the spot instead
        out.pop(hid, None)
    elif st == "OK" and m.get("pano_id"):
        loc = m["location"]
        out[hid] = [m["pano_id"], round(bearing(loc["lat"], loc["lng"], stand.get("look_lat", lat), stand.get("look_lng", lng)))]
        found += 1
    else:
        out[hid] = 0
    n += 1
    if n % 200 == 0:
        print(n, "checked,", found, "with a view", flush=True)
        json.dump(out, open("data/streetview-points.json", "w"), separators=(",", ":"))
    if LIMIT and n >= LIMIT:
        break
    time.sleep(0.03)
json.dump(out, open("data/streetview-points.json", "w"), separators=(",", ":"), sort_keys=True)
print(f"done: {n} checked, {found} with a view, {sum(1 for v in out.values() if v)} of {len(out)} total")
