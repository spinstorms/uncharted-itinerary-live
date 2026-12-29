#!/usr/bin/env python3
"""Download the brand and hotel logos listed in data/logo-downloads.json and save them as small PNGs.

Runs on GitHub Actions (fetch-listed-logos.yml); the cloud sessions can't reach most sites. Free: plain downloads only.

data/logo-downloads.json:
  "brands": {"Grand Hyatt": {"urls": [...], "page": "<where the logo was found>", "licence": "...", "via": "..."}}
  "hotels": {"<property id>": {"name": "...", "urls": [...], "page": "...", "via": "..."}}
Each url can be a normal image URL (PNG/JPG/WebP/SVG), "file:<repo path>" for a file already in the repo, or
"page-svg:<page url>#<marker>" to cut the inline <svg> (or data:image/svg URI) holding <marker> out of that page's HTML.

Output: assets/brand-logos/<slug>.png (added to data/brand-logos.json) and assets/hotel-logos/<id>.png (added to
data/hotel-logos.json). Each logo is cropped to its content, made transparent if it sat on a flat backdrop, darkened if
it is a white logo (they sit on white cards), and fitted inside 240x72 (brands) / 240x96 (hotels). Existing files are
kept unless the entry says "redo": true. Results go to data/logo-downloads-report.json.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DARK = (29, 29, 27)


def slug(name: str) -> str:
    s = name.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "-", s.encode("ascii", "ignore").decode() if s.isascii() else
               __import__("unicodedata").normalize("NFKD", s).encode("ascii", "ignore").decode())
    return s.strip("-")


_LAST: dict[str, float] = {}


def get(url: str, referer: str = "") -> bytes:
    import time

    host = urllib.parse.urlparse(url).netloc
    wiki = host.endswith(("wikimedia.org", "wikipedia.org"))
    wait = (2.5 if wiki else 0.5) - (time.time() - _LAST.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _LAST[host] = time.time()
    # Wikimedia asks bots for a descriptive user agent (and rate-limits browser-like ones)
    h = {"User-Agent": "StayOddsLogoFetch/1.0 (https://stayodds.com; logo credits kept in data/brand-logos.json)" if wiki else UA, "Accept": "image/avif,image/webp,image/png,image/svg+xml,image/*,*/*;q=0.8"}
    if referer:
        h["Referer"] = referer
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r:
        return r.read()


def svg_to_png(svg: bytes) -> bytes:
    import cairosvg  # installed by the workflow

    t = svg.decode("utf-8", "ignore")
    # CSS variables and currentColor (set by the page's stylesheet) mean nothing outside the page: draw them dark
    t = re.sub(r"var\(--[^,)]+(?:,\s*([^)]+))?\)", lambda m: (m.group(1) or "#1d1d1b").strip(), t)
    t = t.replace("currentColor", "#1d1d1b").replace("currentcolor", "#1d1d1b")
    if "xlink:" in t and "xmlns:xlink" not in t:
        t = t.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    t = re.sub(r"&(?!#?\w+;)", "&amp;", t)
    return cairosvg.svg2png(bytestring=t.encode("utf-8"), output_width=900)


def page_svg(spec: str) -> bytes:
    url, _, marker = spec.partition("#")
    import html as _h

    try:
        html = _h.unescape(get(url).decode("utf-8", "ignore"))
    except Exception:  # host blocks the runner: the Internet Archive's copy of the page
        time.sleep(2)
        html = _h.unescape(get("https://web.archive.org/web/2026id_/" + url).decode("utf-8", "ignore"))
    for m in re.finditer(r"<svg\b.*?</svg>", html, re.S | re.I):
        if marker in m.group(0):
            s = m.group(0)
            if "xmlns=" not in s[:200]:
                s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
            return s.encode("utf-8")
    for m in re.finditer(r"data:image/svg\+xml(;base64)?,([^\"')\s]+)", html):
        raw = m.group(2)
        txt = __import__("base64").b64decode(raw).decode("utf-8", "ignore") if m.group(1) else urllib.parse.unquote(raw)
        txt = txt.replace("&quot;", '"').replace("&amp;", "&")
        if marker in txt or marker in raw:
            return txt.encode("utf-8")
    raise ValueError(f"no svg with {marker!r} in {url}")


BAD = ("tripadvisor", "booking", "expedia", "relais", "slh", "lhw", "leading", "michelin", "forbes", "visa", "mastercard",
       "facebook", "instagram", "twitter", "youtube", "linkedin", "pinterest", "tiktok", "whatsapp", "award", "cookie",
       "onetrust", "cookiebot", "gha", "preferred", "condé", "conde", "travelers", "google", "apple", "payment", "partner",
       "sponsor", "flag", "icon-", "spinner", "loader", "virtuoso", "amex", "fine-hotels", "50best", "50-best", "tw50",
       "telegraph", "greenkey", "green-key", "sustainab", "certif", "badge", "member", "design-hotels", "small-luxury",
       # caught on real hotels, 29 Dec 2026 (146 wrong logos taken off)
       "bcom", "leaders", "cntravel", "cnt-u", "bestofthebest", "best-of-the-best", "mr-and-mrs", "mrandmrs", "101beste",
       "101-besten", "collectionneur", "serandipian", "myclimate", "netaffinity", "net-affinity", "falstaff", "foodandwine",
       "biosphere", "verbier", "h10rw", "thai-select", "trust-logo", "historic-hotels", "swiss-bike", "select-red", "freebookers",
       "egalite", "logo-as.png", "tripi", "mediasoul")
BAD_URL = tuple(b for b in BAD if b not in ("google", "apple", "flag", "icon-", "gha", "visa", "loader", "member", "preferred")) + ("favicon-square",)


def not_a_logo(u: str) -> bool:
    """Another company's logo, a badge or a template icon. Only the file name counts: a hotel's own address may hold any word."""
    if u.startswith(("svgtext:", "svgdata:")):
        return False
    return any(b in urllib.parse.unquote(u.split("?")[0]).lower().rsplit("/", 1)[-1] for b in BAD_URL)


def auto_candidates(site: str) -> list[str]:
    """Logo candidates on a hotel's official site, best first: schema.org logo, then <img> tags that say logo (in the
    header first), then inline <svg> logos."""
    import html as _h

    wrap = lambda u: u  # noqa: E731
    try:
        raw = get(site).decode("utf-8", "ignore")
    except Exception:  # site blocks the runner: use the Internet Archive's copy of the same page and images
        arch = "https://web.archive.org/web/2026id_/"
        time.sleep(3)
        raw = get(arch + site).decode("utf-8", "ignore")
        wrap = lambda u: u if u.startswith(("svg", "data:")) or "web.archive.org" in u else arch + u  # noqa: E731
    page = _h.unescape(raw)
    out: list[str] = []
    for m in re.finditer(r'"logo"\s*:\s*(?:\{[^}]*?"url"\s*:\s*)?"([^"]+)"', page):
        out.append(urllib.parse.urljoin(site, m.group(1).replace("\\/", "/")))
    imgs = []
    for m in re.finditer(r"<img\b[^>]*>", page, re.I):
        tag = m.group(0)
        attrs = dict((k.lower(), v) for k, v in re.findall(r'([\w:-]+)\s*=\s*"([^"]*)"', tag))
        attrs.update((k.lower(), v) for k, v in re.findall(r"([\w:-]+)\s*=\s*'([^']*)'", tag))
        src = attrs.get("data-lazy-src") or attrs.get("data-src") or attrs.get("src") or ""
        if not src or src.startswith("data:image/gif") or src.startswith("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB"):
            src = (attrs.get("data-srcset") or attrs.get("srcset") or "").split(",")[0].split(" ")[0]
        if not src or (src.startswith("data:") and "svg" not in src[:20]):
            continue
        hay = " ".join([src, attrs.get("alt", ""), attrs.get("class", ""), attrs.get("id", "")]).lower()
        before = page[max(0, m.start() - 300):m.start()].lower()
        if "logo" not in hay and "logo" not in before[-160:]:
            continue
        if any(b in hay for b in BAD):
            continue
        score = m.start() / max(1, len(page)) + (0 if "logo" in hay else 0.3) + (0 if "<header" in page[:m.start()].lower()[-6000:] else 0.2)
        imgs.append((score, src))
    for _, src in sorted(imgs):
        if src.startswith("data:image/svg"):
            out.append("svgdata:" + src)
        else:
            out.append(urllib.parse.urljoin(site, src))
    for m in re.finditer(r"logo", page[: len(page) // 2], re.I):
        k = page.find("<svg", m.end(), m.end() + 600)
        if k > 0:
            e = page.find("</svg>", k)
            if 0 < e - k < 60000:
                out.append("svgtext:" + page[k:e + 6])
    # last resort: the site's own touch icon / large favicon (the hotel's mark), biggest first
    icons = []
    for m in re.finditer(r"<link\b[^>]*rel=[\"'][^\"']*(?:apple-touch-icon|icon)[^\"']*[\"'][^>]*>", page, re.I):
        tag = m.group(0)
        href = re.search(r'href=["\']([^"\']+)', tag)
        size = re.search(r'sizes=["\'](\d+)', tag)
        if href and not href.group(1).endswith(".ico"):
            icons.append((-(int(size.group(1)) if size else (180 if "apple" in tag.lower() else 32)), href.group(1)))
    for sz, href in sorted(icons):
        if -sz >= 96:
            out.append(urllib.parse.urljoin(site, href))
    seen, res = set(), []
    for u in out:
        if u not in seen and not not_a_logo(u):
            seen.add(u)
            res.append(u)
    return [wrap(u) for u in res[:10]]


def load(u: str, referer: str) -> Image.Image:
    if u.startswith("file:"):
        raw = (ROOT / u[5:]).read_bytes()
    elif u.startswith("svgtext:"):
        t = u[8:]
        if "xmlns=" not in t[:300]:
            t = t.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        raw = svg_to_png(t.encode("utf-8"))
    elif u.startswith("svgdata:"):
        d = u[8:]
        body = d.split(",", 1)[1]
        raw = svg_to_png(__import__("base64").b64decode(body) if ";base64" in d[:40] else urllib.parse.unquote(body).encode("utf-8"))
    elif u.startswith("page-svg:"):
        raw = svg_to_png(page_svg(u[9:]))
    else:
        try:
            raw = get(u, referer)
        except Exception:  # host blocks the runner: the Internet Archive's copy of the same file
            if "web.archive.org" in u:
                raise
            time.sleep(2)
            raw = get("https://web.archive.org/web/2026id_/" + u)
        if raw.lstrip()[:5] in (b"<?xml", b"<svg ") or b"<svg" in raw[:400]:
            raw = svg_to_png(raw)
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def tidy(im: Image.Image, box_wh: tuple[int, int]) -> Image.Image:
    corner = im.getpixel((0, 0))
    if corner[3] == 255:  # flat backdrop (JPG or filled PNG): make that colour transparent
        px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                c = px[x, y]
                if sum(abs(c[k] - corner[k]) for k in range(3)) < 48:
                    px[x, y] = (255, 255, 255, 0)
    box = im.getchannel("A").point(lambda a: 255 if a > 12 else 0).getbbox()
    if box:
        im = im.crop(box)
    # white (or very light) logo: it would vanish on the white cards, so draw it dark
    alpha = im.getchannel("A")
    rgb = im.convert("RGB")
    vis = [p for p, a in zip(rgb.getdata(), alpha.getdata()) if a > 80]
    if vis:
        lum = sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in vis) / len(vis)
        if lum > 225:
            solid = Image.new("RGBA", im.size, DARK + (255,))
            solid.putalpha(alpha)
            im = solid
    im.thumbnail(box_wh, Image.Resampling.LANCZOS)
    return im


def main() -> int:
    cfg = json.loads((ROOT / "data" / "logo-downloads.json").read_text(encoding="utf-8"))
    bl_path = ROOT / "data" / "brand-logos.json"
    hl_path = ROOT / "data" / "hotel-logos.json"
    bl = json.loads(bl_path.read_text(encoding="utf-8"))
    hl = json.loads(hl_path.read_text(encoding="utf-8")) if hl_path.exists() else {
        "note": "Hotel's own logo (independents and one-off hotels), keyed by property id. Files in assets/hotel-logos/, "
                "downloaded by scripts/fetch_listed_logos.py from the source named here. Used by /insights/, hotel pages "
                "and the apps wherever a brand logo would show.", "hotels": {}}
    report: dict[str, dict[str, str]] = {"ok": {}, "failed": {}}
    jobs = [("brand", k, v) for k, v in (cfg.get("brands") or {}).items()] + \
           [("hotel", k, v) for k, v in (cfg.get("hotels") or {}).items()]
    for kind, key, o in jobs:
        if kind == "brand":
            out = ROOT / "assets" / "brand-logos" / f"{o.get('slug') or slug(key)}.png"
            have = key in bl["brands"] and (ROOT / bl["brands"][key]["file"]).exists()
        else:
            out = ROOT / "assets" / "hotel-logos" / f"{key}.png"
            have = key in hl["hotels"] and (ROOT / hl["hotels"][key]["file"]).exists()
        if have and not o.get("redo"):
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        err = ""
        urls: list[str] = []
        for u in o.get("urls") or []:
            if u.startswith("auto:"):
                try:
                    urls += auto_candidates(u[5:])
                except Exception as e:  # noqa: BLE001
                    err = f"{u}: {e}"[:300]
            else:
                urls.append(u)
        for u in urls:
            try:
                im = tidy(load(u, o.get("page", "")), tuple(o["box"]) if o.get("box") else ((240, 72) if kind == "brand" else (240, 96)))
                if im.width < 24 or im.height < 10:
                    raise ValueError(f"too small after crop {im.size}")
                im.save(out, "PNG", optimize=True)
                img = u[5:] if u.startswith("file:") else ("inline SVG on " + (o.get("page") or "")) if u.startswith(("svgtext:", "svgdata:")) else u
                rec = {"file": str(out.relative_to(ROOT)), "source": o.get("page") or u, "image": img,
                       "manual": True, "note": f"Logo via {o.get('via') or 'the official site'}"}
                if o.get("licence"):
                    rec["licence"] = o["licence"]
                if o.get("official"):
                    rec["official"] = True
                if kind == "brand":
                    bl["brands"][key] = rec
                else:
                    hl["hotels"][key] = {"name": o.get("name", ""), **rec}
                o.pop("redo", None)
                report["ok"][key] = f"{im.size[0]}x{im.size[1]} {out.stat().st_size} B from {img[:120]}"
                print(f"ok   {key}: {im.size} {out.stat().st_size} B")
                err = ""
                break
            except Exception as e:  # noqa: BLE001
                err = f"{u[:120]}: {e}"[:300]
        if err or not urls:
            report["failed"][key] = err or "no urls"
            print(f"FAIL {key}: {err}")
    bl_path.write_text(json.dumps(bl, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    hl_path.write_text(json.dumps(hl, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "data" / "logo-downloads.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "data" / "logo-downloads-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"logos: {len(report['ok'])} saved, {len(report['failed'])} failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
