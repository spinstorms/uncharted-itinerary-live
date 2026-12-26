#!/usr/bin/env python3
"""A year of prices for the hotels the price index had too little on (Oliver, 26 Dec 2026: "look for pricing for every hotel").

Free: the same live price lookup as the Monday job (35 hotels a request, Wednesday for two nights, two adults), once for
each week of the year. Works in parts (every 4th week each) so four small jobs can run side by side. A spread of hotels that
already have a full year is asked too: it shows how far the cheapest live room sits under the index's average price.
Hotel ids come from data/app-tables.json (no Supabase reads). Never prints the key.

  NUITEE_API_KEY=... python3 scripts/price_year_fill.py --part 0 --out fill-0.json [--max 3]
"""
from __future__ import annotations
import argparse, concurrent.futures, json, os
from datetime import date, timedelta
from pathlib import Path
from live_rate_policy import blocked_ids
from normalize_regions_and_prices import fetch_liteapi_batch

ROOT = Path(__file__).resolve().parent.parent
CONTROL = 175


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=0, help="only this many batches (a trial)")
    ap.add_argument("--new", action="store_true", help="only hotels with no live prices saved yet (just linked)")
    ap.add_argument("--gaps", action="store_true", help="only the empty weeks of hotels that have a chart, plus about six known weeks each to set the level")
    a = ap.parse_args()
    key = os.environ["NUITEE_API_KEY"]
    have = json.loads((ROOT / "data/price-year.json").read_text(encoding="utf-8"))["h"]
    skip = blocked_ids()
    fixes = json.loads((ROOT / "data/property-corrections.json").read_text(encoding="utf-8"))["properties"]
    checks = ROOT / "data/price-checks.json"
    asked = set(json.loads(checks.read_text(encoding="utf-8"))["hotels"]) if a.new and checks.exists() else set()
    missing: dict[str, list[str]] = {}
    control: dict[str, list[str]] = {}
    for p in json.loads((ROOT / "data/app-tables.json").read_text(encoding="utf-8"))["properties"]:
        fix = fixes.get(p["id"], {})
        nid = str((fix["nuitee_hotel_id"] if "nuitee_hotel_id" in fix else p.get("nuitee_hotel_id")) or "").strip()
        if nid and p["id"] not in skip and p["id"] not in asked:
            (control if p["id"] in have else missing).setdefault(nid, []).append(p["id"])
    every = max(1, len(control) // CONTROL)
    ids = missing if a.new else {**{k: control[k] for k in sorted(control)[::every][:CONTROL]}, **missing}
    nids = list(ids)
    if a.gaps:
        ids = {k: v for k, v in control.items() if any("--" in [have[s][i : i + 2] for i in range(0, 104, 2)] for s in v)}
        nids = list(ids)
    batches = [nids[i : i + 35] for i in range(0, len(nids), 35)][: a.max or None]
    first = date.fromisoformat(json.loads((ROOT / "data/price-year.json").read_text(encoding="utf-8"))["from"])

    def wanted(w: date) -> list[list[str]]:
        if not a.gaps:
            return batches
        n = (w - first).days // 7
        l = [k for j, k in enumerate(nids) if (j + n) % 8 == 0 or any(have[s][n * 2 : n * 2 + 2] in ("--", "") for s in ids[k])]
        return [l[i : i + 35] for i in range(0, len(l), 35)][: a.max or None]

    today = date.today()
    start = today - timedelta(days=today.weekday())
    weeks = [start + timedelta(days=7 * n) for n in range(1, 52) if n % 4 == a.part]
    print(f"{len(missing)} hotels without a year, {len(batches)} batches, {len(weeks)} weeks", flush=True)
    out: dict[str, dict[str, list]] = {}
    for w in weeks:
        ci = (w + timedelta(days=2)).isoformat()
        co = (w + timedelta(days=4)).isoformat()
        got = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            for r in ex.map(lambda b: fetch_liteapi_batch(b, ci, co, key), wanted(w)):
                for nid, price in r.items():
                    for slug in ids.get(nid, []):
                        out.setdefault(slug, {})[w.isoformat()] = [price, today.isoformat()]
                        got += 1
        # saved after every week, so a stopped job loses nothing
        Path(a.out).write_text(json.dumps({"hotels": out}, separators=(",", ":")), encoding="utf-8")
        print(f"week of {w}: {got} hotels with a price", flush=True)


if __name__ == "__main__":
    main()
