#!/usr/bin/env python3
"""Print LiteAPI hotel name and every room/rate for given hotel ids (read-only, free).
Usage: probe_rates.py [--checkin YYYY-MM-DD] [--nights N] ID [ID...]
Shows what each offer includes: total, taxes and fees (included or paid at the hotel), board, refundability,
and LiteAPI's suggested selling price, so the app's live price can be checked against a direct booking."""
import json, os, sys, urllib.request, urllib.parse
from datetime import date, timedelta
K = os.environ["NUITEE_API_KEY"]
H = {"X-API-Key": K, "Accept": "application/json", "Content-Type": "application/json"}
def call(u, b=None):
    r = urllib.request.Request(u, data=json.dumps(b).encode() if b else None, headers=H, method="POST" if b else "GET")
    with urllib.request.urlopen(r, timeout=40) as x:
        return json.loads(x.read().decode())
args = sys.argv[1:]
ci = date.today() + timedelta(days=60)
nights = 2
if "--checkin" in args:
    i = args.index("--checkin"); v = args[i + 1]; del args[i:i + 2]
    if v: ci = date.fromisoformat(v)
if "--nights" in args:
    i = args.index("--nights"); v = args[i + 1]; del args[i:i + 2]
    if v: nights = int(v)
co = ci + timedelta(days=nights)
for hid in args:
    info = call("https://api.liteapi.travel/v3.0/data/hotel?" + urllib.parse.urlencode({"hotelId": hid})).get("data") or {}
    print(f"== {hid}: {info.get('name')} | {info.get('address')} {info.get('city')} {info.get('country')} | stars {info.get('starRating')}")
    print(f"   dates {ci} -> {co} ({nights} nights), 2 adults, GBP")
    d = call("https://api.liteapi.travel/v3.0/hotels/rates", {"hotelIds": [hid], "checkin": ci.isoformat(), "checkout": co.isoformat(), "currency": "GBP", "guestNationality": "GB", "occupancies": [{"adults": 2}]})
    for row in d.get("data") or []:
        rts = row.get("roomTypes") or []
        print(f"   {len(rts)} offers")
        for rt in sorted(rts, key=lambda r: float((r.get('offerRetailRate') or {}).get('amount') or 9e9))[:15]:
            r0 = (rt.get("rates") or [{}])[0]
            rr = r0.get("retailRate") or {}
            tot = (rr.get("total") or [{}])[0].get("amount")
            ssp = (rr.get("suggestedSellingPrice") or [{}])[0].get("amount") if isinstance(rr.get("suggestedSellingPrice"), list) else rr.get("suggestedSellingPrice")
            taxes = [(t.get("description"), t.get("amount"), t.get("currency"), "incl" if t.get("included") else "EXCL (pay at hotel)") for t in (rr.get("taxesAndFees") or [])]
            ref = (r0.get("cancellationPolicies") or {}).get("refundableTag")
            print(f"   offer {(rt.get('offerRetailRate') or {}).get('amount')} | rate total {tot} | ssp {ssp} | {r0.get('name')} | board {r0.get('boardName')} | {ref} | taxes {taxes}")
    sys.stdout.flush()
