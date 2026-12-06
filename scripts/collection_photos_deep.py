#!/usr/bin/env python3
"""Read-only, free: dig deeper into each hotel's official site for a 1500px+ landscape photo.

Input: data/collection-photo-todo.json {"sites": {id: url}} (sites already found, so no Google calls).
For each site: the home page plus up to 5 same-site pages whose links mention gallery/photos/rooms/suites/villas,
every <img>, srcset (largest), og:image and CSS background image; WordPress size variants are tried at full size.
Keeps landscape photos at least 1500px wide. Writes OUT/index.json and review sheets.
Usage: collection_photos_deep.py OUT_DIR
"""
from __future__ import annotations

import html
import io
import json
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from official_photos import ROOT, UA, get  # noqa: E402

PAGE_HINT = re.compile(r"gallery|galerie|galeria|photo|foto|rooms|suites|villas|accommodation|zimmer|camere|habitaciones|stay", re.I)
SKIP = re.compile(r"logo|icon|sprite|favicon|badge|award|tripadvisor|map|placeholder|avatar|flag|payment", re.I)


def page_images(page: str, base: str) -> list[str]:
    out: list[str] = []
    out += re.findall(r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image)["\'][^>]+content=["\']([^"\']+)', page, re.I)
    out += re.findall(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']', page, re.I)
    for ss in re.findall(r'(?:data-)?srcset=["\']([^"\']+)["\']', page, re.I):
        best, bw = "", 0
        for part in ss.split(","):
            bits = part.strip().split()
            if not bits:
                continue
            w = int(re.sub(r"\D", "", bits[1]) or 0) if len(bits) > 1 and bits[1].endswith("w") else 0
            if w >= bw:
                best, bw = bits[0], w
        if best:
            out.append(best)
    out += re.findall(r'<img[^>]+(?:data-src|data-lazy-src|data-original|src)=["\']([^"\']+)["\']', page, re.I)
    out += re.findall(r'url\(["\']?([^"\')]+\.(?:jpe?g|webp)[^"\')]*)["\']?\)', page, re.I)
    res, seen = [], set()
    for u in out:
        u = urllib.parse.urljoin(base, html.unescape(u.strip()))
        if not u.startswith("http") or SKIP.search(u) or re.search(r"\.(svg|gif)(\?|$)", u, re.I):
            continue
        full = re.sub(r"-\d{2,4}x\d{2,4}(?=\.(?:jpe?g|webp|png)(?:\?|$))", "", u)  # WordPress original
        for v in ([full, u] if full != u else [u]):
            if v not in seen:
                seen.add(v)
                res.append(v)
    return res


def links(page: str, base: str) -> list[str]:
    host = urllib.parse.urlparse(base).netloc
    out = []
    for href in re.findall(r'<a[^>]+href=["\']([^"\'#]+)["\']', page, re.I):
        u = urllib.parse.urljoin(base, html.unescape(href))
        if urllib.parse.urlparse(u).netloc == host and PAGE_HINT.search(urllib.parse.urlparse(u).path) and u not in out:
            out.append(u)
    return out[:5]


def measure(u: str, ref: str):
    try:
        b, _ = get(u, {**UA, "Referer": ref}, timeout=20)
        im = Image.open(io.BytesIO(b))
        w, h = im.size
        if w >= 1500 and 1.2 <= w / h <= 2.4:
            im = im.convert("RGB")
            im.thumbnail((600, 400))
            return {"url": u, "w": w, "h": h, "im": im}
    except Exception:  # noqa: BLE001
        pass
    return None


def one(pid: str, site: str):
    imgs, ref = [], site
    try:
        raw, final = get(site)
        page = raw.decode("utf-8", "ignore")
        ref = final
        imgs += page_images(page, final)
        for sub in links(page, final):
            try:
                r2, f2 = get(sub)
                imgs += page_images(r2.decode("utf-8", "ignore"), f2)
            except Exception:  # noqa: BLE001
                continue
    except Exception as e:  # noqa: BLE001
        print(pid, "error", e)
    seen, uniq = set(), []
    for u in imgs:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    picks = []
    for u in uniq[:60]:
        p = measure(u, ref)
        if p:
            picks.append(p)
            if len(picks) >= 6:
                break
    print(pid, site, len(uniq), len(picks), flush=True)
    return pid, site, picks


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    sites = json.loads((ROOT / "data" / "collection-photo-todo.json").read_text(encoding="utf-8"))["sites"]
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(lambda kv: one(*kv), sites.items()))
    index = {pid: {"site": site, "photos": [{k: v for k, v in p.items() if k != "im"} for p in picks]} for pid, site, picks in rows}
    W, H, per = 300, 170, 12
    rows = [r for r in rows if r[2]]
    for s in range(0, len(rows), per):
        chunk = rows[s:s + per]
        sheet = Image.new("RGB", (260 + 6 * W, len(chunk) * (H + 6)), "white")
        dr = ImageDraw.Draw(sheet)
        for r, (pid, _, picks) in enumerate(chunk):
            y = r * (H + 6)
            dr.text((4, y + 60), f"{s + r} {pid[:34]}", fill="black")
            for k, p in enumerate(picks):
                im = p["im"].copy()
                im.thumbnail((W - 6, H))
                sheet.paste(im, (260 + k * W, y))
                dr.text((262 + k * W, y + 2), f"{k} {p['w']}", fill="yellow")
        sheet.save(out / f"deep-{s // per:02d}.jpg", quality=72)
    (out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
