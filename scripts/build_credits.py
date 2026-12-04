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


def write_credits(dist: Path, template: str) -> list[str]:
    try:
        meta = json.loads((ROOT / "data" / "regional-photos.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    head = re.sub(r"<title>.*?</title>", "<title>Photo credits | StayOdds</title>", head, flags=re.S)
    rows = []
    for key, c in sorted(meta.get("credits", {}).items()):
        place = key.replace("region-", "").replace("-", " ").title()
        title = re.sub(r"^File:", "", c.get("title", "")).rsplit(".", 1)[0]
        rows.append(
            f'<li class="al-row" style="grid-template-columns:1fr auto"><div><strong>{esc(place)}</strong>'
            f'<div class="al-meta"><a href="{esc(c.get("page"))}" target="_blank" rel="noopener">{esc(title)}</a></div></div>'
            f'<div class="al-score" style="text-align:right">{esc(c.get("author"))}<br>{esc(c.get("licence"))}</div></li>'
        )
    body = (
        '<main><div class="al-wrap"><div class="al-eyebrow">Credits</div><h1>Photo credits</h1>'
        '<p class="al-sub">Hotel photos come from each hotel or our own stays. The destination photos the StayOdds apps show '
        "when a hotel has no photo of its own are by these Wikimedia Commons photographers, used under the licence shown "
        "(cropped and resized). Thank you.</p>"
        f'<ol class="al-list">{"".join(rows)}</ol></div></main>'
    )
    out = dist / "credits"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(head.replace("</head>", PAGE_CSS + "</head>", 1) + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return ["/credits/"]
