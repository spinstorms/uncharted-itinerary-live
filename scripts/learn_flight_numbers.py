#!/usr/bin/env python3
"""Numbers heard in the air that our list does not have, or has on another route: where do they fly? (28 Dec 2026, Oliver: "the next person comes along and
looks for a flight, they need to be able to find that flight")

  python3 scripts/learn_flight_numbers.py seen.json [how many]

flight_seen.py notes every radio name it hears and where. This takes the ones whose flight number is in none of our files,
then the ones heard far away from every route we have for them (about one in twelve: the list is a season behind), asks adsbdb.com (free) for the route, and keeps it only if the plane was heard on the way between the two airports. Written to
assets/flight/learned.json = {"HU748": "SIN HAK", "XX1": ""} ("": asked, no good answer; asked again after the others) and put into
assets/flight/numbers by build_flight_numbers.py. No key and no paid service. Run once a day by flight-seen.yml."""
import glob, json, math, os, re, sys, time, urllib.error, urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets/flight")
FILE = os.path.join(ROOT, "learned.json")
# cargo, private hire and planes flown for another airline: nobody has these numbers on a ticket
NOT = set("FDX UPS GTI CKS GEC CLX BOX DHK DHL BCS ABX ATN CAO CKK EJA LXJ VJT WUK SRN RPA PDT JIA EDV ENY GJS SKW ASH AWI JZA".split())


def km(a, b):
    p, q = [[math.radians(v) for v in x[:2]] for x in (a, b)]
    return 12742 * math.asin(min(1, math.sqrt(math.sin((q[0] - p[0]) / 2) ** 2 + math.cos(p[0]) * math.cos(q[0]) * math.sin((q[1] - p[1]) / 2) ** 2)))


def on_the_way(a, b, p):
    return km(a, p) + km(p, b) <= km(a, b) * 1.25 + 250


def codes():
    js = open(os.path.join(ROOT, "number.js")).read()
    return json.loads(re.search(r"var ICAO = (\{.*?\});", js).group(1))


def ask(call):
    r = urllib.request.Request(f"https://api.adsbdb.com/v0/callsign/{call}", headers={"User-Agent": "flight-list-check/1.0"})
    try:
        got = json.load(urllib.request.urlopen(r, timeout=15))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    way = got["response"]["flightroute"] if isinstance(got.get("response"), dict) else None
    return (way["origin"]["iata_code"], way["destination"]["iata_code"]) if way else None


def learn(notes, most, ask=ask, wait=1.5):
    ports, have, icao = {}, {}, codes()
    for f in glob.glob(os.path.join(ROOT, "airports/*.json")):
        ports.update(json.load(open(f)))
    learned = json.load(open(FILE)) if os.path.exists(FILE) else {}
    for f in glob.glob(os.path.join(ROOT, "numbers/*.json")):
        have.update({os.path.basename(f)[:-5] + n: way for n, way in json.load(open(f)).items()})
    want = []

    def fits(way, spot):
        t = way.split()
        return any(a in ports and b in ports and on_the_way(ports[a], ports[b], spot) for a, b in zip(t, t[1:]))

    for call, spot in notes.get("where", {}).items():
        m = re.fullmatch(r"([A-Z]{3})([1-9]\d{0,3})", call)
        n = m and m[1] not in NOT and m[1] in icao and icao[m[1]] + m[2]
        if n and not learned.get(n) and not (n in have and any(fits(w, spot) for w in have[n].split("|"))):
            want.append((2 * (n in learned) + (n in have), notes["seen"].get(call, ""), call, n, spot))
    # new numbers first, then new routes, then those asked before without an answer; in each the ones heard last
    want.sort(key=lambda x: x[1], reverse=True)
    want.sort(key=lambda x: x[0])
    new = failed = 0
    for _, _, call, n, spot in want[:most]:
        try:
            way = ask(call)
        except Exception as e:
            print(call, str(e)[:80])
            failed += 1
            if failed >= 3:  # it is a free service: when it struggles, leave it alone until tomorrow
                break
            time.sleep(20 * bool(wait))
            continue
        good = way and way[0] != way[1] and all(c in ports for c in way) and on_the_way(ports[way[0]], ports[way[1]], spot)
        learned[n] = " ".join(way) if good else ""
        new += bool(good)
        time.sleep(wait)
    json.dump(dict(sorted(learned.items())), open(FILE, "w"), separators=(",", ":"))
    print(f"{len(want)} numbers heard and not on the list, {min(most, len(want))} asked, {new} learned, {sum(map(bool, learned.values()))} learned so far")


if __name__ == "__main__":
    learn(json.load(open(sys.argv[1])), int(sys.argv[2]) if len(sys.argv) > 2 else 300)
