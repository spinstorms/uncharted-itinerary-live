#!/usr/bin/env python3
"""Which partners each of Oliver's Travelpayouts projects may link to (free Links API, one call per partner and project).
Saves data/travelpayouts-projects.json. Changes no link. Env: TRAVELPAYOUTS_API_TOKEN, TRAVELPAYOUTS_MARKER."""
import json, os, sys, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from travelpayouts_programs import SAMPLES, create
MORE = {
    "aviasales": "https://www.aviasales.com/search/LON1501BKK1", "airhelp": "https://www.airhelp.com/en-gb/", "compensair": "https://www.compensair.com/",
    "viator": "https://www.viator.com/searchResults/all?text=Reykjavik", "tiqets": "https://www.tiqets.com/en/", "tripadvisor": "https://www.tripadvisor.co.uk/Attractions",
    "yesim": "https://yesim.app/", "welcomepickups": "https://www.welcomepickups.com/", "gettransfer": "https://gettransfer.com/en", "discovercars": "https://www.discovercars.com/",
    "localrent": "https://localrent.com/en/", "economybookings": "https://www.economybookings.com/", "omio": "https://www.omio.co.uk/", "12go": "https://12go.asia/en",
    "kiwi": "https://www.kiwi.com/en/", "radicalstorage": "https://radicalstorage.com/", "ekta": "https://ektatraveling.com/", "hostelworld": "https://www.hostelworld.com/",
    "vrbo": "https://www.vrbo.com/", "searadar": "https://searadar.com/", "wegotrip": "https://wegotrip.com/", "gocity": "https://gocity.com/en", "traveloka": "https://www.traveloka.com/en-en/",
}
PROJECTS = {"uncharteditinerary": 604746, "live": 604747}
token, marker = os.environ["TRAVELPAYOUTS_API_TOKEN"].strip(), int(os.environ["TRAVELPAYOUTS_MARKER"].strip())
out = {}
for project, trs in PROJECTS.items():
    ok, no = {}, {}
    for key, url in {**SAMPLES, **MORE}.items():
        try:
            links = ((create(token, trs, marker, url).get("result") or {}).get("links")) or [{}]
            link = links[0]; partner = link.get("partner_url") or ""
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(partner).query))
            if link.get("code") == "success" and "tp.media" in partner: ok[key] = {"p": q.get("p"), "campaign_id": q.get("campaign_id")}
            else: no[key] = str(link.get("message") or link.get("code") or "not joined")[:160]
        except Exception as e:  # noqa: BLE001
            no[key] = str(e)[:160]
        time.sleep(0.4)
    out[project] = {"trs": trs, "ready": ok, "not": no}
    print(project, "ready:", json.dumps(ok), "\n  not:", no)
Path(__file__).resolve().parent.parent.joinpath("data", "travelpayouts-projects.json").write_text(json.dumps(out, indent=1) + "\n")
