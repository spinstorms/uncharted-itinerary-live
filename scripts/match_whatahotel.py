#!/usr/bin/env python3
"""Match WhataHotel! hotel IDs (their hotels.xlsx: HotelID, HotelName) to StayOdds hotel ids.
Usage: python3 scripts/match_whatahotel.py path/to/hotels.xlsx
Writes data/whatahotel-ids.json = {stayodds_id: whatahotel_id} (high confidence only)
and data/whatahotel-review.json (uncertain pairs for a human look)."""
import json, re, sys, unicodedata, difflib, collections
import openpyxl

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

STOP = {"the","a","hotel","hotels","resort","resorts","and","at","by","of","spa","collection","residences","residence"}
def key(s):
    return " ".join(w for w in norm(s).split() if w not in STOP)

wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
wh = [(int(r[0]), str(r[1]).strip()) for r in list(wb.active.iter_rows(values_only=True))[1:] if r[0] and r[1]]
so = json.load(open("data/stayodds-index.json"))["hotels"]

by_key = collections.defaultdict(list)
for h in so:
    by_key[key(h["name"])].append(h)

ids, review, used = {}, [], collections.defaultdict(list)
wh_keys = collections.defaultdict(list)
for hid, name in wh:
    wh_keys[key(name)].append((hid, name))

so_keys = list(by_key)
for k, items in wh_keys.items():
    if not k: continue
    if len(items) > 1:      # WhataHotel has two entries with the same name: ambiguous
        if k in by_key: review.append({"why": "duplicate name at WhataHotel", "wh": items, "stayodds": [h["id"] for h in by_key[k]]})
        continue
    hid, name = items[0]
    if k in by_key:
        if len(by_key[k]) == 1:
            ids[by_key[k][0]["id"]] = hid; used[hid].append(by_key[k][0]["id"])
        else:
            review.append({"why": "several StayOdds hotels share this name", "wh": items, "stayodds": [h["id"] for h in by_key[k]]})
        continue
    # fuzzy, only very close
    best = difflib.get_close_matches(k, so_keys, n=2, cutoff=0.93)
    if len(best) == 1 and len(by_key[best[0]]) == 1:
        h = by_key[best[0]][0]
        review.append({"why": "fuzzy match, check", "wh": items, "stayodds": [h["id"]], "stayodds_name": h["name"], "location": h.get("location"), "country": h.get("country")})

json.dump(dict(sorted(ids.items())), open("data/whatahotel-ids.json", "w"), indent=0)
json.dump(review, open("data/whatahotel-review.json", "w"), indent=1, ensure_ascii=False)
print("WhataHotel hotels:", len(wh), "| StayOdds hotels:", len(so))
print("confident exact matches:", len(ids), "| for review:", len(review))
