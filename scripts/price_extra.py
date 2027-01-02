#!/usr/bin/env python3
"""A "From £" price for hotels the weekly LiteAPI sample (data/price-snapshots.json) has nothing for (Oliver, 1 Jan 2027:
"There is no excuse to have missing hotel pricing"). In this order:
  1. the middle of the weeks the daily search found (data/price-checks.json LiteAPI, data/price-partner-weeks.json WhataHotel!)
  2. a price read in the browser (data/booking-prices.json: Booking.com, or the hotel's own website when it says so), 60 days
Used by build_stayodds_site.py. Run on its own it puts them into the built data files, with no full rebuild:
  python3 scripts/price_extra.py"""
from __future__ import annotations
import json, statistics as st
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
_c: dict = {}


def _load(n: str, k: str) -> dict:
    if n not in _c:
        p = DATA / n
        _c[n] = (json.loads(p.read_text(encoding="utf-8")).get(k) or {}) if p.exists() else {}
    return _c[n]


def no_placeholder(weeks: dict) -> dict:
    """Without a figure a hotel types in when it is not selling: the same price five weeks or more, four times the usual one
    (Marriott Riyadh, 1 Jan 2027: about £200 in winter, then £1,765 every week until November)."""
    vals = [c[0] for c in weeks.values()]
    for v in {v for v in vals if vals.count(v) >= 5}:
        rest = [x for x in vals if x != v]
        low = [x for x in vals if x < v]  # later in the year the false figures outnumber the real ones: look at the cheaper weeks alone
        if (len(rest) >= 5 and v >= 4 * st.median(rest)) or (len(low) >= 15 and v >= 7 * st.median(low)):
            weeks = {w: c for w, c in weeks.items() if c[0] < v}
    return weeks


def extra(pid: str, skip: tuple = ()) -> dict | None:
    """skip: sources not to trust for this hotel ("LiteAPI", "WhataHotel!"), so that the next one is used instead of none."""
    from price_year_build import WRONG_HOTEL
    if pid in WRONG_HOTEL:
        return None
    today = date.today()
    row = lambda v, src, ci, at: {"nightlyGbp": int(v), "label": f"From £{int(v):,}/nt", "currency": "GBP", "source": src, "sampleCheckin": ci, "checkedAt": at}
    live = {w: c for w, c in (_load("price-checks.json", "hotels").get(pid) or {}).items() if w >= str(today) and c[1] >= str(today - timedelta(60))}
    live = no_placeholder(live)
    if live and "LiteAPI" not in skip:
        mid = st.median_low([c[0] for c in live.values()])
        w, c = next((w, c) for w, c in sorted(live.items()) if c[0] == mid)
        return row(mid, "LiteAPI indicative price (middle of the weeks with a room)", str(date.fromisoformat(w) + timedelta(2)), max(c[1] for c in live.values()))
    part = {w: v for w, v in (_load("price-partner-weeks.json", "hotels").get(pid) or {}).items() if w >= str(today)}
    if part and "WhataHotel!" not in skip:
        mid = st.median_low(list(part.values()))
        return row(round(mid / 5) * 5, "WhataHotel! indicative price (middle of the weeks with a room)", str(date.fromisoformat(next(w for w, v in sorted(part.items()) if v == mid)) + timedelta(2)), str(today))
    b = _load("booking-prices.json", "prices").get(pid)
    if b and b.get("nightlyGbp") and str(b.get("checkedAt") or "") >= str(today - timedelta(60)):
        return row(b["nightlyGbp"], b.get("source") or "Booking.com price for one night, 2 adults", b.get("checkin"), b["checkedAt"])
    return None


def main() -> None:
    from live_rate_policy import blocked_ids
    shut, n = blocked_ids(), 0
    for f in ("stayodds-directory.json", "stayodds-index.json", "stayodds-visited.json"):
        p = DATA / f
        raw = p.read_text(encoding="utf-8")
        d = json.loads(raw)
        sep = next((s for s in ({"separators": (",", ":")}, {}, {"indent": 2}) if json.dumps(d, ensure_ascii=False, **s) == raw.rstrip("\n")), None)
        if sep is None:
            raise SystemExit(f"{f}: cannot be written back exactly as it is")
        k = 0
        for h in d["hotels"]:
            if (h.get("priceSnapshot") or {}).get("nightlyGbp"):
                continue
            x = extra(h["id"], ("LiteAPI", "WhataHotel!") if h["id"] in shut else ())
            if x:
                h["priceSnapshot"] = x if f != "stayodds-index.json" else {a: x[a] for a in ("nightlyGbp", "label", "checkedAt")}
                k += 1
        if k:
            p.write_text(json.dumps(d, ensure_ascii=False, **sep) + raw[len(raw.rstrip("\n")):], encoding="utf-8")
        print(f, k, "prices added;", sum(1 for h in d["hotels"] if not (h.get("priceSnapshot") or {}).get("nightlyGbp")), "still without")
    from bump_data_version import bump
    bump()  # or phones keep the list they have


if __name__ == "__main__":
    main()
