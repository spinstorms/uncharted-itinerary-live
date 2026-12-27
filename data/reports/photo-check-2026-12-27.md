# Photo check, 27 December 2026

## In short

- Looked at the card picture of 4,328 hotels (the local file each one shows), on 91 contact sheets, best known first.
- Found 67 hotels with a picture that needs attention or a second look. They are listed below.
- **Replaced: none. Plane photos added: none.** This cloud environment's network policy refuses commons.wikimedia.org and upload.wikimedia.org (HTTP 403 from the proxy). Nothing was downloaded and no other route was tried.
- No picture was deleted or changed. No Supabase reads or writes, no paid lookups, no workflows run.

## What needs a person

1. Allow `commons.wikimedia.org` and `upload.wikimedia.org` for the cloud environment (cloud environment menu, Edit, Network access, Allowed domains, keep package managers ticked), then run the task again. Or run it on the Mac.
2. Decide about the broken pictures and the ones showing children. Wikimedia Commons may have nothing for many of these. Other photos in the repo's galleries come from the booking partner or the hotel, not under an open licence, so they were not used under this task's rule. Using one (the repo's usual way, data/card-photo-overrides.json) is your call.

## Already fine

- amanpuri-phuket, amangiri-utah, cheval-blanc-randheli and aman-kyoto were listed as placeholders. All four now show real photos from assets/card-photos/. Their old files in assets/thumbs/ are still the placeholder artwork, but the hotel lists no longer point to them.
- Of those four, only amangiri-utah's replacement is openly licensed (public domain, Wikimedia Commons). The other three come from the hotel's website or its Michelin listing, as recorded in data/card-photo-overrides.json.

## Pictures to fix

### Broken: no usable picture at all (6)

Best known first. 'Gallery' means the repo already holds other photos of this hotel in data/hotel-gallery.json.

- `keemala-phuket`: badly upscaled and blurred. File `assets/thumbs/keemala-phuket.webp`. Gallery.
- `palacio-de-los-duques-gran-melia`: solid blur. File `assets/thumbs/palacio-de-los-duques-gran-melia.webp`. Gallery.
- `shangri-la-paris`: cut-off text 'Android A...' on black. File `assets/thumbs/shangri-la-paris.webp`. Gallery.
- `waldorf-astoria-jeddah-qasr-al-sharq`: pixelated grey. File `assets/thumbs/waldorf-astoria-jeddah-qasr-al-sharq.webp`. Gallery.
- `villa-gallici`: blank beige gradient. File `assets/thumbs/villa-gallici.webp`. Gallery.
- `arctic-lodges-hotelli-utsjoki`: default StayOdds artwork. File `assets/placeholders/default-stayodds.webp`.

### Children can be recognised (7)

Best known first. 'Gallery' means the repo already holds other photos of this hotel in data/hotel-gallery.json.

- `hilton-cancun-an-all-inclusive-resort`: family by the pool. File `assets/card-photos/hilton-cancun-an-all-inclusive-resort.webp`. Gallery.
- `hilton-vallarta-riviera-all-inclusive-resort`: man and child in the pool. File `assets/card-photos/hilton-vallarta-riviera-all-inclusive-resort.webp`. Gallery.
- `dreams-bahia-mita-surf-spa-resort`: child on pool ladder. File `assets/card-photos/dreams-bahia-mita-surf-spa-resort.webp`. Gallery.
- `fairmont-kea-lani-maui`: family close-up. File `assets/thumbs/fairmont-kea-lani-maui.webp`. Gallery.
- `nickelodeon-hotels-resorts-punta-cana`: family posing with a mascot. File `assets/thumbs/nickelodeon-hotels-resorts-punta-cana.webp`. Gallery.
- `crockfords-hotel-resorts-world-genting-malaysia`: child on a bed, plus award text. File `assets/thumbs/crockfords-hotel-resorts-world-genting-malaysia.webp`. Gallery.
- `jabulani-safari`: playground snapshot, also plainly not a safari lodge. File `assets/thumbs/jabulani-safari.webp`. Gallery.

### Wrong hotel, or not a picture of the hotel (13)

Best known first. 'Gallery' means the repo already holds other photos of this hotel in data/hotel-gallery.json.

- `conrad-macao`: same picture as The Londoner Hotel, Macau (it shows the Londoner's clock tower). File `assets/thumbs/conrad-macao.webp`. Gallery.
- `artist-residence-london`: food close-up. File `assets/thumbs/artist-residence-london.webp`. Gallery.
- `1-hotel-melbourne`: entrance with a large W logo. File `assets/thumbs/1-hotel-melbourne.webp`. Gallery.
- `hotel-du-palais`: a small three-star townhouse, not the Biarritz palace. File `assets/thumbs/hotel-du-palais.webp`. Gallery.
- `hotel-maximilian-s`: cropped painted portrait. File `assets/thumbs/hotel-maximilian-s.webp`. Gallery.
- `artist-residence-brighton`: food close-up. File `assets/thumbs/artist-residence-brighton.webp`. Gallery.
- `w-santiago`: same picture as The Singular Santiago, which looks like the rightful owner. File `assets/thumbs/w-santiago.webp`. Gallery.
- `aman-summer-palace-beijing`: sign of a Hanting budget hotel. File `assets/thumbs/aman-summer-palace-beijing.webp`. Gallery.
- `savute-elephant-lodge-a-belmond-safari-botswana`: person drinking tea before Tuscan-style hills, not Botswana. File `assets/thumbs/savute-elephant-lodge-a-belmond-safari-botswana.webp`. Gallery.
- `redchurch-townhouse`: food close-up. File `assets/thumbs/redchurch-townhouse.webp`. Gallery.
- `ayurveda-resort-sonnhof-gmbh-co-kg`: studio portrait of a person. File `assets/thumbs/ayurveda-resort-sonnhof-gmbh-co-kg.webp`. Gallery.
- `nobu-hotel-ibiza-bay`: palm trunk. File `assets/thumbs/nobu-hotel-ibiza-bay.webp`. Gallery.
- `quisisana-resort`: Quisisana in Maine shows Capri. File `assets/thumbs/quisisana-resort.webp`. Gallery.

### Logos, awards, adverts or heavy text on the picture (19)

Best known first. 'Gallery' means the repo already holds other photos of this hotel in data/hotel-gallery.json.

- `park-hyatt-kuala-lumpur`: brand name across a rendered tower. File `assets/thumbs/park-hyatt-kuala-lumpur.webp`. Gallery.
- `the-pierre-a-taj-hotel-new-york`: advert with logo and slogan. File `assets/thumbs/the-pierre-a-taj-hotel-new-york.webp`. Gallery.
- `radisson-blu-resort-cam-ranh`: logo and slogan. File `assets/card-photos/radisson-blu-resort-cam-ranh.webp`. Gallery.
- `four-seasons-yacht-i`: video thumbnail with large text. File `assets/thumbs/four-seasons-yacht-i.webp`. Gallery.
- `coolrooms-palacio-de-atocha`: award laurel. File `assets/thumbs/coolrooms-palacio-de-atocha.webp`. Gallery.
- `pullman-maldives-maamutaa-resort`: discount advert. File `assets/thumbs/pullman-maldives-maamutaa-resort.webp`. Gallery.
- `eq`: award badge and text. File `assets/thumbs/eq.webp`. Gallery.
- `room-mate-helen-berger`: review and Michelin badges. File `assets/thumbs/room-mate-helen-berger.webp`. Gallery.
- `the-aoyama-grand-hotel`: Michelin badge. File `assets/thumbs/the-aoyama-grand-hotel.webp`. Gallery.
- `furaveri-maldives`: dated discount advert. File `assets/thumbs/furaveri-maldives.webp`. Gallery.
- `sirru-fen-fushi-private-lagoon-resort`: discount advert. File `assets/thumbs/sirru-fen-fushi-private-lagoon-resort.webp`. Gallery.
- `casa-gangotena`: award badges. File `assets/thumbs/casa-gangotena.webp`. Gallery.
- `iniala-valletta`: award logos. File `assets/thumbs/iniala-valletta.webp`. Gallery.
- `hotel-sainte-victoire-vauvenargues`: collage with cut-off tiles. File `assets/thumbs/hotel-sainte-victoire-vauvenargues.webp`. Gallery.
- `alila-diwa-goa`: Booking.com award badge. File `assets/thumbs/alila-diwa-goa.webp`. Gallery.
- `esplanade-saarbrucken`: Relais & Chateaux and Michelin badges. File `assets/thumbs/esplanade-saarbrucken.webp`. Gallery.
- `copal-tree-lodge-a-muy-ono-resort`: safety medal. File `assets/thumbs/copal-tree-lodge-a-muy-ono-resort.webp`. Gallery.
- `walaker-hotel`: embossed monogram, no hotel. File `assets/thumbs/walaker-hotel.webp`. Gallery.
- `ameron-davos-swiss-mountain-resort`: text banner about January 2025. File `assets/thumbs/ameron-davos-swiss-mountain-resort.webp`. Gallery.

### Weak or doubtful: a person should decide (22)

Best known first. 'Gallery' means the repo already holds other photos of this hotel in data/hotel-gallery.json.

- `es-saadi-marrakech-resort-palace`: bouquet of roses, no hotel. File `assets/card-photos/es-saadi-marrakech-resort-palace.webp`. Gallery.
- `hotel-xcaret-arte`: lighthouse; may be at Xcaret. File `assets/thumbs/hotel-xcaret-arte.webp`. Gallery.
- `four-seasons-hotel-milano`: soft close-up of arches. File `assets/thumbs/four-seasons-hotel-milano.webp`. Gallery.
- `soori-penang`: a George Town clan temple. File `assets/thumbs/soori-penang.webp`. Gallery.
- `the-myst-dong-khoi`: clipped award badge. File `assets/thumbs/the-myst-dong-khoi.webp`. Gallery.
- `barcelo-playa-blanca-lanzarote`: place name written on the photo. File `assets/thumbs/barcelo-playa-blanca-lanzarote.webp`. Gallery.
- `palacio-nazarenas-cusco`: mostly wall and ground. File `assets/thumbs/palacio-nazarenas-cusco.webp`. Gallery.
- `jumeirah-beach-hotel-dubai`: roof and palm detail. File `assets/thumbs/jumeirah-beach-hotel-dubai.webp`. Gallery.
- `centara-mirage-lagoon-maldives`: looks like a computer render. File `assets/thumbs/centara-mirage-lagoon-maldives.webp`. Gallery.
- `jw-marriott-hotel-kolkata`: looks like a computer render. File `assets/thumbs/jw-marriott-hotel-kolkata.webp`. Gallery.
- `meyyafushi-maldives`: looks like a computer render. File `assets/thumbs/meyyafushi-maldives.webp`. Gallery.
- `le-bora-bora`: satellite view of the whole island. File `assets/thumbs/le-bora-bora.webp`. Gallery.
- `anthology-of-athens`: only sky between two walls. File `assets/thumbs/anthology-of-athens.webp`. Gallery.
- `palacio-de-luces`: clipped laurel on an otherwise good photo. File `assets/thumbs/palacio-de-luces.webp`. Gallery.
- `the-telegraph-hotel`: looks like a computer render. File `assets/thumbs/the-telegraph-hotel.webp`. Gallery.
- `sri-panwa-phuket-luxury-pool-villa-hotel`: clipped certification badge. File `assets/thumbs/sri-panwa-phuket-luxury-pool-villa-hotel.webp`. Gallery.
- `the-standard-spa-miami-beach`: loungers with parasols cut off. File `assets/thumbs/the-standard-spa-miami-beach.webp`. Gallery.
- `dunton-hot-springs`: old sepia photo. File `assets/thumbs/dunton-hot-springs.webp`. Gallery.
- `fisher-island-club`: painted white edges, a web banner. File `assets/card-photos/fisher-island-club.webp`. Gallery.
- `fregate-island-private`: small island in a mostly dark sea. File `assets/card-photos/fregate-island-private.webp`. Gallery.
- `gesundheitszentrum-park-igls`: person with a yoga mat. File `assets/thumbs/gesundheitszentrum-park-igls.webp`. Gallery.
- `the-state-hermitage-museum-official-hotel`: city bridge, no hotel. File `assets/thumbs/the-state-hermitage-museum-official-hotel.webp`. Gallery.

## Not looked at

- 16 hotels whose card picture is a remote link (not a file in the repo).
- Gallery, collection, country and region pictures.
- Thumbnail files that no hotel card uses.
- Sharing was checked by near-identical image matching across the shown files, which found one pair (W Santiago and The Singular Santiago). The Conrad Macao and Londoner pair was found by eye, so other re-cropped repeats could remain.
- The sheets were viewed small, so a mild blur or a small face could have been missed. Every flag above was checked again at a larger size.

## Plane photos (job B)

None added, and data/plane-photo-credits-next.json was not created. Still to do when Commons is reachable: United (only UA-boeing-777-300er was in assets/planes/ for it), American, Bangkok Airways, El Al, easyJet, Ryanair, Jet2, TUI, Wizz, Vueling, Iberia, ITA, Aegean and Norwegian.

Note: the Mac session "stayodds app" added plane photos in assets/planes/ on 27 December and released the flight card later that day. Check what is there before starting job B again.
