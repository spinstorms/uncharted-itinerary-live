"""StayOdds 4K YouTube graphics, second set: iPhone Duo, iPad, Apple Watch, Wear OS, Pixel Fold, and a line-up card.
Store badges: put the official files in badges/app-store.(svg|png) and badges/google-play.(png) and re-run."""
import sys, os, glob
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make.py')).read().split("\na = side_panel(")[0]
exec(src)
BADGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'badges')
A = f'{REPO}/assets/app-page'


def rgba(path):
    return Image.open(path).convert('RGBA').crop(Image.open(path).convert('RGBA').getbbox())


def watch(path, keyed):
    p = phone(path) if keyed else rgba(path)
    # straps run off the picture: fade their ends so they don't stop in a hard line
    a = np.array(p.getchannel('A')).astype(np.float32)
    h = a.shape[0]; f = int(h * 0.16)
    ramp = np.ones(h, np.float32); ramp[:f] = np.linspace(0, 1, f); ramp[-f:] = np.linspace(1, 0, f)
    p.putalpha(Image.fromarray((a * ramp[:, None]).astype(np.uint8)))
    return p


def fit(p, w=None, h=None):
    s = min((w or 1e9) / p.width, (h or 1e9) / p.height)
    return p.resize((int(p.width * s), int(p.height * s)), Image.LANCZOS)


def badge_row(canvas, cx, y, height):
    """Official badges when the files are there; otherwise the link pill and a line of text. Returns True with badges."""
    files = [next(iter(sorted(glob.glob(f'{BADGES}/{n}.png'))), None) for n in ('app-store', 'google-play')]
    if all(files):
        bs = [fit(Image.open(f).convert('RGBA'), h=height) for f in files]
        gap = 36; tw = sum(b.width for b in bs) + gap
        x = cx - tw // 2
        for b in bs:
            canvas.alpha_composite(b, (x, y)); x += b.width + gap
        return True
    w_, h_ = pill(canvas, 0, -999, 'stayodds.com', 60)
    pill(canvas, cx - w_ // 2, y - 20, 'stayodds.com', 60)
    text(ImageDraw.Draw(canvas), (cx, y + 170), 'Free on iPhone and Android', font('Inter-SemiBold.otf', 40), (110, 98, 88), 'mb')
    return False


def panel(name, title, sub, devices, dev_h, pw=1060):
    """Side card on the right. devices: list of (image, x offset from centre, y offset) placed in a band dev_h tall."""
    ph = 120 + 128 + 60 + 150 + dev_h + 320
    cv_ = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px, py = W - pw - 100, (H - ph) // 2
    shadow(cv_, (px, py, pw, ph), 72)
    cv_.alpha_composite(card(pw, ph, 72, SAND, 246), (px, py))
    wordmark(cv_, px + 80, py + 80, 128)
    d = ImageDraw.Draw(cv_)
    text(d, (px + 80, py + 300), title, font('InterDisplay-Bold.otf', 70), INK)
    text(d, (px + 80, py + 392), sub, font('Inter-Medium.otf', 44), (110, 98, 88))
    band = py + 470
    for img, dx, dy in devices:
        x = px + pw // 2 + dx - img.width // 2
        y = band + dy
        drop_shadow(cv_, img, x, y, 30, 90)
        cv_.alpha_composite(img, (x, y))
    badge_row(cv_, px + pw // 2, py + ph - 230, 130)
    cv_.save(f'{OUT}/{name}.png')
    return cv_


DUO_CLOCK = (0.835, 0.9, 0.13, 0.165)
duo = fit(phone(f'{A}/framed-146/full/duo-open-hotel.jpg', True, DUO_CLOCK), w=900)
ipad = fit(rgba(f'{A}/framed/ipad-trip-globe.webp'), h=1150)
aw = fit(watch(f'{A}/framed/watch-best-near-you.webp', False), h=850)
# real sizes (Oliver 18 Dec: the Wear OS watch looked far bigger): Apple Watch Ultra is 44 mm wide plus the crown,
# the Pixel Watch 45 mm across plus the crown, so both are drawn at the same millimetres per pixel. In the source
# pictures the Ultra is 360 px across (about 47 mm with crown), the Pixel Watch 563 px (about 48 mm).
MM_AW, MM_WEAR = 360 / 47.0, 563 / 48.0
wear_src = watch(f'{A}/wear-149/full/scorecard.jpg', True)
def wear_like(aw_img):
    s_ = (aw_img.width / 360) * MM_AW / MM_WEAR
    return wear_src.resize((int(wear_src.width * s_), int(wear_src.height * s_)), Image.LANCZOS)
wear = wear_like(aw)
fold = fit(phone(f'{A}/android-149/full/fold-open-hotel.jpg'), w=900)
pixel = fit(phone(f'{A}/android-149/full/pixel10-hotel.jpg'), h=1150)

out = [
    panel('stayodds-yt-side-panel-duo', 'Two screens, one hotel', 'StayOdds on iPhone Duo', [(duo, 0, 0)], duo.height),
    panel('stayodds-yt-side-panel-ipad', 'Plan the whole trip', 'StayOdds on iPad', [(ipad, 0, 0)], ipad.height),
    panel('stayodds-yt-side-panel-watches', 'On your wrist', 'Apple Watch and Wear OS', [(aw, -255, 0), (wear, 275, (aw.height - wear.height) // 2)], 850),
    panel('stayodds-yt-side-panel-android', 'On Android too', 'Pixel and Galaxy, phones and foldables', [(fold, 0, 0)], fold.height),
]


def lineup():
    """Opaque 4K title or end card: every device in a row, QR and stores."""
    bg = Image.new('RGBA', (W, H), SAND + (255,))
    g = np.linspace(0, 1, H)[:, None, None]
    base = np.array(SAND, float) * (1 - g * 0.5) + np.array((240, 222, 208), float) * g * 0.5
    bg = Image.fromarray(np.repeat(base, W, 1).astype(np.uint8)).convert('RGBA')
    wordmark(bg, 200, 150, 150)
    d = ImageDraw.Draw(bg)
    text(d, (200, 460), 'Every hotel scored, every flight tracked.', font('InterDisplay-Bold.otf', 104), INK)
    text(d, (200, 580), 'On iPhone, iPhone Duo, iPad, Apple Watch, Android phones, foldables and Wear OS.', font('Inter-Medium.otf', 52), (110, 98, 88))
    base_y = 2010
    imgs = [fit(ipad, h=1150), fit(duo, h=800), fit(pixel, h=1180), fit(aw, h=800), wear_like(fit(aw, h=800))]
    gap = 90
    tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
    if tot > W - 400:
        k = (W - 400 - gap * (len(imgs) - 1)) / sum(i.width for i in imgs)
        imgs = [i.resize((int(i.width * k), int(i.height * k)), Image.LANCZOS) for i in imgs]
    x = (W - (sum(i.width for i in imgs) + gap * (len(imgs) - 1))) // 2
    for img in imgs:
        y = base_y - img.height
        drop_shadow(bg, img, x, y, 36, 90, 12, 36)
        bg.alpha_composite(img, (x, y))
        x += img.width + gap
    # QR top right
    q = qr_image(380)
    qx, qy = W - 200 - q.width, 150
    bg.alpha_composite(card(q.width + 40, q.height + 110, 36, (255, 255, 255)), (qx - 20, qy - 20))
    bg.alpha_composite(q, (qx, qy))
    text(ImageDraw.Draw(bg), (qx + q.width // 2, qy + q.height + 48), 'stayodds.com/app', font('InterDisplay-Bold.otf', 38), ORANGE, 'mm')
    files = [next(iter(sorted(glob.glob(f'{BADGES}/{n}.png'))), None) for n in ('app-store', 'google-play')]
    if all(files):
        x = 200
        for f in files:
            b = fit(Image.open(f).convert('RGBA'), h=120); bg.alpha_composite(b, (x, 680)); x += b.width + 36
    bg.convert('RGB').save(f'{OUT}/stayodds-yt-lineup.png')
    return bg


lu = lineup()
photo = Image.open(f'{REPO}/assets/stay-photos/heights-melasti-bali/pool.webp').convert('RGBA')
sc = max(W / photo.width, H / photo.height)
ph_ = photo.resize((int(photo.width * sc) + 1, int(photo.height * sc) + 1), Image.LANCZOS)
ph_ = ph_.crop(((ph_.width - W) // 2, (ph_.height - H) // 2, (ph_.width - W) // 2 + W, (ph_.height - H) // 2 + H))
tiles = []
for o in out:
    f_ = ph_.copy(); f_.alpha_composite(o); tiles.append(f_.convert('RGB').resize((1920, 1080), Image.LANCZOS))
tiles.append(lu.convert('RGB').resize((1920, 1080), Image.LANCZOS))
sheet = Image.new('RGB', (1920 * 2 + 30, 1080 * 3 + 60), (30, 30, 30))
for i, t_ in enumerate(tiles):
    sheet.paste(t_, ((i % 2) * 1950, (i // 2) * 1110))
sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS).save(f'{OUT}/preview-sheet-devices.jpg', quality=88)
print('ok')
