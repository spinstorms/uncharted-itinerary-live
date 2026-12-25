#!/usr/bin/env python3
"""A year of prices for every hotel (Oliver, 25 Dec 2026: yes to about $4 in total for one full run).

Nuitee's price index (beta, GET /v3.0/prices/hotels) gives each hotel's average price a night in USD for every day of the
next year, 50 hotels a request, at most 10 requests a minute. IT COSTS MONEY PER REQUEST ($0.02 to $0.05), so:
  * --mode trial sends ONE request; --mode all refuses to send more than MAX_REQUESTS in total, whatever happens;
  * a request is only sent again when the service said "too fast" (429); any other error stops the run;
  * what came back is saved after every request, so nothing paid for is lost.
Hotel ids come from data/app-tables.json (no Supabase reads). Never prints the key.
"""
from __future__ import annotations
import argparse, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from live_rate_policy import blocked_ids

ROOT = Path(__file__).resolve().parent.parent
MAX_REQUESTS = 80
FIRST = ["ritz-carlton-kyoto", "capella-bangkok", "bulgari-resort-bali", "w-maldives", "park-hyatt-kyoto", "four-seasons-kyoto"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["trial", "all"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    skip = blocked_ids()
    ids: dict[str, list[str]] = {}
    props = json.loads((ROOT / "data/app-tables.json").read_text(encoding="utf-8"))["properties"]
    # the trial takes the example hotels first, then an even spread across the list
    first = [p for p in props if p["id"] in FIRST]
    rest = [p for p in props if p["id"] not in FIRST]
    if a.mode == "trial":
        rest = rest[:: max(1, len(rest) // 70)]
    for p in first + rest:
        nid = str(p.get("nuitee_hotel_id") or "").strip()
        if nid and p["id"] not in skip:
            ids.setdefault(nid, []).append(p["id"])
    nids = list(ids)
    batches = [nids[i : i + 50] for i in range(0, len(nids), 50)][: 1 if a.mode == "trial" else None]
    print(f"{len(nids)} hotels, {len(batches)} requests")
    if len(batches) > MAX_REQUESTS:
        sys.exit("more requests than allowed: nothing sent")
    out: dict[str, dict[str, float]] = {}
    sent = 0
    for n, b in enumerate(batches):
        for _ in range(3):
            if sent >= MAX_REQUESTS:
                sys.exit(f"stopped at {sent} requests")
            sent += 1
            req = urllib.request.Request(
                "https://api.liteapi.travel/v3.0/prices/hotels?hotelIds=" + urllib.parse.quote(",".join(b), safe=","),
                headers={"X-API-Key": os.environ["NUITEE_API_KEY"], "Accept": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")[:300]
                if e.code != 429:
                    sys.exit(f"request {n + 1}: {e.code} {body} (sent {sent})")
                time.sleep(min(120, int(e.headers.get("Retry-After") or 60)))
        else:
            sys.exit(f"request {n + 1}: too fast three times (sent {sent})")
        for row in data.get("data") or []:
            days = {p["day"]: p["avgPriceUsd"] for p in row.get("prices") or [] if p.get("avgPriceUsd")}
            for slug in ids.get(str(row.get("hotelId")), []):
                out[slug] = days
        Path(a.out).write_text(json.dumps(out), encoding="utf-8")
        got = sum(1 for nid in b for s in ids[nid][:1] if out.get(s))
        print(f"request {n + 1}/{len(batches)}: {got} of {len(b)} hotels have prices")
        if n + 1 < len(batches):
            time.sleep(6.5)
    print(f"done: {sent} requests sent, {sum(1 for v in out.values() if v)} hotels with prices")


main()
