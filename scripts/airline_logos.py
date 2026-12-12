#!/usr/bin/env python3
"""Airline logos for the apps' flight cards: Wikidata airlines with an IATA code (P229) and a logo on Commons (P154),
still flying (no P576 'dissolved'), most notable first (Wikipedia sitelinks). Saves PNGs (320px wide) to
data/airline-logos/<IATA>.png and credits.json. Run in GitHub Actions."""
import json, time, urllib.parse, urllib.request
from pathlib import Path
UA = "StayOddsAirlineLogos/1.0 (https://stayodds.com; hello@uncharteditinerary.com)"
OUT = Path(__file__).resolve().parent.parent / "data" / "airline-logos"
OUT.mkdir(parents=True, exist_ok=True)
# Hand-cropped logos a rerun must not replace (12 Dec 2026: Emirates is its wide white-on-red wordmark, cropped from
# the same Commons file; the square badge drew as a tiny red square in the apps). Same files as stayscore-app assets.
KEEP = {"EK"}
try:
    KEEP_CREDITS = json.loads((OUT / "credits.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    KEEP_CREDITS = {}
Q = """SELECT ?iata ?logo ?name ?links WHERE {
  ?a wdt:P31/wdt:P279* wd:Q46970; wdt:P229 ?iata; wdt:P154 ?logo; wikibase:sitelinks ?links.
  FILTER NOT EXISTS { ?a wdt:P576 ?end }
  OPTIONAL { ?a rdfs:label ?name FILTER(LANG(?name)="en") }
} ORDER BY DESC(?links)"""
req = urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": Q, "format": "json"}), headers={"User-Agent": UA})
rows = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
seen, credits = set(), {}
for r in rows:
    code = r["iata"]["value"].strip().upper()
    if len(code) != 2 or code in seen:
        continue
    seen.add(code)
    fname = urllib.parse.unquote(r["logo"]["value"].rsplit("/", 1)[-1])
    if code in KEEP and (OUT / f"{code}.png").exists():
        credits[code] = KEEP_CREDITS.get(code) or {"airline": r.get("name", {}).get("value"), "file": fname}
        continue
    q = urllib.parse.urlencode({"action": "query", "titles": "File:" + fname, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 320, "format": "json", "formatversion": 2})
    try:
        pages = json.loads(urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=30).read())["query"]["pages"]
        ii = pages[0]["imageinfo"][0]
        data = urllib.request.urlopen(urllib.request.Request(ii["thumburl"], headers={"User-Agent": UA}), timeout=30).read()
        if len(data) < 300:
            continue
        (OUT / f"{code}.png").write_bytes(data)
        em = ii.get("extmetadata") or {}
        credits[code] = {"airline": r.get("name", {}).get("value"), "file": fname, "page": ii.get("descriptionurl"),
                         "licence": (em.get("LicenseShortName") or {}).get("value")}
        print(code, credits[code]["airline"], flush=True)
    except Exception as e:
        print("skip", code, str(e)[:60])
    if len(credits) >= 320:
        break
    time.sleep(0.25)
(OUT / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=1))
print("saved", len(credits))
