"""StayOdds on-screen graphics for YouTube, 4K (3840x2160), transparent PNG overlays plus an end screen.
Usage: python3 make.py <site repo> <out dir>"""
import sys, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
W, H = 3840, 2160
SAND = (251, 247, 242)
NAVY = (27, 42, 66)
CORAL = (236, 122, 89)
ORANGE = (240, 90, 40)
INK = (31, 26, 22)
F = os.path.join(os.environ.get('INTER_FONTS', '/usr/share/fonts/opentype/inter'), '')  # Mac: INTER_FONTS=folder with the Inter OTFs
def font(name, size): return ImageFont.truetype(F + name, size)
SS = 3  # supersample for smooth shapes


def rrect_mask(w, h, r):
    m = Image.new('L', (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def card(w, h, r, fill, alpha=255):
    im = Image.new('RGBA', (w, h), fill + (0,))
    a = rrect_mask(w, h, r)
    if alpha < 255: a = a.point(lambda v: v * alpha // 255)
    im.putalpha(a)
    return im


def shadow(canvas, box, r, blur=60, opacity=110, dy=24):
    x, y, w, h = box
    pad = blur * 3
    s = Image.new('L', (w + pad * 2, h + pad * 2), 0)
    s.paste(rrect_mask(w, h, r), (pad, pad))
    s = s.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: v * opacity // 255)
    layer = Image.new('RGBA', s.size, (0, 0, 0, 0)); layer.putalpha(s)
    canvas.alpha_composite(layer, (x - pad, y - pad + dy))


def drop_shadow(canvas, p, x, y, blur, opacity, dx=10, dy=30):
    pad = blur * 3
    s = Image.new('L', (p.width + pad * 2, p.height + pad * 2), 0)
    s.paste(p.getchannel('A'), (pad, pad))
    s = s.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: v * opacity // 255)
    layer = Image.new('RGBA', s.size, (0, 0, 0, 0)); layer.putalpha(s)
    canvas.alpha_composite(layer, (x - pad + dx, y - pad + dy))


def phone(path, fix_clock=False, region=None):
    """A framed screenshot (Apple or Google frame on sand) with the sand and its baked shadow made transparent."""
    im = cv2.imread(path)
    if fix_clock: im = clock_0900(im, region)
    h, w = im.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    for sx, sy in [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3), (w // 2, 2), (w // 2, h - 3), (2, h // 2), (w - 3, h // 2)]:
        cv2.floodFill(im, mask, (sx, sy), 0, (4, 4, 4), (4, 4, 4), flags)
    bg = mask[1:-1, 1:-1]
    alpha = 255 - bg
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    rgba = cv2.cvtColor(im, cv2.COLOR_BGR2RGBA); rgba[:, :, 3] = alpha
    p = Image.fromarray(rgba)
    return p.crop(p.getbbox())


def clock_0900(im, region=None):
    """Oliver's rule: screenshots show 09:00. Redraw the iPhone status-bar clock."""
    h, w = im.shape[:2]
    fx0, fx1, fy0, fy1 = region or (0.207, 0.343, 0.071, 0.103)  # the clock, inside the screen
    x0, x1, y0, y1 = int(w * fx0), int(w * fx1), int(h * fy0), int(h * fy1)
    reg = im[y0:y1, x0:x1]
    g = cv2.cvtColor(reg, cv2.COLOR_BGR2GRAY)
    bgv = int(np.median(g))
    dark = (g < bgv - 90) if bgv > 128 else (g > bgv + 90)
    ys, xs = np.where(dark)
    if len(xs) < 20: return im
    bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
    bgc = tuple(int(c) for c in np.median(reg.reshape(-1, 3), axis=0))
    cv2.rectangle(reg, (bx0 - 3, by0 - 3), (bx1 + 3, by1 + 3), bgc, -1)
    th = by1 - by0 + 1
    pil = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(pil)
    fz = int(th * 1.38)
    f = font('Inter-SemiBold.otf', fz)
    tb = d.textbbox((0, 0), '09:00', font=f)
    tw = tb[2] - tb[0]
    cx = x0 + (bx0 + bx1) / 2
    col = (0, 0, 0) if bgv > 128 else (255, 255, 255)
    d.text((cx - tw / 2 - tb[0], y0 + by0 - tb[1]), '09:00', font=f, fill=col)
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def qr_image(size):
    """Re-draw the StayOdds app QR (stayodds.com/app/) crisp at any size: 33 modules, 12 px each in the source."""
    q = np.array(Image.open(f'{REPO}/assets/stayodds-app-qr.png').convert('L'))
    ys, xs = np.where(q < 128)
    x0, y0, n = xs.min(), ys.min(), 33
    cell = (xs.max() - x0 + 1) / n
    mods = np.array([[q[int(y0 + (r + .5) * cell), int(x0 + (c + .5) * cell)] < 128 for c in range(n)] for r in range(n)])
    quiet = 4
    tot = n + quiet * 2
    px = size // tot
    im = Image.new('RGBA', (px * tot, px * tot), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    for r in range(n):
        for c in range(n):
            if mods[r, c]:
                d.rectangle(((c + quiet) * px, (r + quiet) * px, (c + quiet + 1) * px - 1, (r + quiet + 1) * px - 1), fill=NAVY + (255,))
    # check it still scans
    chk = cv2.cvtColor(np.array(im.convert('RGB')), cv2.COLOR_RGB2BGR)
    assert cv2.QRCodeDetector().detectAndDecode(chk)[0] == 'https://stayodds.com/app/', 'QR does not decode'
    return im


ICON = Image.open(f'{REPO}/assets/stayodds-key-icon-512.png').convert('RGBA')
def icon(size):
    i = ICON.resize((size, size), Image.LANCZOS)
    return i


def text(d, xy, s, f, fill, anchor='la'):
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


def wordmark(canvas, x, y, isz, dark=True):
    canvas.alpha_composite(icon(isz), (x, y))
    d = ImageDraw.Draw(canvas)
    f = font('InterDisplay-Bold.otf', int(isz * 0.62))
    text(d, (x + int(isz * 1.18), y + isz // 2), 'StayOdds', f, NAVY if dark else SAND, 'lm')


def pill(canvas, x, y, label, fsize, bg=ORANGE, fg=(255, 255, 255), padx=None, h=None):
    f = font('InterDisplay-Bold.otf', fsize)
    d = ImageDraw.Draw(canvas)
    tw = d.textlength(label, font=f)
    h = h or int(fsize * 1.9)
    padx = padx or int(fsize * 0.9)
    w = int(tw + padx * 2)
    canvas.alpha_composite(card(w, h, h // 2, bg), (x, y))
    text(ImageDraw.Draw(canvas), (x + w // 2, y + h // 2), label, f, fg, 'mm')
    return w, h


BADGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'badges')


def pixel_0900(path):
    """Pixel screenshots: the status bar reads 9:00: repaint it as 09:00, left-aligned like Android, same digit height."""
    im = cv2.imread(path); h, w = im.shape[:2]
    x0, x1, y0, y1 = int(w * 0.14), int(w * 0.21), int(h * 0.074), int(h * 0.090)
    g = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    ys, xs = np.where(g < 120); bx0, by0, by1 = x0 + xs.min(), y0 + ys.min(), y0 + ys.max()
    hole = cv2.dilate((g < 120).astype(np.uint8) * 255, np.ones((5, 5), np.uint8))  # only the old digits, so a map behind stays
    im[y0:y1, x0:x1] = cv2.inpaint(np.ascontiguousarray(im[y0:y1, x0:x1]), hole, 3, cv2.INPAINT_TELEA)
    pil = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(pil)
    f = font('Inter-Medium.otf', 10); tb = d.textbbox((0, 0), '0', font=f)
    f = font('Inter-Medium.otf', round(10 * (by1 - by0 + 1) / (tb[3] - tb[1]))); tb = d.textbbox((0, 0), '09:00', font=f)
    d.text((bx0 - tb[0], by0 - tb[1]), '09:00', font=f, fill=(0, 0, 0))
    out = os.path.join(os.environ.get('TMPDIR', '/tmp'), os.path.basename(path) + '-0900.png'); pil.save(out)
    return out


def badge_row(canvas, cx, y, height):
    import glob
    """Official badges when the files are there; otherwise the link pill and a line of text. Returns True with badges."""
    files = [next(iter(sorted(glob.glob(f'{BADGES}/{n}.png'))), None) for n in ('app-store', 'google-play')]
    if all(files):
        bs = [Image.open(f).convert('RGBA') for f in files]
        bs = [b.resize((round(b.width * height / b.height), height), Image.LANCZOS) for b in bs]
        gap = 36; tw = sum(b.width for b in bs) + gap
        x = cx - tw // 2
        for b in bs:
            canvas.alpha_composite(b, (x, y)); x += b.width + gap
        return True
    w_, h_ = pill(canvas, 0, -999, 'stayodds.com', 60)
    pill(canvas, cx - w_ // 2, y - 20, 'stayodds.com', 60)
    text(ImageDraw.Draw(canvas), (cx, y + 170), 'Free on iPhone and Android', font('Inter-SemiBold.otf', 40), (110, 98, 88), 'mb')
    return False


def side_panel(name, shot, title, sub, fix_clock):
    cv_ = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    pw, ph = 1060, 1960
    px, py = W - pw - 100, (H - ph) // 2
    shadow(cv_, (px, py, pw, ph), 72)
    cv_.alpha_composite(card(pw, ph, 72, SAND, 246), (px, py))
    wordmark(cv_, px + 80, py + 80, 128)
    d = ImageDraw.Draw(cv_)
    text(d, (px + 80, py + 300), title, font('InterDisplay-Bold.otf', 70), INK)
    text(d, (px + 80, py + 392), sub, font('Inter-Medium.otf', 44), (110, 98, 88))
    p = phone(pixel_0900(shot) if 'pixel10' in shot else shot, fix_clock)
    target_h = 1215
    p = p.resize((int(p.width * target_h / p.height), target_h), Image.LANCZOS)
    ppx, ppy = px + (pw - p.width) // 2, py + 470
    drop_shadow(cv_, p, ppx, ppy, 30, 95)
    cv_.alpha_composite(p, (ppx, ppy))
    # footer: official store badges (link pill and a line of text until the badge files are there)
    cv_2 = cv_
    badge_row(cv_2, px + pw // 2, py + ph - 230, 130)
    cv_2.save(f'{OUT}/{name}.png')
    return cv_2


def qr_card():
    cv_ = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    cw, ch = 860, 1100
    cx, cy = W - cw - 120, H - ch - 120
    shadow(cv_, (cx, cy, cw, ch), 64)
    cv_.alpha_composite(card(cw, ch, 64, SAND, 248), (cx, cy))
    d = ImageDraw.Draw(cv_)
    cv_.alpha_composite(icon(96), (cx + 70, cy + 64))
    text(d, (cx + 190, cy + 112), 'Get the StayOdds app', font('InterDisplay-Bold.otf', 58), INK, 'lm')
    q = qr_image(660)
    qx, qy = cx + (cw - q.width) // 2, cy + 210
    cv_.alpha_composite(card(q.width + 8, q.height + 8, 40, (255, 255, 255)), (qx - 4, qy - 4))
    qm = rrect_mask(q.width, q.height, 36); q.putalpha(qm)
    cv_.alpha_composite(q, (qx, qy))
    text(d, (cx + cw // 2, cy + ch - 120), 'Scan with your phone camera', font('Inter-SemiBold.otf', 42), (110, 98, 88), 'mm')
    text(d, (cx + cw // 2, cy + ch - 56), 'stayodds.com/app', font('InterDisplay-Bold.otf', 50), ORANGE, 'mm')
    cv_.save(f'{OUT}/stayodds-yt-qr-card.png')
    return cv_


def lower_third():
    cv_ = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lw, lh = 1640, 250
    lx, ly = 140, H - lh - 150
    shadow(cv_, (lx, ly, lw, lh), lh // 2, blur=40, opacity=100)
    cv_.alpha_composite(card(lw, lh, lh // 2, SAND, 248), (lx, ly))
    cv_.alpha_composite(icon(170), (lx + 40, ly + 40))
    d = ImageDraw.Draw(cv_)
    text(d, (lx + 250, ly + 112), 'stayodds.com', font('InterDisplay-Bold.otf', 92), NAVY, 'ls')
    text(d, (lx + 252, ly + 186), 'See the StayOdds score for this hotel', font('Inter-Medium.otf', 50), (110, 98, 88), 'ls')
    # small coral arrow chip at the end
    ax = lx + lw - 175
    cv_.alpha_composite(card(130, 130, 65, ORANGE), (ax, ly + 60))
    f = font('InterDisplay-Bold.otf', 76)
    text(ImageDraw.Draw(cv_), (ax + 65, ly + 125), '\u2197', ImageFont.truetype(F + 'DejaVuSans-Bold.ttf' if os.path.exists(F + 'DejaVuSans-Bold.ttf') else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 70), (255, 255, 255), 'mm')
    cv_.save(f'{OUT}/stayodds-yt-lower-third-link.png')
    return cv_


def end_screen():
    """Opaque 4K end screen: left half free for YouTube's video and subscribe elements, StayOdds on the right."""
    bg = Image.new('RGBA', (W, H), SAND + (255,))
    g = np.linspace(0, 1, W)[None, :, None]
    base = np.array(SAND, float)[None, None, :] * (1 - g * 0.06) + np.array((236, 220, 205), float)[None, None, :] * g * 0.06
    bg = Image.fromarray(np.repeat(base, H, 0).astype(np.uint8)).convert('RGBA')
    d = ImageDraw.Draw(bg)
    # right side: two phones + QR
    p1 = phone(f'{REPO}/assets/app-page/framed-146/full/hotel-page.jpg', True)
    p2 = phone(pixel_0900(f'{REPO}/assets/app-page/android-149/full/pixel10-flights.jpg'))
    th = 1500
    p1 = p1.resize((int(p1.width * th / p1.height), th), Image.LANCZOS)
    p2 = p2.resize((int(p2.width * th / p2.height), th), Image.LANCZOS)
    for p, x, y in [(p2, 3090, 330), (p1, 2530, 470)]:
        drop_shadow(bg, p, x, y, 40, 85, 14, 40)
        bg.alpha_composite(p, (x, y))
    # left of the phones: name, two lines, QR (starts at 1950 so 'Every hotel,' clears the front phone)
    wordmark(bg, 1950, 250, 150)
    d = ImageDraw.Draw(bg)
    text(d, (1950, 560), 'Every hotel,', font('InterDisplay-Bold.otf', 96), INK)
    text(d, (1950, 676), 'scored.', font('InterDisplay-Bold.otf', 96), ORANGE)
    text(d, (1950, 836), 'Your flight,', font('InterDisplay-Bold.otf', 96), INK)
    text(d, (1950, 952), 'tracked.', font('InterDisplay-Bold.otf', 96), ORANGE)
    q = qr_image(440)
    qx, qy = 1970, 1290
    shadow(bg, (qx - 20, qy - 20, q.width + 40, q.height + 130), 40, blur=40, opacity=70, dy=14)
    bg.alpha_composite(card(q.width + 40, q.height + 130, 40, (255, 255, 255)), (qx - 20, qy - 20))
    bg.alpha_composite(q, (qx, qy))
    text(ImageDraw.Draw(bg), (qx + q.width // 2, qy + q.height + 58), 'stayodds.com/app', font('InterDisplay-Bold.otf', 44), ORANGE, 'mm')
    # top left, above where YouTube's end-screen videos go
    text(d, (170, 230), 'Watch next', font('InterDisplay-Bold.otf', 84), NAVY)
    # faint guides for where YouTube end-screen elements go (not drawn in the final, only in the preview)
    bg.convert('RGB').save(f'{OUT}/stayodds-yt-end-screen.png')
    return bg


a = side_panel('stayodds-yt-side-panel-hotel', f'{REPO}/assets/app-page/framed-146/full/hotel-page.jpg', 'Every hotel, scored', 'Guests, critics and creators in one score', True)
b = side_panel('stayodds-yt-side-panel-flights', f'{REPO}/assets/app-page/android-149/full/pixel10-flights.jpg', 'Your flight, tracked', 'Gate, delays and landing time, live', False)
c = qr_card()
l = lower_third()
e = end_screen()

# previews on a real hotel photo, scaled to 1920 wide
photo = Image.open(f'{REPO}/assets/stay-photos/heights-melasti-bali/pool.webp').convert('RGBA')
ph_ = photo.resize((W, int(photo.height * W / photo.width)), Image.LANCZOS)
if ph_.height < H: ph_ = photo.resize((int(photo.width * H / photo.height), H), Image.LANCZOS)
ph_ = ph_.crop(((ph_.width - W) // 2, (ph_.height - H) // 2, (ph_.width - W) // 2 + W, (ph_.height - H) // 2 + H))
tiles = []
for o in (a, b, c, l):
    f_ = ph_.copy(); f_.alpha_composite(o); tiles.append(f_.convert('RGB').resize((1920, 1080), Image.LANCZOS))
tiles.append(e.convert('RGB').resize((1920, 1080), Image.LANCZOS))
sheet = Image.new('RGB', (1920 * 2 + 30, 1080 * 3 + 60), (30, 30, 30))
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % 2) * 1950, (i // 2) * 1110))
sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS).save(f'{OUT}/preview-sheet.jpg', quality=88)
print('ok')
