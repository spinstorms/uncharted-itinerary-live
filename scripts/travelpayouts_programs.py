#!/usr/bin/env python3
"""Learn how Travelpayouts wraps each partner's links, so the apps and website can turn ANY booking link
(hotel + dates) into an affiliate link that earns commission.

Calls the free Travelpayouts Links API once per partner with a sample URL and saves the tracking pattern
(marker, trs, p, campaign_id) to data/travelpayouts-programs.json. The apps then build
https://tp.media/r?marker=..&trs=..&p=..&campaign_id=..&u=<the real dated hotel URL> on the fly.

Env: TRAVELPAYOUTS_API_TOKEN, TRAVELPAYOUTS_MARKER, optional TRAVELPAYOUTS_TRS (project id, default 604747 = "Live").
Partners that aren't joined in Travelpayouts come back with an error and are listed as not joined.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "travelpayouts-programs.json"

SAMPLES = {
    "booking": "https://www.booking.com/searchresults.html?ss=The+Reykjavik+EDITION",
    "agoda": "https://www.agoda.com/search?textToSearch=The+Reykjavik+EDITION",
    "expedia": "https://www.expedia.co.uk/Hotel-Search?destination=The+Reykjavik+EDITION",
    "hotels": "https://uk.hotels.com/Hotel-Search?destination=The+Reykjavik+EDITION",
    "trip": "https://uk.trip.com/hotels/list?keyword=The+Reykjavik+EDITION",
    "klook": "https://www.klook.com/en-GB/search/result/?query=Reykjavik",
    "getyourguide": "https://www.getyourguide.co.uk/s/?q=Reykjavik",
    "airalo": "https://www.airalo.com/",
    "kiwitaxi": "https://kiwitaxi.com/",
}


def create(token: str, trs: int, marker: int, url: str) -> dict:
    body = json.dumps({"trs": trs, "marker": marker, "shorten": False, "links": [{"url": url}]}).encode()
    req = urllib.request.Request(
        "https://api.travelpayouts.com/links/v1/create",
        data=body,
        headers={"X-Access-Token": token, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def main() -> int:
    token = os.environ.get("TRAVELPAYOUTS_API_TOKEN", "").strip()
    marker = os.environ.get("TRAVELPAYOUTS_MARKER", "").strip()
    trs = int(os.environ.get("TRAVELPAYOUTS_TRS", "604747") or 604747)
    if not token or not marker:
        print("Travelpayouts: TRAVELPAYOUTS_API_TOKEN and TRAVELPAYOUTS_MARKER secrets are needed - nothing changed")
        return 0
    programs, missing = {}, {}
    for key, sample in SAMPLES.items():
        try:
            res = create(token, trs, int(marker), sample)
        except Exception as e:  # noqa: BLE001
            missing[key] = str(e)[:160]
            print(f"  {key}: request failed ({e})")
            continue
        links = (res.get("result") or {}).get("links") or []
        link = links[0] if links else {}
        partner = link.get("partner_url") or ""
        if link.get("code") != "success" or "tp.media" not in partner:
            missing[key] = link.get("message") or link.get("code") or "not joined"
            print(f"  {key}: {missing[key]}")
            continue
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(partner).query))
        programs[key] = {k: q[k] for k in ("marker", "trs", "p", "campaign_id") if k in q}
        print(f"  {key}: ok (p={q.get('p')}, campaign {q.get('campaign_id')})")
    out = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "how": "Affiliate link = https://tp.media/r?marker&trs&p&campaign_id + &u=<url-encoded target URL>",
        "programs": programs,
        "notJoined": missing,
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Travelpayouts: {len(programs)} partners ready, {len(missing)} not joined")
    return 0


if __name__ == "__main__":
    sys.exit(main())
