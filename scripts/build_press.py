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
RAW = "https://raw.githubusercontent.com/spinstorms/stayscore-app/fc4079e18ccbd0fd290c451edb8ad26e71778c1b/promo-artwork"
TREE = "https://github.com/spinstorms/stayscore-app/tree/fc4079e18ccbd0fd290c451edb8ad26e71778c1b/promo-artwork"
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
.pk-changes{list-style:none;padding:0;margin:0 0 18px}
.pk-changes li{position:relative;padding:9px 0 9px 66px;border-top:1px solid #EADBCD;font-size:15px;line-height:1.5}
.pk-changes li:first-child{border-top:0}
.pk-changes span{position:absolute;left:0;top:10px;min-width:50px;text-align:center;font-size:12px;font-weight:800;border-radius:999px;padding:2px 7px;background:#FFF4EC;color:#E8501A}
.pk-feat{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.pk-feat div{background:#fff;border:1px solid #EADBCD;border-radius:16px;padding:14px 16px}
.pk-feat strong{display:block;font-size:16px;margin-bottom:4px}
.pk-feat p{margin:0;font-size:14.5px;color:#4a443c;line-height:1.5}
.pk-shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
.pk-shots figure{margin:0;border-radius:18px;background:linear-gradient(180deg,#FFF4EC,#FBDCC4);display:flex;flex-direction:column;justify-content:space-between;padding:18px 16px 12px}
.pk-shots img{display:block;width:auto;max-width:100%;max-height:340px;height:auto;margin:0 auto}
.pk-shots figcaption{padding:12px 2px 0;font-size:13.5px;color:#3a2e25;font-weight:700;text-align:center}
.pk-store{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 0 12px}
.pk-store img{flex:none;height:440px;width:auto;border-radius:18px;scroll-snap-align:start;box-shadow:0 8px 24px rgba(0,0,0,.10)}
@media(max-width:600px){.pk-store img{height:380px}}
.pk-dl{display:flex;flex-wrap:wrap;gap:10px}
.pk-dl a{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;border-radius:999px;border:1px solid #E8501A;color:#E8501A;font-weight:800;text-decoration:none;font-size:14px}
.pk-dl a.solid{background:#E8501A;color:#fff}
.pk-try{background:#0b2540;color:#fff;border-radius:18px;padding:18px 20px;line-height:1.6;font-size:15px}
.pk-try b{color:#FFB38F}
.pk-wrap h3{font-size:17px;margin:18px 0 8px}
.pk-shots a{color:inherit;text-decoration:none}
.pk-shots figcaption small{display:block;font-weight:600;color:#E8501A;margin-top:3px}
.pk-quote{font-size:18px;line-height:1.5;border-left:4px solid #E8501A;padding:4px 0 4px 16px;margin:8px 0 0;color:#2a241f}
</style>
"""

FEATURES = [
    ("A flight board that uses the hinge", "Half-open a foldable such as iPhone Duo, Galaxy Z Fold or Pixel Fold on a flight day for a full-screen flight board with your hotel in it. The map stays on your plane, then zooms to the airport and your hotel after landing, with the hotel's StayOdds %, the drive time and your baggage belt. In the air, open the phone wider to see where the plane will be later."),
    ("Taxi card and bedside clock", "The taxi card shows the driver your hotel's name and street in the local script, Thai for example. At night, stand a foldable half open for a dim amber clock with the sunrise time and tomorrow's weather."),
    ("Road trip planner", "Choose a start, a finish and how many hours you want to drive each day, and StayOdds picks the three best hotels for each night."),
    ("Price watch on booked stays", "StayOdds tells you when the hotel you've booked is cheaper than what you paid."),
    ("One honest score", "Every hotel gets a StayOdds %: the odds you'll have a great stay, built from verified guest reviews, published critics, major awards and our own filmed stays. Tap any score to see exactly how it was made."),
    ("{n:,} luxury hotels", "MICHELIN Keys, World's 50 Best, LA LISTE and Travel + Leisure winners on a 3D globe, filterable by brand, price, month and type of stay (overwater villas, safari lodges, ski, ryokans…)."),
    ("Trip planner with live prices", "Build a multi-stop trip with hotels, flights, seaplanes and transfers on one map and timeline, with live room prices for your dates and a score for the whole trip. Fly My Trip replays it as a 3D flyover."),
    ("Rate Scout: cheapest dates, with VIP perks", "Checks live prices for a hotel over the next six weeks or the whole season and lists the cheapest stays first. Every stay is priced twice, at the standard rate and at the WhataHotel! VIP perks rate, which can add breakfast, hotel credit or an upgrade."),
    ("Ask StayOdds (on-device AI)", "Describe a trip in a sentence, like \"quiet beach hotel for two in May\", and StayOdds picks hotels from its scores and says why each one fits. It runs on the phone with Apple Intelligence or Gemini Nano, so it's free and private."),
    ("Live flights", "Flights draw along a realistic route with boarding-pass cards, local and home times, and a Live Activity on the Lock Screen, Dynamic Island and Apple Watch (live notification on Android). Every flight sits on one Flights screen with the weather where you land, and a Family tab follows other people's flights."),
    ("Weather for the whole trip", "A page for each stop like Apple Weather: the forecast hour by hour, the sea, air quality, sunshine and golden hour, or the usual weather for dates further off."),
    ("Head to head", "Put two or three hotels side by side and StayOdds says which wins and why, then share it as a picture card."),
    ("Everywhere you are", "Home Screen, Lock Screen, StandBy and CarPlay widgets, Apple Watch app and complications, Siri, iPad, Mac and foldables including iPhone Duo and Pixel Fold. 12 languages."),
    ("Price-drop alerts", "Switch on an alert under any live price and StayOdds tells you when it falls for your dates."),
    ("Made by travellers", "From The Uncharted Itinerary, the luxury hotel YouTube channel: our own hotel films are linked to each score, and we say where we disagree with guests."),
]

SHOTS = [  # Oliver's light-mode captures (5 Dec 2026) in Apple's official device frames
    ("ipad-home.webp", 800, "iPad: Home with the trip map, Score of the Day and top picks"),
    ("duo-hotel-verdict.webp", 1100, "iPhone Duo: every score explained, with the verdict"),
    ("duo-map-kyoto.webp", 1100, "iPhone Duo: the map with brand logos and scores"),
    ("ipad-trip-globe.webp", 800, "iPad: plan the whole trip, flights included"),
    ("duo-guest-ratings.webp", 760, "iPhone Duo: every review site, side by side"),
    ("duo-head-to-head.webp", 1100, "iPhone Duo: head to head, with the gap in points"),
    ("iphone-widgets.webp", 520, "iPhone: Home Screen widgets with real hotel photos"),
]

SHOTS_143 = [  # iPhone 17 Pro and Apple Watch Ultra 4 captures, 14 Dec 2026, current code (1.4.3), Apple's official frames (assets/app-page/framed-143)
    ("home-flight-delayed.webp", 600, 1226, "full/", "Home on flight day: the flight card shows the new time, with the old one crossed out"),
    ("hotel-amangiri-score.webp", 600, 1226, "full/", "A hotel's score with the gap between guests and critics, and the brand logo"),
    ("live-activity-tg917.webp", 900, 385, "", "The flight on the Lock Screen: time to landing, the weather in Bangkok and the time at home"),
    ("watch-travel-tg917.webp", 420, 636, "", "Apple Watch: the new Travel page with the next flight"),
]

NEW_141 = [
    ("Flights", "Every flight in your trips in one place, on a live globe on iPhone and a map on Android, with a countdown, the gate once it's known, the terminal and the weather where you land. It opens from the trip planner's plane button and from Home when a flight is coming up, and the two screens open each other."),
    ("Passport", "The year's flights on a globe, with the miles, the hours in the air, and the airports and countries."),
    ("A flight pass for Apple Wallet (iPhone)", "A pass laid out like a boarding pass, added from the Flights screen."),
    ("A Lock Screen card that starts by itself", "On iPhone the flight's Live Activity starts on its own on the day (iOS 17.2 or newer), and a plane moves along the route between updates. When the flight is more than a day away, the Dynamic Island shows the days to go. On Android an ongoing notification shows the flight \"in N days\". Both can be turned off in Settings."),
    ("Family flights", "A Family tab on the Flights screen follows other people's flights: type a name, a flight number and a date, and the flight shows with the times, terminal and the weather where they land, on the Home Screen widget too. It stays on the phone and isn't added to any trip."),
    ("A full weather page for every stop", "Laid out like Apple Weather, with a sky that matches the weather: the hour by hour forecast with temperature, rain and wind views, each day of the stay, and tiles for sunrise and sunset, UV, wind, sea temperature and waves, air quality and pollen, sunshine, golden hour and the moon. A Highlights card says how the forecast compares with the usual for those dates and picks the best day to be outside. Within 16 days it's the forecast; further off, the usual weather from ten years of records."),
    ("Foldables", "On Pixel Fold the travel boards use the outer screen in tent mode, so they face you, and the new screens are laid out for iPhone Duo."),
    ("Settings", "A new Settings screen behind the gear button on Home: appearance (Automatic, Light, Dark, Midnight, Sunset), language, temperature unit, currency, home time zone, the trip countdown, the privacy fold on foldables, and links to the guide, welcome tour, what's new, rating and contact."),
]

NEW_135 = [
    ("App Clip (iPhone)", "Open any hotel's StayOdds card from a stayodds.com link, a QR code or an NFC tag, without installing the app."),
    ("Stay passes in Apple Wallet (iPhone)", "Check-in and check-out in the hotel's own time, a photo, the hotel's logo and its StayOdds %. The pass comes up on the Lock Screen on check-in day and when you're near the hotel."),
    ("Flight board widget", "Your next flight on the Home Screen, on iPhone and Android."),
    ("Apple Watch", "The taxi card and the bedside clock on your wrist, and a Taxi card complication for the watch face."),
    ("Airport map after landing", "The map zooms to your terminal, with indoor floor plans where Google has them."),
    ("Trip recap", "A picture of your trip to share: the route map, your hotels, the flags, the nights, the kilometres flown and your own star ratings."),
    ("A taxi card for every country", "Hotel names and streets as local people write them, taken from OpenStreetMap, under a hand-written \"Please take me to\"."),
    ("Smaller changes", "Every new feature is translated into 11 languages, the flight board has zoom buttons and frames the route better, and a crash when restarting after an update is fixed."),
]

NEW_136 = [
    ("Directions inside the app", "The route shows on StayOdds's own map with the hotel's logo, with Drive, Walk and Transit times and the steps. Start in Maps hands over for turn-by-turn. Routes come from Apple Maps on iPhone and OpenStreetMap on Android."),
    ("A taxi card that speaks", "The card goes to full brightness and keeps the screen on. StayOdds reads the address and phrases aloud in the local language, which in Hong Kong means Cantonese."),
    ("Add to Calendar", "Stays and flights go into the phone's calendar."),
    ("Reminders as proper banners", "StayOdds asks once, when your first trip gets dates. The check-in day reminder comes at 8:30."),
    ("A bedside clock for the whole night", "It dims and stays on until morning, and a soft chime tells you the wake-up alarm is set."),
    ("Rating prompt", "When you open the recap of a finished trip, the phone's own rating box may ask you to rate StayOdds."),
]

SHOTS_141 = [  # iPhone Duo captures, 14 Dec 2026, in Apple's official iPhone Duo frame (assets/app-page/framed-142)
    ("weather-top.webp", 1600, 1147, "Trip weather: each stop's sky on the hotel's own photo, with Highlights"),
    ("flights-globe.webp", 1600, 1147, "Flights: every flight in your trips on a live globe"),
    ("weather-tiles.webp", 1600, 1147, "Trip weather: the hour by hour forecast and your days at each stop"),
    ("family-flight.webp", 1600, 1147, "Family: follow someone else's flight, here Mum's to New York"),
    ("trip-map.webp", 1600, 1147, "A trip on the map: flights, hotels, scores and each stop's forecast"),
    ("passport.webp", 1600, 1147, "Passport: the year's flight log on a globe"),
]

CHANGES = [  # one list, newest first, with the version each arrived in
    ("1.4.1", "Flights, Family flights and Passport", "every flight in your trips on a live globe, friends' and family's flights in their own tab, and the year's flying in a flight log"),
    ("1.4.1", "A full weather page for every stop", "hour by hour with rain and wind views, the sea, air quality and pollen, sunshine, golden hour and a Highlights card"),
    ("1.4.1", "A Lock Screen flight card that starts by itself", "on iPhone (iOS 17.2 or newer), with a flight countdown notification on Android"),
    ("1.4.1", "Wallet flight passes and a Settings screen", "a boarding-pass style flight pass in Apple Wallet, passes in Google Wallet on Android, and one place for appearance, language, units and currency"),
    ("1.3.6", "Directions inside the app", "Drive, Walk and Transit to your hotel on StayOdds's own map, a taxi card that reads the address aloud, and Add to Calendar"),
    ("1.3.5", "App Clip, stay passes and a trip recap", "a hotel's card without installing the app, Apple Wallet passes for each stay, a flight board widget and a picture of your trip to share"),
    ("1.3.4", "Fold, fly and land", "a flight board on folding phones, a bedside clock, a taxi card in the local script, an arrival card, a packing list from the forecast, price watch on booked stays and a road trip planner"),
    ("1.3.0", "Ask StayOdds and Rate Scout", "on-device AI that finds hotels from a sentence, and the cheapest dates for a hotel with the VIP perks rate alongside the standard one"),
]

NEW_SHOTS = [  # iPhone Duo captures, 11 Dec 2026, in Apple's official iPhone Duo frames (assets/app-page/framed-142)
    ("tent-flight-board-landed-bangkok.webp", 1600, 1147, "Flight board after landing in Bangkok, with the Airport map button"),
    ("taxi-card-thai-capella-bangkok.webp", 1600, 1147, "Taxi card in Thai for Capella Bangkok"),
    ("around-you-board-bangkok.webp", 1600, 1147, "Around you at Capella Bangkok, with the taxi card and bedside clock one tap away"),
    ("bedside-clock-bangkok.webp", 1600, 1147, "Bedside clock at night in Bangkok"),
    ("folded-duo-trip-page-thailand.webp", 900, 1257, "iPhone Duo folded: a Thailand trip with its Trip recap button"),
]

PHONE_SHOTS = [f"iphone-{i:02d}.webp" for i in range(1, 8)]  # the App Store screenshots (iPhone 6.9")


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
        f'<p class="al-sub">Picking a luxury hotel shouldn\'t be a gamble. StayOdds gives every hotel one honest score, then helps you plan the whole trip around it. Free on iPhone, iPad, Mac and Apple Watch. The Android app is in closed testing on Google Play, and everything also works at stayodds.com.</p>'
        f'<div class="pk-hero"><img src="/assets/outreach/stayodds-email-banner.jpg?v=1" width="1200" height="750" alt="StayOdds on iPhone and Apple Watch: a delayed flight on Home, the flight on the Lock Screen, the score for Amangiri and the Watch Travel page"></div>'
        '<div class="pk-dl" style="margin:0 0 22px">'
        f'<a class="solid" href="{APP_STORE}" target="_blank" rel="noopener">Download on the App Store</a>'
        f'<a href="mailto:{EMAIL}?subject=StayOdds%20press">Email us</a>'
        f'<a href="{YOUTUBE}" target="_blank" rel="noopener">Our YouTube channel</a></div>'
        f'<div class="pk-facts">{"".join(f"<div class=pk-fact><b>{esc(a)}</b><span>{esc(b)}</span></div>" for a, b in facts)}</div>'
        '<h2>New in 1.4.1</h2>'
        '<div class="pk-try" style="margin-bottom:12px">StayOdds 1.4.1 is on the App Store. On Android it is in Google Play testing. '
        'Most of it reaches phones already on StayOdds through an in-app update: a <b>Flights</b> screen with every flight on a live globe, <b>Family flights</b> for following someone else\'s flight, '
        'a <b>Passport</b> of the year\'s flying, a <b>full weather page</b> for every stop of a trip and a new <b>Settings</b> screen.</div>'
        f'<div class="pk-feat">{"".join(f"<div><strong>{esc(t)}</strong><p>{esc(d)}</p></div>" for t, d in NEW_141)}</div>'
        "<h2>Every version</h2>"
        f'<ul class="pk-changes">{"".join(f"<li><span>{esc(v)}</span><b>{esc(t)}:</b> {esc(d)}.</li>" for v, t, d in CHANGES)}</ul>'
        '<div class="pk-try">Luxury hotel prices move by hundreds of pounds from one week to the next, and the rate with breakfast included is sometimes cheaper than the room on its own. Finding that means checking every date on two sites. '
        '<b>Rate Scout</b> does the checking: on 9 December 2026 it found 4 nights at Four Seasons Resort Koh Samui (20 to 24 January 2027) at £7,349 on the WhataHotel! VIP perks rate with breakfast, £364 less than the standard rate of £7,713 for the same dates. '
        '<b>Ask StayOdds</b> runs on the phone with Apple Intelligence on iPhone 15 Pro and newer, and Gemini Nano on recent Pixel and Galaxy phones, so it is free and private. <a href="/rate-scout/">How Rate Scout works</a></div>'
        '<h2>Try it in two minutes</h2>'
        '<div class="pk-try">Open the app and the <b>demo trip</b> (Grand Asia &amp; Maldives) is already there with its flights. '
        'Tap the plane on the map for every flight on a globe, open any hotel to see <b>how its score was made</b>, and use the <b>Demo</b> card on Home '
        'to play the <b>demo flight</b> on your Lock Screen and Dynamic Island. Hide the demo there any time, or bring it back.</div>'
        "<h2>What it does</h2>"
        f'<div class="pk-feat">{"".join(f"<div><strong>{esc(t)}</strong><p>{esc(d)}</p></div>" for t, d in ((t.replace("{n:,}", f"{n:,}"), d) for t, d in FEATURES))}</div>'
        "<h2>App Store screenshots</h2>"
        f'<div class="pk-store">{"".join(f"<img src=/assets/app-page/store/{f}?v=1 width=600 height=1304 loading=lazy alt=\"StayOdds App Store screenshot {i}\">" for i, f in enumerate(PHONE_SHOTS, 1))}</div>'
        "<h2>Newest screens</h2>"
        f'<div class="pk-shots">{"".join(f"<figure><a href=/assets/app-page/framed-143/{full}{f} target=_blank rel=noopener><img src=/assets/app-page/framed-143/{f}?v=1 width={w} height={h} loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}<small>Full size</small></figcaption></a></figure>" for f, w, h, full, c in SHOTS_143)}</div>'
        "<h2>New screens in 1.4.1</h2>"
        f'<div class="pk-shots">{"".join(f"<figure><a href=/assets/app-page/framed-142/full/{f} target=_blank rel=noopener><img src=/assets/app-page/framed-142/{f}?v=1 width={w} height={h} loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}<small>Full size</small></figcaption></a></figure>" for f, w, h, c in SHOTS_141)}</div>'
        "<h2>Screens from 1.3.5 and 1.3.6</h2>"
        f'<div class="pk-shots">{"".join(f"<figure><a href=/assets/app-page/framed-142/full/{f} target=_blank rel=noopener><img src=/assets/app-page/framed-142/{f}?v=1 width={w} height={h} loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}<small>Full size</small></figcaption></a></figure>" for f, w, h, c in NEW_SHOTS)}</div>'
        "<h2>In the app</h2>"
        f'<div class="pk-shots">{"".join(f"<figure><img src=/assets/app-page/framed/{f}?v=1 loading=lazy alt=\"{esc(c)}\"><figcaption>{esc(c)}</figcaption></figure>" for f, w, c in SHOTS)}</div>'
        "<h2>Downloads</h2>"
        '<div class="pk-dl">'
        '<a href="/assets/outreach/stayodds-email-banner.jpg" target="_blank" rel="noopener">Banner, newest screens (1200×750 JPG)</a>'
        '<a href="/assets/outreach/stayodds-email-banner@2x.png" target="_blank" rel="noopener">Banner, newest screens (2400×1500 PNG)</a>'
        f'<a href="{RAW}/final-v8/header-3840x1646.png" target="_blank" rel="noopener">Header artwork (3840×1646)</a>'
        f'<a href="{RAW}/final-v8/search-3840x2560.png" target="_blank" rel="noopener">3:2 artwork (3840×2560)</a>'
        f'<a href="{TREE}/final-v8/iphone-6.9" target="_blank" rel="noopener">iPhone screenshots (full size)</a>'
        f'<a href="{TREE}/final-v8/ipad-13" target="_blank" rel="noopener">iPad screenshots (full size)</a>'
        f'<a href="{TREE}/final-v7/duo" target="_blank" rel="noopener">iPhone Duo screenshots (full size)</a>'
        f'<a href="{RAW}/youtube/stayodds-app-qr.png" target="_blank" rel="noopener">App QR code</a>'
        '<a href="/assets/stayodds-logo.png" target="_blank" rel="noopener">Logo (PNG)</a></div>'
        "<h2>About us</h2>"
        "<p>StayOdds is made by <strong>The Uncharted Itinerary</strong>, a UK-based YouTube channel reviewing luxury hotels around the world. "
        "We built it because review sites, critics and awards rarely agree, and we wanted one honest number we'd trust ourselves.</p>"
        "<p>StayOdds is designed by Oliver and built with Claude, Anthropic's AI, which wrote much of the app's code.</p>"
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
