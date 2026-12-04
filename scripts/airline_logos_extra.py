#!/usr/bin/env python3
"""Second pass for important airlines the Wikidata pass missed: Commons search for '<airline> logo' (SVG files)."""
import json, urllib.parse, urllib.request
from pathlib import Path
UA = "StayOddsAirlineLogos/1.0 (https://stayodds.com; hello@uncharteditinerary.com)"
OUT = Path(__file__).resolve().parent.parent / "data" / "airline-logos"
WANT = {"TG": "Thai Airways", "GA": "Garuda Indonesia", "Q2": "Maldivian airline", "UL": "SriLankan Airlines", "SV": "Saudia",
        "VA": "Virgin Australia", "CI": "China Airlines", "MU": "China Eastern Airlines", "CZ": "China Southern Airlines",
        "HX": "Hong Kong Airlines", "WS": "WestJet", "B6": "JetBlue", "AS": "Alaska Airlines", "HA": "Hawaiian Airlines",
        "LA": "LATAM Airlines", "CM": "Copa Airlines", "AM": "Aeroméxico", "MK": "Air Mauritius", "HM": "Air Seychelles",
        "FJ": "Fiji Airways", "TN": "Air Tahiti Nui", "BI": "Royal Brunei Airlines", "PG": "Bangkok Airways", "FD": "Thai AirAsia"}
cred = json.loads((OUT / "credits.json").read_text())
for code, name in WANT.items():
    if (OUT / f"{code}.png").exists():
        continue
    try:
        q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": f'intitle:"{name}" logo filetype:drawing', "gsrnamespace": 6,
                                    "gsrlimit": 5, "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "iiurlwidth": 320, "format": "json", "formatversion": 2})
        pages = json.loads(urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=30).read()).get("query", {}).get("pages", [])
        pages = sorted(pages, key=lambda p: p.get("index", 99))
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            if ii.get("mime") != "image/svg+xml" or "logo" not in p["title"].lower():
                continue
            (OUT / f"{code}.png").write_bytes(urllib.request.urlopen(urllib.request.Request(ii["thumburl"], headers={"User-Agent": UA}), timeout=30).read())
            cred[code] = {"airline": name, "file": p["title"].replace("File:", ""), "page": ii.get("descriptionurl"),
                          "licence": ((ii.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value")}
            print("ok", code, p["title"]); break
        else:
            print("none", code)
    except Exception as e:
        print("skip", code, str(e)[:60])
(OUT / "credits.json").write_text(json.dumps(cred, ensure_ascii=False, indent=1))
