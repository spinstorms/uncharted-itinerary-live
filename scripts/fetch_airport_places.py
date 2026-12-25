#!/usr/bin/env python3
"""What's inside the big airports: lounges, coffee, food, bars, shops and services, with the terminal and nearest gate.

From OpenStreetMap (ODbL, "© OpenStreetMap contributors" is shown wherever this appears) through the free Overpass API.
Raw answers are kept in the folder given as the first argument, so a second run only asks for what is missing.
Usage: python3 scripts/fetch_airport_places.py <cache folder> [IATA ...]
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

MAJOR = """LHR LGW STN LTN LCY MAN BHX EDI GLA BRS NCL LPL DUB BFS CDG ORY NCE LYS AMS BRU FRA MUC BER DUS HAM ZRH GVA VIE CPH ARN OSL
TOS HEL KEF WAW KRK PRG BUD OTP ATH SKG HER MAD BCN PMI AGP ALC TFS LPA LIS OPO FAO FCO MXP LIN VCE NAP CTA OLB MLA IST SAW AYT ADB DXB AUH DOH
JED RUH MCT BAH KWI AMM TLV CAI HRG SSH RAK CMN CPT JNB NBO ADD MRU SEZ ZNZ DEL BOM BLR MAA HYD COK GOI CMB MLE KTM DAC BKK DMK HKT USM KBV CNX SIN KUL PEN LGK
DPS CGK SUB LOP LBJ SGN HAN DAD PNH SAI REP MNL CEB HKG MFM TPE KHH PEK PKX PVG SHA CAN SZX CTU HND NRT KIX ITM NGO FUK CTS OKA ICN GMP CJU
SYD MEL BNE PER ADL CNS OOL AKL CHC ZQN WLG NAN PPT JFK EWR LGA BOS PHL IAD DCA BWI ATL MIA FLL MCO TPA CLT ORD MDW DTW MSP DFW IAH AUS DEN SLC LAS PHX
LAX SAN SFO SJC OAK SEA PDX HNL OGG KOA LIH ANC YYZ YVR YUL YYC CUN MEX SJD PVR GDL NAS PUJ SDQ MBJ BGI ANU UVF SJU AUA CUR GRU GIG EZE SCL LIM BOG CTG UIO PTY SJO""".split()

Q = """[out:json][timeout:50];area["iata"="%s"]["aeroway"="aerodrome"]->.a;(
nwr(area.a)["amenity"~"^(cafe|restaurant|fast_food|bar|pub|pharmacy|atm|bureau_de_change|place_of_worship|prayer_room|lounge|ice_cream|food_court|shower|toilets|drinking_water|left_luggage|luggage_locker|car_rental|taxi|nursery|clinic|doctors|spa)$"]["name"];
nwr(area.a)["amenity"~"^(prayer_room|shower|drinking_water|atm|bureau_de_change|place_of_worship|left_luggage|luggage_locker|lounge)$"];
nwr(area.a)["shop"]["name"];nwr(area.a)["lounge"]["name"];nwr(area.a)["aeroway"~"lounge"]["name"];nwr(area.a)["name"~"lounge",i];nwr(area.a)["tourism"="hotel"]["name"];
);out tags center;nwr(area.a)["aeroway"="terminal"];out geom;node(area.a)["aeroway"="gate"]["ref"];out tags center;"""


def main() -> int:
    cache = Path(sys.argv[1])
    cache.mkdir(parents=True, exist_ok=True)
    codes = sys.argv[2:] or MAJOR
    # twice round: the free server is often busy, so whatever it refused is asked for again at the end
    for c in codes * 2:
        out = cache / f"{c}.json"
        if out.exists():
            continue
        for wait in (0, 8, 25):
            time.sleep(wait)
            try:
                req = urllib.request.Request("https://overpass-api.de/api/interpreter", headers={"User-Agent": "airport-places/1.0"},
                                             data=urllib.parse.urlencode({"data": Q % c}).encode())
                d = json.load(urllib.request.urlopen(req, timeout=60))
                if d.get("remark"):
                    raise RuntimeError(d["remark"])
                out.write_text(json.dumps(d["elements"], ensure_ascii=False), encoding="utf-8")
                print(c, len(d["elements"]), flush=True)
                break
            except Exception as e:  # noqa: BLE001
                print(c, "retry", str(e)[:80], flush=True)
        time.sleep(1.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
