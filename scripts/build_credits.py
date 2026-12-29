#!/usr/bin/env python3
"""/credits/ — photographers of the destination photos used in the apps (Wikimedia Commons, free licences)."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from build_award_lists import PAGE_CSS, _shell

ROOT = Path(__file__).resolve().parent.parent


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


LICENCES = {"CC BY-SA": "by-sa", "CC BY": "by", "CC0": "zero"}


def _licence(lic: str) -> str:
    m = re.match(r"(CC BY-SA|CC BY) (\d\.\d)$", lic or "")
    return f'<a href="https://creativecommons.org/licenses/{LICENCES[m[1]]}/{m[2]}/" target="_blank" rel="noopener">{esc(lic)}</a>' if m else esc(lic)


def _app_photos() -> str:
    """The other photos in the app. The list is made by scripts/photo-credits.py in the app's repo."""
    try:
        data = json.loads((ROOT / "data" / "app-photo-credits.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    out = []
    for key, head in (("countries", "Countries"), ("places", "Cities"), ("roads", "Famous roads"), ("planes", "Planes"), ("hotels", "Hotels")):
        rows = "".join(
            f'<li><span translate="no"><a href="{esc(page)}" target="_blank" rel="noopener">{esc(what)}</a>: {esc(by or "Wikimedia Commons")}</span>, {_licence(lic)}</li>'
            for what, by, lic, page in data.get(key, [])
        )
        if rows:
            out.append(f'<details class="pg-more is-card" id="{key}"><summary>{head} ({rows.count("<li>")})</summary><ul class="cr-list">{rows}</ul></details>')
    return "".join(out)


def write_credits(dist: Path, template: str) -> list[str]:
    try:
        meta = json.loads((ROOT / "data" / "regional-photos.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    head = re.sub(r"<title>.*?</title>", "<title>Photo and data credits | StayOdds</title>", head, flags=re.S)
    rows = []
    for key, c in sorted(meta.get("credits", {}).items()):
        place = key.replace("region-", "").replace("-", " ").title()
        title = re.sub(r"^File:", "", c.get("title", "")).rsplit(".", 1)[0]
        rows.append(
            f'<li class="cr-row"><div><strong>{esc(place)}</strong>'
            f'<div class="al-meta"><a href="{esc(c.get("page"))}" target="_blank" rel="noopener">{esc(title)}</a></div></div>'
            f'<div class="al-score" style="text-align:right">{esc(c.get("author"))}<br>{esc(c.get("licence"))}</div></li>'
        )
    more = _app_photos()
    body = (
        '<main><div class="al-wrap"><div class="al-eyebrow">Credits</div><h1>Photo and data credits</h1>'
        '<p class="al-sub">Hotel photos come from each hotel or our own stays. The destination photos the StayOdds apps show '
        "when a hotel has no photo of its own are by these Wikimedia Commons photographers, used under the licence shown "
        "(cropped and resized). Thank you.</p>"
        f'<details class="pg-more is-card"><summary>Destinations ({len(rows)})</summary><ol class="cr-list">{"".join(rows)}</ol></details>{more}'
        '<div class="pg-card" id="data"><h2>Data</h2><ul>'
        '<li>Usual weather: <a href="https://www.chelsa-climate.org/datasets/chelsa_climatologies" target="_blank" rel="noopener">CHELSA V2.1</a> (CC0), '
        'set to nearby weather stations from the <a href="https://www.ncei.noaa.gov/data/oceans/archive/arc0216/0253808/" target="_blank" rel="noopener">WMO Climatological Normals 1991-2020</a> and GHCN, both from NOAA.</li>'
        '<li><span>Sea, snow, humidity and clear sky:</span> <span translate="no">NOAA, NASA POWER, MeteoSwiss, GeoSphere Austria (CC BY 4.0), Finnish Meteorological Institute (CC BY 4.0), Japan Meteorological Agency</span></li>'
        '<li>Live planes: <a href="https://adsb.lol" target="_blank" rel="noopener">adsb.lol</a>, open data under the <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noopener">ODbL 1.0</a>.</li>'
        '<li>Flight routes: <a href="https://www.adsbdb.com" target="_blank" rel="noopener">adsbdb.com</a>.</li>'
        '<li>Satellite pictures on the flight maps in the StayOdds app: <a href="https://cloudless.eox.at" target="_blank" rel="noopener">Sentinel-2 cloudless by EOX</a> (Contains modified Copernicus Sentinel data 2025), <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a>.</li>'
        '<li>The Earth at night in the StayOdds app: NASA Earth Observatory, Black Marble 2016.</li></ul></div></div></main>'
    )
    out = dist / "credits"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(head.replace("</head>", PAGE_CSS + "</head>", 1) + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return ["/credits/"]
