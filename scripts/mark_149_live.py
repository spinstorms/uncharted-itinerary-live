"""Run once StayOdds 1.4.9 is live on Google Play (phones and Wear OS): turns every "with Google for review" line
for 1.4.9 into "out now" on the app page, the guide and the press kit. Safe to run twice."""
import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
SWAPS = [
    ("stayodds-src/app/index.html", "It comes with StayOdds 1.4.9, with Google for review now.", "It's out now in StayOdds 1.4.9 on Google Play."),
    ("stayodds-src/guide/index.html", "StayOdds for Wear OS comes with version 1.4.9, which is with Google for review now.", "StayOdds for Wear OS is out now with version 1.4.9."),
    ("scripts/build_press.py", "Version 1.4.9, with Google for review now, adds StayOdds for Wear OS", "Version 1.4.9, out now, adds StayOdds for Wear OS"),
    ("scripts/build_press.py", "Wear OS watches (from 1.4.9)", "Wear OS watches"),
]
for rel, old, new in SWAPS:
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    if old in s:
        p.write_text(s.replace(old, new), encoding="utf-8")
        print("updated", rel)
