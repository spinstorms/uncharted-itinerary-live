# Year-of-prices check, 27 December 2026

Branch `price-check-dec27`. Nothing was pushed to main or merged. Nothing was spent, no paid lookup or data workflow was run, and Supabase was not read or written.

## What was checked

All 2,938 charts in `data/price-year.json`, decoded and compared with their source readings (`price-year-base.json`, `price-checks.json`, `price-partner-weeks.json`), the 21 December snapshots, Booking.com readings, the stated price ranges and the hotel ID audits kept in `data/`. Before any change, `price_year_build.py publish` reproduced the committed file exactly (apart from the time stamp).

## Fixed

| Chart | Was | Now | Proof in the repo |
|---|---|---|---|
| Hôtel du Palais, Biarritz (`hotel-du-palais`) | A year of prices, middle week £681 | No chart | Its price ID `lp86c7c` is the Grand Hôtel du Palais Royal in Paris, 669 km away (`link-audit.json`, `pin-audit.json`). The two charts were identical. |
| Mandarin Oriental, Paris (`mandarin-oriental-paris`) | £1,636 | No chart | Price ID `lpc1bda` is named Mandarin Oriental Lutetia in `hotel-gallery.json`, where this hotel has its own ID, `lp5d025`. The two charts were identical. |
| W Santiago (`w-santiago`) | £240 | No chart | Price ID `lp74d60` is The Singular Santiago; `hotel-gallery.json` gives W Santiago `lp4cad6`. Its index and live prices were The Singular's. It has only 14 WhataHotel! weeks of its own, under the 26 needed. |
| Gem Forest Hotel Nairobi (`gem-forest-hotel-nairobi-mgallery`), week of 1 November 2027 | £20 | Empty week | The index reads £20, then £1 for the next three weeks, against about £80 the rest of the year. |

No price was invented or changed: wrong ones were only removed. The other 2,934 charts are unchanged. The rule is in `scripts/price_year_build.py` (`WRONG_HOTEL`, `WRONG_WEEKS`), so the Monday job does not bring them back once this is merged.

## Needs a person

### Before or after merging
- The Monday price job (28 December, 04:15 UTC) rewrites `data/price-year.json` on main. If the pull request then conflicts in that file, run `python3 scripts/price_year_build.py publish` on the branch and commit the result.
- Give the three hotels their right IDs (through `property-corrections.json` and your usual apply step, not run here): Mandarin Oriental Paris `lp5d025`, W Santiago `lp4cad6`, Hôtel du Palais `lp1c148` (`link-audit.json`) or `lp67f48` (`hotel-gallery.json`), which disagree. After fresh prices arrive under the new ID, delete the old index and live entries and take the hotel off `WRONG_HOTEL`.
- These three hotels also have a 21 December "From £..." snapshot, which may come from the same wrong ID. This check did not change snapshots.
- `verifiedLiveRates` in `live-rate-coverage.json` contains both Mandarin Oriental hotels and both Santiago hotels although each pair shares one ID, which switches off the duplicate-ID guard for them. Please re-check those entries.

### Probably wrong, but the repo cannot prove it
- **The Merrion, Dublin:** chart £177 (index £157, live £115), WhataHotel! £498. The price ID `lp2b744` differs from the gallery ID `lp22746`.
- **Rixos Premium Saadiyat Island:** chart £3,358, from the index alone, with no live or partner price to compare. Price ID `lp65578354`, gallery ID `lpf82e2`.
- **Two IDs on file, cannot tell which is right:** 1-hotel-melbourne, alexander, brunelleschi-hotel, casa-da-calcada, crossroads-hotel, dar-maya, das-rubezahl, homewood, hotel-de-la-ville-a-rocco-forte-hotel, hotel-du-couvent-nice, hotel-goldener-hirsch, hotel-maria-cristina, hotel-savoy, hotel-sevilla, hyatt-place-bangkok-sukhumvit-1, palazzo-margherita, paradisus-palma-real, residence-inn-by-marriott-munich-central, the-old-rectory.
- **Half Moon and Eclipse at Half Moon** share one ID and nearly the same chart. `property-corrections.json` already says only the whole resort should be listed.
- **Stated range disagrees:** Four Seasons Whistler says £700+, but live (£320) and WhataHotel! (£373) agree on much less, so the stated range looks out of date. Pink Sands says £800+ against a chart of £1,824, which may simply be a low "from" figure. No other chart with a stated range is below half of it or more than 2.2 times above it.
- **Possible renames:** `22-summits-boutique-hotel` is listed as THE SIXTEEN 20 in our directory.

### Other findings
- No chart is ten times away from its snapshot, so there is no sign of a whole chart in the wrong currency or with a missing zero.
- The data holds no low and high pair for a hotel, only "from" figures, so "low above high" could not occur beyond the range check above.
- Single bad readings exist in the raw files (for example £1 weeks for Gem Forest and £5,238 weeks for The Ritz-Carlton Istanbul). The build's four-times limit already hides those.

## Hotels without a chart

Not attempted beyond the first refusals. This session's network settings block public price sites: kayak.co.uk, booking.com, tripadvisor.com and the LiteAPI host were all refused, so I stopped. Web search returned only scattered, undated figures, which are not a year of prices. None of Sofitel Legend Old Cataract Aswan, Capella Tufu Bay, Kimpton Bem Budapest, Palazzo Versace Macau, Villa Boutique 1880, Singita Kruger, Royal Champagne, Six Senses Ibiza or The Leela Palace Jaipur has a chart. To try them, allow the price sites in the environment's network settings and run again.

## Full suspect lists (none changed)

### Most expensive week more than 8 times the cheapest

| Hotel | Chart middle week | Index | Live checks | WhataHotel! | 21 Dec snapshot | Cheapest to most expensive week |
|---|---|---|---|---|---|---|
| cap-juluca-anguilla | £2,818 | £4,452 | £1,838 | £1,920 | £1,680 | £1,139 to £9,379 |
| certosa-di-maggiano | £586 | £618 | £502 |  | £375 | £201 to £1,770 |
| conrad-las-vegas-at-resorts-world | £120 | £122 | £85 | £210 | £120 | £56 to £468 |
| ecrin-blanc-resort-courchevel | £420 | £1,058 | £272 |  | £590 | £150 to £1,759 |
| eichardts-private-hotel | £1,846 | £1,860 | £770 | £2,004 | £1,520 | £900 to £7,365 |
| fairmont-le-chateau-frontenac | £477 | £501 | £420 | £553 | £195 | £230 to £1,869 |
| filitheyo-island-resort-maldives | £375 | £366 | £352 |  | £360 | £162 to £1,357 |
| hotel-martinez-the-unbound-collection | £393 | £623 | £460 |  | £220 | £192 to £1,676 |
| hotel-zaza-austin | £368 | £647 | £370 |  | £395 | £147 to £1,270 |
| jumeirah-al-qasr-dubai | £832 | £875 | £840 | £887 | £830 | £269 to £3,358 |
| jumeirah-beach-hotel-dubai | £597 | £595 |  | £600 | £640 | £231 to £2,200 |
| jumeirah-marsa-al-arab-dubai | £1,285 | £1,287 |  |  | £1,235 | £452 to £3,632 |
| lux-south-ari-atoll | £589 |  | £590 |  |  | £215 to £1,950 |
| splendido-mare-a-belmond-hotel-portofino | £1,109 | £798 | £968 | £2,357 | £925 | £415 to £3,677 |
| stein-eriksen-lodge | £1,125 | £2,454 | £1,125 |  | £785 | £359 to £4,407 |
| taj-dubai | £297 | £325 | £140 | £169 | £160 | £132 to £1,285 |
| the-cosmopolitan-las-vegas | £258 | £257 | £130 | £258 | £295 | £71 to £973 |
| the-nile-ritz-carlton-cairo | £438 | £438 | £1,430 | £1,172 | £355 | £186 to £1,686 |
| the-vanderbilt-auberge-collection | £1,009 | £639 | £595 | £1,078 | £745 | £322 to £3,123 |

### Single weeks more than 2.5 times above (or below 0.4 of) the weeks around them

Many are New Year or an event, and several are confirmed by two sources, so none was changed.

- adare-manor-ireland: 28 Dec 2026 £2,409, 15 Feb 2027 £2,009, 8 Mar 2027 £2,084
- anantara-ubud-bali-resort: 16 Aug 2027 £685
- andaz-condesa-mexico-city: 22 Feb 2027 £933
- andaz-peninsula-papagayo: 3 May 2027 £2,423, 7 Jun 2027 £2,528
- annandale-coastal-farm: 8 Mar 2027 £4,381
- artist-residence-cornwall: 1 Feb 2027 £391
- artist-residence-oxfordshire: 28 Dec 2026 £681
- ashford-castle: 8 Mar 2027 £2,887
- ayada-maldives: 31 May 2027 £1,494
- banyan-tree-mayakoba: 13 Dec 2027 £3,258
- bellagio-hotel-casino: 11 Jan 2027 £70, 8 Feb 2027 £70
- bulgari-resort-dubai: 13 Dec 2027 £1,550
- cape-cadogan-boutique-hotel: 8 Nov 2027 £1,349
- conrad-bahrain-financial-harbour: 8 Mar 2027 £630
- conrad-los-angeles: 8 Feb 2027 £1,224
- cordis-auckland: 14 Jun 2027 £348
- delano-miami-beach: 29 Nov 2027 £1,676
- etereo-auberge-riviera-maya: 15 Nov 2027 £4,174
- fairmont-breakers-long-beach: 12 Apr 2027 £1,098
- fairmont-grand-del-mar: 22 Nov 2027 £1,707
- fairmont-le-montreux-palace: 28 Dec 2026 £1,676, 17 May 2027 £1,513
- fairmont-monte-carlo: 11 Oct 2027 £1,626
- four-seasons-costa-palmas: 7 Jun 2027 £3,677
- four-seasons-hotel-houston: 1 Feb 2027 £2,254
- four-seasons-hotel-macao: 28 Dec 2026 £685
- four-seasons-hotel-prague: 2 Aug 2027 £1,802
- four-seasons-kyoto: 28 Dec 2026 £2,637
- four-seasons-resort-napa-valley: 26 Jul 2027 £2,735
- goldener-hirsch-auberge-collection: 31 May 2027 £1,950
- grand-hotel-du-lac-vevey: 5 Apr 2027 £873
- grand-hyatt-berlin: 20 Sep 2027 £950
- gut-steinbach-hotel-chalets-spa: 28 Jun 2027 £711
- hapuku-lodge-tree-houses: 15 Mar 2027 £3,298, 8 Nov 2027 £3,318
- holiday-inn-express-madrid-airport: 4 Oct 2027 £507
- hotel-de-paris-monte-carlo: 18 Jan 2027 £3,239
- hotel-de-rougemont-spa: 28 Dec 2026 £847
- hotel-le-temple-borobudur: 28 Dec 2026 £314
- hotel-lily-of-the-valley: 19 Apr 2027 £1,531
- hotel-louis-c-jacob: 28 Dec 2026 £562
- hotel-sanders: 28 Dec 2026 £1,656
- hotel-unique: 8 Mar 2027 £769
- hotel-zaza-austin: 15 Mar 2027 £1,270
- hulbert-house-luxury-boutique-lodge: 15 Feb 2027 £1,749
- hyatt-regency-cairo-west: 2 Aug 2027 £611
- hyatt-regency-vienna: 25 Jan 2027 £653
- jumeirah-beach-hotel-dubai: 25 Jan 2027 £2,200
- jw-marriott-hotel-kolkata: 4 Jan 2027 £607
- jw-marriott-hotel-nara: 28 Dec 2026 £582
- jw-marriott-phu-quoc: 22 Nov 2027 £2,022
- lagacio-hotel-mountain-residence: 30 Aug 2027 £837
- le-chateau-de-beaulieu: 28 Dec 2026 £381, 5 Apr 2027 £410
- le-clair-de-la-plume: 11 Oct 2027 £355
- les-haras: 8 Mar 2027 £418
- les-hauts-de-loire: 13 Dec 2027 £764
- links-house-at-royal-dornoch: 21 Jun 2027 £1,973
- lux-south-ari-atoll: 31 May 2027 £589
- maison-souquet: 8 Feb 2027 £1,112
- maleny-lodge: 1 Nov 2027 £420
- mandarin-oriental-al-faisaliah-riyadh: 22 Mar 2027 £1,293
- mauna-lani-auberge-hawaii: 28 Dec 2026 £2,528
- mercer-sevilla: 2 Aug 2027 £950
- mollie-aspen: 15 Feb 2027 £1,666
- montage-kapalua-bay: 22 Nov 2027 £4,174
- old-course-hotel: 28 Dec 2026 £807
- one-and-only-le-saint-geran: 4 Jan 2027 £2,994
- park-hyatt-marrakech: 2 Aug 2027 £1,568
- park-hyatt-saigon: 26 Apr 2027 £742
- patrick-hellmann-schlosshotel: 28 Dec 2026 £375
- penha-longa-resort: 19 Apr 2027 £1,504
- raffles-sentosa-singapore: 26 Apr 2027 £2,543
- rio-hotel-casino: 15 Mar 2027 £114
- rio-sagrado-a-belmond-hotel: 22 Mar 2027 £2,637
- ritz-carlton-grand-cayman: 14 Jun 2027 £2,870
- ritz-carlton-nikko: 28 Dec 2026 £2,084
- rome-cavalieri-a-waldorf-astoria-hotel: 24 May 2027 £3,086
- rosewood-castiglion-del-bosco: 21 Dec 2026 £1,040
- rosewood-sanya: 2 Aug 2027 £900
- royal-evian-resort: 28 Dec 2026 £1,686
- royal-savoy-hotel-spa: 5 Apr 2027 £900
- santa-catalina-royal-hideaway-gran-canaria: 28 Dec 2026 £911
- six-senses-kaplankaya: 19 Apr 2027 £1,686
- six-senses-kyoto: 28 Dec 2026 £1,846
- sofitel-legend-santa-clara-cartagena: 6 Sep 2027 £1,202
- st-regis-kanai-riviera-maya: 28 Dec 2026 £2,409
- st-regis-langkawi: 19 Apr 2027 £1,717
- story-hotel-malmo: 22 Feb 2027 £375
- sumaq-machu-picchu-hotel: 28 Dec 2026 £2,380
- taj-dubai: 5 Jul 2027 £552
- the-american-club: 15 Feb 2027 £1,373
- the-dorchester-london: 4 Oct 2027 £3,611
- the-hoxton-brussels: 1 Feb 2027 £522
- the-langham-huntington-pasadena: 26 Jul 2027 £291
- the-lince-braga: 28 Dec 2026 £314
- the-manchester-hotel: 5 Apr 2027 £802
- the-portman-ritz-carlton-shanghai: 9 Aug 2027 £694
- the-ritz-carlton-atlanta: 30 Aug 2027 £783
- the-ritz-carlton-berlin: 19 Apr 2027 £1,146
- the-ritz-carlton-dallas-las-colinas: 12 Apr 2027 £1,332
- the-ritz-carlton-half-moon-bay: 4 Oct 2027 £2,887
- the-sanya-edition: 2 Aug 2027 £884
- the-st-regis-abu-dhabi: 6 Dec 2027 £1,059
- the-st-regis-qingdao: 4 Jan 2027 £575
- the-tampa-edition: 21 Dec 2026 £769
- the-tennessean-hotel: 29 Mar 2027 £477
- the-ungasan-bali: 1 Mar 2027 £1,433
- the-westin-grand-berlin: 20 Sep 2027 £685
- thornbury-castle: 28 Dec 2026 £626
- tsinandali-estate-a-radisson-collection-hotel: 28 Dec 2026 £792
- umaid-bhawan-palace-jodhpur: 25 Jan 2027 £3,632, 15 Feb 2027 £3,567
- viceroy-at-ombria-algarve: 28 Dec 2026 £792
- w-algarve: 10 May 2027 £1,125
- w-budapest: 12 Apr 2027 £1,009
- w-sydney: 23 Aug 2027 £922
- zamek-eba: 28 Dec 2026 £510

### One price on 90% or more of the weeks

| Hotel | Chart middle week | Index | Live checks | WhataHotel! | 21 Dec snapshot | Live checks |
|---|---|---|---|---|---|---|
| bratus-hotel | £115 | £107 | £115 |  | £90 | 49 live weeks, 2 different prices |
| castel-maurn | £351 |  | £350 |  | £350 | 46 live weeks, 5 different prices |
| castello-di-monterone | £180 | £222 | £180 |  | £180 | 43 live weeks, 3 different prices |
| chateau-de-la-barre | £130 |  | £130 |  | £130 | 44 live weeks, 1 different prices |
| chateau-de-la-resle | £240 |  | £240 |  | £240 | 28 live weeks, 2 different prices |
| corte-della-maesta | £410 |  | £410 |  | £410 | 36 live weeks, 2 different prices |
| esplanade-saarbrucken | £240 | £269 | £240 |  | £240 | 33 live weeks, 2 different prices |
| ibis-styles-siem-reap | £50 | £34 | £50 |  | £50 | 50 live weeks, 1 different prices |
| la-maison | £226 | £225 | £225 |  | £225 | 50 live weeks, 3 different prices |
| le-chateau-de-beaulieu | £145 | £148 | £145 |  | £145 | 49 live weeks, 3 different prices |
| neuwirt-hotel-wirtshaus | £145 | £146 | £145 |  | £145 | 49 live weeks, 4 different prices |
| park-hotel-sonnenhof | £474 | £488 | £475 |  | £475 | 48 live weeks, 3 different prices |
| purs-luxury-boutique-hotel-and-restaurant | £280 | £271 | £280 |  | £320 | 44 live weeks, 2 different prices |
| shangri-la-phnom-penh | £120 | £139 | £120 |  | £120 | 51 live weeks, 2 different prices |
| wellness-and-sport-hotel-jagdhof | £535 |  | £535 |  | £535 | 41 live weeks, 3 different prices |

### Chart more than 3 times away from the 21 December snapshot

The snapshot is one February date, so a gap alone proves nothing.

| Hotel | Chart middle week | Index | Live checks | WhataHotel! | 21 Dec snapshot |
|---|---|---|---|---|---|
| ana-intercontinental-appi-kogen-resort | £291 | £292 | £280 |  | £1,000 |
| andaz-peninsula-papagayo | £785 | £960 |  | £786 | £2,520 |
| arctic-light-hotel | £143 | £147 | £115 |  | £515 |
| capri-palace-jumeirah | £1,926 | £1,923 | £1,868 |  | £570 |
| dusit-thani-krabi-beach-resort | £135 | £164 | £115 |  | £540 |
| grand-hotel-excelsior-vittoria | £1,177 | £1,187 | £1,255 |  | £375 |
| madeline-hotel-residences-auberge-collection | £764 | £1,160 | £610 | £762 | £5,595 |
| mandarin-oriental-bodrum | £1,578 | £1,919 | £1,540 | £1,610 | £495 |
| montage-deer-valley | £726 | £748 |  | £671 | £4,130 |
| nobu-hotel-marbella | £779 | £779 | £692 |  | £235 |
| park-hyatt-dubai | £647 | £650 | £440 | £539 | £2,365 |
| pendry-park-city | £388 | £388 | £675 | £304 | £1,365 |
| pullman-phuket-arcadia-naithon-beach | £115 | £126 | £172 |  | £370 |
| st-regis-aspen | £1,174 | £2,266 | £1,260 | £1,230 | £3,700 |
| st-regis-cap-cana | £702 | £610 | £1,685 | £650 | £2,155 |
| the-ritz-carlton-fort-lauderdale | £600 | £714 | £470 | £618 | £2,085 |
| the-st-regis-longboat-key-resort | £1,072 | £1,416 | £1,075 | £1,109 | £3,535 |
| thompson-chicago | £480 | £388 | £385 |  | £155 |
| villa-igiea-a-rocco-forte-hotel | £1,324 | £1,331 | £1,080 | £1,204 | £385 |
| walt-disney-world-swan | £276 | £286 | £222 |  | £905 |
| white-barn-inn-auberge-collection | £781 | £1,046 | £285 | £741 | £235 |
