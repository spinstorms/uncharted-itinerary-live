#!/usr/bin/env python3
"""A few hotel brand logos still missing, from Wikidata (P154 logo on Commons), as 400px PNGs in data/extra-brand-logos/."""
import json, urllib.parse, urllib.request
from pathlib import Path
UA = "StayOddsBrandLogos/1.0 (https://stayodds.com; hello@uncharteditinerary.com)"
OUT = Path(__file__).resolve().parent.parent / "data" / "extra-brand-logos"; OUT.mkdir(parents=True, exist_ok=True)
WANT = {"club-med": "Club Med", "ikos": "Ikos Resorts", "elewana": "Elewana Collection", "wilderness": "Wilderness Safaris",
        "sani": "Sani Resort", "martinhal": "Martinhal", "zoetry": "Zoëtry Wellness & Spa Resorts", "karisma": "Karisma Hotels & Resorts"}
credits = {}
for slug, label in WANT.items():
    try:
        s = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbsearchentities", "search": label, "language": "en", "limit": 3, "format": "json"}), headers={"User-Agent": UA}), timeout=30).read())
        logo = None
        for hit in s.get("search", []):
            e = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.wikidata.org/wiki/Special:EntityData/{hit['id']}.json", headers={"User-Agent": UA}), timeout=30).read())
            claims = e["entities"][hit["id"]]["claims"].get("P154")
            if claims:
                logo = claims[0]["mainsnak"]["datavalue"]["value"]; break
        if not logo:
            print("no logo", slug); continue
        q = urllib.parse.urlencode({"action": "query", "titles": "File:" + logo, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 400, "format": "json", "formatversion": 2})
        ii = json.loads(urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=30).read())["query"]["pages"][0]["imageinfo"][0]
        (OUT / f"{slug}.png").write_bytes(urllib.request.urlopen(urllib.request.Request(ii["thumburl"], headers={"User-Agent": UA}), timeout=30).read())
        credits[slug] = {"brand": label, "file": logo, "page": ii.get("descriptionurl"), "licence": ((ii.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value")}
        print("ok", slug, logo)
    except Exception as e:
        print("skip", slug, str(e)[:80])
(OUT / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=1))
