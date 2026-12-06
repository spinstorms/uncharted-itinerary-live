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
- 2026-12-06 18:20 · cloud chat "flip-flop data run" (session_01LHrGLGXb1PscB8tLQAt5jt) · browser data run for the 175 new Flip-Flop hotels
  (Tripadvisor/Google/Booking/Expedia → `data/tripadvisor.json`, `data/google-ratings.json`, `data/browser-extra-sources.json`, renames/closures in
  `data/property-corrections.json` for those ids only); `scripts/browser/ta/queue-flipflop.json`. Also running flush-supabase-queue.yml now
  (Oliver 18:11: Supabase uploads are fine any time; only downloads need his check).
- 2026-12-06 17:57 · cloud chat "translations" (15-min check-ins) · `data/i18n-batches/`, `data/i18n-manual/`, `scripts/translate_site.py`,
  `scripts/i18n_manual.py`, `assets/stayodds-i18n.js`; stayscore-app `lib/i18n-dict.json`, `lib/i18n.ts`.
- 2026-12-06 17:50 · cloud agent "walker/logos" · Walker Hotel Index rows (done), brand logo aliases + new logos:
  `scripts/build_insights.py` (BRAND_NORMALISE/BRAND_ALIAS only), `data/brand-logos.json`, `assets/brand-logos/`, `data/brand-raw-map.json`,
  new `data/hotel-logos.json` + `assets/hotel-logos/` (per-hotel logos for independents), logo workflow/script.
  App (stayscore-app): lib/widgetSync.ts (BRAND_ALIASES, brandLogoSource), lib/bundledMedia.ts (logo maps), components/BrandPlate.tsx,
  LogoPinIcons.tsx, TripRouteMap.native.tsx (logo lookup only), assets/brand-logos + assets/hotel-logos, insights.tsx logoForKey.
- 2026-12-06 17:40 · cloud chat "insights/prices" · prices: `scripts/normalize_regions_and_prices.py`, `data/price-snapshots.json`,
  LiteAPI links in `data/property-corrections.json` (`nuitee_hotel_id` only), `scripts/match_liteapi_missing.py`, Booking.com price
  checks for hotels LiteAPI doesn't list (`data/booking-prices.json`, new).

## Requests

## Done today (6 Dec)
- cloud chat "insights/prices": uncharteditinerary.com home page now leads with intro, written reviews and guides (AdSense thin-content fix).
- cloud chat "insights/prices": insights brand logos + priced counts; website guest-ratings design E; press band; guide nav;
  "Get the app" header pill and footer links on every page; Northern Lights / Christmas markets / Winter sun collections;
  Supabase queue sent (368 of 369; the failed batch re-queued row by row, its redacted Google Maps link fixed).
