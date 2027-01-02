#!/usr/bin/env python3
"""The night palette for stayodds.com (28 Dec 2026, Oliver: "Apply the color palettes for dark mode and for light mode to the website").

The day site is not touched. Every colour written in the built pages gets a night partner:
    color:#1B1A17   becomes   color:var(--ni-1b1a17,#1b1a17)
By day the variable does not exist, so the browser uses the old colour. When the phone or computer is set to dark, the
sheet /assets/stayodds-night.css gives the variables their night values, from the app's palette (stayscore-app DESIGN.md).
A colour is worked out by its ROLE: words (i), a surface (b) or a line (l). Runs last in build_stayodds_domain.py, on the
finished pages only, so nothing in the sources changes. Something wrong at night? Add a rule to HAND below.
"""
from __future__ import annotations

import colorsys
import re
from pathlib import Path

# Oliver, 28 Dec 2026: "I don't want a dark website, I want a light website." Everybody gets the light site, whatever their
# phone or computer is set to. True again brings back the night palette below for devices set to dark.
NIGHT = False
LIGHT_PAGE = "#F7F0E3"
ORANGE_BAR = "#E8501A"  # pages with the orange menu bar (assets/stayodds-bar.css): the browser's own bar takes its colour
DARK_MEDIA = re.compile(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{")

PAGE, BOX, TINT = "#141312", "#26211d", "#2c231d"
INK, SOFT, LINE, TAP, DARK_BTN = "#f5f2ec", "#c4b9ad", "#3f362f", "#ff8b5e", "#3a342f"
COL = re.compile(r"#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\([^()]*\)|\bwhite\b|\bblack\b")
VAR = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,[^()]*)?\)")
DECL = re.compile(r"(?P<p>(?<![\w-])(?:--[\w-]+|background(?:-color|-image)?|color|fill|stroke|border(?:-(?:top|bottom|left|right|block|inline))?(?:-color)?|outline(?:-color)?|caret-color|-webkit-text-fill-color))(?P<s>\s*:\s*)(?P<v>[^;{}\"'`<>\n]+)")
INKY = re.compile(r"ink|text|muted|sub\b|sub2|deep|secondary|navy|green$|amber$|red$|tone|heading|title", re.I)
SURF = re.compile(r"bg|sand|card|panel|soft|apricot|surface|cream|paper|canvas|track|tint|white|page", re.I)
LINY = re.compile(r"line|border|rule|hair", re.I)
KEEP = re.compile(r"logo|plate|qr|store-badge|appstore|pk-hero|flag|share-card|sc-canvas|\.so-t\b|al-banner|al-chip|so-gg-how", re.I)
ENDS = re.compile(r"(^|[\s,>])(html|body|footer|header|main|section)\b[^,{]*$", re.I)


def rgb(c: str):
    c = c.strip().lower()
    if c == "white":
        return 255, 255, 255, 1.0
    if c == "black":
        return 0, 0, 0, 1.0
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    n = re.findall(r"[\d.]+%?", c)
    if len(n) < 3:
        return None
    v = [float(x.rstrip("%")) for x in n]
    a = v[3] / (100 if len(n) > 3 and n[3].endswith("%") else 1) if len(v) > 3 else 1.0
    return v[0], v[1], v[2], a


def lum(r, g, b) -> float:
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r / 255) + 0.7152 * f(g / 255) + 0.0722 * f(b / 255)


def hexa(r, g, b) -> str:
    return "#%02x%02x%02x" % (round(r), round(g), round(b))


def tone(r, g, b, light: float, sat: float = 1.0) -> str:
    h, _, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return hexa(*(x * 255 for x in colorsys.hls_to_rgb(h, light, min(1, s * sat))))


def ratio(a, b) -> float:
    a, b = max(a, b), min(a, b)
    return (a + 0.05) / (b + 0.05)


BOX_L = lum(0x26, 0x21, 0x1D)


def night(role: str, c: str) -> str | None:
    """the night partner of a day colour, or None: the same by day and night"""
    x = rgb(c)
    if not x:
        return None
    r, g, b, a = x
    y = lum(r, g, b)
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    chroma = max(r, g, b) - min(r, g, b)
    if role == "i":
        if a < 0.35 or ratio(y, BOX_L) >= 5.5:
            return None
        if chroma < 60:
            return INK if y < 0.035 else SOFT
        if h < 0.09 or h > 0.97:
            return TAP if g > 40 or r > 200 else "#ff9a8f"
        for step in range(50, 92, 3):
            t = tone(r, g, b, step / 100, 0.85)
            if ratio(lum(*rgb(t)[:3]), BOX_L) >= 5.5:
                return t
        return INK
    if role == "l":
        if a < 0.5:
            return "rgba(245,242,236,0.16)" if y < 0.1 else None
        return LINE if y > 0.45 and chroma < 70 else None
    # a surface
    if a < 0.55:
        return "rgba(255,255,255,%.2f)" % max(0.06, a) if y < 0.05 and a <= 0.12 else None
    if y < 0.5:
        return None
    if chroma > 110:
        return None
    if min(r, g, b) >= 252:
        t = BOX
    elif chroma <= 26 and r >= b and y > 0.72:
        t = PAGE if chroma >= 6 else "#2b2622"
    elif r > g > b and h < 0.13:
        t = TINT
    else:
        t = tone(r, g, b, 0.17, 0.55)
    if a < 1:
        q = rgb(t)
        return "rgba(%d,%d,%d,%.2f)" % (q[0], q[1], q[2], a)
    return t


class Night:
    def __init__(self) -> None:
        self.used: dict[str, str] = {}
        self.vars: dict[str, str] = {}
        self.known: set[str] = set()

    def swap(self, role: str, c: str) -> str:
        n = night(role, c)
        if not n:
            return c
        key = "--n%s-%s" % (role, re.sub(r"[^0-9a-z]+", "_", c.lower().lstrip("#")).strip("_"))
        self.used[key] = n
        return "var(%s,%s)" % (key, c)

    def role_of(self, prop: str) -> str:
        if prop.startswith("--"):
            return "l" if LINY.search(prop) else "b" if SURF.search(prop) else "i" if INKY.search(prop) else ""
        if prop.startswith(("border", "outline")):
            return "l"
        return "b" if prop.startswith("background") else "i"

    def learn(self, css: str) -> None:
        self.known.update(m[1] for m in re.finditer(r"(--[\w-]+)\s*:", css))
        for m in re.finditer(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8}|white|black)\b", css):
            self.vars.setdefault(m[1], m[2])

    def decls(self, body: str, selector: str = "") -> str:
        """one rule's declarations, or a style attribute"""
        if "var(--n" in body or KEEP.search(selector):
            return body
        found = {m["p"]: m["v"] for m in DECL.finditer(body)}
        bg = found.get("background") or found.get("background-color") or ""
        solid = COL.findall(bg) if "url(" not in bg else []
        first = rgb(solid[0]) if solid else None
        # words on a colour that stays bright at night keep their own colour
        bright = bool(first and first[3] > 0.55 and lum(*first[:3]) > 0.3 and night("b", solid[0]) is None)
        ink = rgb((COL.findall(found.get("color", "")) or ["#000"])[0])
        button = bool(first and first[3] > 0.7 and lum(*first[:3]) < 0.035 and ink and lum(*ink[:3]) > 0.6 and ("radius" in body or "padding" in body) and not ENDS.search(selector))

        def one(m: re.Match) -> str:
            p, v = m["p"], m["v"]
            role = self.role_of(p)
            if not role or "url(" in v:
                return m[0]
            if bright and p in ("color", "fill", "stroke"):
                return m[0]
            if role == "b":
                if button and not p.startswith("--"):
                    self.used["--nb-button"] = DARK_BTN
                    return m["p"] + m["s"] + COL.sub(lambda c: "var(--nb-button,%s)" % c[0], v, count=1) if COL.search(v) else m[0]

                def named(k: re.Match) -> str:
                    day = self.vars.get(k[1])
                    if day and INKY.search(k[1]) and not SURF.search(k[1]) and lum(*rgb(day)[:3]) < 0.05:
                        self.used["--nb-button"] = DARK_BTN
                        return "var(--nb-button,%s)" % k[0]
                    return k[0]
                if not p.startswith("--"):
                    v = VAR.sub(named, v)
            elif role == "i" and not p.startswith("--"):
                # a surface colour used for words (cream words on a photo) stays light
                v = VAR.sub(lambda k: self.vars[k[1]] if k[1] in self.vars and SURF.search(k[1]) and lum(*rgb(self.vars[k[1]])[:3]) > 0.6 else k[0], v)
            parts, last = [], 0
            for c in COL.finditer(v):
                before = v[: c.start()]
                # inside var(--x, #fff) the colour only counts when nobody defines --x
                at = before.rfind("var(")
                name = re.match(r"var\(\s*(--[\w-]+)", before[at:]) if at > before.rfind(")") else None
                inside_var = at > before.rfind(")") and (not name or name[1] in self.known)
                parts += [v[last : c.start()], c[0] if inside_var else self.swap(role, c[0])]
                last = c.end()
            return p + m["s"] + "".join(parts) + v[last:]

        return DECL.sub(one, body)

    def css(self, text: str) -> str:
        if "prefers-color-scheme" in text and "color-scheme" in text and re.search(r"prefers-color-scheme:\s*dark\)\s*\{\s*:root", text):
            return text  # the page has a night of its own
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        return re.sub(r"([^{}]*)\{([^{}]*)\}", lambda m: m[1] + "{" + self.decls(m[2], m[1]) + "}", text)


# what the roles cannot know
HAND = """
:root{color-scheme:dark;--muted:#C4B9AD}
/* a hotel brand's logo is drawn for white paper: it keeps a small plate the size of the logo, in the night palette's own white */
img[src*="/brand-logos/"],img[src*="/hotel-logos/"],img[src*="airline-logos"],img[src*="flight-logos"]{background:#f5f2ec;border-radius:9px;padding:4px 8px;box-sizing:border-box}
html .so2-brand-logo{padding:7px 11px;max-height:52px;max-width:172px}
html .so2-brand-logo.is-pale{background:#141210}
/* already on a plate of its own: one plate, not two */
html .cmap-plate,html .hl-logo{background:#f5f2ec}html .cmap-plate::before{background:#f5f2ec}html .cmap-plate::after{border-top-color:#f5f2ec}
html .gi-brandstrip span,html .so-btab-ring:not(.is-all){background:#f5f2ec}
html .cmap-plate img,html .hl-logo img,html .gi-brandstrip img,html .so-btab-ring img{background:none;padding:0;border-radius:0}
/* the "better in the app" bar is a box like the others */
html .so-appbar{background:#26211d;border-bottom:1px solid #3f362f}
/* numbers on a sunny or watery block keep dark words */
html #soWx .w-t i{color:#14110E}
html #soYear{--lowT:#4cc79e;--highT:#f0b35a}
/* the StayOdds word beside our logo */
.so-ourmark{color:#f5f2ec!important}
/* award tiles stay the colours of the award: white ones white, critics one step lighter than the page */
.so-t.is-white,.so-t.is-laliste{color:#14110E!important}.so-t.is-white{background:#fff!important}.so-t.is-critic{background:#3a342f!important}
"""


def one_palette(dist: Path) -> None:
    """The shared styles come from the video site with its own orange (#FF5D22) and older greens and teals: on StayOdds our
    orange is #E8501A and the one green, for guests and good news, is #0F7A5C, as in the app (DESIGN.md)."""
    for p in [*dist.rglob("*.html"), *dist.rglob("*.css"), *(dist / "assets").glob("*.js")]:
        s = p.read_text(encoding="utf-8", errors="ignore")
        t = re.sub(r"#ff5d22|#e8743b", "#E8501A", s, flags=re.I)
        t = re.sub(r"#(?:16a34a|15803d|166534|0f766e)\b", "#0F7A5C", t, flags=re.I)
        if t != s:
            p.write_text(t, encoding="utf-8")


def no_dark_rules(css: str) -> str:
    """the text without its @media (prefers-color-scheme: dark) blocks"""
    out, i = [], 0
    while m := DARK_MEDIA.search(css, i):
        out.append(css[i : m.start()])
        i, depth = m.end(), 1
        while depth and i < len(css):
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
    return "".join(out) + css[i:]


def with_tiles(t: str) -> str:
    """The photo tiles' look and movement, right after the light sheet, on every page that has it."""
    m = re.search(r'<link rel="stylesheet" href="/assets/stayodds-light\.css[^>]*>', t)
    if not m or "stayodds-tiles.css" in t:
        return t
    t = t[:m.end()] + '\n  <link rel="stylesheet" href="/assets/stayodds-tiles.css?v=3" />' + t[m.end():]
    return t.replace("</body>", '  <script src="/assets/stayodds-tiles.js?v=1" defer></script>\n</body>', 1)


def light_only(dist: Path) -> int:
    """Light for everybody: no dark rule is left in a page or a sheet, and the browser is told so (form boxes, scroll bars, its own bar)."""
    n = 0
    for p in [*dist.rglob("*.html"), *dist.rglob("*.css")]:
        s = p.read_text(encoding="utf-8", errors="ignore")
        t = no_dark_rules(s)
        if p.suffix == ".html" and "</head>" in t:
            own = re.search(r'<meta name="theme-color" content="(#[0-9a-fA-F]{6})"', t)  # the sky page keeps its own light blue
            bar = own[1] if own and lum(*rgb(own[1])[:3]) > 0.7 else LIGHT_PAGE
            if re.search(r'<header class="(?:site-header|top")', t):
                bar = ORANGE_BAR
            metas = '<meta name="color-scheme" content="light only" />\n  <meta name="theme-color" content="%s" />' % bar
            t = re.sub(r'[ \t]*<meta name="(?:color-scheme|theme-color)"[^>]*>[ \t]*\n?', "", t)
            t = re.sub(r"(<head[^>]*>(?:\s*<meta charset=[^>]*>)?)", lambda m: m[1] + "\n  " + metas, t, count=1, flags=re.I)
            t = with_tiles(t)
        if t != s:
            p.write_text(t, encoding="utf-8")
            n += 1
    for p in (dist / "assets").rglob("*.js"):
        if "prefers-color-scheme" in p.read_text(encoding="utf-8", errors="ignore"):
            raise SystemExit("%s follows the device's dark setting: the site is light for everybody (scripts/build_night.py)" % p)
    return n


def apply(dist: Path) -> int:
    one_palette(dist)
    if not NIGHT:
        return light_only(dist)
    n = Night()
    pages = [p for p in dist.rglob("*.html")]
    sheets = [p for p in dist.rglob("*.css")]
    scripts = [p for p in (dist / "assets").glob("*.js")]
    for p in sheets:
        n.learn(p.read_text(encoding="utf-8", errors="ignore"))
    done: dict[str, str] = {}

    def block(m: re.Match) -> str:
        if m[2] not in done:
            n.learn(m[2])
            done[m[2]] = n.css(m[2])
        return m[1] + done[m[2]] + m[3]

    def attr(m: re.Match) -> str:
        if m[0] not in done:
            done[m[0]] = m[1] + n.decls(m[2]) + m[3]
        return done[m[0]]

    for p in sheets:
        p.write_text(n.css(p.read_text(encoding="utf-8")), encoding="utf-8")
    for p in scripts:
        s = p.read_text(encoding="utf-8")
        s = re.sub(r'(style=\\?")([^"\\]*)(\\?")', attr, s)
        s = re.sub(r"(\.style\.(background|color|backgroundColor|borderColor)\s*=\s*)(['\"])(#[0-9a-fA-F]{3,6})\3", lambda m: m[1] + m[3] + n.swap("i" if m[2] == "color" else "l" if "border" in m[2] else "b", m[4]) + m[3], s)
        # style sheets written inside a script
        s = re.sub(r"([.#][\w-][^{}\"'`\n]*)\{([^{}\"'`\n$]*)\}", lambda m: m[1] + "{" + n.decls(m[2], m[1]) + "}", s)
        p.write_text(s, encoding="utf-8")
    link = '<link rel="stylesheet" href="/assets/stayodds-night.css?v=%s" media="(prefers-color-scheme: dark)">'
    texts = {}
    for p in pages:
        s = p.read_text(encoding="utf-8", errors="ignore")
        if "</head>" not in s:
            continue
        s = re.sub(r"(<style[^>]*>)(.*?)(</style>)", block, s, flags=re.S)
        s = re.sub(r'(\sstyle=")([^"]*)(")', attr, s)
        texts[p] = s
    sheet = "/* made by scripts/build_night.py: never edit by hand */\n:root{%s}\n%s" % (";".join("%s:%s" % kv for kv in sorted(n.used.items())), HAND.strip())
    import hashlib
    v = hashlib.md5(sheet.encode()).hexdigest()[:8]
    (dist / "assets" / "stayodds-night.css").write_text(sheet, encoding="utf-8")
    for p, s in texts.items():
        if "stayodds-night.css" not in s:
            s = s.replace("</head>", link % v + "\n</head>", 1)
        p.write_text(s, encoding="utf-8")
    return len(n.used)


if __name__ == "__main__":
    import sys
    print("pages changed:", apply(Path(sys.argv[1])))
