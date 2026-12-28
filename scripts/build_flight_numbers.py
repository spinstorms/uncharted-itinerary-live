#!/usr/bin/env python3
"""Every flight number with where it flies, one file for each airline, so a number somebody types can be looked up (28 Dec 2026:
the list held 241,211 numbers, filed by airport, and nothing could find one by its number). Worked out from assets/flight/routes,
so nothing is downloaded; build_flight_routes.py runs it.
Writes assets/flight/numbers/<airline>.json = {"15": "LHR SIN SYD", "283": "LHR LAX"}: the whole trip with its stops, "|"
between two different trips of one number. The website (find.js, page.js) and the app read these files: keep the shape."""
import collections, glob, json, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets/flight")


def inside(a, b):
    return len(a) < len(b) and any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


def whole(trips):
    """the list never says where a round trip ends (Doha to Accra to Abidjan to Doha is kept as two halves): put together again"""
    trips = {t for t in trips if not any(inside(t, o) for o in trips)}
    joined = {a + b[-1:] for a in trips for b in trips if a != b and a[1:] == b[:-1] and a[0] == b[-1]}
    ends = {tuple(sorted(j[:-1])) for j in joined}
    keep = {}
    for j in sorted(joined):
        keep.setdefault(tuple(sorted(j[:-1])), j)
    return sorted([t for t in trips if tuple(sorted(t)) not in ends] + list(keep.values()), key=lambda t: (-len(t), t))


def build():
    trips = collections.defaultdict(set)
    for f in glob.glob(os.path.join(ROOT, "routes", "*.json")):
        for a, to in json.load(open(f)).items():
            for b, flights in to.items():
                for x in flights.split():
                    n, *via = x.split("/")
                    trips[n].add((a, *via, b))
    files = collections.defaultdict(dict)
    for n in sorted(trips, key=lambda n: (n[:2], int(n[2:]))):
        files[n[:2]][n[2:]] = "|".join(" ".join(t) for t in whole(trips[n]))
    out = os.path.join(ROOT, "numbers")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    for c, d in files.items():
        with open(os.path.join(out, f"{c}.json"), "w") as fh:
            json.dump(d, fh, separators=(",", ":"))
    print(len(trips), "flight numbers,", len(files), "airlines")


if __name__ == "__main__":
    build()
