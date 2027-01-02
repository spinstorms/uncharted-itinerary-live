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
GOOGLE_PLAY = "https://play.google.com/store/apps/details?id=com.stayodds.app"
YOUTUBE = "https://www.youtube.com/@TheUnchartedItinerary"
EMAIL = "hello@uncharteditinerary.com"


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


CSS = """
<style>
/* Looks like the app (Oliver, 28 Dec 2026): photos and big numbers first, long lists behind a tap. Colours: stayscore-app DESIGN.md */
.pk-wrap{color:#0F2B33}
.pk-hero{position:relative;border-radius:24px;overflow:hidden;margin:6px 0 14px}
.pk-hero img{display:block;width:100%;height:auto}
.pk-wrap h1{margin:0 0 6px}
.pk-lead{font-size:19px;line-height:1.5;font-weight:600;margin:0 0 16px;max-width:760px;color:#0F2B33}
.pk-wrap h2{font-size:26px;font-weight:900;letter-spacing:-.02em;margin:34px 0 12px;color:#0F2B33}
.pk-both{display:flex;flex-direction:column}.pk-both section{min-width:0}.pk-and-first .pk-and{order:-1}
.pk-facts{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:0}
.pk-fact b,.pk-fact span{color:inherit}.pk-fact{border:0;border-radius:24px;padding:20px 22px;background:#fff;color:#0F2B33;min-height:138px;display:flex;flex-direction:column;justify-content:flex-end}
.pk-fact b{display:block;font-size:clamp(32px,4.6vw,50px);font-weight:900;letter-spacing:-.03em;line-height:1.05}
.pk-fact span{font-size:16px;font-weight:700;line-height:1.3;margin-top:4px}
.pk-fact.or{background:#C2410C;color:#fff}.pk-fact.gr{background:#0F7A5C;color:#fff}.pk-fact.rd{background:#DA1F26;color:#fff}
.pk-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.pk-tile{position:relative;display:block;aspect-ratio:1/1;border-radius:24px;overflow:hidden;background:#0F2B33;color:#fff!important;text-decoration:none!important}
.pk-tile img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.pk-tile::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(8,20,26,0) 30%,rgba(8,20,26,.74) 62%,rgba(8,20,26,.95))}
.pk-tile span{position:absolute;z-index:1;left:0;right:0;bottom:0;padding:14px 16px;font-size:14px;font-weight:600;line-height:1.3}
.pk-tile b{display:block;font-size:21px;font-weight:900;letter-spacing:-.02em;line-height:1.15;margin-bottom:3px}
.pk-tile .i,.pk-and-first .pk-tile .a{display:block}.pk-tile .a,.pk-and-first .pk-tile .i{display:none}
.pk-store{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding:2px 0 12px}
.pk-store>img{flex:none;height:440px;width:auto;border-radius:24px;scroll-snap-align:start}
.pk-store figure{flex:none;margin:0;scroll-snap-align:start;background:#fff;border-radius:24px;padding:14px;display:flex;flex-direction:column;justify-content:space-between}
.pk-store figure img{display:block;height:330px;width:auto;margin:0 auto;border-radius:14px}
.pk-store figure.w img{height:250px}
.pk-store figcaption{font-size:15px;font-weight:700;line-height:1.3;width:0;min-width:100%;padding:10px 4px 0;color:#0F2B33}
.pk-store a{color:inherit;text-decoration:none}
.pk-note{font-size:16.5px;line-height:1.5;margin:6px 0 0;max-width:820px;color:#0F2B33}
.pk-row{background:#fff;border-radius:24px;margin:0 0 12px}
.pk-row>summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:66px;padding:0 24px;font-size:19px;font-weight:800;letter-spacing:-.01em;color:#0F2B33}
.pk-row>summary::-webkit-details-marker{display:none}
.pk-row>summary::after{content:"";flex:none;width:10px;height:10px;border:solid #C2410C;border-width:0 3px 3px 0;transform:rotate(45deg);margin:-5px 4px 0 0}
.pk-row[open]>summary::after{transform:rotate(225deg);margin-top:5px}
.pk-in{padding:0 24px 22px;font-size:16.5px;line-height:1.55;color:#0F2B33}
.pk-in p{margin:0 0 10px}
.pk-feat{display:grid;grid-template-columns:repeat(2,1fr);gap:18px 32px}
.pk-feat strong{display:block;font-size:17px;margin-bottom:2px}
.pk-feat p{margin:0;font-size:16px;line-height:1.5;color:#4A443C}
.pk-changes{list-style:none;padding:0;margin:0}
.pk-changes li{padding:11px 0;border-top:1px solid #EDE3D3;font-size:16px;line-height:1.5}
.pk-changes li:first-child{border-top:0}
.pk-changes span{display:block;font-size:13px;font-weight:800;color:#4A443C}
.pk-dl{display:flex;flex-wrap:wrap;gap:10px}
.pk-dl a{display:inline-flex;align-items:center;min-height:46px;padding:0 20px;border-radius:999px;background:#fff;color:#0F2B33;font-weight:800;text-decoration:none;font-size:15.5px}
.pk-dl a.solid{background:#E8501A;color:#fff}
.pk-end{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:34px}
.pk-end>div{border-radius:24px;padding:24px;background:#fff;font-size:16.5px;line-height:1.55}
.pk-end>div.or{background:#C2410C;color:#fff}.pk-end .or a{color:#fff;font-weight:800}
.pk-end h2{margin:0 0 8px;color:inherit}.pk-end p{margin:0 0 10px}
.pk-tile:focus-visible,.pk-row>summary:focus-visible,.pk-dl a:focus-visible{outline:3px solid #E8501A;outline-offset:3px}
@media(max-width:900px){.pk-tiles{grid-template-columns:1fr 1fr}.pk-end{grid-template-columns:1fr}}
@media(max-width:600px){.pk-lead{font-size:17.5px}.pk-facts{grid-template-columns:1fr 1fr}.pk-fact{min-height:118px;padding:16px}.pk-fact span{font-size:15px}.pk-tile span{padding:12px;font-size:0}.pk-tile b{font-size:18px;margin:0}.pk-store>img{height:390px}.pk-store figure img{height:270px}.pk-store figure.w img{height:132px}.pk-feat{grid-template-columns:1fr}.pk-row>summary{padding:0 18px}.pk-in{padding:0 18px 18px}}
</style>
"""

# Photo tiles: guide topic, iPhone picture, Android picture, title, line. Pictures: stayscore-app press-kit-android/make_guide_tiles.py
TILES = [
    ("score", "score-ios", "score-and", "One honest %", "Guests, critics, awards and our stays"),
    ("flights", "flights-ios", "flights-and", "Your flight, live", "Gate, delays and landing time"),
    ("compare", "compare-ios", "compare-and", "Which hotel wins?", "Two or three, side by side"),
    ("best-month", "month-ios", "month-and", "The best month", "Weather and prices through the year"),
    ("map", "map-ios", "map-and", "Every hotel on a map", "With prices for your dates"),
    ("award-lists", "awards-ios", "awards-and", "The best hotels", "Top 10, Gold and MICHELIN Keys"),
    ("trips", "trip-ios", "trip-and", "The whole trip", "Hotels and flights in one place"),
    ("airport-boards", "boards-ios", "boards-and", "Airport boards", "Every flight leaving and landing"),
    ("airport-maps", "gates-ios", "gates-and", "Find your gate", "Food, shops and lounges too"),
    ("flightboard", "board-ios", "board-and", "A board on your tray", "Stand a foldable like a tent"),
    ("taxicard", "taxi", "taxi", "Show the driver", "The address in their language"),
    ("passport", "passport-ios", "passport", "Your Passport", "Every flight and stay"),
]


def _tile(t: tuple[str, ...]) -> str:
    i, ios, android, name, line = t
    img = lambda f, c: f'<img class="{c}" src="/assets/app-page/tiles/{f}.webp?v=8" width="960" height="768" loading="lazy" alt="">'
    return f'<a class="pk-tile" href="/guide/#{i}">{img(ios, "i")}{img(android, "a")}<span><b>{esc(name)}</b>{esc(line)}</span></a>'


def _list(rows: list[tuple[str, str]]) -> str:
    return '<div class="pk-feat">' + "".join(f"<div><strong>{esc(t)}</strong><p>{esc(d)}</p></div>" for t, d in rows) + "</div>"


def _row(title: str, inner: str) -> str:
    return f'<details class="pk-row"><summary>{esc(title)}</summary><div class="pk-in">{inner}</div></details>'


def _shots(folder: str, rows: list[tuple[str, str]], full: bool = True) -> str:
    out = []
    for f, c in rows:
        fig = f'<img src="/assets/app-page/{folder}/{f}?v=7" loading="lazy" alt="{esc(c)}"><figcaption>{esc(c)}</figcaption>'
        out.append(f'<figure><a href="/assets/app-page/{folder}/full/{f[:-5]}.jpg" target="_blank" rel="noopener">{fig}</a></figure>' if full else f"<figure>{fig}</figure>")
    return f'<div class="pk-store">{"".join(out)}</div>'


FEATURES = [
    ("One honest score", "Every hotel gets a StayOdds %: the odds you'll have a great stay, built from verified guest reviews, published critics, major awards and our own filmed stays. Tap any score to see exactly how it was made."),
    ("Over {n:,} luxury hotels", "MICHELIN Keys, World's 50 Best, LA LISTE and Travel + Leisure winners on a 3D globe, filterable by brand, price, month and type of stay (overwater villas, safari lodges, ski, ryokans…)."),
    ("Head to head", "Put two or three hotels side by side and StayOdds says which wins and why, then share it as a picture card."),
    ("Prices for your dates on the map", "Pick your dates and every hotel on the map shows its live price a night. Keep only the ones under your budget, and see the same prices in search."),
    ("Trip planner with live prices", "Build a multi-stop trip with hotels, flights, seaplanes and transfers on one map and timeline, with live room prices for your dates and a score for the whole trip. Fly My Trip replays it as a 3D flyover."),
    ("Rate Scout: cheapest dates, with VIP perks", "Checks live prices for a hotel over the next six weeks or the whole season and lists the cheapest stays first. Every stay is priced twice, at the standard rate and at the WhataHotel! VIP perks rate, which can add breakfast, hotel credit or an upgrade."),
    ("Ask StayOdds (on-device AI)", "Describe a trip in a sentence, like \"quiet beach hotel for two in May\", and StayOdds picks hotels from its scores and says why each one fits. It runs on the phone with Apple Intelligence or Gemini Nano, so it's free and private."),
    ("Road trip planner", "Choose a start, a finish and how many hours you want to drive each day, and StayOdds picks the three best hotels for each night."),
    ("Price watch on booked stays", "StayOdds tells you when the hotel you've booked is cheaper than what you paid."),
    ("Price-drop alerts", "Switch on an alert under any live price and StayOdds tells you when it falls for your dates."),
    ("Weather for the whole trip", "A page for each stop like Apple Weather: the forecast hour by hour, the sea, air quality, sunshine and golden hour, or the usual weather for dates further off."),
    ("Everywhere you are", "Home Screen, Lock Screen, StandBy and CarPlay widgets (or describe your own), Apple Watch app and complications, Siri, Messages, iPad, Mac, Android phones and tablets, Wear OS watches, and foldables: iPhone Duo and Android foldables (Galaxy Z Fold, Pixel Fold and others). 12 languages."),
    ("Taxi card and bedside clock", "The taxi card shows the driver your hotel's name and street in the local script, Thai for example. At night, stand a foldable half open for a dim amber clock with the sunrise time and tomorrow's weather."),
    ("Live flights", "Flights draw along a realistic route with boarding-pass cards, local and home times, and a Live Activity on the Lock Screen, Dynamic Island and Apple Watch (live notification on Android). Every flight sits on one Flights screen with the weather where you land, and a Family tab follows other people's flights."),
    ("A flight board that uses the hinge", "Stand a foldable such as iPhone Duo or an Android foldable (Galaxy Z Fold, Pixel Fold and others) up like a tent on a flight day for a full-screen flight board with your hotel in it. The map stays on your plane, then zooms to the airport and your hotel after landing, with the hotel's StayOdds %, the drive time and your baggage belt. In the air, open the phone wider to see where the plane will be later."),
    ("Made by travellers", "From The Uncharted Itinerary, the luxury hotel YouTube channel: our own hotel films are linked to each score, and we say where we disagree with guests."),
]

# 1.4.6: with Apple for review since 16 Dec 2026. Set True when the App Store has it (the guide's 1.4.6 tags change
# from "soon" at the same time)
LIVE_146 = True

NEW_DEC = [  # late December 2026 and 1 January 2027, newest first
    ("One question at a time", "New trips, filters, saving, bookings and changes all ask one thing per screen, with big buttons."),
    ("Add a flight, one question at a time", "Type the number, pick the day, then put it in a trip or keep it on its own."),
    ("Airport boards", "See every flight leaving and landing at an airport, with its gate or baggage belt. It covers airports in Norway, Finland, Sweden and Taiwan, and Amsterdam, Geneva, Lyon, Hamburg and Tel Aviv. The times come from the airports themselves."),
    ("Airport maps", "Find your gate, and the food, shops, lounges and toilets on the way. It covers 16 big airports, including Singapore, London Heathrow, Dubai and Hong Kong. Your gate has an orange flag. A map you have opened works without internet too."),
    ("Prices by month", "Some hotels only have prices for part of the year. They show “Prices by month” instead. Tap a month for the live price."),
    ("Watch it land", "The map follows the plane down to the runway, and the card counts the last minutes. It says Landed once a receiver hears the plane on the ground. Some flights have another name on the radio. KL 1013, for example, is KLM77C. StayOdds looks for both."),
    ("The plane itself, live", "While a flight is in the air, its page shows how high and how fast the plane is going, the wind around it and the country below. The figures come from volunteers' receivers on the ground, so there are gaps over oceans."),
    ("A new Apple Watch app", "Big buttons and one thing on each screen: the countdown, then the gate in very large numbers, then the time left in the air."),
    ("Folding phones, in every position", "Half open an iPhone Duo or an Android foldable like a laptop and every page splits at the fold. Stand it up like a tent and it becomes a flight board."),
    ("Past flights", "Add a flight you have already flown by its number, and it goes straight into your Passport."),
    ("Press and hold", "Hold the flight on Home to archive or delete it."),
    ("Hotels in pictures", "A hotel page opens with big photos for our stay, prices, weather, reviews and what is nearby. A tap opens the detail behind each one, on every phone, folded or open, and on iPad."),
    ("Type any flight number", "The list behind the search holds about 360,000 flight numbers from more than 800 airlines and is refreshed every day. If a number isn't there, StayOdds asks where you fly from and to."),
    ("Every review at a glance", "A hotel's page puts its scores side by side: our own filmed stay, guests, critics, and awards from the MICHELIN Guide, Forbes Travel Guide, LA LISTE, The World's 50 Best Hotels and Travel + Leisure."),
    ("StayOdds Gold", "StayOdds Gold is for hotels with an expert award, over 1,000 guest reviews and a score of 97% or more, and the Top 10 is the ten best of them. An orange logo marks hotels we stayed in ourselves and recommend."),
    ("Every colour means one thing", "Orange is StayOdds and anything you tap, green is guests, near-black is critics, yellow is sunshine and blue is water. The app shows its own palette, for day and for night, in Settings."),
    ("Quick view, or the full pages", "Home, Trips, Explore, Compare and Insights now open on one question and a few big photos. One tap shows the full page with all the maps, prices and scores, and each page remembers which one you chose."),
    ("A year of prices", "A chart on over 3,400 hotel pages shows what a usual night costs in every week of the year, with the cheapest and most expensive weeks, and the festivals and holidays behind the busy ones."),
    ("Where is warm, dry and good value", "Pick a month, or any of 126 places, and see the usual afternoon heat, the rain and how far prices sit above or below normal. In Bali, May has dry weather at the lowest price; July costs 19% more than usual."),
    ("Snow, warm seas and sticky heat", "Insights lists the snowiest places (Saariselkä in Finland has snow on the ground 206 days a year), the warmest sea, humidity, blue skies, cool nights and daylight, from public weather records."),
    ("Compare two or three hotels", "Scores, price and weather month by month, and one map with the distance to the airport, the town and the beach. One line says which hotel wins and why. If friends need to decide, send them a voting link that opens in any browser."),
    ("Follow any flight by its number", "Gate, delays, landing time and the plane's position on a map. Updates keep arriving on the free messaging Wi-Fi many airlines offer. Friends can follow from a web link without the app."),
    ("A passport that opens like a book", "A page for each country, with your flights and a stamp for every hotel. Past trips can come from the places in your photos, or from Flighty, myFlightradar24 and OpenFlights. The Passport stays on your phone and in your own iCloud."),
    ("Ask about weather and prices", "Ask StayOdds uses the same monthly weather and prices in its answers, on the phone, with Apple Intelligence or Gemini Nano. People who use Claude or ChatGPT can connect StayOdds there too."),
    ("Photos without internet", "On iPhone, from version 1.7.9, 1,000 hotel photos are built into the app, so they show on the plane."),
]

NEW_146 = [
    ("Plan it like Uncharted Itinerary", "Type \"a week in Thailand in March\" and get a route made only of hotels we stayed in and filmed, with the nights at each stop and our film for each. Plus Higher or Lower, a quick game with hotel scores."),
    ("Why this score?", "One tap shows what a hotel's StayOdds score is built from, why it isn't higher and why it isn't lower."),
    ("See the entrance before you arrive", "Right under the scores, Apple Maps Look Around (Google Street View on Android) shows the street and the front door, so you know what to look for when the taxi pulls up. It appears wherever there is imagery of the street."),
    ("Hotel votes in Messages", "Pick two to four hotels and send them to a group chat. Everyone taps their favourite, and the card shows the votes so far."),
    ("Made for iPhone Duo", "Folded, StayOdds works like any iPhone. Open the Duo and a hotel becomes a two-page spread: photos on the left, the score, verdict and prices on the right. Or open the map beside the list, with every hotel's score and price for your dates."),
    ("Make a widget", "Say what you want in a sentence, like \"countdown to Thailand with the weather there\", and StayOdds builds that Home Screen widget on the phone from your own trips and hotels, with Apple Intelligence on iPhone or Gemini Nano on Android where the phone has it. Change it by asking again (\"make it dark\")."),
    ("Your bags", "List the bags you're taking, open Find My for the AirTag in each one (Find Hub for a Google tracker on Android), share a lost bag's location with the airline, and get a reminder to check your bags after you land."),
    ("Postcards with Image Playground", "Turn any hotel into a postcard to send, drawn on the phone."),
    ("Siri and Shortcuts answers you can tap", "Ask for a hotel's score and the answer comes back as the hotel's card, with buttons to open it or get directions."),
    ("Everything StayOdds can do", "Every feature on one page, at the top of Settings, with the steps for each."),
]

NEW_UPDATE = [
    ("Out on Android", "StayOdds is out on Google Play for Android phones, tablets and foldables, with home screen widgets, live flight notifications, Google Wallet passes and the flight board on Android foldables (Galaxy Z Fold, Pixel Fold and others). StayOdds for Wear OS adds your next flight, trip countdown and hotels on your watch, with 7 Tiles and 12 watch face complications."),
    ("Top score today", "Each time you open StayOdds, a different top-scoring hotel greets you with its photo and its score counting up while the app loads."),
    ("Easier for everyone", "Clearer VoiceOver and TalkBack labels, text that grows with your text size setting, and calmer screens when Reduce Motion is on."),
    ("Prices for your dates, on the map and in search", "Pick your dates and every hotel on the map shows its live price a night, on its pin and its card, with the total for the stay. Filter to the hotels under a price, and see the same prices on search results. In Bangkok for 23 to 27 December, Capella scores 92% at £3,487 a night, and the Bangkok Marriott Hotel The Surawongse scores 95% at £197. Looking at Rovaniemi for 18 to 20 December, it showed that only 3 of 9 hotels had rooms left, from £664 a night. Out now on every version through an in-app update."),
]

SHOTS_146 = [  # 1.4.6 captures, 16 Dec 2026, in Apple's official iPhone Duo, iPhone 17 and iPhone 18 frames (assets/app-page/framed-146)
    ("widget-maker.webp", 600, 1106, "Make a widget: a countdown to Thailand with the weather"),
    ("2-hotel-vote-card.webp", 600, 1106, "A hotel vote in Messages"),
    ("iphone18pro-lookaround.webp", 600, 1109, "iPhone 18 Pro: Look Around at the hotel's door"),
]

SHOTS_ANDROID = [  # StayOdds 1.4.9 captures, 18 Dec 2026, Pixel 10 and Pixel 10 Pro Fold emulators, in Google's own device
    # frames from Android Studio (assets/app-page/android-149; sources in stayscore-app promo-artwork/site-android-149)
    ("pixel10-home.webp", 600, 1165, "Pixel 10: Home, with hotels near you, Score of the Day and the next flight"),
    ("pixel10-hotel.webp", 600, 1165, "Pixel 10: Capella Bangkok, 92%, guests 15 points above the critics"),
    ("pixel10-trip.webp", 600, 1165, "Pixel 10: a trip through Bangkok, Bali and the Maldives on the map"),
    ("pixel10-flights.webp", 600, 1165, "Pixel 10: London to Bangkok on the Flights map"),
    ("pixel10-compare.webp", 600, 1165, "Pixel 10: head to head, TA'AKTANA against The St. Regis Bali"),
    ("fold-open-hotel.webp", 1200, 1230, "Pixel 10 Pro Fold open: Fairmont Windsor Park as a two-page spread"),
    ("fold-half-open-flight-board.webp", 1200, 1230, "Pixel Fold: the flight board on the way to Mexico City"),
    ("fold-open-home.webp", 1200, 1230, "Pixel 10 Pro Fold open: Home with the trip map and hotels near you"),
    ("fold-open-trip.webp", 1200, 1230, "Pixel 10 Pro Fold open: a trip beside the map"),
    ("fold-folded-hotel.webp", 600, 1122, "Pixel 10 Pro Fold folded: Capella Bangkok on the outer screen"),
]

SHOTS_WEAR = [  # Wear OS captures of 29 Dec 2026 (the watch face: 1.4.9, 18 Dec) in Google's own Pixel Watch 5 render (Stephen Curry Edition, from
    # Google's product pages); sources in stayscore-app promo-artwork/wear-pixelwatch, site copies in assets/app-page/wear-149
    ("face-photo.webp", "Pixel Watch 5 face: StayOdds complications with hotel photos, the flight board and trip weather"),
    ("flight.webp", "Pixel Watch 5: flight TG917 from London to Bangkok, in the air"),
    ("tile-stay.webp", "Pixel Watch 5 tile: staying now at Capella Bangkok, 92%"),
    ("scorecard.webp", "Pixel Watch 5: Capella Bangkok's scorecard, 92% with guests at 97%"),
    ("nearby.webp", "Pixel Watch 5: the best hotels near you"),
    ("taxi.webp", "Pixel Watch 5: the taxi card in Thai"),
    ("tile-flight.webp", "Pixel Watch 5 tile: the flight with terminal and gate"),
    ("tile-weather.webp", "Pixel Watch 5 tile: Bangkok's weather"),
    ("bedside.webp", "Pixel Watch 5: the bedside clock in hotel time"),
    ("shortlist.webp", "Pixel Watch 5: your shortlist"),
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
    ("A Lock Screen card that starts by itself", "On iPhone the flight's Live Activity starts by itself 12 hours before take-off (iOS 18 or newer) and stays until landing, and a plane moves along the route between updates. On Android an ongoing notification does the same. From 24 hours before, one tap in Flights shows it straight away. Both can be turned off in Settings."),
    ("Family flights", "A Family tab on the Flights screen follows other people's flights: type a name, a flight number and a date, and the flight shows with the times, terminal and the weather where they land, on the Home Screen widget too. It stays on the phone and isn't added to any trip."),
    ("A full weather page for every stop", "Laid out like Apple Weather, with a sky that matches the weather: the hour by hour forecast with temperature, rain and wind views, each day of the stay, and tiles for sunrise and sunset, UV, wind, sea temperature and waves, air quality and pollen, sunshine, golden hour and the moon. A Highlights card says how the forecast compares with the usual for those dates and picks the best day to be outside. Within 16 days it's the forecast; further off, the usual weather from ten years of records."),
    ("Foldables", "On Android foldables (Galaxy Z Fold, Pixel Fold and others) the travel boards use the outer screen in tent mode, so they face you, and the new screens are laid out for iPhone Duo."),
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
    ("Update", "One question at a time", "new trips, filters, saving, bookings and changes, with big buttons"),
    ("Update", "Airport boards and airport maps", "every flight leaving and landing at the airport, and a map with your gate, food, shops and lounges"),
    ("Update", "Add a flight, one question at a time", "the number, the day, then a trip for it or none"),
    ("Update", "The plane itself, live", "the flight page shows the plane's height, speed and wind, and the country below it, from volunteers' receivers on the ground"),
    ("Update", "Flights you have already flown", "add one by its number and it goes straight into the Passport"),
    ("Update", "Press and hold a flight on Home", "archive it or delete it without opening it"),
    ("Update", "Every page splits at the fold", "half open a folding phone like a laptop and the picture stands up while the controls lie flat. Stood up like a tent, it is a flight board"),
    ("Update", "Data saving", "smaller photos and less loading on roaming or slow Wi-Fi"),
    ("1.8.9", "A new Apple Watch app", "big buttons, one thing on each screen, the gate in very large letters, and a delay you can change or cancel"),
    ("1.6.9", "Android 1.6.9 and Wear OS, out on Google Play", "the Wear OS watch app with 12 complications and 7 Tiles, a comparison map widget, and Google Wallet passes added without leaving the app"),
    ("Update", "Reviews, colours and weather", "scores side by side with award logos, one meaning for each colour by day and by night, the best months marked, places near each hotel and deals in pictures"),
    ("1.7.11", "Where the plane is, on the iPhone Lock Screen", "in the air the flight card adds where the plane is, its height, its speed and how far is left, on the Lock Screen, Dynamic Island, widgets and Apple Watch. Android has it on the flight notification and the widgets"),
    ("Update", "Snow, warm seas and sticky heat", "the snowiest places, the warmest sea, humidity, blue skies, cool nights and daylight in Insights"),
    ("1.7.9", "Photos without internet, and Quick view", "1,000 hotel photos built into the app, a Quick view of Home, Trips, Explore, Compare and Insights, a simpler Settings page and a six-step tour"),
    ("Update", "Weather and prices through the year", "the usual heat, rain and price for every month, on hotel pages, in Compare, in Insights and in the answers from Ask StayOdds"),
    ("Update", "Passport book and hotel stamps", "a page for each country, a stamp for every hotel, and past trips found from the places in your photos"),
    ("Update", "Live tracking and voting links", "friends follow your flight or vote on a hotel in any browser, without the app"),
    ("1.6.6", "Compare on a map", "two or three hotels on one map, with how far each is from the airport, the town and the beach"),
    ("Update", "Flights: the view, the airport and your history", "which side to sit on for the sunset or Mount Fuji, shops and lounges by terminal, delay compensation under UK and EU rules, past flights from Flighty, and a web page to share a flight"),
    ("Update", "Prices for your dates", "live prices a night on the map's pins and cards and on search results, with a price filter"),
    ("1.4.6", "Plan it like Uncharted Itinerary, Why this score? and hotel votes in Messages", "routes built from the hotels we filmed, the figures behind every score, a group vote on hotels, the hotel's entrance under the scores and Higher or Lower"),
    ("1.4.6", "Made for iPhone Duo, Make a widget, your bags and postcards", "the map beside the list on the open Duo, widgets you describe in a sentence, AirTags in Find My for each bag with a reminder when you land, and Image Playground postcards"),
    ("1.4.3", "Choose what a widget shows", "Edit Widget picks the trip or hotel, with new widgets for trip weather, Passport, Price watch and Packing, and more Apple Watch complications"),
    ("1.4.3", "The weather where you land", "on the flight's Lock Screen card, with a Flight Board that follows your next journey of any kind"),
    ("1.4.1", "Flights, Family flights and Passport", "every flight in your trips on a live globe, friends' and family's flights in their own tab, and the year's flying in a flight log"),
    ("1.4.1", "A full weather page for every stop", "hour by hour with rain and wind views, the sea, air quality and pollen, sunshine, golden hour and a Highlights card"),
    ("1.4.1", "A Lock Screen flight card that starts by itself", "on iPhone (iOS 18 or newer), with a flight countdown notification on Android"),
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

SHOTS_NEXT = [  # 29 Dec 2026, newest design (1.8.2), real flight in the air; made by stayscore-app press-kit-apple/make_press_shots.py
    ("../dec31/01-home.webp", "Home: the flight in the air, the score of the day and a price"),
    ("../dec31/02-flight.webp", "BA15 from London to Singapore, in the air"),
    ("../dec31/03-hotel.webp", "W Maldives with its 94% StayOdds score"),
    ("04-weather.webp", "W Maldives in March, with the best months in colour"),
    ("../dec31/05-compare.webp", "Two Koh Samui hotels, side by side"),
    ("06-prices.webp", "Where hotels cost least in January"),
    ("../dec31/07-awards.webp", "Every MICHELIN three Key hotel, in order of guest score"),
    ("08-explore.webp", "Explore: hotels with their scores"),
    ("09-trip.webp", "A trip through Asia and the Maldives, flights included"),
    ("10-passport.webp", "The passport: every flight and stay"),
    ("11-widget.webp", "Make a widget: a countdown to a trip, with the weather"),
    ("12-vote.webp", "A hotel vote in Messages"),
    ("13-look-around.webp", "The Savoy: Look Around at the hotel's entrance"),
]
SHOTS_PLAY = [  # the Android posters, 31 Dec 2026; made by stayscore-app press-kit-android/make_press_heroes.py
    ("play-01-home.webp", "Android: Home, with a flight in the air, hotels and trips"),
    ("play-02-live.webp", "Android: a flight from London to Mexico City, live on the map"),
    ("play-03-hotel.webp", "Android: W Maldives with its 94% StayOdds score"),
    ("play-04-cmp.webp", "Android: two Koh Samui hotels on one map"),
    ("play-05-cheap.webp", "Android: where hotels cost least in January"),
    ("play-06-top.webp", "Android: the StayOdds Top 10"),
    ("play-07-ex.webp", "Android: Explore, hotels with their scores"),
    ("play-08-trip.webp", "Android: a trip through Asia and the Maldives, flights included"),
]
# The top picture is one iPhone and one Android phone. Someone on a phone sees their own kind, and /press/?p=and (the link in
# the Android press emails) shows Android first on any device.
PHONE_JS = """<script>(function(){var q=new URLSearchParams(location.search).get('p'),u=navigator.userAgent,p=q==='and'||q==='ios'?q:location.hash==='#android'||/Android/i.test(u)?'and':/iPhone|iPad/i.test(u)?'ios':'';
if(!p)return;document.documentElement.classList.add('pk-'+p+'-first');var h=document.getElementById('pk-hero');
h.src=p==='and'?'/assets/press/stayodds-press-hero-android.webp?v=2':'/assets/press/stayodds-press-hero.webp?v=6';
h.alt=p==='and'?'StayOdds on an open Pixel Fold and a Pixel phone: a flight from London to Mexico City, live on the map, and W Maldives with its 94% score':'StayOdds on two iPhones: a British Airways flight from London to Singapore, and W Maldives with its 94% score'})()</script>"""
SHOTS_NEXT_BIG = [
    ("fold-live.webp", 1200, 1230, "Open Pixel Fold: a flight in the air beside its map"),
    ("fold-hotel.webp", 1200, 1230, "Open Pixel Fold: W Maldives in photo tiles"),
    ("fold-ex.webp", 1200, 1230, "Open Pixel Fold: what kind of stay do you want?"),
    ("fold-trip.webp", 1200, 1230, "Open Pixel Fold: a trip beside its map"),
    ("fold-cmp.webp", 1200, 1230, "Open Pixel Fold: two hotels, and where they are"),
    ("fold-top.webp", 1200, 1230, "Open Pixel Fold: the StayOdds Top 10"),
    ("android-home.webp", 600, 1133, "Android phone: Home"),
    ("android-hotel.webp", 600, 1133, "Android phone: a hotel page in photos"),
    ("android-live.webp", 600, 1133, "Android phone: a flight in the air"),
    ("android-trip.webp", 600, 1133, "Android phone: a trip"),
]
SHOTS_JAN1 = [  # two real flights followed on 1 Jan 2027, KL 1013 and KL 1023; made by stayscore-app press-kit-next/make_jan1_shots.py
    ("ios-coming-in.webp", "iPhone: a KLM flight coming in to London, 16 minutes to go"), ("duo-four-minutes.webp", "iPhone Duo folded: four minutes from landing in Leeds"), ("duo-landed.webp", "iPhone Duo folded: landed in Leeds, six minutes early")]
SHOTS_WIDE = [("../dec31/duo-flight.webp", "iPhone Duo open: a flight in the air"), ("../dec31/duo-hotel.webp", "iPhone Duo open: W Maldives"), ("../dec31/duo-home.webp", "iPhone Duo open: Home"), ("../dec31/duo-cmp.webp", "iPhone Duo open: two hotels compared"), ("duo-ex.webp", "iPhone Duo open: Explore"),
              ("duo-board.webp", "iPhone Duo: the flight board"),
              ("ipad-home.webp", "iPad: Home"), ("ipad-hotel.webp", "iPad: W Maldives"), ("ipad-live.webp", "iPad: a flight in the air")]


# The newest guide pictures (assets/app-page/guide-182, 29 Dec 2026) that the rows above do not show yet (Oliver, 30 Dec 2026)
GUIDE_SCREENS = [("lock-live", "Lock Screen: the flight, live"), ("island-checkin", "Dynamic Island: check-in countdown"), ("widgets", "Home Screen: the trip widget")]
GUIDE_WATCH = [("aw-home", "The first page"), ("aw-face-bangkok", "Your next flight on the watch face"), ("aw-face-air", "In the air: the time left and where the plane is"), ("aw-face-landing", "Coming in to land"), ("aw-flight-gate", "Your gate"), ("aw-flight-air", "In the air: both clocks and where you are"), ("aw-flight-departs", "The countdown"),
               ("aw-near-fairmont", "Near me, with directions"), ("aw-shortlist-colima", "Your shortlist"), ("aw-compare-map", "Two hotels compared"), ("aw-taxi", "Taxi card in Thai"), ("aw-bedside", "Bedside clock"), ("aw-choose-pick", "Pick what the face shows")]  # Oliver's own watch, 30 Dec 2026, app 1.8.9 (gate and in the air: simulator)
GUIDE_CAR = [("ios-carplay-dash", "CarPlay: your flight next to the map"), ("ios-carplay-flight", "CarPlay: your trip and next flight"), ("ios-carplay-watch", "CarPlay: your watchlist and a price"), ("mac-explore", "The full app on a Mac")]
GUIDE_MORE = [("ios-new-trip", "New trip: one question to start"), ("ios-filters", "Filters: what matters most?"), ("ios-change-flight", "Change one thing at a time"), ("ios-trip-tools", "Tools: what do you need?"), ("ios-airport-board", "Every flight leaving Oslo"), ("ios-airport-map", "Your gate, flagged"), ("ios-add-flight-trip", "Put it in a trip, or keep it on its own"), ("ios-months", "Prices by month"),
              ("ios-map-prices", "Prices on the map for your dates"), ("ios-year-prices", "A year of prices for one hotel"), ("ios-ask", "Ask in your own words"), ("ios-postcard", "A postcard made in the app"),
              ("ios-wallet-flight", "A flight in Apple Wallet"), ("ios-loyalty-hotel", "Hotel cards, with example details"), ("ios-share-live", "Share a live flight"), ("ios-higher-lower", "The Higher or Lower game"), ("ios-app-clip", "App Clip: nothing to install")]
GUIDE_DUO = [("duo-arrival-board", "iPhone Duo: the arrival board"), ("duo-weather", "iPhone Duo: weather for each stop"), ("duo-around-you", "iPhone Duo: around your hotel"), ("duo-passport", "iPhone Duo: your passport")]
GUIDE_AND = [("and-new-trip", "New trip: one question to start"), ("and-filters", "Filters: what matters most?"), ("and-change-flight", "Change one thing at a time"), ("and-trip-tools", "Tools: what do you need?"), ("and-airport-board", "Every flight leaving Oslo"), ("and-airport-map", "Your gate, flagged"), ("and-add-flight-trip", "Put it in a trip, or keep it on its own"), ("and-months", "Prices by month"),
              ("and-widgets", "Trip and film widgets"), ("and-map-prices", "Prices on the map for your dates"), ("and-year-prices", "A year of prices for one hotel"), ("and-ask", "Search in your own words"),
             ("and-gw-hotel", "A hotel card in Google Wallet"), ("and-phrases", "Local phrases, read aloud"), ("and-share-live", "Share a live flight"), ("and-higher-lower", "The Higher or Lower game")]


def _guide(rows: list[tuple[str, str]]) -> str:
    """Same row as _shots; each picture opens its full-size copy, which is a .webp or a .jpg."""
    d, out = Path(__file__).resolve().parents[1] / "assets/app-page/guide-182", []
    for f, c in rows:
        full = next(x for x in (f"{f}.jpg", f"{f}.webp") if (d / "full" / x).exists())
        wide = " class=w" if f == "mac-explore" or "carplay" in f else ""
        out.append(f'<figure{wide}><a href="/assets/app-page/guide-182/full/{full}" target="_blank" rel="noopener"><img src="/assets/app-page/guide-182/{f}.webp?v=3" loading="lazy" alt="{esc(c)}"><figcaption>{esc(c)}</figcaption></a></figure>')
    return f'<div class="pk-store">{"".join(out)}</div>'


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
    desc = f"StayOdds: Hotel + Flight Tracker. One honest score for over {n // 1000:,},000 luxury hotels, with live prices for your dates, trips planned in a sentence, and apps for iPhone, iPad, Apple Watch, Android phones, Android foldables and Wear OS watches. Facts, screenshots, logos and contact."
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(title)} | StayOdds</title>", head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + f"{SITE}/press/" + m.group(2), head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), head)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    facts = [
        (f"{n // 1000:,},000+", "luxury hotels scored"),
        (f"{countries}", "countries"),
        (f"{reviews / 1e6:.1f}M+" if reviews >= 1e6 else f"{reviews:,}", "verified guest reviews"),
        (f"{filmed}", "hotels we've filmed"),
        ("12", "languages"),
        ("Free", "on iPhone, iPad, Mac, Android and both watches"),
    ]
    tone = ["or", "", "gr", "rd", "", ""]  # orange is StayOdds, green is guests, red is our films
    body = (
        '<main><div class="al-wrap pk-wrap"><div class="al-eyebrow">Press kit</div>'
        "<h1>StayOdds: Hotel + Flight Tracker</h1>"
        '<p class="pk-lead">One honest score for every luxury hotel, and your flight live on a map. Free on iPhone and Android.</p>'
        '<div class="pk-hero"><img id="pk-hero" src="/assets/press/stayodds-press-hero-both.webp?v=3" width="1920" height="823" alt="StayOdds on an iPhone and an Android phone: a flight live on the map, and a hotel with its score"></div>'
        + PHONE_JS +
        '<div class="pk-dl" style="margin:0 0 14px">'
        f'<a class="solid" href="{APP_STORE}" target="_blank" rel="noopener">Download on the App Store</a>'
        f'<a class="solid" href="{GOOGLE_PLAY}" target="_blank" rel="noopener">Get it on Google Play</a>'
        f'<a href="mailto:{EMAIL}?subject=StayOdds%20press">Email us</a>'
        '<a href="#downloads">Downloads</a>'
        f'<a href="{YOUTUBE}" target="_blank" rel="noopener">Our YouTube channel</a></div>'
        f'<div class="pk-facts">{"".join(f"<div class=\"pk-fact {c}\"><b>{esc(a)}</b><span>{esc(b)}</span></div>" for (a, b), c in zip(facts, tone))}</div>'
        f'<h2>What it does</h2><div class="pk-tiles">{"".join(_tile(t) for t in TILES)}</div>'
        '<div class="pk-both"><section class="pk-ios">'
        "<h2>On iPhone</h2>"
        f'<div class="pk-store">{"".join(f"<img src=/assets/app-page/store-next/{f}?v=6 width=720 height=1564 loading=lazy alt=\"{esc(c)}\">" for f, c in SHOTS_NEXT)}</div>'
        "<h2 id=\"landing\">Down to the runway</h2>"
        '<p class="pk-note" style="margin-bottom:16px">The map follows the plane down to the runway, and the card counts the last minutes. It says Landed once a receiver hears the plane on the ground.</p>' + _shots("jan1", SHOTS_JAN1) +
        "<h2 id=\"watch\">The new Apple Watch app</h2>"
        '<p class="pk-note" style="margin-bottom:16px">Out now on the App Store. It has big buttons and shows one thing on each screen: the countdown, then your gate in very large letters, then the time left in the air. Hotels near you come up one at a time, each on its own photo.</p>' + _guide(GUIDE_WATCH) +
        "<h2>Lock Screen and widgets</h2>" + _guide(GUIDE_SCREENS) +
        "<h2 id=\"carplay\">In CarPlay and on the Mac</h2>" + _guide(GUIDE_CAR) +
        "<h2>More on iPhone</h2>" + _guide(GUIDE_MORE) +
        '<p class="pk-note">There is a picture of nearly every feature in the <a href="/guide/">user guide</a>. You can use any of them.</p>'
        '</section><section class="pk-and">'
        "<h2 id=\"android\">On Android</h2>"
        f'<div class="pk-store">{"".join(f"<img src=/assets/app-page/store-next/{f}?v=1 width=720 height=1280 loading=lazy alt=\"{esc(c)}\">" for f, c in SHOTS_PLAY)}</div>'
        '<p class="pk-note">On a plane with free messaging Wi-Fi, delays, gate changes, new landing times and the baggage belt reach the flight card on your phone. The card also shows where the plane is, its height and its speed.</p>'
        "<h2>More on Android</h2>" + _guide(GUIDE_AND) +
        '<p class="pk-note">These show the newest version.</p>'
        "<h2>On open Android foldables</h2>"
        + _shots("store-next", [(f, c) for f, _, _, c in SHOTS_NEXT_BIG if f.startswith("fold-")]) +
        "<h2>On Wear OS</h2>"
        + _shots("wear-149", SHOTS_WEAR) +
        '</section></div>'
        "<h2>iPhone Duo and iPad</h2>"
        + _shots("store-next", SHOTS_WIDE, full=False) + _guide(GUIDE_DUO) +
        "<h2>For your story</h2>"
        + _row("Try it in two minutes",
        'Open the app and take the six-step tour. For a trip to look at, open <b>Settings › Help, tour and contact › Demo and try-outs</b> and show the <b>demo trip</b> (Grand Asia &amp; Maldives), which comes with its flights. '
        'Tap the plane on the map for every flight on a globe (a map on Android), open any hotel to see <b>how its score was made</b>, and use the same Settings page '
        'to play the <b>demo flight</b> on your Lock Screen and Dynamic Island (in your notifications on Android). Hide the demo there any time, or bring it back.')
        + _row("New this month", "<p>StayOdds now shows the plane itself in the air, and it got simpler. The app needs iOS 16.4 or newer; the Apple Intelligence features need an iPhone 15 Pro or newer.</p>" + _list(NEW_DEC))
        + _row("Every feature", _list([(t.replace("{n:,}", f"{n // 1000:,},000"), d) for t, d in FEATURES]))
        + _row("A real example: £364 less for the same dates",
        'Luxury hotel prices move by hundreds of pounds from one week to the next, and the rate with breakfast included is sometimes cheaper than the room on its own. Finding that means checking every date on two sites. '
        '<b>Rate Scout</b> does the checking: on 9 December 2026 it found 4 nights at Four Seasons Resort Koh Samui (20 to 24 January 2027) at £7,349 on the WhataHotel! VIP perks rate with breakfast, £364 less than the standard rate of £7,713 for the same dates. '
        '<b>Ask StayOdds</b> runs on the phone with Apple Intelligence on iPhone 15 Pro and newer, and Gemini Nano on recent Pixel and Galaxy phones, so it is free and private. <a href="/rate-scout/">How Rate Scout works</a>')
        + _row("Out on Android", "<p>Free on Google Play since 17 December 2026, for Android phones, tablets and foldables. The Wear OS watch app comes with it: trips, flights, hotels near you, a taxi card, a bedside clock, Tiles and watch-face complications. The phone pictures here show a Pixel 10 Pro Fold, folded, and the watch is a Google Pixel Watch 5.</p>" + _list(NEW_UPDATE))
        + _row("Earlier this month, in 1.4.6", _list(NEW_146))
        + _row("Every version", f'<ul class="pk-changes">{"".join(f"<li><span>{esc(v)}</span><b>{esc(t)}:</b> {esc(d)}.</li>" for v, t, d in CHANGES)}</ul>') +
        '<h2 id="downloads">Downloads</h2>'
        '<div class="pk-dl">'
        '<a href="/assets/press/stayodds-banner-2400.jpg?v=3" target="_blank" rel="noopener">Banner (2400×1029 JPG)</a>'
        '<a href="/assets/press/stayodds-banner-android-2400.jpg" target="_blank" rel="noopener">Android banner (2400×1029 JPG)</a>'
        '<a href="/assets/press/stayodds-iphone-screenshots.zip?v=2" download>iPhone screenshots (full size, ZIP)</a>'
        '<a href="/assets/press/stayodds-ipad-screenshots.zip?v=2" download>iPad screenshots (full size, ZIP)</a>'
        '<a href="/assets/press/stayodds-duo-screenshots.zip?v=2" download>iPhone Duo screenshots (full size, ZIP)</a>'
        '<a href="/assets/press/stayodds-more-apple-screenshots.zip?v=6" download>Apple Watch, CarPlay, Mac and widget screenshots (full size, ZIP)</a>'
        '<a href="/assets/press/stayodds-android-screenshots.zip?v=3" download>Android phone and foldable screenshots (full size, ZIP)</a>'
        f'<a href="{RAW}/youtube/stayodds-app-qr.png" target="_blank" rel="noopener">App QR code</a>'
        '<a href="/assets/stayodds-logo.png" target="_blank" rel="noopener">Logo (PNG)</a></div>'
        '<div class="pk-end"><div><h2>About us</h2>'
        "<p>StayOdds is made by <strong>The Uncharted Itinerary</strong>, a UK-based YouTube channel reviewing luxury hotels around the world. "
        "We built it because review sites, critics and awards rarely agree, and we wanted one honest number we'd trust ourselves.</p>"
        "<p>StayOdds is designed by Oliver and built with Claude, Anthropic's AI, which wrote much of the app's code.</p>"
        "<p>Hotels, booking partners and travel agencies have no say in our scores or rankings. We may earn commission if you book through our links.</p>"
        "<p>Photos, calendar entries and booking emails you paste into the app are read on your phone and never uploaded. Your past flights are never saved on our server.</p></div>"
        '<div class="or"><h2>Contact</h2>'
        f'<p>Interviews, review access and partnerships: <a href="mailto:{EMAIL}">{EMAIL}</a></p>'
        "<p>&ldquo;Every score shows its working: what guests say, what critics say, and what we found when we stayed.&rdquo;</p>"
        '<p><a href="/methodology/">How StayOdds scores hotels</a> · <a href="/guide/">User guide</a> · <a href="/credits/">Photo credits</a></p></div></div>'
        "</div></main>"
    )
    out = dist / "press"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(head.replace("</head>", PAGE_CSS + CSS + "</head>", 1) + body + foot + "</body>\n</html>\n", encoding="utf-8")
    return ["/press/"]
