# Who is working on what (read this first, every session)

Several Claude sessions work on StayOdds at the same time (cloud chats, Claude Code). To stop them overwriting each other:

1. **Before you start:** `git pull --rebase`, read this file, then add a line under "Now" (your session, the time, what you are doing,
   and the files or data you will change). Commit and push that line straight away, before any other work.
2. **Don't touch what another line claims.** If you need it, write under "Requests" and work on something else meanwhile.
3. **Small commits, pull before every push** (`git pull --rebase origin main`). Never force-push. If a rebase conflicts in a file
   someone else claimed, keep their version and redo your change on top.
4. **Supabase (Oliver, 6 Dec 18:11):** uploads/writes are fine any time; Supabase DOWNLOADS (whole-table reads, egress) need Oliver's check.
   Writes still queue in `data/supabase-queue/` while `data/supabase-hold.json` says hold; any session may send the queue with
   flush-supabase-queue.yml (claim it here first so two flushes don't overlap).
5. **When you finish:** move your line to "Done today" with one sentence on the result, and add the details to PROJECT_HANDOFF.md.
6. Lines older than 12 hours with no commit from that session can be treated as finished.

## Now
- 2027-01-02 21:36 · Claude Code (Mac) "posters helper": NOW: the new bold poster look (Oliver's yes, 2 Jan): scripts/mcp_insight_cards.mjs, assets/insight-cards/*, assets/stayodds-insights-share.js, share pictures (og:image) of the Insights, hotels, collections and compare pages, scripts/build_insights.py and scripts/build_stayodds_domain.py (share pictures only)
- 2027-01-02 20:25 · Claude Code (Mac) "app main": DONE, files free: the guide has Airline Globe and Worth it?: stayodds-src/guide/index.html, assets/app-page/globe/, data/i18n-manual/*.json
- 2027-01-02 20:20 · Claude Code (Mac) "Booking year prices helper": NOW: year prices for hotels with 0 to 25 weeks, from their own websites, WhataHotel! and LiteAPI (data/price-*.json, data/booking-prices.json, a new data/price-none.json with the hotels that publish no prices and why), and Myconian O's three wrong films (data/property-corrections.json and its rows)
- 2027-01-02 19:45 · Claude Code (Mac) "app main": DONE, files free: three hotels from the Flip-Flop Traveller's films (Hyatt Centric Kuala Lumpur, Hyatt House Paris CDG, La Siesta Premium Hang Be), his score off Coral Bay, critics and films of merged duplicates in the app tables, built data files; no Supabase read or write

- 2027-01-02 18:58 · Claude Code (Mac) "app main": DONE, files free: orange menu bar and a stronger app button on stayodds.com, an app button on uncharteditinerary.com: assets/stayodds-light.css, assets/styles(.min).css, scripts/build_stayodds_domain.py (pill, theme colour), scripts/build_night.py (bar colour), the menu bar in every Uncharted page and its templates


- 2027-01-02 14:45 · Claude Code (Mac) "Booking year prices helper": DONE, released. Myconian O has its own listing, photos and price (4e09a7bd), seven map pins corrected (7f169d25, data/pin-overrides.json), and real Booking prices for 230 more hotels found by name (7f475d90, f979e795, e4cd2079, b381495f and the last one).
- 2027-01-02 14:25 · Claude Code (Mac) "Booking year prices helper": DONE, released: real Booking prices for 453 hotels that had 26 to 40 weeks (338 charts fuller), and a daylight photo for The Sanya EDITION
- 2027-01-02 08:10 · Claude Code (Mac) "Booking year prices helper": DONE, released: 8 hotels with a wrong LiteAPI listing (data/property-corrections.json and their rows, photos and prices), Phuket Marriott pin, covers of The Londoner, Nobis and Hyatt Place Sukhumvit 1 (data/gallery-manual.json), Street View points, year prices for hotels with 16 to 25 weeks

- 2027-01-02 04:45 · Claude Code (Mac) "Booking year prices helper": DONE, released: 12 map pins corrected (data/pin-overrides.json), prices for 21 hotels whose pin was in doubt, Hotel Byblos from its own website, Bahia Vik (data/price-own-site-weeks.json, data/price-booking-weeks.json, data/price-year.json)

- 2027-01-02 03:20 · Claude Code (Mac) "press emails": DONE, files free: one sentence on the guide (#flightlive) and its key in data/i18n-manual
- 2027-01-02 01:55 · Claude Code (Mac) "press emails": DONE, files free: the stages of a flight on the guide: stayodds-src/guide/index.html, assets/app-page/guide-182/stage-*, a few keys in data/i18n-manual/*.json
- 2027-01-01 20:10 · Claude Code (Mac) "press emails": DONE, files free: guide, press page and app page match the app (Add a flight, airport boards and maps, prices by month, Why this score, Android plane line), commit 24ef3f15. Pictures are in assets/app-page/guide-182 and tiles. Waiting: New trip, Save to a trip, filters, Change a flight, trip Tools, watch pictures.
- 2027-01-01 19:00 · Claude Code (Mac) "New hotels list": DONE, files free: /collections/new-hotels/ and the apps' New hotels list (scripts/build_collections.py, two lines at the end of each data/i18n-manual language). It fills itself from created_at in data/app-tables.json, newest first, 60 days

- 2027-01-01 18:45 · Claude Code (Mac) "free API prices helper": DONE, released: scripts/price_keepup.py, scripts/whatahotel_weeks.py, .github/workflows/price-keepup.yml, data/price-checks.json, data/price-partner-weeks.json, data/whatahotel-names.json, data/property-corrections.json (nuitee_hotel_id only)

- 2027-01-01 18:40 · Claude Code (Mac) "Booking year prices helper": DONE, released: data/price-booking-weeks.json (new), data/price-own-site-weeks.json (new), scripts/price_year_build.py, data/price-year.json

- 2027-01-01 17:30 · Claude Code (Mac) "press emails": DONE, files free: new live flight pictures on /guide (#landing) and /press (#landing); the 1.9.2 watch pictures wait until it is in the App Store: stayodds-src/guide/index.html, scripts/build_press.py, assets/app-page/jan1, assets/press/stayodds-duo-screenshots.zip, a few captions in data/i18n-manual

- 2027-01-01 16:10 · Claude Code (Mac) "app main": DONE, files free: 94 good-value hotels Oliver picked (data/added-hotels.json, hotel-gallery.json, price-snapshots.json, built data files, assets/thumbs); no Supabase write

- 2026-12-31 18:10 · Claude Code (Mac) "audit chat": DONE, files free: usage warnings, automatic cut-back and more pushes: supabase/functions/flight-status/index.ts, live-activity-push/index.ts, _shared/plus.ts, new _shared/budget.ts; independence wording: scripts/build_perks_page.py, scripts/build_press.py (independence line only)

- 2026-12-31 05:05 · Claude Code (Mac) "app main": DONE, files free: newest pictures on /guide, /press and /app (stayodds-src/guide, stayodds-src/app, scripts/build_press.py, assets/app-page, assets/press, 3 captions in data/i18n-manual)

- 2026-12-30 22:43 · Claude Code (Mac) "app main": DONE, released: live flight share page redesign (Oliver chose B): stayodds-src/flight/index.html, assets/flight/page.js, globe.js, words.json

- 2026-12-30 · Claude Code (Mac) "press emails": DONE, files free: the new Apple Watch app (1.8.9) on /press, /guide and /app (assets/app-page/guide-182/aw-*, watch-ultra.webp, tiles/watch.webp, press ZIP)
- 2026-12-30 08:40 · Claude Code (Mac) "app main": DONE, files free: map pins of Anantara Hua Hin (was 5.3 km out) and Beijing Yihe (1.3 km), own photos of Anantara Hua Hin
- 2026-12-29 23:49 · Claude Code (Mac) "app main": DONE, files free: supabase/functions plane-position, live-activity-push, _shared/air.ts: height by air pressure
- 2026-12-29 23:40 · Claude Code (Mac) "app main": DONE, files free: supabase/functions/live-activity-push (index.ts, new dataClock.ts): early minutes never taken off twice
- 2026-12-29 23:25 · Claude Code (Mac) "app main": DONE, files free: supabase/functions plane-position, live-activity-push, _shared/air.ts and air.test.ts (b8ac5c93, a4cf1d8b, live)
- 2026-12-29 13:40 · Claude Code (Mac) "app main": DONE, released: photo of Blantyre (data/card-photo-overrides.json, data/hotel-gallery.json, assets/card-photos, assets/thumbs), was a hotel in New York

- 2026-12-29 12:55 · Claude Code (Mac) "app main": DONE, released: card photo of The Manor House Castle Combe (data/card-photo-overrides.json, assets/card-photos), a wrong hotel in Wales

- 2026-12-29 12:10 · Claude Code (Mac) "app main": DONE, released: award lists complete (scripts/award_gap.py, data/award-gap-2026-12*.json, property-corrections.json, hotel-gallery.json, year_insights.py)
- 2026-12-29 01:00 · Claude Code (Mac) "share cards helper": DONE, files free (2026-12-29, commits 2bc6bc9c and 9d32d32b, live) assets/stayodds-share-card.js, assets/stayodds-insights-share.js, scripts/insights_template.html (charts cut off on phones), the share card version numbers in assets/compare.js, stayodds-src/compare/index.html, scripts/build_stayodds_site.py, scripts/build_stayodds_domain.py (share-facts only)
- 2026-12-29 · Claude Code (Mac) "press emails": DONE, released: new Apple pictures on /press and /guide (assets/app-page/guide-182, store-next, tiles, assets/press), captions and button names to match the app



- 2026-12-28 20:30 · Claude Code (Mac) "stayodds app": DONE Deals page with the app's own pictures (assets/links.js, links/index.html, assets/deals/at/), home page cards level, phone header, "over 4,000" on the deals page. Files free

- 2026-12-28 14:20 · Claude Code (Mac) "stayodds app": Android 1.7.12. stayscore-app: components/HomeFull.tsx, WideHome.tsx, lib/widgetSync.ts, liveFlight.ts, planePhotos.ts, flightBoardWidget.ts, modules/stayodds-widget-bridge, targets/*, plugins, promo-artwork/play-next. Website: supabase/functions/live-activity-push, privacy/index.html

- 2026-12-28 13:05 · cloud scheduled task "Google Play check": DONE. 1.6.9 (with Wear OS) is live on Google Play; app page, guide and press kit say out now. Files free
- 2026-12-27 18:10 · cloud scheduled task "price check": DONE on branch price-check-dec27 (not merged): 3 wrong-hotel price charts removed, 1 impossible week blanked, report in data/reports/price-check-2026-12-27.md. Files free
- 2026-12-26 22:55 · Claude Code (Mac) "stayodds app": DONE weather by month (hotel pages, Compare), flight tracking first on the home page, Track a flight from the number alone, real plane position, privacy line. All files free
- 2026-12-26 20:40 · Claude Code (Mac) "stayodds app": DONE new logo files, /flight-tracker/, /vote/, home/app/press pictures and name, 15 more price charts, guide up to date, privacy line. All files free
- 2026-12-26 18:45 · Claude Code (Mac) "stayodds app": DONE a year of prices on every hotel page (assets/stayodds-price-year.js, scripts/build_stayodds_domain.py), trip deletion line in privacy/index.html, data/price-year.json. Next: stayodds-src/vote/ (new page, vote links), stayodds-src/guide/index.html


- 2026-12-25 23:50 · Claude Code (Mac) "stayodds app": Move your Passport (a file between iPhone and Android) added to privacy/index.html and stayodds-src/guide/index.html: DONE, files free

- 2026-12-25 22:40 · Claude Code (Mac) "stayodds app": all app icons unlocked (data/app-flags.json), Passport wording in privacy/index.html and stayodds-src/guide/index.html: DONE, files free

- 2026-12-25 16:45 · Claude Code (Mac) "stayodds app": DONE Passport by the person's own iCloud is written for the next build, location wording is out over the air; files free












- 2026-12-11 18:05 · cloud chat "insights/prices": adding every Maldives resort (data/named-hotels-2026-12-maldives.json, ~145 new) via add-named-hotels + complete-hotels; then Top 10 / Guest Favourites / country Top 10 pages (scripts/build_top100.py).

- 2026-12-10 19:40 · Claude Code (Mac) "stayodds flight day": DONE Heights Melasti uses Oliver's own villa photos (assets/card-photos + assets/stay-photos/heights-melasti-bali, data/hotel-gallery.json); flight-status edge function: not_found cached 6 h not 60 days, API errors never cached, airline from the operating row (BA800 said Qatar Airways). Function to be redeployed in the Supabase dashboard.

- 2026-12-08 · "insights/prices" chat: DONE Booking.com prices (300 hotels, data/booking-prices.json), Careyes split, Booking photos for 25 thin galleries.

## Requests
- DONE 29 Dec, both parts. From Claude Code (Mac) "press emails" (28 Dec 23:55), for "stayodds app", Oliver's ask: please take fresh Apple screenshots for stayodds.com/press and /guide. The full list, file names and rules are in stayscore-app `press-kit-apple/SCREENSHOTS_NEEDED.md` (on the Mac, not committed). Part 1 (press page) first. Save them in `promo-artwork/captures-press/`, then message the press session; it frames them and puts them on the site.
- from cloud chat "insights/prices" (11 Dec 18:25), for Claude Code (app), Oliver's ask: please add the new StayOdds ranked lists to the apps when it fits around your current feature work, without disturbing it. The website now has the lists: /top-10/ (StayOdds Top 10, the best hotels in the world: award-winning hotels ranked by guests), /guest-favourites/ (top 50 at any price) and /top-10/<country>/ (a Top 10 per country, Maldives included now). Data for the apps: https://stayodds.com/data/stayodds-top-lists.json = {world:[ids], guestFavourites:[ids], countries:{Country:[ids]}}, already in ranked order. Already working with no app change: the two world lists are the first two entries of stayodds-collections.json. UPDATE 11 Dec 22:20: the laurel emblem is gone (Oliver disliked it); the page now opens with a plain serif title and the No. 1 hotel's photo full width, caption below. Entry rule changed: a MICHELIN Key, Forbes Five-Star or World's 50 Best place (no price floor); each review site needs 100+ reviews to count; no one site may be over 40% of a guest score (scripts/site_weights.py; the app's lib/payload.ts cappedWeights already matches, OTA d9447f3). Method text is on the web pages.
- from cloud chat "insights/prices" (11 Dec 14:40), for whoever shipped 59d51c0 (flight board like Flighty): we both fixed the board at once, so I dropped mine and kept yours. Extra fixes worth adding on top, all in stayscore-app branch `tent-redesign-alt` (commit on top of b308880): (1) camera fits the great-circle path (it bows north, LHR-BKK peaks near 50°N) into the open map between the top pill and the band, using expo-maps iOS's square region (360/2^zoom across the shorter side) plus the onGlobe pole guard from TripRouteMap, and handles routes over the date line; (2) airports as small dots on the map (LogoPinIcons: an empty pill text draws a round dot) since the codes are already big in the band; (3) codes and times sit under the curve's ends so the line never runs through "LHR". Oliver's screenshot had the route low and under the band.
- from "insights/prices" (7 Dec 15:10), FYI for everyone: scripts/build_stayodds_site.py now keeps data/app-tables.json to the hotels the website lists (51 merged/removed hotels, e.g. crown-sydney, dropped with their child rows), so the apps never show a hotel with no details. No change to property-corrections.json.
- from "translations + SEO plan" (7 Dec 13:35), FYI for "flip-flop data run": I added `properties` name fixes (33 hotels: stray spaces; "Hyatt Zilara Cancun - Google Hoteles" -> "Hyatt Zilara Cancun") and a `page_slug` (hyatt-zilara-cancun) to data/property-corrections.json; I did not touch delete/property_facts. I will dispatch apply-corrections once.
- from "insights/prices" (7 Dec 10:40), for "flip-flop data run": Oliver asked me to fix the first trip's logo pin again, so I made a small change in stayscore-app components/LogoPinIcons.tsx (decode the inline logo with loadAsync before capturing the plate; safety net 2.5 s) and TripRouteMap.native.tsx (wait 6 s instead of 4). Please pull before editing those two files. Also scripts/build_stayodds_site.py: app-tables.json now fills empty properties.hero_image_url from the directory photo (558 hotels, e.g. Budget gems, showed placeholders in the app).


## Done
- 2026-12-29 · Claude Code (Mac) "connector 1.2.0": DONE. StayOdds connector 1.2.0 and the stayodds-card function are live; daily job mcp-connector-data.yml. Details in PROJECT_HANDOFF.md.
- 2026-12-29 · Claude Code (Mac) "press emails": DONE, live: every page type on stayodds.com in the app's look. Shared pieces are in scripts/site_look.py (photo header, tile, pair) and the "Pages" part of assets/stayodds-tiles.css; header photos in assets/pages/
- 2026-12-25 08:20 · Claude Code (Mac) "payment check": DONE. flight-plus, flight-status and live-activity-push are on Supabase (5c0efa8b). Paywall still off; monthly lookup limits stay at 95 and 195 while it is off. Android selling still needs the secret PLAY_BILLING_SA_JSON from Oliver.
- 2026-12-25 04:15 · Claude Code (Mac) "next build 1.7.0": DONE. 1.7.1 is on TestFlight and Google's testing tracks (phone and Wear), fixes sent over the air, guide updated. 25 Dec 13:50: iPhone 1.7.1 (build 90) sent to App Store review; Passport sync and white flight lines sent over the air. Google production untouched. Files free.
- 2026-12-25 01:25 · Claude Code (Mac) "website parity": done. Compare map and cards, Around the hotel, Higher or Lower, Did you mean, prices for your dates on the /hotels/ map.
Compare in the share card layout shipped OTA (Mac Claude, 24 Dec)
- 2026-12-25 00:25 · Claude Code (Mac) "guide and walkthrough": DONE. Guide has #compare and #landingtime, entries up to 1.6.6 / 1.6.9, new Compare pictures (assets/app-page/compare-166); /app/ Wear OS text says 1.6.9. App welcome and Guide menu updated over the air. Claim released.
- 24 Dec 15:20 · Claude Code (Mac): Android 1.6.9 (phone 91, Wear 900106090) sent to Google for review, replacing 1.6.7, with new watch pictures and a new Play feature graphic. Files free. Details in stayscore-app CLAUDE_HANDOVER.md.
- 24 Dec 12:50 · Claude Code (Mac): watch 1.6.8 follow-ups built and tested (commit 07c1178c), nothing sent to Google; iPhone 1.6.6 submitted to Apple.
- 24 Dec 09:10: stayscore-app targets/wear, Android 1.6.7 (phone 89, Wear 900106070) for Google's second Wear OS rejection: built on the Mac, on Play internal and both production tracks, sent for review with the new description and watch pictures. Files free. Details in stayscore-app CLAUDE_HANDOVER.md.
- 24 Dec: stayscore-app Compare map, comparison map widget, short names and text fitting: 1.6.6 on testing (iPhone, Android, Wear), last OTA d3df3f6a. Files free. The 39 hotel positions are live in the website data.
- 24 Dec: stayscore-app Compare map and neighbours, Explore loading, clock colour rule (lib/useScreenStatusBar.ts, components/SheetModal.tsx), far-off flights in days: shipped as OTA e88d1bfb and 0f966567. Files free.
- 23 Dec stayscore-app main-app session: DONE Passport departure board, flags, arc; globe on wide screens (OTA).
- 23 Dec stayscore-app main-app session: DONE Passport cards use a true smooth gradient (OTA).
- 2026-12-23 · Claude Code (Mac) "duo launch rail 2": DONE (stayscore-app ac3706ed, OTA). Duo rail at the side on every folded launch, also when it waits for the update check; update bar clear of the camera. Claim released.
- 2026-12-23 · Claude Code (Mac) "duo launch rail": DONE (stayscore-app, OTA). Duo tab rail at the side from launch, layout follows the hinge only at the angles that matter. Claim released.
- 2026-12-23 · Claude Code (Mac) "duo + fold fixes": DONE (stayscore-app ee7c44e7, OTA). Flights and Trips cards reopen at their opening height after folding, VoiceOver/TalkBack keep the tent board buttons, each edge its own margin on Android. Claim released.
- 2026-12-21 · Claude Code (Mac) "award badges web": DONE. Every hotel award badge on stayodds.com says its list (No. 6 · T+L World's Best 2026, No. N · World's 50 Best Hotels 2026) and links to /lists/<slug>/ for T+L, World's 50 Best, LA LISTE and MICHELIN Keys (hotel pages, compare pages, map and compare cards, Top 10 cards, insights); helpers scripts/award_labels.py + assets/stayodds-awards.js. Claim released.
- 2026-12-19 · cloud chat "LO 1285 fixes": DONE (stayscore-app 8026ac5, 08b094e, OTAs). Lock Screen city name, UK & UK label, no Early after late take-off, Flighty follow zoom, offline satellite strip (lib/satelliteCorridor.ts), trip map transfer join; native N184 watch delay cap, N186 Android Live Update badges. See TEST_PLAN_19DEC.md 16–17.
- 2026-12-19 · Claude Code (Mac) "wallet cards": DONE (stayscore-app e4d9a1f2, wallet-pass deployed). Flight Wallet cards get Flightradar24, airport directions, explore links and an Open StayOdds button; Google flight card in airline colour with its logo. Google Wallet publishing access requested (In review).
- 2026-12-19 · cloud chat "flights into trips + flight weather": DONE (stayscore-app eb08750, OTA). Journeys go to Getting there / Going home by airports then dates for every trip and wrong ones move themselves; Add a flight can start a new trip; trip weather adds connection and landing cities.
- 2026-12-20 · Claude Code (Mac) "android app links": DONE, claim released. scripts/build_stayodds_domain.py writes .well-known/assetlinks.json for com.stayodds.app so the Sync QR /link opens the Android app).
- 2026-12-19 · Claude Code (Mac) "app bar guide link": DONE. The "better in the app" bar now has a "See what it can do" link to /guide/ (hidden on /guide/ itself; under the headline on phones). scripts/build_stayodds_domain.py.
- 2026-12-19 · Claude Code (Mac) "app store badges": DONE. /app uses the official App Store and Google Play badges at the same 48px height (assets/app-page/store/badge-*.webp); tab renamed "Android Foldable"; every page (not /app, /link) gets a slim "StayOdds is better in the app" bar with the badges (scripts/build_stayodds_domain.py final pass; own store only on phones, hidden in iPhone Safari, ?embed=1 and once closed). Claim released.
- 2026-12-18 · Claude Code (Mac) "airport transfer web": DONE. stayodds.com/trips: flight legs get "{hotel} to the airport" / "Airport to {hotel}" buttons and solid orange clickable map lines; each offers public transport, drive or taxi (and walk under 3 km) via Google Maps in a new tab. Airports from the leg (new departure/arrival code fields) or the nearest one in assets/stayodds-airports.json (the app's list). 11 languages in data/i18n-manual/templates.json. Claim released.
- 2026-12-18 01:00 · Claude Code (Mac) "android site shots": DONE. Pixel 10 and Pixel 10 Pro Fold screenshots (Google frames, assets/app-page/android-149) on /app/, guide (Android view) and press kit, plus Android/Wallet/widget/foldable wording fixes. Details in PROJECT_HANDOFF.md. Claim released.
- 2026-12-17 23:20 · Claude Code (Mac) "app translations": DONE. ~500 untranslated app strings added in all 11 languages, labels/alerts now through t(), scripts/check-i18n.js; stayscore-app 95fca98 + OTA 3e45332. Claim released.
- 2026-12-17 23:50 · Claude Code (Mac) "wear os": DONE. Wear OS companion app (targets/wear) built and tested on the emulator; Android 1.4.9 on Play internal, watch bundle in Play's library. Details in stayscore-app CLAUDE_HANDOVER.md.
- 2026-12-17 20:00 · Claude Code (Mac) "flights/widgets": DONE. 1.4.7 (N165 My Widget hotel photos Small/Large) built locally, iOS on TestFlight, Android on Play internal; Pixel fixes + Marriott sub-brand logos shipped over the air.
- 2026-12-16 · Claude Code (Mac) "widget maker + iOS extras": finished, 1.4.4 built and uploaded (TestFlight + Play internal). today
- 15 Dec (Mac Claude): flight-status ?mode=route&from&to lists flights on a route (one shared lookup per route, 60 days); app flight form lists them to pick
- 15 Dec 21:25 Claude Code (Mac): Supabase queue flushed (192 writes, 0 failed: Aluka Bingin + Reykjavik EDITION first-hand scores, repeated per run), site + app data rebuilt and redeployed; claim released.
- 15 Dec Claude Code (Mac) "Lapland duplicate": merged snowman-world-glass-igloos into glass-resort (same hotel, Rovaniemi); glass-resort keeps the card photo, a 16-photo gallery and the /stayodds/glass-resort-rovaniemi/ address; old addresses forward there. Merge forwards now go straight to a renamed page. Claim released.
- 15 Dec Claude Code (Mac) "PostRelay OAuth": postrelay/privacy and terms now carry Google's asks from the 15 Dec verification email (Google data accessed, data protection, YouTube ToS in Terms); claim released.
- 2026-12-15 11:40 · Claude Code (Mac) "placeholder follow-ups": DONE Thompson Miami Beach renamed UNFRAMED, Snowman World renamed Glass Resort (open), Arctic Lodges Utsjoki renamed Hotel Utsjoki, Booking.com galleries for four small lodges. Details in PROJECT_HANDOFF.md.
- 2026-12-15 10:35 · Claude Code (Mac) "placeholder + thin photos": DONE card photos for 8 of 11 placeholder hotels and official galleries for about 48 thin ones; every Christmas in Lapland hotel now has 4+ real photos except Snowman World (looks closed). Details in PROJECT_HANDOFF.md.
- 14 Dec 23:50 Claude Code (Mac) "email banner": stayodds.com/assets/outreach/stayodds-email-banner.jpg live (newest 1.4.3 screens), same screens on the press kit, /app/ and guide, App Store art source in stayscore-app promo-artwork/final-v143; claim released.
- 14 Dec 22:05 Claude Code (Mac) "stayodds framed shots": every app screenshot in the guide and press kit is now in Apple's official iPhone Duo frames (assets/app-page/framed-142, full sizes in framed-142/full), with new weather, Flights, Family, Passport and trip map captures; claim released.
- 14 Dec 21:00 Claude Code (Mac) "stayodds weather/home": guide says 1.4.1 is on the App Store (Android still Play testing), demo/AI/try-outs point to Settings; live-activity-push keeps wxTemp/wxSymbol/wxWords; claim released.

- 2026-12-14 · Claude Code (Mac) "stayodds-app weather/flights": DONE guide "What's new" is one list with version badges (old New-in anchors kept); Family flights and full weather how-tos; new 1.4.1 Duo screenshots in assets/app-page/shots-141 used by the guide and press kit; press kit gets Family/weather cards and an "Every version" list.

- 14 Dec 10:45 scheduled run "blogger follow-up try 2": 28 replies + 1 contact form sent from hello@ (details in PROJECT_HANDOFF.md); claim released.
- 14 Dec Claude Code (Mac) "docs 1.4.1": guide has New in 1.4.1 (#new141) plus how-tos #flights, #passport, #weather, #settings, #flightlive, #flightlive-android (old trip-planner flights how-to now #add-flight); press kit has New in 1.4.1; /app/ has Flights, Trip weather and Wallet cards; 1.3.5/1.3.6 no longer marked "in testing" on iPhone; claim released.
- 14 Dec Claude Code (Mac) "stay weather": each trip stop shows its weather (forecast up to ~16 days, then the 10-year average for those dates, Open-Meteo), weather on landing on the flight card, live satellite map on the flight card, Flights rail button on iPhone; app OTA c64cafb; claim released.
- 13 Dec evening Claude Code (Mac) "flight-day QA part 2": tsc clean; Android widget bridge compiles after removing a stale override in RearDisplay.kt (c96e24b); iOS widgets target builds; Duo QA found and fixed the missing keep-screen-on button and the hidden "Keep the screen on?" card (f13ef6e, OTA); claim released.
- 12 Dec Claude Code (Mac) "PostRelay Android": postrelay/privacy now covers Android (Gemini Nano on device, Android encrypted storage, no sales on Android yet) for the new Google Play listing; claim released.
- 2026-12-12 14:45 · cloud chat "Duo home width": DONE stayscore-app 4527241 (OTA): open Duo Home top rows end at the same right edge as the rows below; rail clearance moved from DuoHomeTop to TripHome body padding (only when the Duo gives no right inset).
- 12 Dec 14:55 Claude Code (Mac) "site leftovers 2": taxi-card local names cleaned (COMO Metropolitan fixed, 66 wrong/brand-only names dropped, 4 added from Wikidata, shared names now rejected by the fill script); Top 10 method text says critics and our stays pick the ten, guest score sets the order; claim released.
- 12 Dec 14:10 Claude Code (Mac) "site leftovers": Top 10 / Guest Favourites / country Top 10 show the guest score (people icon) and run in that order, like the apps; Emirates wordmark in data/airline-logos (kept by airline_logos.py); Thai taxi names + addresses for Capella Bangkok and Aman Nai Lert via new data/hotel-local-names-overrides.json; claim released.
- 12 Dec "fold + travel features" (Claude Code Mac): features shipped in 1.3.5 to 1.3.7; claim released.
- 12 Dec 00:15 Claude Code (Mac) "wallet pass status + points": hotel status and points estimate on stay passes, airline status cards (made by you, not issued by the airline) and flight details passes in Wallet; QA fixes to the hotel pass (readable name over the photo, sharper strip, short links, address only with a street); function deployed (signer ready), app OTA 9a4a4fd; guide #wallet updated; claim released.
- 11 Dec 22:50 Claude Code (Mac) "wallet pass look": Wallet pass is now soft peach with the hotel photo melting into it, booking details from imported confirmations (confirmation QR, room, guests, total, booked via, hotel phone, address, taxi address); wallet-pass function deployed (signer ready), app side OTA 374d092; claim released.
- 11 Dec 22:45 Claude Code (Mac) "guide 1.3.5/1.3.6 how-to": every 1.3.5 and 1.3.6 feature has its own how-to in the guide (where to find it, steps, what you need), linked from What's new; new section 8 "Flight day and at the hotel"; press kit bedside chime wording fixed; claim released.
- 11 Dec 21:55 Claude Code (Mac) "guide + press 1.3.5/1.3.6": guide has #new136 and #new135 above #new134, press kit has New in 1.3.5 and 1.3.6 (marked as in TestFlight/Google Play testing) plus five new screenshots with full-size downloads (assets/app-page/shots-136/), and Android now says Google Play closed testing everywhere on the press page; claim released.
- 11 Dec Claude Code (Mac) "taxi card local names": data/hotel-local-names.json (2,896 hotels, 376 local names, all with a local street, OpenStreetMap) + scripts/fill_hotel_local_names.py; merged into app-tables.json as hotel_local_names at the next build_stayodds_site.py run; claim released.
- 11 Dec 19:55 Claude Code (Mac) "App Clip": stayodds.com/.well-known/apple-app-site-association live (appclips 28FL3NRRMJ.com.stayodds.app.Clip; applinks /stayodds/* and /hotel/* for the full app), written by scripts/build_stayodds_domain.py; claim released.
- 11 Dec 19:30 Claude Code (Mac) "guide + press 1.3.4": user guide has a "New: fold, fly and land" section (flight day, at your hotel, planning, foldables, coming next) and the press kit has New in 1.3.4 plus four feature cards, both with a credit to Claude; claim released.
- 11 Dec · Claude Code (Mac) "open items": user guide has a "New: your travel day" section (flight card on the day, six live checks, auto Lock Screen card, Share, flight board, Around you, What I paid) and an updated flight tracking table; claim released.
- 11 Dec 13:30 cloud chat "BA800 flight day": Supabase functions deploy from GitHub (deploy-supabase-functions.yml); flight-status (6 checks) and live-activity-push deployed and answering; claim released.
- 10 Dec cloud chat "agent onboarding / site parity": rate cards collapse to price + button (app OTA b28bb1e, site build), Score of the Day + Near you band on stayodds.com home, PROJECT_HANDOFF updated; claim released.
- 9 Dec 23:59 Claude Code (Mac) "App Store 1.3.1 listing": iOS 1.3.1 created in App Store Connect (not submitted), build 46, AI-led English text + v10 iPhone screenshots (stayscore-app 9de9f28); claim released.
- 9 Dec 23:00 Claude Code (Mac) "PostRelay": checked PostRelay privacy/terms; they already name Little Italy (Eastbourne) Limited as publisher, no change needed. Claim released.

- 9 Dec 22:15 cloud chat "PostRelay Meta verification": PostRelay pages (/postrelay/, privacy, terms, support, data-deletion) now name Little Italy (Eastbourne) Limited (07783179) as publisher, The Uncharted Itinerary as developer; claim released.
- 9 Dec 15:05 Claude Code (Mac) "local builds": site note under both plain-English search boxes (AI search is in the app) + Rate Scout page says app-only (live 15:00). App OTA 9776240: prices always in the phone currency (AI facts, Rate Scout, VIP perks, second FX source). Claim released.
- 9 Dec 18:30 Claude Code (Mac) "local builds": Rate Scout site work done and live; claim released. Now drafting App Store 1.3.1 listing + screenshots v9 in stayscore-app (store/, promo-artwork/), nothing uploaded.
- 9 Dec 14:45 Claude Code (Mac) "local builds": app OTA 96499b1, Rate Scout as a half tile beside Score of the Day on phones (wide screens keep the card below the scores). stayodds.com deploy went through at 14:33 (rate-scout, press, guide live).
- 9 Dec 14:40 Claude Code (Mac) "PostRelay iOS": added TikTok's URL verification file under postrelay/ so TikTok can verify uncharteditinerary.com/postrelay/; claim released.
- 9 Dec 14:30 Claude Code (Mac) "local builds": app OTAs dc0a9c1 (currency from phone region) + bba9446 (Rate Scout card below the scores, guide spacing); press kit Rate Scout + Ask StayOdds; site marks iPhone AI as coming with 1.3.1. Claim released. Pages deploys timing out at syncing_files (GitHub side) since 13:56.
- 9 Dec cloud chat "forum promo / WhataHotel": dropped the "perks can cost more" note (site + app OTA); site "Check live rates" now points to the VIP perks rate on WhataHotel! (not Booking.com) for matched hotels; claim released.
- 9 Dec Claude Code (Mac) "local builds": Rate Scout + WhataHotel! VIP perks in the app (OTA 2973cb6: lib/perksRates.ts, RateScoutHomeCard, AIInsightCard, WelcomeTour/GuideSheet) and on stayodds.com (/rate-scout/, guide #ai #rate-scout, app page). Claim released.
- 9 Dec Claude Code (Mac) "local builds": OTA 2c0e857: Rate Scout retries failed lookups (fetchLiveStopRate no longer caches errors) + clearer no-rooms message; AI guide page gives the reason AI is missing; claim released.
- 9 Dec Claude Code (Mac) "local builds": OTAs 00ae45e (Home box asks on-device AI; "Ask AI" guide page, 11 languages) and 42f0c95 (Android trip maps: logo plates fixed, pills instead of red pins); claim released.
- 9 Dec Claude Code (Mac) "local builds": iPhone 1.3.0 (40) refused by Apple (1.3.0 train closed); iOS bumped to 1.3.1, iPhone 1.3.1 (41) on TestFlight; ota-update.yml now also publishes to 1.3.0.
- 9 Dec Claude Code (Mac) "local builds": StayOdds 1.3.0 built locally (eas build --local) from stayscore-app 0574643: iPhone (40) on TestFlight, Android (7) on Play internal testing; claim released.
- 9 Dec cloud chat "AI features / build list": stayscore-app 42a44f6, N75 iPhone crash guard (expo-image NaN) + NEXT_BUILD_FEATURES.md now shows what iPhone build 39 / Android build 6 already contain; claim released.
- 9 Dec cloud chat "translations + SEO plan": on-device AI written for the next build (N68 Apple Intelligence, N69 Gemini Nano); Rate Scout live by OTA; new-page translations fixed; claim released.
- 9 Dec helper of "translations + SEO plan": VIP perks rate converted to £ on hotel pages and to the visitor's currency in the app (live ECB rate, Frankfurter); claim released.
- 9 Dec cloud chat "forum promo / WhataHotel": hotel pages show the VIP perks rate first and as the filled button (standard rate outlined) for matched hotels; goes live with the next site build; apps not done yet; claim released.
- 9 Dec cloud chat "translations + SEO plan": App Store links carry pt=117846794 (campaign analytics); all 115 YouTube videos/Shorts have titles in 11 languages; claim released.
- 8 Dec 22:30 cloud chat "Tech in the Car / auto-share": WhataHotel! perks button in both apps (OTA iOS+Android, stayscore-app 92826dd) and a compare-both note under it on stayodds.com; claim released.
- 8 Dec cloud chat "flip-flop data run": Trip.com ratings for all 129 Chinese/HK/Macau/Taiwan hotels live; Hotel Am Belvedere rating blanked (rebrand rule); claim released.
- 8 Dec 21:45 cloud chat "Tech in the Car / auto-share": WhataHotel! "Book with free VIP perks" button on the 1,077 matched hotel pages (stayodds.com), dates follow the visitor's choice (default 60 days ahead, 1 night), referCode=uncharted; 10 IDs tested on whatahotel.com. Apps not done yet. Claim released.
- 8 Dec cloud chat "Tech in the Car / auto-share": stayodds.com header gets a Head-to-head link (/matchups/) on every page, menu fits on iPad (Uncharted Videos pill hidden, icons off up to 1500px, burger menu up to 1160px), matchup verdict box/table readable in Dark Mode, "wins by 1 point" wording; claim released.
- 8 Dec cloud chat "Tech in the Car / auto-share": guide photos on uncharteditinerary.com were broken (Wikimedia returns 429 to direct links); the 10 photos are now saved in assets/guide-photos/ (WebP, 36-222 KB), data/guide-photos.json points there, home page + 10 guide pages updated; claim released.
- 7 Dec cloud chat "partners/booking links": matched WhataHotel! hotel IDs to StayOdds (1,077 confident, new files data/whatahotel-ids.json, data/whatahotel-review.json, scripts/match_whatahotel.py); no site/app links added yet; claim released.
- 7 Dec cloud chat "translations + SEO plan": campaign tracking + Smart App Banner on every page, 250 matchups (/compare/a-vs-b/, /matchups/), 40 best-of pages (/best/), live; claim released. (6 Dec)
- cloud chat "insights/prices": prices (rate-limit retries, summer dates, 194 new LiteAPI links), uncharteditinerary.com home page, guide photos/maps, flight guides, Aluka Bingin review. Booking.com prices for unlisted hotels not started (waiting on Oliver).
- cloud chat "flip-flop data run": 175 new Flip-Flop hotels got Tripadvisor/Google/booking-site ratings (browser run); W Bogota + Royal Victoria pins fixed; queue flushed 18:20.
- cloud chat "translations": site + apps translated in all 11 languages (only names and guests' own words stay English); 15-min check-ins stopped; morning check booked 7 Dec 09:00.
- cloud chat "insights/prices": uncharteditinerary.com home page now leads with intro, written reviews and guides (AdSense thin-content fix).
- cloud chat "insights/prices": insights brand logos + priced counts; website guest-ratings design E; press band; guide nav;
  "Get the app" header pill and footer links on every page; Northern Lights / Christmas markets / Winter sun collections;
  Supabase queue sent (368 of 369; the failed batch re-queued row by row, its redacted Google Maps link fixed).
- 2026-12-18 Claude Code (Mac) "YouTube store badges": DONE scripts/youtube/badges, make.py, make_devices.py, assets/press/youtube-4k: official App Store + Google Play badges on all six side panels and the line-up card; Pixel clocks 09:00; claim released.
- 2026-12-18 00:50 · Claude Code (Mac) "wear os shots": DONE stayodds-src/app/index.html, stayodds-src/guide/index.html, scripts/build_press.py, assets/app-page/wear-149 (Pixel Watch images at WEAR-OS-SHOTS markers).
- Done 20 Dec: OTA stayscore-app Flights weather (FlightsScreen.tsx, TripWeatherScreen.tsx); claim released

- 2026-12-24 · Claude Code (Mac) "app main": DONE hotel text never in the first person (scripts/third_person.py + data/third-person.json, hooked into build_stayodds_site.py sb_get_all; site data rebuilt).

- 2026-12-25 · Claude Code (Mac) "app main": DONE data/price-year.json + data/partner-year.json (VIP perks rate against the ordinary rate, one stay a month, 621 hotels), scripts/partner_year.py, scripts/price_year_build.py; claim released.

- 2026-12-25 · Claude Code (Mac) "app main": DONE scripts/partner_year.py (can be given a list of hotels), data/whatahotel-ids.json (2 more links), build_stayodds_site.py (3 hotels wrongly filed under Aman / Cheval Blanc become Independent at the next build); claim released.

- 2026-12-25 · Claude Code (Mac) "app main": DONE data/whatahotel-names.json (new: WhataHotel!'s own hotel names, used by build_stayodds_site.py and partner_year.py), data/whatahotel-ids.json (+8), data/partner-year.json and data/price-year.json rebuilt (734 hotels with partner prices); claim released.

- 2026-12-26 22:10 · Claude Code (Mac) "app main": DONE (22:45), released: supabase/functions/{flight-status,plane-position,live-activity-push,_shared/air.ts}, assets/flight/*, stayodds-src/flight-tracker/index.html, stayodds-src/flight/index.html, privacy/index.html.

- 2026-12-26 23:40 · Claude Code (Mac) "app main": DONE (27 Dec 00:10), released: stayscore-app Home (components/TripHome.tsx, SimpleHome.tsx, WelcomeTour.tsx, app/settings.tsx), then Insights pages.

- 2026-12-27 02:00 · Claude Code (Mac) "app main": DONE, released: scripts/build_press.py, stayodds-src/guide/index.html, assets/app-page/store/iphone-179-*.webp (press page and guide for the simple pages, weather and prices)

- 2026-12-27 12:19 · Claude Code (Mac) "app main": DONE, released: scripts/insights_template.html, scripts/year_insights.py, data/climate-more.json, data/i18n-manual/*, guide, app, press and credits pages (more weather in Insights, all recent pages translated)

- 2026-12-27 12:55 · Claude Code (Mac) "app main": DONE, released: assets/stayodds-kinds.js (new, same hotel kinds as the app), assets/stayodds-categories.js, compare.js, hotels.js (Beach, City, Mountain and Safari lists by position)

- 2026-12-27 23:22 · Claude Code (Mac) "app main": DONE, released: privacy/index.html (what is around a hotel); stayscore-app Explore, hotel pages, Trips, Home, map colours. IN USE next: four online helpers write only data/reviews-found/*.json and data/reports/ratings-check-2026-12-27.md on their own branches (reviews-found-a, -b, -c, -ratings); "app main" checks and merges them.

- 2026-12-28 00:37 · Claude Code (Mac) "app main": DONE, released: assets/deals/ (new: makers own product pictures for the app Deals page)

- 2026-12-28 00:50 · Claude Code (Mac) "app main": DONE, released: assets/places/ (new: bright photos of the cities you land in, for the app)

- 2026-12-28 01:05 · Claude Code (Mac) "app main": DONE, released: assets/awards/ (new: award logos for the app), assets/deals/ (five more product pictures)

- 2026-12-28 01:19 · Claude Code (Mac) "app main": DONE, released: scripts/build_holidays.py and the quick dates in build_stayodds_site.py (a holiday that has gone drops off; Lunar New Year added)

- 2026-12-28 01:23 · Claude Code (Mac) "app main": DONE, released: scripts/build_credits.py, data/app-photo-credits.json (every photographer named on /credits/, so the app no longer writes names on pictures)

- 2026-12-28 01:36 · Claude Code (Mac) "app main": DONE, released: assets/awards/ (50 Best and Travel + Leisure logos)

- 2026-12-28 01:44 · Claude Code (Mac) "app main": DONE, released: guide, press page (reviews, colours, weather, nearby, deals), data/i18n-manual. released
- 2026-12-28 · Claude Code (Mac) "app main": DONE, released: website day and night palettes (scripts/build_night.py), award tiles, StayOdds Gold page and logo rule (scripts/score_logo.py, same rule as the app lib/scoreLogo.ts), guide and press lines
- 2026-12-28 03:22 · Claude Code (Mac) "app main": DONE, released: 292 written reviews (data/editorial-overlay.json, no scores), Hamburg Airport landings (supabase/functions/_shared/airports.ts, flight-status), privacy line. released

- 2026-12-28 03:57 · Claude Code (Mac) "app main": DONE, released: Top 10, StayOdds Gold and Our picks as three separate lists (scripts/build_award_lists.py, build_top_lists.py text, score_logo.py css, data/i18n-manual). released
- 2026-12-28 04:45 · Claude Code (Mac) "app main": DONE, released: flight tracker finds any of 241,211 flight numbers (assets/flight/numbers), Gold / Recommended / Top 10 by one rule (score_logo.py, build_award_lists.py), stray code in review text. light website for everybody DONE, released (night palette kept but off: NIGHT = False in build_night.py)
- 2026-12-28 06:20 · Claude Code (Mac) "app main": released. Photo tiles on home, hotel page, lists, Top 10, Compare and Insights (assets/stayodds-tiles.*, scripts/build_home.py, data/logo-plates.json); 130 wrong videos out
- 2026-12-28 11:05 · Claude Code (Mac) "app main": daily free price search (scripts/price_keepup.py, .github/workflows/price-keepup.yml), charts from 16 weeks (price_year_build.py, assets/stayodds-price-year.js), 10 pins and 7 price IDs corrected (pin-overrides, property-corrections, live-rate-coverage). DONE, released
- 2026-12-28 18:50 · Claude Code (Mac) "app main": DONE, released: Recommended only counts stays (scripts/score_logo.py STAYED), list photos use the chosen cover (build_award_lists.py), gallery clean-up (data/hotel-gallery.json), EDITION review, satellite credit. released

- 2026-12-29 · Claude Code (Mac) "app main": DONE, released: Time Out stars counted as a critic for 13 hotels (data/editorial-overlay.json, Oliver yes 29 Dec); rebuild-site-data run follows

- 2026-12-29 05:09 · Claude Code (Mac) "app main": DONE, released: scripts/fill_hotel_local_names.py, data/hotel-local-names*.json (a taxi address only uses the road the map gives for the hotel itself), data/pin-overrides.json (35 pins)

- 2026-12-29 11:10 · Claude Code (Mac) "app main": DONE, released: data/hotel-logos*.json, assets/hotel-logos (203 wrong or empty logos off), scripts/find_hotel_logos.py and fetch_listed_logos.py (refuse badges and empty pictures)

- 2026-12-29 12:26 · Claude Code (Mac) "app main": DONE, released: scripts/build_stayodds_site.py (awards_as_on_site), data/app-tables.json, data/data-version.json: the apps now get every award the website shows

- 2026-12-29 15:50 · Claude Code (Mac) "app main": DONE, released: photos for hotels added 29 Dec (data/gallery-manual.json, hotel-gallery.json)

- 2026-12-29 16:51 · Claude Code (Mac) "app main": DONE, released: photos from 16 hotels' own websites (data/gallery-manual.json, assets/card-photos)
- 2026-12-29 19:05 · Claude Code (Mac) "app main": DONE, released: scripts/build_stayodds_site.py and data/written-takeaways.json (lines that say nothing, like "None mentioned", are left out for the site and the apps)

- 2026-12-29 21:45 · Claude Code (Mac) "app main": CLAIMED: supabase/functions/_shared/airports.ts and airports.test.ts (Taiwan airports), privacy line

- 2026-12-29 22:05 · Claude Code (Mac) "app main": DONE, released: Taiwan airports reader, live-activity-push (landing time with news from one airport only), privacy line

- 2026-12-30 15:26 · Claude Code (Mac) "app main": DONE, released: privacy/index.html (one line: the app asks adsb.lol for the plane you have open)

- 2026-12-30 16:11 · Claude Code (Mac) "app main": DONE, released: flight-status (passes on the plane registration already in the same answer) and one privacy line

- 2026-12-31 03:16 · Claude Code (Mac) "app main": DONE, claim released: stayodds-src/app/index.html, stayodds-src/guide/index.html, scripts/build_press.py, data/i18n-manual/, assets/app-page/dec31/ (app page, guide and press page brought up to date)

- 2026-12-31 03:54 · Claude Code (Mac) "app main": CLAIMED: privacy/index.html, stayodds-src/guide/index.html, data/i18n-manual/ (trips by email) DONE 31 Dec 2026, released.

- 2026-12-31 04:20 · Claude Code (Mac) PostRelay main chat: DONE, released: postrelay/privacy/index.html (what the AI limits keep, and for how long)

- 2026-12-31 11:59 · Claude Code (Mac) "app main": CLAIMED: stayscore-app components/BookingImportModal.tsx (Read this text button) DONE 31 Dec 2026, released.
- 2026-12-31 12:59 · Claude Code (Mac) "app main": RELEASED 13:50, live: supabase/functions/airport-board, _shared/board.ts, _shared/airports.ts (exports only); stayscore-app components/flights/AirportBoard*, lib/airportBoard.ts, server/boards (airport boards)

- 2026-12-31 15:28 · Claude Code (Mac) "app main": DONE, released: supabase/functions/airport-board, _shared/board.ts, board.test.ts (which flights left late, for the late plane warning)
- 2026-12-31 17:28 · Claude Code (Mac) "app main": DONE, released: data/airport-maps/ (new, drawn from OpenStreetMap), scripts/build_stayodds_domain.py (copies them), privacy/index.html (Apple Watch line)

- 2026-12-31 23:57 · Claude Code (Mac) "app main": DONE, released: scripts/price_keepup.py, scripts/price_extra.py, .github/workflows/price-keepup.yml, data/price-*.json, data/booking-price*.json (missing hotel prices)
- 2027-01-01 03:15 · Claude Code (Mac) "price helper": DONE, released: data/booking-prices.json and priceSnapshot in data/stayodds-directory.json, stayodds-index.json, stayodds-visited.json (hand-found hotel prices)
- 2027-01-01 08:43 · Claude Code (Mac) "app main": DONE, released: data/booking-prices.json, priceSnapshot in data/stayodds-directory.json and stayodds-index.json, scripts/price_extra.py, scripts/build_stayodds_site.py (67 more hotel prices)
- 2027-01-01 08:54 · Claude Code (Mac) "app main": DONE, released: data/property-corrections.json, app-tables.json, stayodds-directory.json, stayodds-index.json (Jumeirah Mallorca closed until 2028; four new hotel names)
- 2027-01-01 12:01 · Claude Code (Mac) "app main": DONE, released: data/booking-prices.json, property-corrections.json, app-tables.json, stayodds-directory.json, stayodds-index.json (8 more hotel prices; JW Marriott Mauritius is The St. Regis Le Morne Resort)
- 2027-01-01 15:02 · Claude Code (Mac) "app main": RELEASED: scripts/good_value_candidates.py, data/good-value-names.txt, .github/workflows/good-value-candidates.yml (new, read only)
- 2027-01-01 15:11 · Claude Code (Mac) "app main": DONE, released: data/added-hotels.json (new), scripts/build_stayodds_site.py, data/app-tables.json, stayodds-directory.json, stayodds-index.json, hotel-gallery.json, google-ratings.json, price-snapshots.json, app-photos.json (Moxy Tokyo Kinshicho)
- 2027-01-01 · Claude Code (Mac) "app main": DONE, released: supabase/functions/plane-position/index.ts (short answer for the watch)
- 2027-01-01 18:00 · Claude Code (Mac) "app main": DONE, released: KLM's answer shared 5 to 15 min and the plane's place shared between copies of the server (supabase/functions/_shared/airline.ts + test, plane-position/index.ts); flight-status redeployed (Oliver's yes, 1 Jan: cut unnecessary calls).
- 2027-01-01 18:35 · Claude Code (Mac) "own-website price helper": DONE, released: data/booking-prices.json, and priceSnapshot in data/stayodds-directory.json, stayodds-index.json, stayodds-visited.json through scripts/price_extra.py (prices from hotels' own websites)
- 2027-01-01 19:05 · Claude Code (Mac) "awards, critics and films helper": DONE, released: data/added-hotels.json and the awards, critics and films of its 95 hotels in data/app-tables.json, stayodds-directory.json, stayodds-index.json
- 2027-01-01 20:36 · Claude Code (Mac) "press and guide helper": CLAIMED: stayodds-src/guide/index.html, data/i18n-manual/, assets/app-page/guide-182/, scripts/build_press.py (the new one-question menus: New trip, trip Tools, filters, Save, bookings, change a flight)
- 2027-01-01 21:13 · Claude Code (Mac) "press and guide helper": RELEASED the guide, i18n-manual, guide-182 and build_press.py. Live in 2843a605.
- 2027-01-02 04:18 · Claude Code (Mac) "app main": DONE, released: data/guest-spread.json, scripts/fetch_guest_spread.py, .github/workflows/guest-spread.yml; added assets/places/edinburgh.webp
- 2027-01-02 06:56 · Claude Code (Mac) "press and guide helper": DONE, released: stayodds-src/guide/index.html, data/i18n-manual/, assets/app-page/guide-182/, scripts/build_press.py, assets/press/stayodds-more-apple-screenshots.zip (iPhone 1.9.6 is public; new watch faces)
- 2027-01-02 17:55 · Claude Code (Mac) "app main": DONE, released: scripts/build_stayodds_domain.py, build_stayodds_site.py (30 Travelpayouts partners on "Live", no link tracked twice), data/travelpayouts-programs.json, stayodds-src/connect/index.html + assets/ai-logos/muse.png (Muse), and the Live Drive code on uncharteditinerary.com

- 2027-01-02 18:05 · Claude Code (Mac) "app main": DONE, released: scripts/build_reviews.py, reviews/, guides/, best-hotels/index.html (Travelpayouts code for "Live" on every page; build_reviews.py rewrites sitemap.xml with fewer lines, so check that file before committing it)
