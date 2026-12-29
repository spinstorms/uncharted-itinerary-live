#!/usr/bin/env python3
"""Find a logo for every independent hotel that has none yet (Oliver, 6 Dec 2026: "if the hotel has a website it has a
logo"). Runs on GitHub Actions (find-hotel-logos.yml); free: a web search page and the hotel's own site, nothing paid.

For each hotel with no brand logo and no entry in data/hotel-logos.json:
  1. official site: data/official-sites.json if we have it, else the first web-search result (Bing, then DuckDuckGo)
     whose domain is not a booking/review/press site AND shares a distinctive word with the hotel's name;
  2. logo: schema.org "logo", then <img> tags marked logo (header first), then inline <svg> logos on that site
     (fetch_listed_logos.auto_candidates); the image must look like a logo (few colours or transparent, sensible shape);
  3. saved as assets/hotel-logos/<id>.png (fits 240x96) and recorded in data/hotel-logos.json with "auto": true and the
     site it came from, so anyone can check it. Hotels with no match go to data/hotel-logos-todo.json with the reason.

Usage: python3 scripts/find_hotel_logos.py [--limit N] [--minutes M] [--ids a,b,c]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_listed_logos as fl  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKIP_DOMAINS = (
    "booking.", "tripadvisor", "expedia", "hotels.com", "agoda", "kayak", "trip.com", "trivago", "priceline", "orbitz",
    "hotelscombined", "momondo", "skyscanner", "airbnb", "vrbo", "wikipedia", "wikivoyage", "facebook", "instagram",
    "youtube", "twitter", "x.com", "linkedin", "pinterest", "tiktok", "yelp", "google.", "bing.", "cntraveler",
    "forbestravelguide", "telegraph", "timeout", "nytimes", "theguardian", "lonelyplanet", "fodors", "frommers",
    "mrandmrssmith", "tablethotels", "slh.com", "lhw.com", "relaischateaux", "designhotels", "guide.michelin",
    "michelin.com", "virtuoso", "travelandleisure", "travelweekly", "jetsetter", "i-escape", "secretescapes",
    "luxuryhotel", "5starluxury", "historichotels", "preferredhotels", "the50", "worlds50best", "traveloka",
    "hotelsone", "hotel-mix", "hotelmix", "destinia", "ostrovok", "zenhotels", "edreams", "lastminute", "travelocity",
    "hostelworld", "goibibo", "makemytrip", "cleartrip", "yatra", "ctrip", "qunar", "fliggy", "rakuten", "jalan",
    "ikyu", "yanolja", "agoda", "klook", "kkday", "tablet", "kiwi.com", "hrs.", "holidaycheck", "zoover", "weg.de",
    "check24", "opodo", "ebookers", "wotif", "lastminute", "travelzoo", "groupon", "tiket.com", "pegipegi", "mmt",
    "visit", "tourism", "travel.", "magazine", "news", "blog", "medium.com", "reddit", "quora", "findglocal",
    "allhotels", "hotelguide", "hotelinsider", "h-rez", "hotellyhub", "hotelwithflight",
)


# registrable domains that are guides/aggregators that put the hotel's name in a subdomain or path, not the hotel itself
AGGREGATOR_WORDS = ("hotelsin", "hotels-", "-hotels", "dubrovnikhotels", "hotelmotel", "tourism", "visit", "destination", "experience", "construction", "memphishotels",
                    "meridanhotel", "amsterdamuhotel", "opatijacroatia", "ljubljana-hotel", "hangzhouhotel", "aucklandnz",
                    "littlerock", "franschhoek.org", "ambergriscaye", "hermanus", ".site", "hotelsof", "booking", "guide")


def registrable(host: str) -> str:
    """example.co.uk / example.com: the part a hotel buys (aggregators put the hotel's name in a subdomain instead)."""
    parts = host.split(".")
    if parts and parts[0] == "www":
        parts = parts[1:]
    n = 3 if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "ac", "gov", "or", "ne", "go") else 2
    return ".".join(parts[-n:])
STOP = {"the", "hotel", "hotels", "resort", "resorts", "spa", "and", "by", "at", "of", "de", "la", "le", "du", "di",
        "el", "les", "des", "a", "an", "&", "villa", "villas", "suites", "lodge", "house", "inn", "boutique", "luxury",
        "collection", "retreat", "camp", "beach", "island", "private", "residence", "residences", "palace", "grand"}


def words(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return [w for w in re.split(r"[^a-z0-9]+", s) if w]


def distinctive(name: str) -> list[str]:
    return [w for w in words(name) if w not in STOP and len(w) >= 3]


def search(q: str) -> list[str]:
    """Result URLs, best first (Bing, then DuckDuckGo's HTML page)."""
    out: list[str] = []
    try:
        html = fl.get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "setlang": "en", "cc": "gb"})).decode("utf-8", "ignore")
        for m in re.finditer(r'<li class="b_algo".*?<h2[^>]*>\s*<a[^>]+href="([^"]+)"', html, re.S):
            out.append(m.group(1))
        if not out:
            out += [m.group(1) for m in re.finditer(r"<cite>(https?://[^<\s]+)", html)]
    except Exception:  # noqa: BLE001
        pass
    if not out:
        try:
            html = fl.get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q})).decode("utf-8", "ignore")
            for m in re.finditer(r'class="result__a"[^>]+href="([^"]+)"', html):
                u = m.group(1)
                if "uddg=" in u:
                    u = urllib.parse.unquote(u.split("uddg=")[1].split("&")[0])
                out.append(u)
        except Exception:  # noqa: BLE001
            pass
    return out


def pick_site(h: dict) -> tuple[str, str]:
    toks = distinctive(h["name"])
    for u in search(f'{h["name"]} {h.get("location") or h.get("country") or ""} official site'):
        host = urllib.parse.urlparse(u).netloc.lower()
        if not host or any(s in host for s in SKIP_DOMAINS):
            continue
        hw = "".join(words(registrable(host)))
        if toks and not any(t in hw for t in toks):
            continue
        return f"https://{host}/", "search"
    return "", "no official site found in search"


def looks_like_logo(im) -> bool:
    w, h = im.size
    if w < 24 or h < 12 or w / h > 14 or h / w > 3:
        return False
    alpha = im.getchannel("A")
    seen = [c for c in im.convert("RGBA").getdata() if c[3] > 128]
    if not seen or max(sum(1 for c in seen if max(abs(c[k] - m[k]) for k in range(3)) < 12) for m in [seen[len(seen) // 2]]) > 0.985 * len(seen) and len(seen) > 0.7 * w * h:
        return False  # a plain box or circle with nothing drawn on it
    transparent = sum(1 for a in alpha.getdata() if a < 20) / (w * h) > 0.15
    colours = len(set(im.convert("RGB").getdata()))
    return transparent or colours < 2500


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=400)
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    import build_insights as bi

    hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    hl_path = ROOT / "data" / "hotel-logos.json"
    hl = json.loads(hl_path.read_text(encoding="utf-8"))
    todo_path = ROOT / "data" / "hotel-logos-todo.json"
    todo = json.loads(todo_path.read_text(encoding="utf-8")) if todo_path.exists() else {"note": "Hotels with no logo found yet, with the reason (scripts/find_hotel_logos.py).", "hotels": {}}
    known = json.loads((ROOT / "data" / "official-sites.json").read_text(encoding="utf-8"))
    found_p = ROOT / "data" / "hotel-sites-found.json"  # sites found by the browser search run (name word in the domain)
    if found_p.exists():
        for k, v in (json.loads(found_p.read_text(encoding="utf-8")).get("sites") or {}).items():
            reg = registrable(urllib.parse.urlparse(v).netloc.lower()) if v else ""
            if v and k not in known and not any(b in reg for b in AGGREGATOR_WORDS):
                known[k] = v
    # a hotel that had no site before gets another go once one is known
    for k in list(todo["hotels"]):
        if known.get(k) and str(todo["hotels"][k].get("why", "")).startswith("no official site"):
            todo["hotels"].pop(k)
    listed = set(json.loads((ROOT / "data" / "logo-downloads.json").read_text(encoding="utf-8")).get("hotels") or {})
    want = set(a.ids.split(",")) if a.ids else None
    queue = [h for h in hotels if (want is None or h["id"] in want) and h["id"] not in hl["hotels"]
             and (want is not None or (not bi.brand_logo(h.get("brand")) and h["id"] not in todo["hotels"] and h["id"] not in listed))]
    t0, n_ok, n = time.time(), 0, 0
    for h in queue[: a.limit]:
        if time.time() - t0 > a.minutes * 60:
            break
        n += 1
        hid = h["id"]
        site, how = (known[hid], "the official-site lists") if known.get(hid) else pick_site(h)
        if not site:
            todo["hotels"][hid] = {"name": h["name"], "why": how}
            continue
        err = "no logo on the site"
        try:
            for u in fl.auto_candidates(site):
                try:
                    im = fl.tidy(fl.load(u, site), (240, 96))
                    if not looks_like_logo(im):
                        err = f"image did not look like a logo ({u[:80]})"
                        continue
                    out = ROOT / "assets" / "hotel-logos" / f"{hid}.png"
                    out.parent.mkdir(parents=True, exist_ok=True)
                    im.save(out, "PNG", optimize=True)
                    img = ("inline SVG on " + site) if u.startswith(("svgtext:", "svgdata:")) else u
                    hl["hotels"][hid] = {"name": h["name"], "file": str(out.relative_to(ROOT)), "source": site, "image": img,
                                         "manual": True, "auto": True, "note": f"Logo from the hotel's site (found via {how})"}
                    todo["hotels"].pop(hid, None)
                    n_ok += 1
                    err = ""
                    print(f"ok   {hid}: {site} {im.size}")
                    break
                except Exception as e:  # noqa: BLE001
                    err = f"{u[:80]}: {e}"[:200]
        except Exception as e:  # noqa: BLE001
            err = f"site {site}: {e}"[:200]
        if err:
            todo["hotels"][hid] = {"name": h["name"], "site": site, "why": err}
            print(f"miss {hid}: {err}")
        if n % 25 == 0:  # save as we go
            hl_path.write_text(json.dumps(hl, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            todo_path.write_text(json.dumps(todo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    hl_path.write_text(json.dumps(hl, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    todo_path.write_text(json.dumps(todo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"hotel logos: {n_ok} found of {n} tried; {len(queue) - n} still to try; {len(todo['hotels'])} in the todo file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
