#!/usr/bin/env python3
"""More photos for hotels with a thin gallery (free, links only: nothing is downloaded into the repo).

For every hotel with fewer than MIN photos (LiteAPI gallery + hand-picked official sets):
  1. the hotel's official website (data/official-sites.json or the directory's officialSite): the home page and up to
     two gallery/photos pages it links to; every large image (img/srcset/og:image/JSON-LD) is checked by downloading it
     here (in the GitHub runner) to confirm it is at least 1200 px wide, a real photo (not a logo or icon), and that
     the host serves it to other sites (Referer: stayodds.com);
  2. if still short, the hotel's MICHELIN Guide page (data/michelin-hotel-pages.json): its slideshow photos.
Writes data/gallery-boost.json: {id: {"src": "official"|"michelin"|"official+michelin", "photos": [{"u","w","h","c"}]}}.
Only the image addresses are kept; the apps and website show them from the hotel's / guide's own servers.
"""
from __future__ import annotations

import html as htmllib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "gallery-boost.json"
MIN = 6          # hotels with fewer photos than this get boosted
KEEP = 12        # photos kept per hotel
MIN_W = 1200     # official photos must be at least this wide
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "en-GB,en;q=0.9", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
IMG_UA = dict(UA, Accept="image/avif,image/webp,image/*,*/*;q=0.8", Referer="https://stayodds.com/")
BAD = re.compile(r"logo|icon|sprite|favicon|badge|award|tripadvisor|avatar|placeholder|blank|pixel|spinner|loader|map|flag|\.svg|\.gif|cobrand|credit-?card|gift-?card|voucher|festive|countdown", re.I)
GALLERY_LINK = re.compile(r"gallery|galerie|galeria|photos?\b|images|media", re.I)


def get(url: str, headers: dict, limit: int | None = None, timeout: int = 20) -> tuple[bytes, str, str]:
    r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)
    data = r.read(limit) if limit else r.read()
    return data, r.geturl(), r.headers.get("Content-Type", "")


def page_images(page_url: str) -> tuple[list[str], list[str]]:
    """(image urls, gallery page links) on one page, biggest srcset entry first."""
    try:
        raw, final, ct = get(page_url, UA, limit=3_000_000)
    except Exception:
        return [], []
    if "html" not in ct and not raw[:200].lstrip().startswith(b"<"):
        return [], []
    h = raw.decode("utf-8", "ignore")
    urls: list[str] = []
    for m in re.finditer(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)(?::src)?["\'][^>]*content=["\']([^"\']+)', h, re.I):
        urls.append(m.group(1))
    for m in re.finditer(r'srcset=["\']([^"\']+)["\']', h, re.I):
        best, bw = None, 0
        for part in m.group(1).split(","):
            bits = part.strip().split()
            if not bits:
                continue
            w = 0
            if len(bits) > 1 and bits[1].endswith("w"):
                try:
                    w = int(bits[1][:-1])
                except ValueError:
                    w = 0
            if w >= bw:
                best, bw = bits[0], w
        if best:
            urls.append(best)
    for m in re.finditer(r'<img[^>]+(?:data-src|data-lazy-src|data-original|src)=["\']([^"\']+)["\']', h, re.I):
        urls.append(m.group(1))
    for m in re.finditer(r'"image"\s*:\s*(\[[^\]]*\]|"[^"]+")', h):
        for u in re.findall(r'https?://[^"\s]+', m.group(1)):
            urls.append(u)
    for m in re.finditer(r'url\((["\']?)(https?://[^)"\']+\.(?:jpe?g|webp|png)[^)"\']*)\1\)', h, re.I):
        urls.append(m.group(2))
    out, seen = [], set()
    for u in urls:
        u = htmllib.unescape(u.strip())
        if u.startswith("//"):
            u = "https:" + u
        u = urllib.parse.urljoin(final, u)
        if not u.startswith("http") or BAD.search(u) or u in seen:
            continue
        if not re.search(r"\.(jpe?g|webp|png)(\?|$)|/image|/media|/photo|imgix|cloudinary|cloudimg|akamai|images\.", u, re.I):
            continue
        seen.add(u)
        out.append(u)
    links = []
    host = urllib.parse.urlparse(final).netloc
    for m in re.finditer(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', h, re.I | re.S):
        href, text = m.group(1), re.sub(r"<[^>]+>", " ", m.group(2))
        if GALLERY_LINK.search(href) or GALLERY_LINK.search(text):
            full = urllib.parse.urljoin(final, href)
            if urllib.parse.urlparse(full).netloc == host and full not in links:
                links.append(full)
    return out, links[:2]


def check(u: str, min_w: int) -> dict | None:
    """Download the image (in the runner only) to confirm it is a big real photo that other sites may show."""
    try:
        raw, _, ct = get(u, IMG_UA, limit=12_000_000, timeout=25)
        if len(raw) < 40_000:
            return None
        im = Image.open(io.BytesIO(raw))
        w, h = im.size
        if w < min_w or h < min_w * 0.45 or w / h > 2.6 or h / w > 1.6:
            return None
        # skip near-blank graphics (one or two colours)
        sm = im.convert("RGB").resize((24, 24))
        if len(set(sm.getdata())) < 40:
            return None
        return {"u": u, "w": w, "h": h, "c": ""}
    except Exception:
        return None


def official(site: str) -> list[dict]:
    imgs, links = page_images(site)
    for l in links:
        more, _ = page_images(l)
        imgs += [u for u in more if u not in imgs]
    got: list[dict] = []
    for u in imgs[:40]:
        r = check(u, MIN_W)
        if r and not any(x["u"] == r["u"] for x in got):
            got.append(r)
        if len(got) >= KEEP:
            break
    return got


def michelin(path: str) -> list[dict]:
    try:
        raw, _, _ = get(f"https://guide.michelin.com/en/hotels-stays/{path}", UA, limit=3_000_000)
    except Exception:
        return []
    h = raw.decode("utf-8", "ignore")
    urls = list(dict.fromkeys(re.findall(r"https?://static\.prod\.r53\.tablethotels\.com/media/hotels/slideshow_images_staged/large/\d+\.(?:jpe?g|png|webp)", h)))
    got = []
    for u in urls[:KEEP]:
        r = check(u, 600)
        if r:
            got.append(r)
    return got


def main() -> int:
    hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    gal = json.loads((ROOT / "data" / "hotel-gallery.json").read_text(encoding="utf-8")).get("hotels", {})
    man = json.loads((ROOT / "data" / "gallery-manual.json").read_text(encoding="utf-8"))
    mg = man.get("galleries") or {}
    sites = json.loads((ROOT / "data" / "official-sites.json").read_text(encoding="utf-8"))
    mich = json.loads((ROOT / "data" / "michelin-hotel-pages.json").read_text(encoding="utf-8")).get("pages", {})
    old = json.loads(OUT.read_text(encoding="utf-8")).get("hotels", {}) if OUT.exists() else {}
    only = set(a for a in sys.argv[1:] if not a.startswith("--"))

    def have(hid: str) -> int:
        return len((gal.get(hid) or {}).get("photos") or []) + len(mg.get(hid) or [])

    todo = [h for h in hotels if have(h["id"]) < MIN and (not only or h["id"] in only)]
    todo = [h for h in todo if "--refresh" in sys.argv or len((old.get(h["id"]) or {}).get("photos") or []) < 4]
    print(f"hotels to boost: {len(todo)}")

    def work(h: dict):
        hid = h["id"]
        site = sites.get(hid) or h.get("officialSite")
        got, src = [], []
        if site:
            got = official(site)
            if got:
                src.append("official")
        if len(got) < 4 and mich.get(hid):
            m = michelin(mich[hid])
            if m:
                got += m[: KEEP - len(got)]
                src.append("michelin")
        return hid, ({"src": "+".join(src), "photos": got} if got else None)

    res = dict(old)
    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for hid, rec in ex.map(work, todo):
            done += 1
            if rec and len(rec["photos"]) > len((res.get(hid) or {}).get("photos") or []):
                res[hid] = rec
            if done % 25 == 0:
                print(f"  {done}/{len(todo)}  boosted so far: {sum(1 for v in res.values() if v)}")
    OUT.write_text(json.dumps({"updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "note": "Extra photos (links only) for hotels with a thin gallery: official websites (>=1200px) then MICHELIN Guide pages.",
                               "hotels": dict(sorted(res.items()))}, ensure_ascii=False, indent=1), encoding="utf-8")
    n = sum(1 for v in res.values() if v)
    full = sum(1 for v in res.values() if v and len(v["photos"]) >= 4)
    print(f"boosted {n} hotels ({full} with 4+ photos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
