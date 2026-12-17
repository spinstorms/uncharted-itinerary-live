#!/usr/bin/env python3
"""StayOdds 1.4.6 is on the App Store: switch the website from "with Apple for review" to "out now".

Run once, when the iTunes lookup (https://itunes.apple.com/lookup?id=6839838086&country=gb) says version 1.4.6:
  - guide: the What's new intro, and the 1.4.6 version labels go from "soon" (amber) to released (green)
  - app page: the "Coming in 1.4.6" tags go
  - press page: LIVE_146 = True in scripts/build_press.py
The new wording is already translated in data/i18n-manual (added 17 Dec 2026), so no language shows English.
Safe to run twice: it only changes what is still in the "review" state.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OLD_INTRO = (
    "StayOdds 1.4.3 is on the App Store now and 1.4.6 is with Apple for review, so the 1.4.6 features reach you when "
    "Apple approves it. On Android the app is in Google Play testing."
)
NEW_INTRO = "StayOdds 1.4.6 is on the App Store now. On Android the app is in Google Play testing."


def main() -> None:
    changed = []
    g = ROOT / "stayodds-src/guide/index.html"
    s = g.read_text(encoding="utf-8")
    t = s.replace(OLD_INTRO, NEW_INTRO)
    t = t.replace('<span class="ver soon">1.4.6</span>', '<span class="ver">1.4.6</span>')
    t = t.replace('<span class="tag soon">1.4.6</span>', '<span class="tag v">1.4.6</span>')
    if t != s:
        g.write_text(t, encoding="utf-8")
        changed.append("guide")

    a = ROOT / "stayodds-src/app/index.html"
    s = a.read_text(encoding="utf-8")
    t = s.replace('<span class="tag soon">Coming in 1.4.6</span>', "")
    if t != s:
        a.write_text(t, encoding="utf-8")
        changed.append("app page")

    p = ROOT / "scripts/build_press.py"
    s = p.read_text(encoding="utf-8")
    t = re.sub(r"^LIVE_146 = False$", "LIVE_146 = True", s, flags=re.M)
    if t != s:
        p.write_text(t, encoding="utf-8")
        changed.append("press page")

    print("changed:", ", ".join(changed) or "nothing (already live)")


if __name__ == "__main__":
    main()
