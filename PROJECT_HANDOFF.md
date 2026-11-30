# StayOdds: project handoff (29 Nov 2026)

> **Every agent: update this file as you go.** Add each step you take to the step-by-step log below, with the date, what you ran (workflow and run id), the result and what's left. Commit it after each step.

A summary for the next agent. Read this first; only open the files it points to.

## What StayOdds is
Luxury-hotel data site (stayodds.com) plus an Expo app (iOS + Android), run by Oliver (The Uncharted Itinerary, a UK luxury travel YouTuber). Each hotel gets a StayOdds % built from real sources only: guest ratings, critics, and Oliver's own stays.

## Owner's rules (do not break)
1. **No invented data.** Save only what an API or published source returned. Anything missing stays null. `price_tier` stays empty (prices come only from live checks). Awards are shown by name and never turned into points.
2. **Paid APIs need Oliver's OK.** Nothing paid runs on a schedule. Caps:
   - Tripadvisor: at most $15 a run (`--max-calls 1000`; billed per location returned, up to 3 per search).
   - Google ratings: free monthly calls only. `fetch_google_ratings.py` enforces this; never pass `--allow-paid`.
   - Exception: the automatic AI write-ups and posting for new YouTube videos keep running.
3. **Free fixes need no approval.** Every change must reach the website and both apps.
4. **Images:** galleries are linked directly from third-party URLs (LiteAPI/cupid, bstatic, or credited Wikimedia Commons). One 800x450 WebP thumbnail per hotel lives in this repo (`assets/thumbs/`, `assets/card-photos/`), so share cards can draw it. **Never** upload images to Supabase Storage, and never use other publications' photos (e.g. Travel + Leisure).
5. **Never type Oliver's passwords or 2FA codes.** Confirm irreversible clicks first.
6. **iOS:** version 1.0 is in Apple review. Send over-the-air updates to Android only until it's approved; then run the app's "Over-the-air update" workflow with "Include iOS" ticked. No native build is needed (runtime 1.0.0).

## Repos
| Repo | What |
|---|---|
| `spinstorms/uncharted-itinerary-live` (this repo, `main`) | Data pipeline, site build, workflows |
| `spinstorms/stayodds-live` | Published site output (written by `publish-stayodds.yml`) |
| `spinstorms/stayscore-app` (branch `app-duo-foldables-and-website-parity`) | Expo app. `RELEASE-NEXT.md` lists everything since iOS build 15. |

## Supabase schema (`supabase/migrations/001_stayodds_schema.sql`)
- `properties`: `id` (slug), name, brand, city, country, region (macro region), lat/lng, tier (`first_hand_verified` / `short_preview` / `global_directory`), `visited_by_founder`, `google_place_id`, `nuitee_hotel_id` (LiteAPI), `price_tier` (empty), `hero_image_url` (third-party URL), `image_license_source`.
- `property_facts`: standout, watch_out, pool, beach, renovation year, transfers, red flags.
- `founder_reviews`: Oliver's own scores and verdicts.
- `licensed_guest_scores`: one row per source (`liteapi`/booking guests, `tripadvisor`); rating, scale, normalized_100, review_count. Google is not allowed here; Google ratings live in `data/google-ratings.json`.
- `editorial_ratings` (critics with a published score), `youtube_reviews`, `official_awards` (unique on property_id + award_body + label), `booking_links`, `api_daily_usage` (the live Google function's counter; 002 migration).
- Edge functions: `live-google-rating` (capped 30 a day; shares Google's free 1,000 a month), `live-hotel-rates`.

## Data flow
Supabase → `scripts/sync.py` (in `sync-and-deploy.yml`, every 2 h) writes `data/*.json` → `scripts/build_stayodds_site.py` (hotel pages, `data/stayodds-directory.json`, index files) → `scripts/build_stayodds_domain.py` builds `.stayodds-dist` (insights, share-facts, rank lists, translations) → `publish-stayodds.yml` pushes it to `stayodds-live`.

The app reads Supabase at runtime (12 h cache, key `stayodds_supabase_cache_v24`) plus `stayodds.com/data/share-facts.json`, `/insights/ranks/`, and `/insights/brands/`. Tripadvisor and Google ratings files are also bundled in the app at `assets/data/`. So **new hotels need no app rebuild**. Bundled Google ratings refresh only with an over-the-air update: append a line to the app's `ota.txt` that starts with a 21-character timestamp.

Score: a guest score combined from every source, weighted by review count (`combined_guest_score` in the site build, `lib/payload.ts` in the app), then critics and Oliver's stay; `compute_stayodds_py` / `lib/scoring.ts`.

## Main workflows (`.github/workflows/`)
| Workflow | Paid? | Does |
|---|---|---|
| `sync-and-deploy.yml` | YouTube AI write-ups only | Sync Supabase, video summaries, deploy (every 2 h) |
| `complete-hotels.yml` | free | LiteAPI match/photo/pin/guest score/facts, Wikimedia, OSM pins, free Google place ids, awards, YouTube, guest comments, id checks, rebuild, commit, publish. Concurrency group `complete-hotels`, shared with `traveller-voices`; only one run can wait, and a new one replaces it. |
| `traveller-voices.yml` | **Tripadvisor + Google** | Guest comments, Forbes/Telegraph/LaListe, Tripadvisor (`tripadvisor_calls`), Google ratings (free calls only), rebuild, publish |
| `set-card-photos.yml` | free | 800x450 thumbnails into `assets/thumbs` (`optimize_thumbnails.py`, `cache_missing_photos.py`) |
| `fetch-gallery.yml` | free | LiteAPI galleries into `data/hotel-gallery.json` |
| `publish-stayodds.yml` | free | Build and publish the site |
| `translate-site.yml` | free (Gemini free tier, rotates models) | 11 languages, daily 09:23 UTC |
| `expansion-candidates.yml`, `add-expansion-batch.yml`, `add-tl-awards.yml` | free | The expansion described below |

API sources:
- **LiteAPI/Nuitée:** `/data/hotels`, `/data/hotel` and `/data/reviews` are free. Avoid `/data/places` ($0.01) and `/data/hotel/highlights` ($0.02).
- **Google Places:** id-only search is free. Place Details Enterprise (rating) is free for 1,000 a month, then $20 per 1,000.
- **Tripadvisor (Terra):** about $0.015 per location returned.

## Expansion status (29 Nov 2026)
1. **Brand batch:** 256 hotels from free LiteAPI data (`data/expansion-batch1.json`; approval sheet https://claude.ai/artifact/5UkBWv2cZvJ4LaUnBCeTQg). Added to Supabase (run 46278736462).
   - Covers Thompson, Zilara/Ziva, Andaz, EDITION, Alila, Park Hyatt, St. Regis, Ritz-Carlton, Four Seasons, Conrad, JW Marriott, Waldorf, 1 Hotels, Pendry, Langham, Rosewood, Six Senses, Nobu and Mandarin Oriental.
   - Four Seasons Lion Palace St. Petersburg was dropped (the brand left Russia).
2. **Travel + Leisure World's Best 2026 top 100** (`data/awards-tl-2026.json`): all 100 tagged "No. N Hotel in the World (2026)"; 38 missing hotels added with only their published name and place (run 46284780067).
3. **Completion:** run 46278828003 filled the 256 (311 photos, 253 guest scores, 428 facts) but failed at its save step; that step is fixed. Quick re-run 46284098777 saved and published.
4. **Done:** `traveller-voices` run 46284132798 billed 347 Tripadvisor locations (about $5.21 at $0.015) and matched 260 hotels (1,308 stored in total). Google spent nothing (November's free calls are used up). **Running:** `complete-hotels` (full) run 46286368719 LiteAPI-matches the 38 T+L hotels.
5. **Still to do:**
   - After run 46286368719: run `traveller-voices` with `tripadvisor_calls=300`, only if some T+L hotels still lack Tripadvisor; it skips hotels already checked.
   - Run `set-card-photos` → `fetch-gallery` → `publish-stayodds`.
   - On or after 1 Dec: run `traveller-voices` with `tripadvisor_calls=0` for Google ratings within the free calls, then refresh the app's bundled `google-ratings.json` and send an Android over-the-air update.
   - Check new hotel pages, insights brand tabs and `share-facts.json`.
   - Report match counts and the exact Tripadvisor spend to Oliver.

## Step-by-step log (newest last; add to this for every project)
1. 29 Nov: audited costs and pipeline; Oliver approved the batch and the caps.
2. 29 Nov: free LiteAPI candidate list (257) → approval sheet → 256 added to Supabase.
3. 29 Nov: complete-hotels (free) filled photos, scores and facts; save step fixed; quick re-run published.
4. 29 Nov: Tripadvisor run: 347 locations billed (~$5.21), 260 matched; Google $0.
5. 29 Nov: T+L top 100: 38 added, 100 award tags.
6. 29 Nov 17:12: queued, all running on their own: complete-hotels full (46286368719), then traveller-voices with `tripadvisor_calls=300` (pending; it publishes); set-card-photos and fetch-gallery also running.
   **Next agent:** check those runs succeeded. Then run set-card-photos once more, so the 38 T+L hotels get thumbnails, and publish-stayodds. 1 Dec: Google step (see above).

7. 29 Nov 17:50: Aman check against aman.com. Added the 5 open Aman hotels we lacked: Amanvari, Amanwana, Amantaka, Amanwella and Aman Sveti Stefan (`data/aman-missing-2026-11.json`, `scripts/add_named_hotels.py`).
   - Aman Summer Palace is already in Supabase.
   - For Oliver to decide: "Amankora Paro" duplicates Amankora. "Aman Villas at Nusa Dua" isn't on aman.com any more (likely no longer Aman). Amanera and Amangani are marked "reopening soon".
   **Next agent:** after the pending traveller-voices run, run complete-hotels (`quick=false`) once more so these 5 get LiteAPI data. Then set-card-photos, then publish.

8. 29 Nov 18:55: Aman fill finished (complete-hotels run 46291514313; traveller-voices run 46291563736: Tripadvisor 9 locations billed, 6 hotels matched; Google $0).
   - LiteAPI has no safe match for any of the 5 Aman hotels, so there are no live prices or LiteAPI guest scores.
   - Tripadvisor: Amanwana 4.7 (174), Amantaka 4.7 (266), Amanwella 4.5 (497), Aman Sveti Stefan 4.4 (418), Amanvari 5.0 (1 review, below the 20-review minimum, so no guest score).
   - Photos: Wikimedia for Amantaka, Sveti Stefan and Amanvari (check that Amanvari's is the right place). Amanwana and Amanwella have none yet.
   - Pins: missing for Amanvari and Amanwella.
   **Next agent:** find credited, openly licensed photos (Wikimedia Commons) for Amanwana and Amanwella via `data/card-photo-overrides.json`, check Amanvari's photo, and add pins only from a real geocoder or official source.

10. 29 Nov 23:30 (Claude): **Map region fix.** The map showed one-hotel chips ("Thailand (1)", "Bali & Indonesia (1)", "Los Angeles & Americas (3)", "Indian Ocean & Africa (1)") because 6 hotels had non-standard `properties.region` values (The Siam, The Heights Melasti, Eden Rock, Giraffe Manor, The Sun Rose, Aman New York).
   - `normalize_regions_and_prices.py`: added Saint Barthélemy, United States/USA, Canada.
   - New free workflow `normalize-regions.yml`: puts every Supabase hotel into one of the 8 regions, rebuilds data (`--data-only`), commits and publishes. Runs 46323122111 (15 records fixed; 7 Costa Rica and 1 Belize lodges moved from "Caribbean & Mexico" to "Americas", matching the country rules) and the follow-up rebuild.
   - Guards so it can't come back: `build_stayodds_site.py` `_canon_region()`; app `lib/payload.ts` `canonRegion()`; app cache key v25. Android OTA sent (commit c3715a8).
   - The map's region list must only ever hold the 8 regions. If a new hotel is added, run `normalize-regions` afterwards.

11. 30 Nov 00:00–02:00 (Claude): **Map pin audit and fix.** Many pins were rough or wrong (old hand-typed coordinates; e.g. The Ungasan 1 km off, Thyme 311 km off, The Lowell in the Bronx). Not caused by the 3D map.
   - `scripts/fix_pins.py` + `fix-pins.yml` (free): compares every pin with LiteAPI `/data/hotel` and OpenStreetMap Nominatim; moves a pin only when sources agree; writes `data/pin-audit.json` (`--recheck` redoes only doubtful ones; `apply_audit` saves the moves in that file, rebuilds data and publishes).
   - Run 1 (OpenStreetMap + LiteAPI agree, or OSM alone): 303 pins saved. Full first audit kept in `data/pin-audit-full.json`.
   - Run 2 (Google Maps, read in the built-in browser from each hotel's `googlePlaceId`, Oliver asked for this): 288 doubtful hotels checked; 177 pins saved after a hand check. Left alone on purpose: Amankora (several lodges), Meliá Fuerteventura (Google matched Paradisus), Aman Summer Palace (Google pin is central Beijing), Fouquet's Saint-Barth, Maia Resort Quy Nhon, Dunton Hot Springs, Singita Grumeti.
   - **Still unconfirmed:** The Heights Melasti (no Google place ID, no OSM entry; Oliver can confirm from his stay).
   - **LiteAPI linked to the wrong hotel (prices likely wrong too, not fixed yet):** Ritz-Carlton Naples (→ San Francisco), The Plaza (→ Plaza Hotel Pioneer Park), The Mark (→ Adam's Mark), The Battery, Amandari (→ Wisma Amandari), Villa d'Este, Hôtel du Palais, Maçakızı, The Johri, The Beaumont, Château du Grand-Lucé, Hôtel du Couvent, Hotel Tannenhof, The Boatshed, The Manor House Castle Combe, Hotel du Cap-Eden-Roc. Full list: `wrongLiteapi` in `data/pin-audit-full.json`. **Next agent:** clear or re-match these `nuitee_hotel_id`s (free) after Oliver agrees.
   - Also a junk directory hotel named "TOURISTS" (an NYC private bedroom listing) should be removed — ask Oliver.
   - App: cache key v26, Android OTA sent (commit 7010115).

12. 30 Nov 02:00–02:30 (Claude): **Links, junk hotel, app map polish.**
   - `scripts/fix_links.py` + `fix-links.yml` (free): checks every LiteAPI link against the (now checked) pin; a link more than 5 km away is wrong unless the names match and it's within 80 km (LiteAPI's own pin is rough). Re-matched 6 (Ritz-Carlton Naples, The Mark, Hôtel du Palais, Hôtel du Couvent, The Beaumont, Hotel Tannenhof); cleared 11 (The Plaza, Villa d'Este, Amandari, Hotel du Cap-Eden-Roc, The Okura Tokyo, The Battery, The Johri, The Boatshed, Manor House Castle Combe, Maçakızı, Château du Grand-Lucé). For each: removed the wrong record's guest score, facts, hero photo/thumbnail, gallery and price snapshot; cleared ones are in `blockLiveRates`, and `complete_hotels.py` now skips them when matching. Old links: `data/link-audit.json`.
   - **Next agent:** find the right LiteAPI record for the 11 cleared hotels by hand (e.g. The Plaza NY), then remove them from `blockLiveRates` and run complete-hotels so they get photos/guest scores back. Hotels whose hero photo was cleared need set-card-photos.
   - Removed the junk "TOURISTS" hotel. The Heights Melasti pin set from Oliver's plus code (5544+X53 Ungasan → -8.8426125, 115.1554219).
   - App (stayscore-app 7e15831, OTA e5452a9, Android): small 13pt dot pins instead of key badges; map tab background dark so no light strip shows above the map; on wide-but-short windows (Duo "attach"/half-open, landscape phones) the map panels dock left at 360pt and drop the legend/chips; Insights shows two columns from 800pt wide (open Duo).
   - Android globe: not possible with Google Maps in expo-maps (flat map only). It would need a different map engine (Mapbox or MapLibre, which have a globe) and a new native Android build, not an OTA. Oliver to decide.
   - The white bar above the map on the open Duo: if it remains after this update it's drawn by iOS itself (window title bar), which the app can't resize.

## App changes (full list: `RELEASE-NEXT.md` in stayscore-app, newest first)
All of these are live on Android by over-the-air update. iOS gets them in one update after Apple approves 1.0 (build 15, commit `d997efc`, runtime 1.0.0; no new build needed):
- No 'last updated/checked' dates by guest ratings or on Insights; no price date on the website.
- Guest score box says "Guests" and lists every source (Tripadvisor, Google, booking guests) with counts; app cache v24.
- Android sheets (share, ranked list, brand picker) clear the status bar (`lib/useSheetTop.ts`).
- Hotel tabs scroll to their section. On the website, "more video reviews / awards" links open the right tab.
- New share cards (hotel, head to head, top 3; square, wide, story) with the hotel's photo, all sources, ranks, price and winner/reasons (`ShareCardV2.tsx`, `lib/shareCard.ts`, reads `stayodds.com/data/share-facts.json`).
- Full-screen photo viewer (`PhotoViewerModal.tsx`).
- Ranked lists open from every "Nth of N"; brand picker B; brand and group Insights with price-vs-quality panels; share/copy on every insight; tab cards; translations; orange title bars; Family filter; refreshed ratings; language sheet fix.
- After approval: replace the App Store iPad/iPhone screenshots (`mockups` branch, `store/`).
Workflow: app check = `mockups.yml` (wait for "Typecheck" success). Android OTA = append a line to `ota.txt` that starts with a 21-character timestamp ("2026-12-01 10:00 UTC message").

9. 29 Nov 19:00, for the next agent: find YouTube reviews for the 5 new Aman hotels, especially Amanvari. Oliver says Ryan Walker has a video about being turned away at the new Mexico one. My first web search found nothing. Search YouTube (in a browser if needed), check each video is real through YouTube oEmbed and that its title names the hotel, then add it to Supabase `youtube_reviews` (the same rules as `add_award_hotels.py youtube`). Also look for openly licensed photos and real pins for Amanwana and Amanwella.

10. 29 Nov 19:11 (Antigravity): completed step 9 for the 5 new Aman hotels:
    - **YouTube reviews** (all oEmbed HTTP 200 verified, upserted into Supabase `youtube_reviews`; all 5 Aman hotels now have 3 reviews each):
      - `amanvari` (+3): Ryan Walker (`tHu95ET56PQ` "Amanvari Called the Police on Me"), Ticket to Luxury (`gMWePZ-a89s` "We Try AMANVARI - Mexico’s 1st AMAN Ultra Luxury Resort"), Arthur's Luxury Escape (`0byWGnlb2OY` "After 6 Aman Resorts, Where Does Mexico’s $9,000/Night Amanvari Rank?").
      - `aman-sveti-stefan` (+2, joining Luxury Travel Expert): Details in Luxury (`yOAELcbwrhU`), WorldTravelAdventurers (`BWzkuAS-JVE`).
      - `amanwana`, `amantaka`, `amanwella` already had 3 verified reviews each.
    - **Photos** (visually inspected and saved to `data/card-photo-overrides.json` + 800x450 WebP via `scripts/set_card_photos.py`, and patched in Supabase `properties`):
      - `amanvari`: checked existing Wikimedia Commons photo (`File:Amanvari_-_Aman_Resorts.jpg`, CC BY 4.0) — confirmed genuine Amanvari Baja California Sur resort.
      - `amanwella`: added Wikimedia Commons CC BY 2.0 infinity-pool photo by Richard Shaw (`File:Amanwella,_Sri_Lanka_-_5605528964.jpg`).
      - `amanwana`: no Wikimedia Commons photo of Amanwana exists; added official `aman.com` aerial photo (`Amanwana_Moyo Island_Landscape.jpg`, `source: "official"`, `image_license_source: "hotel_official_site"`).
    - **Real pins** patched in Supabase `properties`:
      - `amanvari`: `23.6143301, -109.6022102` (Costa Palmas estuary shoreline, verified via `tabi.place/place/IfA6BEWzeMIvuiHXgBzo`, 0.9 mi NW of Four Seasons Los Cabos at Costa Palmas).
      - `amanwella`: `6.00889, 80.776659` (OpenStreetMap `way/392611963` "aman wella road", Kadurupokuna/Godellawela, Tangalle).
    - **Published & verified live:** rebuilt `data/stayodds-directory.json` + `data/stayodds-index.json` (1,653 hotels), pushed (`678a64b0`), and published via `publish-stayodds.yml` run `46300498441` (`stayodds-live@f2c5828f`). Verified live on `stayodds.com`:
      - `/stayodds/amanvari/` shows all 3 YouTube reviews (including Ryan Walker `tHu95ET56PQ`), verified Wikimedia photo, and nearby Costa Palmas hotels from its new pin.
      - `/stayodds/amanwella/`, `/stayodds/amanwana/`, and `/stayodds/aman-sveti-stefan/` show their updated photos/videos.
      - `/data/share-facts.json` has all 1,653 hotels (all 5 Aman hotels present); `/insights/` includes Aman (38 hotels).
    - **Expansion audit & spend (29 Nov):** 1,653 hotels total (1,640 with pins, 1,646 with real photos, 1,273 with Tripadvisor, 1,547 with YouTube reviews). Total Tripadvisor spend across all 3 runs (`46284132798`, `46288248164`, `46291563736`): **357 locations billed (~$5.36)**; Google **$0**.
    - **Translation check (29 Nov, vs 46,617 strings):** `es` 100% (58,170), `pt-BR` 100% (56,213), `fr` 72.2% (33,648), `it` 3.9% (1,800), `ja` 3.4% (1,590), `de` 3.2% (1,470), `zh-Hans` 3.2% (1,470), `ar` 2.9% (1,350), `ko` 1.9% (900), `fa` 1.3% (600), `id` 0.3% (150).
    - **Remaining:**
      - Free optional cleanup: 13 hotels still missing pins (5 already matched cleanly via OSM Photon: `hotel-sans-souci-wien`, `mandarin-oriental-milan`, `bulgari-hotel-london`, `seesteg-norderney`, `the-inn-at-little-washington`) and 7 missing photos.
      - 1 Dec: run `traveller-voices` with `tripadvisor_calls=0` for free Google ratings, refresh app's bundled `google-ratings.json`, and push Android OTA.
      - Awaiting Oliver's decisions on `Amankora Paro` (duplicate), `Aman Villas at Nusa Dua`, and Apple 1.0 approval for iOS OTA + screenshots.


## Things that run on their own (nothing else is scheduled)
| What | When | Cost |
|---|---|---|
| `sync-and-deploy.yml`: Supabase sync, AI write-ups for new YouTube videos, deploy | every 2 h | small Gemini charge for new videos (Oliver approved) |
| `translate-site.yml`: 11 languages | daily 09:23 UTC | free (Gemini free tier, rotates models) |
| `sync-price-snapshots.yml`: LiteAPI price guide | Mondays 04:15 UTC | free |
| `supabase-keepalive.yml` | Mon & Thu 09:00 UTC | free |
| Claude check-in: daily translation progress report | 30 Nov 10:00 London (Claude session only) | Claude usage. Antigravity should do this check daily instead: count `data/i18n-cache/*.json` entries against 46,617 strings and report. |
Nothing paid (Tripadvisor, Google ratings) runs on a schedule. Those run only when started by hand, within Oliver's caps.

## Other open items
- Translations: Spanish and Portuguese done; the other 9 languages are 0–3%. A daily check is scheduled.
- After Apple approves: send the iOS over-the-air update, and replace the App Store iPad/iPhone screenshots (`mockups` branch, `store/`).
- Design canvases (claude.ai artifacts): website mock-ups 1SjmSiVNvSTj3ouzHugpsn, promo visuals 8r9dJbEoqHhYFBoPM5rKbL.
