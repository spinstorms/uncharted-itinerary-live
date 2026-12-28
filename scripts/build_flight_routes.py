#!/usr/bin/env python3
"""Free search by city: which flight numbers fly from A to B (Oliver, 26 Dec 2026: "can we also make it so we can search by
the city airports?"). Source: github.com/vradarserver/standing-data, CC0 (public domain), kept by volunteers.

  curl -L -o /tmp/v.zip https://github.com/vradarserver/standing-data/archive/refs/heads/main.zip && unzip /tmp/v.zip -d /tmp/v
  python3 scripts/build_flight_routes.py /tmp/v/standing-data-main

A second argument is the notes of flight_seen.py (branch "flight-seen"): a number not heard flying for five weeks is left out.
Writes assets/flight/routes/<first two letters>.json = {"LHR": {"SIN": "BA11 QF2 SQ305", "SYD": "QF2/SIN"}} ("/SIN": stops at
Singapore) and assets/flight/cities.json = [[code, city, airport name, country, number of flights], ...], busiest first.
Then build_flight_numbers.py writes assets/flight/numbers (the same list by flight number). Only numbers people see on a ticket: passenger airlines whose logo we have, no letters after the number (radio names only), no
positioning or charter numbers. Some are out of date or missing, and the pages say so."""
import collections, csv, datetime, glob, json, math, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = sys.argv[1]
OUT = os.path.join(ROOT, "assets/flight/routes")


def rows(kind):
    for f in glob.glob(f"{SRC}/{kind}/schema-01/**/*.csv", recursive=True):
        yield from csv.DictReader(open(f, encoding="utf-8-sig"))


logos = {f[:-4] for f in os.listdir(os.path.join(ROOT, "assets/flight/airlines")) if re.fullmatch(r"[A-Z0-9]{2}\.png", f)}
air = open(os.path.join(ROOT, "supabase/functions/_shared/air.ts")).read()
main = json.loads(re.search(r"MAIN: Record<string, string> = (\{.*?\});", air).group(1).replace(", }", "}"))
CARGO = set("FX 5X 5Y CV 3S K4 RU PO CK QY D0 3V GB 8C LD KZ M6 NC 5C ZO YG O3 P3 MP".split())
# the list has another airline than our logo under these codes (compared by name, 26 Dec 2026): mostly ones that stopped flying
OTHER = set("2I 2U 6D 6T 8H AG DP E9 HP HZ IK JC JO JW KS N8 PT QT TZ VH XM".split())
ours = {}
for f in glob.glob(os.path.join(ROOT, "assets/flight/airports/*.json")):
    ours.update(json.load(open(f)))
iata = {r["ICAO"]: r["IATA"] for r in rows("airports") if r["ICAO"] and r["IATA"] in ours}
# several airlines can share a two-letter code (BA is also three tiny ones): the one with the most routes is the one people mean
flown = collections.Counter(r["AirlineCode"] for r in rows("routes"))
best = {}
for r in rows("airlines"):
    if r["IATA"] and flown[r["Code"]] > flown[best.get(r["IATA"], "")]:
        best[r["IATA"]] = r["Code"]
lines, plainer = {}, {}
for r in rows("airlines"):
    c = r["IATA"]
    if re.fullmatch(r"[A-Z0-9]{2}", c or "") and c not in CARGO | OTHER and r["ICAO"] and (main.get(c) or best.get(c)) == r["ICAO"]:
        # no logo: not in the search by city, but its numbers can be looked up (28 Dec 2026)
        (lines if c in logos else plainer)[r["Code"]] = (c, [re.compile(p) for p in (r["PositioningFlightPattern"], r["CharterFlightPattern"]) if p])
pairs = collections.defaultdict(lambda: collections.defaultdict(set))
every = collections.defaultdict(set)  # for build_flight_numbers.py: each number with its whole trip
for r in rows("routes"):
    line = lines.get(r["AirlineCode"]) or plainer.get(r["AirlineCode"])
    n = r["Number"]
    if not line or not re.fullmatch(r"[1-9]\d{0,3}", n) or any(p.match(n) for p in line[1]):
        continue
    stops = [iata.get(x) for x in r["AirportCodes"].split("-")]
    if line[0] == "TK" and 6000 <= int(n) < 7000:  # Turkish Cargo
        continue
    if None in stops or len(stops) > 4:
        continue
    if len(stops) > 1:
        every[f"{line[0]}{int(n)}"].add(tuple(stops))
    if r["AirlineCode"] not in lines:
        continue
    for i, a in enumerate(stops):
        for j in range(i + 1, len(stops)):
            if a != stops[j]:
                pairs[a][stops[j]].add((line[0], int(n), "/".join(stops[i + 1:j])))


# numbers that have stopped flying (Oliver, 26 Dec 2026). Careful on purpose: only after listening on 30 of the last days for
# five weeks; only where that kind of plane of that airline calls its real number (British Airways' short flights mostly use
# letters, so silence says nothing there); and only when at least four in ten of its numbers of that kind have been heard
def gone(notes, pairs, lines, today):
    if len(notes.get("days", [])) < 30 or (today - datetime.date.fromisoformat(notes["since"])).days < 35:
        return set()
    cut = (today - datetime.timedelta(days=35)).isoformat()
    call = {}
    for code, (c, _) in lines.items():
        call[c] = code
    far = collections.defaultdict(float)
    for a, to in pairs.items():
        for b, got in to.items():
            p, q = [[math.radians(v) for v in ours[x][:2]] for x in (a, b)]
            d = 12742 * math.asin(math.sqrt(math.sin((q[0] - p[0]) / 2) ** 2 + math.cos(p[0]) * math.cos(q[0]) * math.sin((q[1] - p[1]) / 2) ** 2))
            for c, n, via in got:
                if not via:
                    far[(c, n)] = max(far[(c, n)], d)
    kinds = collections.defaultdict(list)
    for (c, n), d in far.items():
        kinds[(c, "big" if d > 5500 else "small")].append((n, notes["seen"].get(f"{call.get(c)}{n}", "") >= cut))
    out = set()
    for (c, kind), l in kinds.items():
        num, let = notes.get("mix", {}).get(call.get(c), {}).get(kind, [0, 0])
        if num >= 50 and let <= 0.1 * (num + let) and sum(h for _, h in l) >= 0.4 * len(l):
            out |= {(c, n) for n, h in l if not h}
    return out


drop = set()
if len(sys.argv) > 2:
    drop = gone(json.load(open(sys.argv[2])), pairs, lines, datetime.date.today())
files = collections.defaultdict(dict)
busy = collections.Counter()
for a, to in pairs.items():
    for b, got in to.items():
        small = {c for c, n, _ in got if n < 1000}
        # cargo and extra flights carry 7000 and up at airlines that also fly this route under a normal number
        keep = sorted(x for x in got if (x[0], x[1]) not in drop and not (x[1] >= 7000 and x[0] in small))
        if not keep:
            continue
        # the airline with the most flights on the route first
        many = collections.Counter(x[0] for x in keep)
        keep.sort(key=lambda x: (-many[x[0]], x))
        files[a[:2]].setdefault(a, {})[b] = " ".join(f"{c}{n}" + (f"/{v}" if v else "") for c, n, v in keep)
        busy[a] += len(keep); busy[b] += len(keep)
# a broken download or a silly result must never empty the list
was = sum(len(v.split()) for f in glob.glob(OUT + "/*.json") for a in json.load(open(f)).values() for v in a.values())
now = sum(len(v.split()) for f in files.values() for a in f.values() for v in a.values())
if now < 0.7 * was:
    sys.exit(f"only {now} flights now and {was} before: nothing written")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    os.remove(os.path.join(OUT, f))
size = 0
for k, v in files.items():
    s = json.dumps({a: dict(sorted(v[a].items())) for a in sorted(v)}, separators=(",", ":"))
    size += len(s)
    open(os.path.join(OUT, f"{k}.json"), "w").write(s)
cities = [[c, ours[c][5], ours[c][2], ours[c][3], n] for c, n in busy.most_common() if n >= 2]
s = json.dumps(cities, ensure_ascii=False, separators=(",", ":"))
open(os.path.join(ROOT, "assets/flight/cities.json"), "w").write(s)
print(len(files), "files", size // 1024, "KB, biggest", max(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) // 1024, "KB;", len(cities), "airports; left out as not flying:", len(drop), ";", len(s) // 1024, "KB;", len(lines), "airlines")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_flight_numbers
build_flight_numbers.build(every)
