# StayOdds 4K YouTube graphics

`python3 scripts/youtube/make.py . assets/press/youtube-4k` builds the first set: hotel and flight side panels, the QR card, the link lower third and the end screen.
`python3 scripts/youtube/make_devices.py . assets/press/youtube-4k` builds the device set: iPhone Duo, iPad, watches, Android and the line-up card. It reads make.py from the same folder.

Store badges (to do, 18 Dec): save Apple's official "Download on the App Store" badge (black, English) as `scripts/youtube/badges/app-store.png` and Google's "Get it on Google Play" badge as `scripts/youtube/badges/google-play.png`, both PNG at least 300 px tall, then run both scripts again. The cards then show the badges in place of the stayodds.com button, and the line-up card adds them under the headline.
Screenshots are drawn with 09:00 clocks. The iPhone and Duo status bars are redrawn by `clock_0900`.
