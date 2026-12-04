#!/usr/bin/env python3
"""Aircraft maker logos (Boeing, Airbus, Embraer) from Wikimedia Commons as PNGs, for the apps' flight cards."""
import json, urllib.parse, urllib.request
from pathlib import Path
UA = "StayOddsLogos/1.0 (https://stayodds.com; hello@uncharteditinerary.com)"
OUT = Path(__file__).resolve().parent.parent / "data" / "aircraft-logos"
OUT.mkdir(parents=True, exist_ok=True)
FILES = {"boeing": ["File:Boeing full logo.svg", "File:Boeing wordmark.svg"],
         "airbus": ["File:Airbus Logo 2017.svg", "File:Airbus logo 2017.svg"],
         "embraer": ["File:Embraer logo.svg", "File:Embraer.svg"]}
credits = {}
for key, titles in FILES.items():
    q = urllib.parse.urlencode({"action": "query", "titles": "|".join(titles), "prop": "imageinfo", "iiprop": "url|extmetadata",
                                "iiurlwidth": 600, "format": "json", "formatversion": 2})
    with urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=40) as r:
        pages = json.loads(r.read())["query"]["pages"]
    for p in pages:
        ii = (p.get("imageinfo") or [None])[0]
        if not ii:
            continue
        with urllib.request.urlopen(urllib.request.Request(ii["thumburl"], headers={"User-Agent": UA}), timeout=40) as r:
            (OUT / f"{key}.png").write_bytes(r.read())
        em = ii.get("extmetadata") or {}
        credits[key] = {"title": p["title"], "page": ii.get("descriptionurl"), "licence": (em.get("LicenseShortName") or {}).get("value")}
        print(key, p["title"])
        break
(OUT / "credits.json").write_text(json.dumps(credits, indent=1))
