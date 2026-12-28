#!/usr/bin/env python3
"""Every flight number with where it flies, one file for each airline, so a number somebody types can be looked up (28 Dec 2026:
the list held 241,211 numbers, filed by airport, and nothing could find one by its number). build_flight_routes.py runs it with
the whole list, airlines without a logo included (China Eastern and Virgin Australia were missing for that reason alone). Run by
itself it downloads nothing: it keeps what is in the files and adds what assets/flight/routes and learned.json have on top.
Two more things go in: numbers heard in the air that the list does not have (learned.json, learn_flight_numbers.py), and the
numbers North American airlines sell but a partner flies: AA5123 is flown by PSA and listed only as OH5123.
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


# who flies for whom, and the cities the big airline flies from: a partner's number is only the big one's if it touches one of them
PARTNERS = {
    "AA": ("MQ OH PT OO YX", "CLT DFW ORD PHL MIA DCA PHX LGA JFK LAX BOS"),
    "DL": ("9E OO YX", "ATL DTW MSP SLC JFK LGA BOS SEA LAX RDU AUS"),
    "UA": ("OO YX YV G7 C5", "ORD IAD EWR IAH DEN SFO LAX"),
    "AC": ("QK RV", "YYZ YVR YUL YYC YOW YHZ YEG YWG"),
    "AS": ("QX OO", "SEA PDX SFO SAN LAX ANC GEG"),
}


def partners(files):
    """1000 and up only: that is where the big airlines keep them. More than two answers is a guess, so none is given"""
    own = {c: dict(d) for c, d in files.items()}
    for big, (small, hubs) in PARTNERS.items():
        hubs, found = set(hubs.split()), collections.defaultdict(set)
        for c in small.split():
            for n, way in own.get(c, {}).items():
                if int(n) >= 1000 and n not in own.get(big, {}):
                    found[n] |= {t for t in way.split("|") if hubs & set(t.split())}
        for n, ways in found.items():
            if 0 < len(ways) <= 2:
                files[big][n] = "|".join(sorted(ways))


def build(every=None):
    """every: {"BA15": {("LHR", "SIN", "SYD")}} from the whole list; without it, what assets/flight/routes holds"""
    out = os.path.join(ROOT, "numbers")
    os.makedirs(out, exist_ok=True)
    trips = collections.defaultdict(set)
    for n, ways in (every or {}).items():
        trips[n] |= ways
    if not every:
        for f in glob.glob(os.path.join(out, "*.json")):
            for n, way in json.load(open(f)).items():
                trips[os.path.basename(f)[:-5] + n] = {tuple(t.split()) for t in way.split("|")}
    had = set() if every else set(trips)  # these are whole already
    for f in [] if every else glob.glob(os.path.join(ROOT, "routes", "*.json")):
        for a, to in json.load(open(f)).items():
            for b, flights in to.items():
                for x in flights.split():
                    n, *via = x.split("/")
                    if n in had:
                        continue
                    trips[n].add((a, *via, b))
    learned = os.path.join(ROOT, "learned.json")
    for n, way in (json.load(open(learned)) if os.path.exists(learned) else {}).items():
        # a number heard away from every route the list has for it gets the new route beside the old one
        if way and not any(inside(tuple(way.split()), t) or tuple(way.split()) == t for t in trips[n]):
            trips[n].add(tuple(way.split()))
    files = collections.defaultdict(dict)
    for n in sorted(trips, key=lambda n: (n[:2], int(n[2:]))):
        files[n[:2]][n[2:]] = "|".join(" ".join(t) for t in (sorted(trips[n], key=lambda t: (-len(t), t)) if n in had else whole(trips[n])))
    partners(files)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    for c, d in files.items():
        with open(os.path.join(out, f"{c}.json"), "w") as fh:
            json.dump(dict(sorted(d.items(), key=lambda x: int(x[0]))), fh, separators=(",", ":"))
    print(sum(map(len, files.values())), "flight numbers,", len(files), "airlines")


if __name__ == "__main__":
    build()
