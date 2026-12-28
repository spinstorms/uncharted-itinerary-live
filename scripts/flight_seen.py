#!/usr/bin/env python3
"""Which flight numbers are really flying? (Oliver, 26 Dec 2026: "if it's free, do a free daily check")

  python3 scripts/flight_seen.py seen.json [how many places]

Asks adsb.lol (free, open data, ODbL 1.0) which planes are near the world's busy airports now and notes the day each radio
name (BAW11) was last heard. Run every three hours in the cloud by .github/workflows/flight-seen.yml, about 350 questions a
day; the notes live on the branch "flight-seen". build_flight_routes.py then leaves out numbers not heard for five weeks.
No people: only radio names, days, counts and roughly where each name was last heard, so that learn_flight_numbers.py can tell
whether a route it is given for a new number is right."""
import datetime, json, os, random, re, sys, time, urllib.error, urllib.request

PLACES = """51.5,-0.3 53.4,-2.2 50.0,8.5 48.9,2.4 40.4,-3.6 41.6,12.4 52.3,4.8 59.6,17.9 47.5,19.2 41.0,28.9 37.9,23.9 55.6,37.5
25.2,55.3 24.7,46.7 32.0,34.9 30.1,31.4 28.6,77.1 19.1,72.9 13.0,77.6 13.7,100.7 1.4,104.0 -6.1,106.7 14.5,121.0 22.3,113.9
31.2,121.5 40.0,116.5 25.1,121.4 37.5,126.6 35.6,139.8 -33.9,151.2 -27.4,153.1 -37.0,174.8 -31.9,116.0 -26.1,28.2 -1.3,36.9
9.0,38.8 6.6,3.3 40.7,-74.0 33.6,-84.4 25.8,-80.3 41.9,-87.9 32.9,-97.0 39.8,-104.7 34.0,-118.3 47.4,-122.3 43.7,-79.6
19.4,-99.1 4.7,-74.1 -23.4,-46.5 -34.8,-58.5 64.0,-22.6 4.2,73.5""".split()
WIDE = re.compile(r"A3[03458]|A359|A35K|B7[4678]|B78X|MD11|IL96")
KEEP = 120  # days a name is remembered


def note(old, planes, day):
    """adds what is in the air now. mix: for each airline, how many numbers and letters its big and small planes call"""
    seen, mix = old.setdefault("seen", {}), old.setdefault("mix", {})
    old.setdefault("since", day)
    days = old.setdefault("days", [])
    if day not in days:
        days.append(day); days[:] = days[-60:]
    n = 0
    for x in planes:
        m = re.fullmatch(r"([A-Z]{3})0*(\d{1,4})([A-Z]{0,2})", (x.get("flight") or "").strip())
        if not m or x.get("alt_baro") == "ground":
            continue
        if not m[3]:
            seen[m[1] + m[2]] = day; n += 1
            if x.get("lat") is not None and x.get("lon") is not None:
                old.setdefault("where", {})[m[1] + m[2]] = [round(x["lat"], 1), round(x["lon"], 1)]
        k = "big" if WIDE.match(x.get("t") or "") else "small"
        c = mix.setdefault(m[1], {"big": [0, 0], "small": [0, 0]})[k]
        c[1 if m[3] else 0] += 1
    return n


def tidy(old, day):
    cut = (datetime.date.fromisoformat(day) - datetime.timedelta(days=KEEP)).isoformat()
    old["seen"] = {k: v for k, v in sorted(old["seen"].items()) if v >= cut}
    old["where"] = {k: v for k, v in sorted(old.get("where", {}).items()) if k in old["seen"]}


if __name__ == "__main__":
    path = sys.argv[1]
    old = json.load(open(path)) if os.path.exists(path) else {}
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    ok = names = 0
    places = PLACES[:]
    random.shuffle(places)  # if the service asks us to stop early, it is not always the same places that miss out
    slow = 0
    for p in places[: int(sys.argv[2]) if len(sys.argv) > 2 else None]:
        la, lo = p.split(",")
        for go in range(2):
            try:
                r = urllib.request.Request(f"https://api.adsb.lol/v2/point/{la}/{lo}/250", headers={"User-Agent": "flight-list-check/1.0"})
                names += note(old, json.load(urllib.request.urlopen(r, timeout=15)).get("ac") or [], day); ok += 1
                break
            except Exception as e:
                print(p, str(e)[:80])
                if getattr(e, "code", 0) != 429:
                    break
                slow += 1
                time.sleep(30)  # it is a free service: when it says slow down, wait
        if slow >= 6:
            print("asked to slow down too often: enough for now")
            break
        time.sleep(4)
    if not ok:
        sys.exit("adsb.lol gave nothing: the notes stay as they were")
    tidy(old, day)
    json.dump(old, open(path, "w"), separators=(",", ":"))
    print(f"{ok} places, {names} names heard, {len(old['seen'])} known, {len(old['days'])} days since {old['since']}")
