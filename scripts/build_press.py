#!/usr/bin/env python3
"""/press/ — press kit for journalists, reviewers and creators: facts, features, screenshots, downloads, contact.
Numbers come from the directory at build time. Full-size downloads link to the public GitHub copy (no site bandwidth)."""
from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from build_award_lists import PAGE_CSS, _shell

SITE = "https://stayodds.com"
RAW = "https://raw.githubusercontent.com/spinstorms/stayscore-app/510e6ad7d23e12259ccbea871bc9d49f5829f0db/promo-artwork"
APP_STORE = "https://apps.apple.com/app/id6839838086"
YOUTUBE = "https://www.youtube.com/@TheUnchartedItinerary"
EMAIL = "hello@uncharteditinerary.com"


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


CSS = """
<style>
.pk-hero{border-radius:22px;overflow:hidden;box-shadow:0 10px 32px rgba(15,23,42,.16);margin:6px 0 22px}
.pk-hero img{display:block;width:100%;height:auto}
.pk-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:0 0 26px}
.pk-fact{background:#FFF4EC;border:1px solid #F7C9AE;border-radius:16px;padding:14px 16px}
.pk-fact b{display:block;font-size:26px;color:#E8501A;letter-spacing:-.5px}
.pk-fact span{font-size:13.5px;color:#5b4a3f;font-weight:600}
.pk-wrap h2{font-size:22px;margin:28px 0 10px}
.pk-feat{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.pk-feat div{background:#fff;border:1px solid #EADBCD;border-radius:16px;padding:14px 16px}
.pk-feat strong{display:block;font-size:16px;margin-bottom:4px}
.pk-feat p{margin:0;font-size:14.5px;color:#4a443c;line-height:1.5}
.pk-shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.pk-shots figure{margin:0;border-radius:16px;overflow:hidden;background:#1f1a16}
.pk-shots img{display:block;width:100%;height:auto}
.pk-shots figcaption{padding:9px 12px;font-size:13.5px;color:#f4ede3;font-weight:600}
.pk-dl{display:flex;flex-wrap:wrap;gap:10px}
.pk-dl a{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;border-radius:999px;border:1px solid #E8501A;color:#E8501A;font-weight:800;text-decoration:none;font-size:14px}
.pk-dl a.solid{background:#E8501A;color:#fff}
.pk-try{background:#0b2540;color:#fff;border-radius:18px;padding:18px 20px;line-height:1.6;font-size:15px}
.pk-try b{color:#FFB38F}
.pk-quote{font-size:18px;line-height:1.5;border-left:4px solid #E8501A;padding:4px 0 4px 16px;margin:8px 0 0;color:#2a241f}
</style>
"""

FEATURES = [
    ("One honest score", "Every hotel gets a StayOdds %: the odds you'll have a great stay, built from verified guest reviews, published critics, major awards and our own filmed stays. Tap any score to see exactly how it was made."),
    ("Nearly 4,000 luxury hotels", "MICHELIN Keys, World's 50 Best, LA LISTE and Travel + Leisure winners on a 3D globe, filterable by brand, price, month and type of stay (overwater villas, safari lodges, ski, ryokans…)."),
    ("Trip planner with live prices", "Build a multi-stop trip with hotels, flights, seaplanes and transfers on one map and timeline, with live room prices for your dates and a score for the whole trip. Fly My Trip replays it as a 3D flyover."),
    ("Live flights", "Flights draw along a realistic route with boarding-pass cards, local and home times, and a Live Activity on the Lock Screen, Dynamic Island and Apple Watch (live notification on Android)."),
    ("Head to head", "Put two or three hotels side by side and StayOdds says which wins and why, then share it as a picture card."),
    ("Everywhere you are", "Home Screen, Lock Screen, StandBy and CarPlay widgets, Apple Watch app and complications, Siri, iPad, Mac and foldables including iPhone Duo and Pixel Fold. 12 languages."),
    ("Price-drop alerts", "Switch on an alert under any live price and StayOdds tells you when it falls for your dates."),
    ("Made by travellers", "From The Uncharted Itinerary, the luxury hotel YouTube channel: our own hotel films are linked to each score, and we say where we disagree with guests."),
]

SHOTS = [
    ("home.webp", "Home: Score of the Day, your trip and the best odds near you"),
    ("trip-planner.webp", "Every score explained: guests, critics, awards and our stay"),
    ("map-awards.webp", "Nearly 4,000 luxury stays on a 3D globe, filtered by award"),
    ("hotel-score.webp", "Trip planner: hotels, flights and transfers with live prices"),
    ("head-to-head.webp", "Head to head: which hotel wins, and why"),
    ("insights.webp", "Insights: how 13.9 million guest reviews rate luxury hotels"),
]

PHONE_SHOTS = [
    ("phone-home.webp", "Home on iPhone"),
    ("phone-search.webp", "Explore and search"),
    ("phone-map.webp", "The globe"),
    ("phone-trip.webp", "Your trip, live"),
    ("phone-h2h.webp", "Head to head"),
]


def write_press(dist: Path, hotels: list[dict[str, Any]], template: str) -> list[str]:
    head, foot = _shell(template)
    head, foot = head.replace('"../../', '"/').replace("'../../", "'/"), foot.replace('"../../', '"/').replace("'../../", "'/")
    n = len(hotels)
    countries = len({h.get("country") for h in hotels if h.get("country")})
    filmed = sum(1 for h in hotels if h.get("visitedByUs"))
    reviews = 0
    for h in hotels:
        lic = ((h.get("verifiedGuest") or {}).get("licensed") or {})
        try:
            reviews += int(lic.get("reviewCount") or 0)
        except Exception:
            pass
    title = "StayOdds press kit"
    desc = f"StayOdds: Your Travel Sidekick. One honest score for {n:,} luxury hotels, 3D trips, live flights, widgets, Siri and Apple Watch. Facts, screenshots, logos and contact."
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(title)} | StayOdds</title>", head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + f"{SITE}/press/" + m.group(2), head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), head)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    facts = [
        (f"{n:,}", "luxury hotels scored"),
        (f"{countries}", "countries"),
        (f"{reviews / 1e6:.1f}M+" if reviews >= 1e6 else f"{reviews:,}", "verified guest reviews behind the scores"),
        (f"{filmed}", "hotels we've filmed ourselves"),
        ("12", "languages"),
        ("Free", "iPhone, iPad, Mac and Apple Watch"),
    ]
    body = (
        '<main><div class="al-wrap pk-wrap"><div class="al-eyebrow">Press kit</div>'
        "<h1>StayOdds: Your Travel Sidekick</h1>"
        f'<p class="al-sub">Picking a luxury hotel shouldn\'t be a gamble. StayOdds gives every hotel one honest score, then helps you plan the whole trip around it. Free on iPhone, iPad, Mac and Apple Watch; Android coming soon, and everything also works at stayodds.com.</p>'
        f'<div class="pk-hero"><img src="/assets/press/stayodds-press-hero.webp" width="1920" height="823" alt="StayOdds on iPhone, iPhone Duo, iPad and Apple Watch"></div>'
        '<div class="pk-dl" style="margin:0 0 22px">'
        f'<a class="solid" href="{APP_STORE}" target="_blank" rel="noopener">Download on the App Store</a>'
        f'<a href="mailto:{EMAIL}?subject=StayOdds%20press">Email us</a>'
        f'<a href="{YOUTUBE}" target="_blank" rel="noopener">Our YouTube channel</a></div>'
        f'<div class="pk-facts">{"".join(f"<div class=pk-fact><b>{esc(a)}</b><span>{esc(b)}</span></div>" for a, b in facts)}</div>'
        '<h2>Try it in two minutes</h2>'
        '<div class="pk-try">Open the app and the <b>demo trip</b> (Grand Asia &amp; Maldives) is already there with its flights. '
        'Tap <b>Fly My Trip</b> on the map for the 3D flyover, open any hotel to see <b>how its score was made</b>, and use the <b>Demo</b> card on Home '
        'to play the <b>demo flight</b> on your Lock Screen and Dynamic Island. Hide the demo there any time, or bring it back.</div>'
        "<h2>What it does</h2>"
        f'<div class="pk-feat">{"".join(f"<div><strong>{esc(t)}</strong><p>{esc(d)}</p></div>" for t, d in FEATURES)}</div>'
        "<h2>Screenshots</h2>"
        f'<div class="pk-shots">{"".join(f"<figure><img src=/assets/app-page/{f}?v=2 width=1400 height=985 loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}</figcaption></figure>" for f, c in SHOTS)}</div>'
        f'<div class="pk-shots pk-phones" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))">{"".join(f"<figure><img src=/assets/app-page/{f}?v=2 width=700 height=1029 loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}</figcaption></figure>" for f, c in PHONE_SHOTS)}</div>'
        "<h2>Downloads</h2>"
        '<div class="pk-dl">'
        f'<a href="{RAW}/final-v5/stayodds-apple-header-3840x1646.png" target="_blank" rel="noopener">Header artwork (3840×1646)</a>'
        f'<a href="{RAW}/final-v5/stayodds-apple-universal-5244x2950.png" target="_blank" rel="noopener">Wide artwork (5244×2950)</a>'
        f'<a href="{RAW}/final-v5/stayodds-apple-search-3840x2560.png" target="_blank" rel="noopener">3:2 artwork (3840×2560)</a>'
        f'<a href="{RAW}/youtube/stayodds-app-qr.png" target="_blank" rel="noopener">App QR code</a>'
        '<a href="/assets/stayodds-logo.png" target="_blank" rel="noopener">Logo (PNG)</a></div>'
        "<h2>About us</h2>"
        "<p>StayOdds is made by <strong>The Uncharted Itinerary</strong>, a UK-based YouTube channel reviewing luxury hotels around the world. "
        "We built it because review sites, critics and awards rarely agree, and we wanted one honest number we'd trust ourselves.</p>"
        '<p class="pk-quote">&ldquo;Every score shows its working: what guests say, what critics say, and what we found when we stayed.&rdquo;</p>'
        "<h2>Contact</h2>"
        f'<p>Interviews, review access and partnerships: <a href="mailto:{EMAIL}">{EMAIL}</a>. '
        f'Methodology: <a href="/methodology/">how StayOdds scores hotels</a>. Photo credits: <a href="/credits/">credits</a>.</p>'
        "</div></main>"
    )
    out = dist / "press"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(head.replace("</head>", PAGE_CSS + CSS + "</head>", 1) + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return ["/press/"]
