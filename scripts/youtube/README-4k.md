# StayOdds 4K YouTube graphics

`python3 scripts/youtube/make.py . assets/press/youtube-4k` builds the first set: hotel and flight side panels, the QR card, the link lower third and the end screen.
`python3 scripts/youtube/make_devices.py . assets/press/youtube-4k` builds the device set: iPhone Duo, iPad, watches, Android and the line-up card. It reads make.py from the same folder.

Store badges (done 18 Dec): `badges/app-store.png` is Apple's black English "Download on the App Store" badge (SVG from toolbox.marketingtools.apple.com, the old tools.applemarketingtools.com host no longer resolves, drawn at 400 px tall) and `badges/google-play.png` is Google's en_badge_web_generic.png trimmed to the badge edge and scaled to 400 px tall. Every side panel (hotel, flights, Duo, iPad, watches, Android) shows them in place of the stayodds.com button; the line-up card has them under the headline.
On the Mac: set `INTER_FONTS` to a folder holding InterDisplay-Bold.otf, Inter-SemiBold.otf, Inter-Medium.otf (rsms/inter release, extras/otf) and DejaVuSans-Bold.ttf; Python needs pillow, numpy and opencv-python-headless.
Screenshots are drawn with 09:00 clocks. The iPhone and Duo status bars are redrawn by `clock_0900`; the Pixel shots (9:00 in the source) by `pixel_0900`.
