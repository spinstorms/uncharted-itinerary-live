#!/usr/bin/env python3
"""Sharper hotel logos: re-download each hotel logo at the best size its official site offers.

The logos in assets/hotel-logos/ are fitted inside 240x96 (fine on stayodds.com cards). The apps also draw them on
widgets, the Live Activity, the Watch, CarPlay, map pins and hotel pages, where they need about 3x the largest draw
size. This script goes back to the source recorded in data/hotel-logos.json (the image URL, the page SVG, or the
hotel's official site), loads the largest version it can find (SVG drawn large, the full-size file behind a resized
WordPress image, srcset entries), and fits it inside 720x240.

A new file is only kept when it is the SAME logo as the checked one: shrunk to the old file's size it must match it
closely (so a different picture from the same site can never slip in), and it must be clearly bigger. Results go to
assets/hotel-logos-hd/<id>.png and data/hotel-logos-hd.json (separate from hotel-logos.json so it never clashes with
the logo finder). Free: plain downloads, no Supabase.

Usage: python3 scripts/hires_hotel_logos.py [--checked-only] [--limit N] [--minutes M] [--ids a,b]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_listed_logos as fl  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOX = (720, 240)
OUT = ROOT / "assets" / "hotel-logos-hd"
LOG = ROOT / "data" / "hotel-logos-hd.json"


def on_white(im: Image.Image) -> Image.Image:
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    return Image.alpha_composite(bg, im.convert("RGBA")).convert("L")


def same_logo(cand: Image.Image, old: Image.Image) -> float:
    """Mean difference (0-255) between the candidate shrunk to the old file's size and the old file, on white."""
    if abs(cand.width / cand.height - old.width / old.height) > 0.12 * (old.width / old.height):
        return 999.0
    small = cand.resize(old.size, Image.Resampling.LANCZOS)
    return ImageStat.Stat(ImageChops.difference(on_white(small), on_white(old))).mean[0]


def variants(u: str) -> list[str]:
    """The URL itself plus the full-size file behind a resized copy (WordPress -300x100, ?w=, /w_200/ ...)."""
    out = []
    if u.startswith("http"):
        base = re.sub(r"-\d{2,4}x\d{2,4}(?=\.(png|jpe?g|webp|svg)\b)", "", u, flags=re.I)
        base = re.sub(r"[?&](w|h|width|height|resize|fit)=[^&]*", "", base)
        base = re.sub(r"/(w|h)_\d+(,[a-z]_\w+)*/", "/", base)
        if base != u:
            out.append(base)
        # an SVG twin of a PNG logo
        if re.search(r"\.png$", base, re.I):
            out.append(re.sub(r"\.png$", ".svg", base, flags=re.I))
    out.append(u)
    return out


def load_big(u: str, referer: str) -> Image.Image:
    # fl.svg_to_png draws at 900 px wide; draw SVGs at 2400 so tall logos are sharp too
    orig = fl.svg_to_png

    def big(svg: bytes) -> bytes:
        import cairosvg

        t = svg.decode("utf-8", "ignore")
        t = re.sub(r"var\(--[^,)]+(?:,\s*([^)]+))?\)", lambda m: (m.group(1) or "#1d1d1b").strip(), t)
        t = t.replace("currentColor", "#1d1d1b").replace("currentcolor", "#1d1d1b")
        if "xlink:" in t and "xmlns:xlink" not in t:
            t = t.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
        t = re.sub(r"&(?!#?\w+;)", "&amp;", t)
        return cairosvg.svg2png(bytestring=t.encode("utf-8"), output_width=2400)

    fl.svg_to_png = big
    try:
        return fl.load(u, referer)
    finally:
        fl.svg_to_png = orig


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checked-only", action="store_true")
    ap.add_argument("--limit", type=int, default=400)
    ap.add_argument("--minutes", type=float, default=50)
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    hl = json.loads((ROOT / "data" / "hotel-logos.json").read_text(encoding="utf-8"))["hotels"]
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {
        "note": "Sharper copies of assets/hotel-logos/ (fit 720x240) made by scripts/hires_hotel_logos.py. 'hd' = the "
                "file in assets/hotel-logos-hd/; 'none' = nothing bigger and identical found (reason given).",
        "hotels": {}}
    want = [x for x in a.ids.split(",") if x] or list(hl)
    checked = lambda o: bool(o.get("checked") or (o.get("manual") and not o.get("auto")))  # noqa: E731  (auto finds are "manual" too)
    want = sorted(want, key=lambda k: (not checked(hl.get(k, {})), k))
    if a.checked_only:
        want = [k for k in want if checked(hl.get(k, {}))]
    OUT.mkdir(parents=True, exist_ok=True)
    t0, done = time.time(), 0
    for pid in want:
        o = hl.get(pid)
        if not o or pid in log["hotels"] and not a.ids:
            continue
        if done >= a.limit or time.time() - t0 > a.minutes * 60:
            break
        done += 1
        old_p = ROOT / o.get("file", f"assets/hotel-logos/{pid}.png")
        if not old_p.exists():
            continue
        old = Image.open(old_p).convert("RGBA")
        site = o.get("source") or ""
        cands: list[str] = []
        img = o.get("image") or ""
        if img.startswith(("http", "page-svg:")):
            cands += variants(img)
        if site.startswith("http"):
            try:
                for u in fl.auto_candidates(site)[:8]:
                    cands += variants(u)
            except Exception:  # noqa: BLE001
                pass
        best, best_u, best_d, why = None, "", 999.0, "no source to re-download"
        seen = set()
        for u in cands:
            if u in seen:
                continue
            seen.add(u)
            try:
                im = fl.tidy(load_big(u, site), BOX)
            except Exception as e:  # noqa: BLE001
                why = f"download failed: {str(e)[:80]}"
                continue
            d = same_logo(im, old)
            if d > 14:
                why = "only different pictures found"
                continue
            if best is None or im.width * im.height > best.width * best.height:
                best, best_u, best_d = im, u, d
        if best is not None and (best.height >= old.height * 1.35 or best.width >= old.width * 1.35):
            dest = OUT / f"{pid}.png"
            best.save(dest, "PNG", optimize=True)
            src = ("inline SVG on " + site) if best_u.startswith(("svgtext:", "svgdata:")) else best_u
            log["hotels"][pid] = {"hd": f"assets/hotel-logos-hd/{pid}.png", "size": list(best.size), "old_size": list(old.size),
                                  "from": src[:300], "match": round(best_d, 1), "checked": checked(o)}
            print(f"HD   {pid}: {old.size} -> {best.size}")
        else:
            if best is not None:
                why = f"largest copy of the same logo is {best.size}, not clearly bigger than {old.size}"
            log["hotels"][pid] = {"none": why, "old_size": list(old.size), "checked": checked(o)}
            print(f"--   {pid}: {why}")
    LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n = sum(1 for v in log["hotels"].values() if "hd" in v)
    print(f"{done} hotels this run; {n} sharper logos in total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
