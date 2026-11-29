#!/usr/bin/env python3
"""Save a copy on our own site of every hotel photo still loaded from another server (data/app-photos.json).

Free: it only downloads the image file the site already shows; no paid API is called.
A local copy is needed so share cards can draw the hotel's own photo (other servers block that),
and the site build and app then pick up assets/thumbs/<id>.webp automatically.
"""
from __future__ import annotations

import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
THUMBS = ROOT / "assets" / "thumbs"


def fetch(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (StayOdds photo cache)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read()
    except Exception as e:  # noqa: BLE001
        print(f"  failed {url}: {e}")
        return None


def save(raw: bytes, out: Path) -> None:
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    tw, th = 1200, 675  # 16:9, big enough for a 1920px share card's photo half
    r = max(tw / w, th / h)
    im = im.resize((max(tw, int(w * r)), max(th, int(h * r))), Image.LANCZOS)
    w, h = im.size
    im = im.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th))
    im.save(out, "WEBP", quality=82, method=6)


def main() -> int:
    data = json.loads((ROOT / "data" / "app-photos.json").read_text(encoding="utf-8"))
    photos, galleries = data.get("photos", {}), data.get("galleries", {})
    THUMBS.mkdir(parents=True, exist_ok=True)
    done = 0
    for pid, url in photos.items():
        if "uncharteditinerary.com" in url or "stayodds.com" in url:
            continue
        out = THUMBS / f"{pid}.webp"
        if out.exists() and out.stat().st_size > 2500:
            continue
        for u in [url] + [g for g in galleries.get(pid, []) if g != url][:3]:
            raw = fetch(u)
            if raw:
                try:
                    save(raw, out)
                    done += 1
                    print(f"  saved {pid}")
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"  bad image {pid}: {e}")
    print(f"Saved {done} hotel photos on our site")
    return 0


if __name__ == "__main__":
    sys.exit(main())
