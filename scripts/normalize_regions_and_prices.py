#!/usr/bin/env python3
"""
StayOdds Macro-Region Consolidation & Batched Indicative Price Snapshot Pipeline
1. Consolidates fragmented Supabase `properties.region` strings into 8 clean,
   mutually exclusive macro regions:
     - Europe
     - Asia
     - Maldives & Indian Ocean
     - Australia & Pacific
     - Americas
     - Caribbean & Mexico
     - Middle East
     - Africa
2. Queries LiteAPI (/v3.0/hotels/rates) in batches of 40 hotelIds across all
   properties with a mapped `nuitee_hotel_id` for a fixed benchmark 2-night
   window (+45 days out, 2 adults, GBP) and writes `data/price-snapshots.json`
   so directory/compare cards can display indicative "From £X/nt" pricing with
   ZERO per-pageview API calls.

Flags:
  --regions-only   Only normalize regions in Supabase
  --prices-only    Only refresh data/price-snapshots.json (used by weekly GitHub Action)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

COUNTRY_TO_MACRO_REGION: dict[str, str] = {
    # Maldives & Indian Ocean
    "Maldives": "Maldives & Indian Ocean",
    "Seychelles": "Maldives & Indian Ocean",
    "Mauritius": "Maldives & Indian Ocean",
    "Madagascar": "Maldives & Indian Ocean",
    "Sri Lanka": "Asia",
    # Australia & Pacific
    "Australia": "Australia & Pacific",
    "New Zealand": "Australia & Pacific",
    "French Polynesia": "Australia & Pacific",
    "Fiji": "Australia & Pacific",
    "Cook Islands": "Australia & Pacific",
    # Caribbean & Mexico
    "Mexico": "Caribbean & Mexico",
    "Dominican Republic": "Caribbean & Mexico",
    "Antigua and Barbuda": "Caribbean & Mexico",
    "Saint Lucia": "Caribbean & Mexico",
    "St. Lucia": "Caribbean & Mexico",
    "Turks and Caicos Islands": "Caribbean & Mexico",
    "Turks & Caicos": "Caribbean & Mexico",
    "Romania": "Europe", "Bulgaria": "Europe", "Serbia": "Europe", "Latvia": "Europe", "Lithuania": "Europe",
    "Estonia": "Europe", "Slovenia": "Europe", "Slovakia": "Europe", "Luxembourg": "Europe", "Liechtenstein": "Europe",
    "Andorra": "Europe", "Jersey": "Europe", "Russia": "Europe", "Georgia": "Europe", "Armenia": "Europe", "Azerbaijan": "Europe",
    "Nepal": "Asia", "Myanmar": "Asia", "Uzbekistan": "Asia", "Kazakhstan": "Asia", "Mongolia": "Asia",
    "Tunisia": "Africa", "Benin": "Africa", "Honduras": "Americas", "Guatemala": "Americas",
    "Saint Martin": "Caribbean & Mexico", "Bonaire": "Caribbean & Mexico", "Cuba": "Caribbean & Mexico",
    "Jamaica": "Caribbean & Mexico",
    "Saint Barthélemy": "Caribbean & Mexico",
    "St. Barths": "Caribbean & Mexico",
    "St Barths": "Caribbean & Mexico",
    "United States": "Americas",
    "USA": "Americas",
    "Canada": "Americas",
    "Bahamas": "Caribbean & Mexico",
    "The Bahamas": "Caribbean & Mexico",
    "Barbados": "Caribbean & Mexico",
    "Anguilla": "Caribbean & Mexico",
    "Saint Barthélemy": "Caribbean & Mexico",
    "St. Barths": "Caribbean & Mexico",
    "British Virgin Islands": "Caribbean & Mexico",
    "Cayman Islands": "Caribbean & Mexico",
    "Puerto Rico": "Caribbean & Mexico",
    "Grenada": "Caribbean & Mexico",
    "Dominica": "Caribbean & Mexico",
    "Aruba": "Caribbean & Mexico",
    "Curaçao": "Caribbean & Mexico",
    "Saint Kitts and Nevis": "Caribbean & Mexico",
    "Saint Vincent and the Grenadines": "Caribbean & Mexico",
    "Bermuda": "Caribbean & Mexico",
    "US Virgin Islands": "Caribbean & Mexico",
    "U.S. Virgin Islands": "Caribbean & Mexico",
    "Trinidad and Tobago": "Caribbean & Mexico",
    "Martinique": "Caribbean & Mexico",
    "Guadeloupe": "Caribbean & Mexico",
    "Saint Martin": "Caribbean & Mexico",
    "Sint Maarten": "Caribbean & Mexico",
    "Bonaire": "Caribbean & Mexico",
    "Cuba": "Caribbean & Mexico",
    # Americas
    "United States": "Americas",
    "USA": "Americas",
    "Canada": "Americas",
    "Costa Rica": "Americas",
    "Brazil": "Americas",
    "Argentina": "Americas",
    "Chile": "Americas",
    "Peru": "Americas",
    "Colombia": "Americas",
    "Ecuador": "Americas",
    "Panama": "Americas",
    "Belize": "Americas",
    "Nicaragua": "Americas",
    "Uruguay": "Americas",
    # Middle East
    "United Arab Emirates": "Middle East",
    "UAE": "Middle East",
    "Oman": "Middle East",
    "Qatar": "Middle East",
    "Kuwait": "Middle East",
    "Saudi Arabia": "Middle East",
    "Jordan": "Middle East",
    "Bahrain": "Middle East",
    "Israel": "Middle East",
    # Africa
    "Egypt": "Africa",
    "South Africa": "Africa",
    "Morocco": "Africa",
    "Kenya": "Africa",
    "Ivory Coast": "Africa",
    "Senegal": "Africa",
    "Tanzania": "Africa",
    "Rwanda": "Africa",
    "Botswana": "Africa",
    "Namibia": "Africa",
    "Zambia": "Africa",
    "Zimbabwe": "Africa",
    "Mozambique": "Africa",
    # Asia
    "Japan": "Asia",
    "Indonesia": "Asia",
    "Thailand": "Asia",
    "India": "Asia",
    "Vietnam": "Asia",
    "Singapore": "Asia",
    "Malaysia": "Asia",
    "Hong Kong": "Asia",
    "China": "Asia",
    "South Korea": "Asia",
    "Taiwan": "Asia",
    "Cambodia": "Asia",
    "Laos": "Asia",
    "Philippines": "Asia",
    "Bhutan": "Asia",
    "Nepal": "Asia",
    "Macau": "Asia",
    # Europe
    "Italy": "Europe",
    "United Kingdom": "Europe",
    "UK": "Europe",
    "Greece": "Europe",
    "France": "Europe",
    "Spain": "Europe",
    "Turkey": "Europe",
    "Switzerland": "Europe",
    "Portugal": "Europe",
    "Austria": "Europe",
    "Germany": "Europe",
    "Ireland": "Europe",
    "Croatia": "Europe",
    "Netherlands": "Europe",
    "Norway": "Europe",
    "Denmark": "Europe",
    "Sweden": "Europe",
    "Iceland": "Europe",
    "Monaco": "Europe",
    "Czech Republic": "Europe",
    "Czechia": "Europe",
    "Hungary": "Europe",
    "Montenegro": "Europe",
    "Cyprus": "Europe",
    "Malta": "Europe",
    "Belgium": "Europe",
    "Finland": "Europe",
}


def load_env_local() -> None:
    env_path = ROOT / ".env.local"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def sb_request(sb_url: str, sb_key: str, method: str, path: str, body: Any = None, extra_headers: dict[str, str] | None = None) -> Any:
    headers = {
        "apikey": sb_key,
        "Authorization": f"Bearer {sb_key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{sb_url}/rest/v1/{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None


def sb_get_all(sb_url: str, sb_key: str, table: str, select: str = "*") -> list[dict[str, Any]]:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_stayodds_site import sb_get_all as _cached  # reuses .sb-cache when the table hasn't changed (free egress)
    return _cached(sb_url, sb_key, table, select)


def resolve_macro_region(country: str, existing_region: str) -> str:
    c = (country or "").strip()
    if c in COUNTRY_TO_MACRO_REGION:
        return COUNTRY_TO_MACRO_REGION[c]
    r = (existing_region or "").lower()
    if "maldives" in r or "indian ocean" in r:
        return "Maldives & Indian Ocean"
    if "caribbean" in r or "mexico" in r:
        return "Caribbean & Mexico"
    if "australia" in r or "pacific" in r or "bora" in r:
        return "Australia & Pacific"
    if "europe" in r:
        return "Europe"
    if "middle east" in r:
        return "Middle East"
    if "africa" in r:
        return "Africa"
    if "america" in r:
        return "Americas"
    return "Asia"


def normalize_regions(sb_url: str, sb_key: str, props: list[dict[str, Any]]) -> None:
    changes: list[tuple[str, str, str]] = []
    counts: dict[str, int] = {}
    for p in props:
        old_r = (p.get("region") or "").strip()
        new_r = resolve_macro_region(p.get("country") or "", old_r)
        counts[new_r] = counts.get(new_r, 0) + 1
        if new_r != old_r:
            changes.append((p["id"], old_r, new_r))

    print(f"Macro-region distribution across {len(props)} properties:")
    for k, v in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print(f"Updating {len(changes)} properties in Supabase...")

    by_new_region: dict[str, list[str]] = {}
    for pid, _, new_r in changes:
        by_new_region.setdefault(new_r, []).append(pid)

    for new_r, pids in by_new_region.items():
        for i in range(0, len(pids), 60):
            chunk = pids[i : i + 60]
            in_clause = ",".join(chunk)
            sb_request(
                sb_url,
                sb_key,
                "PATCH",
                f"properties?id=in.({urllib.parse.quote(in_clause, safe=',')})",
                body={"region": new_r},
                extra_headers={"Prefer": "return=minimal"},
            )
    print(f"Normalized {len(changes)} region records cleanly!")


def fetch_liteapi_batch(hotel_ids: list[str], checkin: str, checkout: str, api_key: str, nights: int = 2) -> dict[str, int]:
    payload = json.dumps(
        {
            "hotelIds": hotel_ids,
            "checkin": checkin,
            "checkout": checkout,
            "currency": "GBP",
            "guestNationality": "GB",
            "occupancies": [{"adults": 2}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.liteapi.travel/v3.0/hotels/rates",
        data=payload,
        headers={
            "X-API-Key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    out: dict[str, int] = {}
    import time as _time
    data = None
    # LiteAPI answers 429 when called too fast: wait and try again (Dec 2026: 46 of 100 batches were lost this way)
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                _time.sleep(3 * (attempt + 1))
                continue
            print(f"  Batch warning ({len(hotel_ids)} ids): {e}")
            return out
        except Exception as e:
            if attempt < 5:
                _time.sleep(3 * (attempt + 1))
                continue
            print(f"  Batch warning ({len(hotel_ids)} ids): {e}")
            return out
    try:
        for row in (data or {}).get("data") or []:
            hid = str(row.get("hotelId") or "")
            if not hid:
                continue
            totals: list[float] = []
            for rt in row.get("roomTypes") or []:
                amt = (rt.get("offerRetailRate") or {}).get("amount")
                if amt is not None:
                    try:
                        val = float(amt)
                        if val > 40:
                            totals.append(val)
                    except Exception:
                        pass
            if totals:
                # a two-night stay unless told otherwise -> indicative nightly rate rounded to nearest £5
                per_night = min(totals) / nights
                rounded = max(50, int(round(per_night / 5.0) * 5))
                out[hid] = rounded
    except Exception as e:
        print(f"  Batch warning ({len(hotel_ids)} ids): {e}")
    return out


def far_days(today: date) -> int:
    """This Monday's far sample date: weeks 18 to 50 ahead, five weeks on each time, so 33 Mondays cover them all."""
    return 7 * (18 + (today.toordinal() // 7) * 5 % 33) + 1


def near_prices(seen: dict[str, list], last: dict[str, Any], today: date) -> list[int]:
    """Prices for stays 2 weeks to 4 months ahead that were checked in the last 5 weeks."""
    since = (today - timedelta(days=35)).isoformat()
    lo, hi = (today + timedelta(days=14)).isoformat(), (today + timedelta(days=125)).isoformat()
    out = [p for k, (p, at) in seen.items() if lo <= k <= hi and at >= since]
    # the first weeks: last time's middle price still counts as one of the three
    if len(out) < 3 and last.get("nightlyGbp") and last.get("checkedAt", "") >= since and last.get("checkedAt") != today.isoformat() and lo <= str(last.get("sampleCheckin")) <= hi:
        out.append(last["nightlyGbp"])
    return out


def sync_price_snapshots(props: list[dict[str, Any]], nuitee_key: str) -> None:
    # Skip hotels blocked in data/live-rate-coverage.json (official-site-only brands etc.): no point pricing them.
    from live_rate_policy import blocked_ids

    skip = blocked_ids()
    mapped = [
        (p["id"], str(p["nuitee_hotel_id"]).strip()) for p in props if p.get("nuitee_hotel_id") and p["id"] not in skip
    ]
    id_by_nuitee: dict[str, list[str]] = {}
    for slug, nid in mapped:
        id_by_nuitee.setdefault(nid, []).append(slug)

    unique_nids = list(id_by_nuitee.keys())
    # Benchmark window: 45 days out, 2 nights (mid-range indicative rate)
    ci_date = date.today() + timedelta(days=45)
    co_date = ci_date + timedelta(days=2)
    ci, co = ci_date.isoformat(), co_date.isoformat()

    batches = [unique_nids[i : i + 35] for i in range(0, len(unique_nids), 35)]
    print(f"Fetching indicative GBP nightly snapshots for {len(unique_nids)} LiteAPI hotels ({len(batches)} batches, {ci} -> {co})...")

    # Three sample dates a week, the same number of lookups as always (Oliver, 25 Dec 2026: the free way to keep "A year of
    # prices" fresh). Two are near (about 1 and 2 months out) and set the "From" price; the third walks round the rest of
    # the year, a different week every Monday. Every price seen is kept in data/price-checks.json.
    import statistics as _st
    today = date.today()
    checks_path = ROOT / "data" / "price-checks.json"
    try:
        checks: dict[str, dict[str, list]] = json.loads(checks_path.read_text(encoding="utf-8"))["hotels"]
    except FileNotFoundError:
        checks = {}

    def keep(nid: str, checkin: str, price: int) -> None:
        d = date.fromisoformat(checkin)
        for slug in id_by_nuitee.get(nid, []):
            checks.setdefault(slug, {})[(d - timedelta(days=d.weekday())).isoformat()] = [price, today.isoformat()]

    far = far_days(today)
    far_rates: dict[str, int] = {}
    for days in (30, 60, far):
        w_ci = (today + timedelta(days=days)).isoformat()
        w_co = (today + timedelta(days=days + 2)).isoformat()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            futs = [ex.submit(fetch_liteapi_batch, b, w_ci, w_co, nuitee_key) for b in batches]
            for f in concurrent.futures.as_completed(futs):
                for k, v in f.result().items():
                    keep(k, w_ci, v)
                    if days == far:
                        far_rates[k] = v
    try:
        last = json.loads((ROOT / "data" / "price-snapshots.json").read_text(encoding="utf-8")).get("prices") or {}
    except Exception:
        last = {}
    # the "From" price: the middle of the prices seen in the last 5 weeks for stays 2 weeks to 4 months ahead
    nid_rates: dict[str, int] = {}
    for nid, slugs in id_by_nuitee.items():
        near = near_prices(checks.get(slugs[0]) or {}, last.get(slugs[0]) or {}, today)
        if near:
            nid_rates[nid] = int(round(_st.median(near) / 5.0) * 5)

    # Retry misses once with a 75-day window (catches seasonal closures / sold-out weekends)
    misses = [nid for nid in unique_nids if nid not in nid_rates]
    if misses:
        ci2 = (date.today() + timedelta(days=75)).isoformat()
        co2 = (date.today() + timedelta(days=77)).isoformat()
        retry_batches = [misses[i : i + 35] for i in range(0, len(misses), 35)]
        print(f"Retrying {len(misses)} seasonal/unavailable hotels on secondary window ({ci2} -> {co2})...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            futs = [ex.submit(fetch_liteapi_batch, b, ci2, co2, nuitee_key) for b in retry_batches]
            for f in concurrent.futures.as_completed(futs):
                for k, v in f.result().items():
                    keep(k, ci2, v)
                    nid_rates.setdefault(k, v)

    # Summer-only hotels (Greek islands, the Med, Alpine summer lodges) have no rooms in winter: try next
    # summer's dates for anything still unpriced, so they get a price before they reopen
    misses = [nid for nid in unique_nids if nid not in nid_rates]
    summer_from: dict[str, str] = {}
    far_ci = (today + timedelta(days=far)).isoformat()
    for nid in misses:
        if nid in far_rates:  # this week's far date already has a price: no need to ask again
            nid_rates[nid] = far_rates[nid]
            summer_from[nid] = far_ci
    misses = [nid for nid in misses if nid not in nid_rates]
    if misses:
        yr = date.today().year + (1 if date.today().month >= 8 else 0)
        for ci_s in (f"{yr}-06-20", f"{yr}-07-25", f"{yr}-09-10"):
            todo = [n for n in misses if n not in nid_rates]
            if not todo:
                break
            co_s = (date.fromisoformat(ci_s) + timedelta(days=2)).isoformat()
            print(f"Trying {len(todo)} unpriced hotels on summer dates ({ci_s} -> {co_s})...")
            sb = [todo[i : i + 35] for i in range(0, len(todo), 35)]
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                futs = [ex.submit(fetch_liteapi_batch, b, ci_s, co_s, nuitee_key) for b in sb]
                for f in concurrent.futures.as_completed(futs):
                    for k, v in f.result().items():
                        keep(k, ci_s, v)
                        if k not in nid_rates:
                            nid_rates[k] = v
                            summer_from[k] = ci_s

    now_iso = datetime.now(timezone.utc).isoformat()
    snapshots: dict[str, dict[str, Any]] = {}
    for nid, rate_gbp in nid_rates.items():
        for slug in id_by_nuitee.get(nid, []):
            snapshots[slug] = {
                "nightlyGbp": rate_gbp,
                "label": f"From £{rate_gbp:,}/nt",
                "currency": "GBP",
                "source": ("LiteAPI indicative price, later dates (closed or full in the next few months)" if nid in summer_from
                           else "LiteAPI indicative price (middle of the sample dates with a room)"),
                "sampleCheckin": summer_from.get(nid, ci),
                "checkedAt": now_iso[:10],
            }

    out_path = ROOT / "data" / "price-snapshots.json"
    # a hotel with no room on this run's sample dates keeps its last price for up to 5 weeks (same LiteAPI link),
    # so it doesn't drop out of the price charts for a week because one date was full
    try:
        prev = json.loads(out_path.read_text(encoding="utf-8")).get("prices") or {}
    except Exception:
        prev = {}
    linked = {slug for slugs in id_by_nuitee.values() for slug in slugs}
    cutoff = (date.today() - timedelta(days=35)).isoformat()
    kept = 0
    for slug, snap in prev.items():
        if slug not in snapshots and slug in linked and str(snap.get("checkedAt") or "") >= cutoff:
            snapshots[slug] = snap
            kept += 1
    print(f"Kept {kept} recent prices for hotels with no room on this run's dates")
    out_path.write_text(
        json.dumps(
            {
                "updatedAt": now_iso,
                "currency": "GBP",
                "benchmarkWindow": f"{ci} to {co}",
                "totalMapped": len(unique_nids),
                "totalPriced": len(snapshots),
                "prices": snapshots,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    old = (today - timedelta(days=400)).isoformat()
    lines = []
    for slug in sorted(checks):
        w = {k: v for k, v in sorted(checks[slug].items()) if k >= old}
        if w and slug in linked:
            lines.append(f"{json.dumps(slug)}:{json.dumps(w, separators=(',', ':'))}")
    checks_path.write_text('{"hotels":{\n' + ",\n".join(lines) + "\n}}\n", encoding="utf-8")
    from price_year_build import write_publish

    write_publish()
    print(f"Saved {len(snapshots)}/{len(unique_nids)} indicative nightly price snapshots -> {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--regions-only", action="store_true")
    parser.add_argument("--prices-only", action="store_true")
    args = parser.parse_args()

    load_env_local()
    sb_url = os.environ["SUPABASE_URL"].rstrip("/")
    sb_key = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_PUBLISHABLE_KEY") or ""
    nuitee_key = os.environ.get("NUITEE_API_KEY", "")

    props = sb_get_all(sb_url, sb_key, "properties", "id,country,region,nuitee_hotel_id")
    if not args.prices_only:
        normalize_regions(sb_url, sb_key, props)
    if not args.regions_only and nuitee_key:
        # hand corrections win (data/property-corrections.json): links found by match_liteapi_missing.py, and
        # links set to null because they were another hotel
        try:
            corr = json.loads((Path(__file__).resolve().parent.parent / "data" / "property-corrections.json").read_text(encoding="utf-8"))
        except Exception:
            corr = {}
        fix = {k: v["nuitee_hotel_id"] for k, v in (corr.get("properties") or {}).items() if "nuitee_hotel_id" in v}
        props = [{**p, "nuitee_hotel_id": fix[p["id"]]} if p.get("id") in fix else p for p in props]
        sync_price_snapshots(props, nuitee_key)


if __name__ == "__main__":
    main()
