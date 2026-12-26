#!/usr/bin/env python3
"""Full-site translation for stayodds.com.

Two jobs:

  --translate DIST   Read every built page in DIST, collect each piece of visible text, and translate the
                     pieces not yet in the cache (data/i18n-cache/<lang>.json) with Gemini. Resumable: the
                     cache is saved as it goes, so a stopped run carries on next time and nothing is paid twice.

  --shards DIST      Write the translations the pages need into DIST/assets/i18n/<lang>/:
                     common.json (text on many pages) and p/<page>.json (text on one page).
                     stayodds-i18n.js loads common + the page's own file when a language is picked.

Hotel names and brand names are left as they are. Nothing is translated on the visitor's device.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "i18n-cache"
LANGS = {
    "es": "Spanish (Spain)",
    "pt-BR": "Brazilian Portuguese",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "ar": "Modern Standard Arabic",
    "ja": "Japanese",
    "id": "Indonesian",
    "fa": "Persian (Farsi)",
    "zh-Hans": "Simplified Chinese",
    "ko": "Korean",
}
SKIP_TAGS = {"script", "style", "noscript", "svg", "code", "pre"}
ATTRS = ("placeholder", "aria-label", "title", "alt")
COMMON_MIN_PAGES = 20
MAX_LEN = 2000
BATCH = 150


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def page_key(rel: str) -> str:
    """Same rule as stayodds-i18n.js: the URL path without slashes at the ends, '/' -> '__', '' -> 'home'."""
    p = rel.replace("\\", "/")
    if p.endswith("index.html"):
        p = p[: -len("index.html")]
    elif p.endswith(".html"):
        p = p[: -len(".html")]
    p = p.strip("/")
    return re.sub(r"[^A-Za-z0-9_-]+", "__", p) or "home"


class TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.out: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        for k, v in attrs:
            if k in ATTRS and v:
                self._add(v)

    def handle_startendtag(self, tag, attrs):
        for k, v in attrs:
            if k in ATTRS and v:
                self._add(v)

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self._add(data)

    def _add(self, s: str) -> None:
        s = norm(s)
        if s and len(s) <= MAX_LEN and re.search(r"[A-Za-z]{2}", s):
            self.out.append(s)


def keep_as_is() -> set[str]:
    """Hotel and brand names: never translated."""
    names: set[str] = set()
    try:
        hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    except Exception:
        return names
    for h in hotels:
        for k in ("name", "brand"):
            if h.get(k):
                names.add(norm(str(h[k])))
    names |= {"StayOdds", "StayOdds.", "The Uncharted Itinerary", "Uncharted Itinerary"}
    return names


def collect(dist: Path) -> dict[str, set[str]]:
    skip = keep_as_is()
    pages: dict[str, set[str]] = {}
    for f in dist.rglob("*.html"):
        rel = f.relative_to(dist).as_posix()
        if rel.startswith("assets/"):
            continue
        p = TextParser()
        p.feed(f.read_text(encoding="utf-8", errors="ignore"))
        pages[page_key(rel)] = {s for s in p.out if s not in skip}
    return pages


SCRIPT_STRINGS = {
    # stayodds-photo-viewer.js
    "Previous photo", "Next photo", "Photo", "photo", "Photos",
    # stayodds-hotel-tabs.js (tab cards)
    "· see all →", "this hotel", "Couldn’t load this list", "Please try again.",
    "Close ✕", "No brand matches that.",
    "Price and quality", "Which luxury brands give the most for the money?", "Typical price", "vs same price", "Points", "Best value", "Least for the money",
    "Hotel groups", "Brands", "All hotels", "Brand", "Hotel group", "Every hotel", "Destinations", "Price and value", "Local rivals",
    "Our stays vs guests", "The critics", "Loading…", "lowest to highest-rated hotel", "hotels in the top quarter of their own area",
    "Share", "Copy link", "Making image…", "Link copied", "Image saved", "Couldn't make the image, so the link was copied instead",
    "Share this insight as an image", "Copy a link to this insight", "GUEST INSIGHTS", "Guest scores from 20+ reviews",
    "Our stay, guests and critics", "guest reviews: what they love and warn about", "What guests love and warn about",
    "Best months, room tips and good to know", "a night, from. Pick dates for live prices", "Pick dates for live prices", "Open →",
    # stayodds-hotel-acc.js
    "How guests rank it", "Where it sits among hotels nearby", "Why this score", "Our stay, guests and critics, side by side",
    "Before you book", "Best months, prices and tips", "What guests love", "And what to know before you go",
    "Every review and score", "Each source and how we weigh it",
    # stayodds-hotel-tabs.js
    "Scores", "What guests say", "Before you book", "Prices",
    "Our filmed stay, guests and critics side by side, and how it ranks against hotels nearby",
    "What guests love, what to know, and every review source with how we weigh it",
    "Best months to go, the room to book, tips and similar hotels to compare",
    "Live prices for your dates, holiday dates and partner sites",
}


def ui_strings() -> set[str]:
    """Strings the site's own scripts draw on the page (the small UI dictionaries, plus the hotel-page rows)."""
    try:
        keys = set(json.loads((ROOT / "assets" / "i18n" / "es.json").read_text(encoding="utf-8")).keys())
    except Exception:
        keys = set()
    try:
        # wording the site's scripts draw (filters, compare verdicts, trips, brands, share cards), found by scanning
        # the scripts and the live pages in another language on 6 Dec 2026
        keys |= set(json.loads((ROOT / "data" / "i18n-ui-extra.json").read_text(encoding="utf-8")))
    except Exception:
        pass
    return keys | SCRIPT_STRINGS | video_titles() | script_manual_strings()


def script_manual_strings() -> set[str]:
    """Hand-translated text written straight into the site's scripts (room tips, insight cards...): every string in
    assets/*.js that has a hand-written translation (exact or with its numbers as {0}) goes to every page."""
    try:
        import i18n_manual as manual
        js = "\n".join(f.read_text(encoding="utf-8") for f in (ROOT / "assets").glob("*.js"))
    except Exception:
        return set()
    out = set()
    for m in re.finditer(r'"((?:[^"\\\n]|\\.){12,400})"|\'((?:[^\'\\\n]|\\.){12,400})\'|`([^`$]{12,400})`', js):
        v = norm((m.group(1) or m.group(2) or m.group(3) or "").replace("\\'", "'").replace('\\"', '"'))
        if re.search(r"[A-Za-z]{3} [A-Za-z]{2}", v) and "<" not in v and manual.translate("ja", v, {}):
            out.add(v)
    return out


def video_titles() -> set[str]:
    """Our YouTube video titles. The videos page draws them in the browser, so the page scan never saw them; they are
    added here so every language gets them (Oliver, 6 Dec 2026: titles should read in the visitor's language)."""
    try:
        d = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
        vids = (d.get("videos") or []) + (d.get("shorts") or [])
    except Exception:
        return set()
    return {norm(str(v["title"])) for v in vids if v.get("title")}


# Fields of the directory that are our own wording (not names, sources, dates or guests' own words)
DIRECTORY_TEXT = {"verdict", "whereWeDiffer", "standout", "watchOut", "takeaway", "label", "redFlags", "text", "summary",
                  "title", "pool", "gym", "why", "renovationsExtensions", "operatingStatus", "viewsText", "rawScore",
                  "priceRange", "location", "country", "region", "poolHeating", "beachOrReef", "transferLogistics",
                  "nearbyConstruction", "travellerType", "sentiment", "roomTip", "bestMonths", "goodToKnow"}


def directory_strings() -> set[str]:
    """Our own hotel wording in the directory (pros, cons, verdicts, room tips, places, short-video titles...).
    Guest reviews (headline / liked / disliked, guestQuotes) stay in the guest's own words."""
    try:
        hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
    except Exception:
        return set()
    out: set[str] = set()

    def add(v: str) -> None:
        v = norm(v)
        if v and re.search(r"[A-Za-z]{2}", v) and not v.startswith("http") and len(v) <= MAX_LEN:
            out.add(v)
            for sep in (" • ", " · "):
                if sep in v:
                    out.update(p.strip() for p in v.split(sep) if p.strip())

    def walk(o, key=""):
        if isinstance(o, dict):
            for k2, v2 in o.items():
                if k2 not in ("guestQuotes", "guestReviews", "headline", "liked", "disliked"):
                    walk(v2, k2)
        elif isinstance(o, list):
            for v2 in o:
                walk(v2, key)
        elif isinstance(o, str) and key in DIRECTORY_TEXT:
            add(o)
    for h in hotels:
        walk(h)
    return out


def video_app_strings() -> set[str]:
    """What the app's Watch tab shows for each video besides the title: the short summary, the place and the category."""
    try:
        vids = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))["videos"]
    except Exception:
        return set()
    out = set()
    for v in vids:
        for t in (v.get("location"), v.get("category"), (v.get("summary") or {}).get("tldr")):
            if t:
                out.add(norm(str(t)))
    return out


def load_cache(lang: str) -> dict[str, str]:
    f = CACHE_DIR / f"{lang}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_cache(lang: str, cache: dict[str, str]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_DIR / f"{lang}.json.tmp"
    tmp.write_text(json.dumps(dict(sorted(cache.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(CACHE_DIR / f"{lang}.json")


QUOTA_HIT = threading.Event()


def gemini(items: list[str], lang_name: str, key: str) -> list[str] | None:
    prompt = (
        f"Translate each string in this JSON array from English into {lang_name} for a luxury hotel comparison website "
        "(StayOdds, by the travel channel The Uncharted Itinerary). Keep it natural and concise, the way a native travel "
        "site would write it. Do NOT translate hotel names, brand names, people's names, 'StayOdds', 'Uncharted', "
        "currency amounts, numbers, URLs or {placeholders}. Keep symbols like →, ↗, %, £ and emoji where they are. "
        "Return ONLY a JSON array of the same length, in the same order.\n\n" + json.dumps(items, ensure_ascii=False)
    )
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }).encode("utf-8")
    for attempt in range(8):
        with MODEL_LOCK:
            if MODEL_I[0] >= len(MODELS):
                QUOTA_HIT.set()
                return None
            model = MODELS[MODEL_I[0]]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "X-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            out = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            if isinstance(out, list) and len(out) == len(items) and all(isinstance(x, str) for x in out):
                return out
            print(f"  [warn] wrong length ({len(out) if isinstance(out, list) else '?'} vs {len(items)})", flush=True)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                msg = e.read().decode("utf-8", "ignore")
                # Free tier: a per-DAY limit means stop until tomorrow; a per-minute
                # limit just means wait and retry.
                if "PerDay" in msg or attempt == 7:
                    # each free model has its own daily allowance: move on to the next one
                    with MODEL_LOCK:
                        if MODEL_I[0] < len(MODELS) and MODELS[MODEL_I[0]] == model:
                            MODEL_I[0] += 1
                            nxt = MODELS[MODEL_I[0]] if MODEL_I[0] < len(MODELS) else None
                            print(f"  [quota] {model} used up for today; {'switching to ' + nxt if nxt else 'no free models left'}", flush=True)
                        if MODEL_I[0] >= len(MODELS):
                            QUOTA_HIT.set()
                            print("  [stop] Gemini daily quota reached on every free model", flush=True)
                            return None
                    continue
                wait = re.findall(r'"retryDelay":\s*"(\d+)', msg)
                time.sleep(int(wait[0]) + 2 if wait else 20 * (attempt + 1))
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(4 * (attempt + 1))
                continue
            if e.code in (400, 404) and b"model" in (err := e.read()).lower():
                with MODEL_LOCK:
                    if MODEL_I[0] < len(MODELS) and MODELS[MODEL_I[0]] == model:
                        MODEL_I[0] += 1
                        print(f"  [model] {model} not available; trying the next free model", flush=True)
                continue
            print(f"  [warn] HTTP {e.code}", flush=True)
            return None
        except Exception as e:  # noqa: BLE001
            print(f"  [warn] {e}", flush=True)
            time.sleep(2)
    return None


# Free-tier models, each with its own daily allowance (no billing on this key). Tried in order.
MODELS = [m.strip() for m in os.environ.get(
    "GEMINI_TRANSLATE_MODELS",
    os.environ.get("GEMINI_TRANSLATE_MODEL", "") or
    # 2.0/2.5 models are retired for this key (HTTP 404 "no longer available", checked 30 Nov 2026)
    "gemini-3.1-flash-lite-preview,gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3-flash-preview,gemini-flash-latest",
).split(",") if m.strip()]
MODEL_I = [0]
MODEL_LOCK = threading.Lock()


def translate(dist: Path, langs: list[str], budget_s: int) -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY is not set")
    pages = collect(dist)
    counts = Counter(s for strs in pages.values() for s in strs)
    # most-used text first, so a partial run already covers the menus, buttons and shared blocks
    wanted = [s for s, _ in counts.most_common()] + sorted(ui_strings() - set(counts))
    wanted += sorted(video_app_strings() - set(wanted))
    # hotel text the page scripts draw from data (home cards, lists, collections, trips) never appears in the built
    # HTML, so it is added here too; it goes to the app's hotels.json, which the website now also loads
    wanted += sorted(directory_strings() - set(wanted))
    if os.environ.get("TRANSLATE_SCOPE", "").strip().lower() == "common":
        # site wording only (menus, buttons, headings, labels shared across pages, app strings):
        # run for every language before any hotel write-ups, so each language reads properly first
        common = {s for s, n in counts.items() if n >= COMMON_MIN_PAGES} | ui_strings()
        # plus everything on the main section pages (home, compare, insights, brands, holidays, deals, videos...)
        for pk, strs in pages.items():
            if "__" not in pk:
                common |= strs
        wanted = [s for s in wanted if s in common]
        print(f"Site wording only: {len(wanted)} strings", flush=True)
    deadline = time.time() + budget_s
    print(f"{len(pages)} pages, {len(wanted)} unique strings, {sum(map(len, wanted)):,} characters", flush=True)
    import i18n_manual as manual
    quotes = manual.guest_quotes()
    qpre = {q[:50] for q in quotes}
    # guest review quotes stay in the guest's own words (Oliver, 5 Dec 2026)
    wanted = [s for s in wanted if not manual.is_guest_quote(s, quotes, qpre)]
    for lang in langs:
        cache = load_cache(lang)
        todo = [s for s in wanted if s not in cache and manual.translate(lang, s, cache) is None]
        print(f"[{lang}] {len(cache):,} cached, {len(todo):,} to translate", flush=True)
        batches, cur, size = [], [], 0
        for s in todo:
            if cur and (len(cur) >= BATCH or size + len(s) > 14000):
                batches.append(cur)
                cur, size = [], 0
            cur.append(s)
            size += len(s)
        if cur:
            batches.append(cur)
        lock, done = threading.Lock(), [0]

        def run(b: list[str]) -> None:
            if time.time() > deadline or QUOTA_HIT.is_set():
                return
            out = gemini(b, LANGS[lang], key)
            if not out:
                return
            with lock:
                for src, tr in zip(b, out):
                    tr = norm(tr)
                    if tr:
                        cache[src] = tr
                done[0] += 1
                if done[0] % 25 == 0:
                    save_cache(lang, cache)
                    print(f"  [{lang}] {done[0]}/{len(batches)} batches", flush=True)

        with ThreadPoolExecutor(max_workers=int(os.environ.get("TRANSLATE_THREADS", "8"))) as ex:
            for f in as_completed([ex.submit(run, b) for b in batches]):
                f.result()
        save_cache(lang, cache)
        print(f"[{lang}] now {len(cache):,} cached", flush=True)
        if time.time() > deadline or QUOTA_HIT.is_set():
            print("Stopped (time budget or Gemini daily quota); the next run carries on from here.", flush=True)
            break


def shards(dist: Path) -> None:
    pages = collect(dist)
    counts = Counter(s for strs in pages.values() for s in strs)
    common_keys = {s for s, n in counts.items() if n >= COMMON_MIN_PAGES} | ui_strings()
    import i18n_manual as manual
    quotes = manual.guest_quotes()
    qpre = {q[:50] for q in quotes}
    every = set(counts) | ui_strings()
    for lang in LANGS:
        gem = load_cache(lang)
        cache = dict(gem)
        added = 0
        for s in every:
            if manual.is_guest_quote(s, quotes, qpre):
                continue
            t = manual.translate(lang, s, gem)
            if t is not None and t != s and cache.get(s) != t:
                cache[s] = t
                added += 1
        # Gemini sometimes kept a country as it was ("Italy" -> "Italy"); the hand-written place names fix those.
        for k, tr in manual.vocab().get("place", {}).items():
            v = tr.get(lang)
            if v and v != k and cache.get(k, k) == k:
                cache[k] = v
                added += 1
        print(f"[{lang}] hand-written translations: {added:,}")
        if not cache:
            continue
        out = dist / "assets" / "i18n" / lang
        (out / "p").mkdir(parents=True, exist_ok=True)
        # an entry left as English ("by The Uncharted Itinerary ↗") would stop the page script's own patterns, so it is left out
        common = {s: cache[s] for s in common_keys if s in cache and cache[s] != s}
        # Text the site's scripts draw at run time ("{0} reviews", "Part of {s}", months, places): the page script
        # fills the numbers / names in itself, so these keys go to every page.
        for k, tr in manual.templates().items():
            if not k.startswith("@") and tr.get(lang):
                common.setdefault(k, tr[lang])
        for k, tr in manual.vocab().get("place", {}).items():
            if tr.get(lang):
                common.setdefault(k, cache.get(k) or tr[lang])
        # Page text with a count in it ("any of our 3,967 properties") changes every build, so the exact key stops
        # matching. Add such sentences with their numbers as {0}, {1}... (the page script tries that form too),
        # taking the translation from any earlier count of the same sentence.
        numre = re.compile(r"\d[\d,]*(?:\.\d+)?")

        def numify(x: str) -> str:
            k = iter(range(99))
            return numre.sub(lambda m_: "{%d}" % next(k), x)

        page_pats: dict[str, set[str]] = {}
        for pk, strs in pages.items():
            for s0 in strs:
                if any(len(n.replace(",", "")) >= 3 for n in numre.findall(s0)):
                    page_pats.setdefault(numify(s0), set()).add(pk)
        # a sentence that belongs to a few pages (one hotel's own answers) goes with those pages only. All 4,700 of them
        # used to sit in common.json (7.5 MB), which every page and every opening of the app in that language loads.
        pat_pages: dict[str, dict[str, str]] = {}
        for s0, t0 in cache.items():
            if not t0 or t0 == s0 or not re.search(r"\d{3}|\d,\d{3}", s0):
                continue
            pat = numify(s0)
            if pat not in page_pats or pat in common:
                continue
            t1, ok = t0, True
            for i, n in enumerate(numre.findall(s0)):
                for v in (n, n.replace(",", ""), n.replace(",", "."), n.replace(",", "\u00a0"), n.replace(",", " "), n.replace(",", "\u202f")):
                    if v in t1:
                        t1 = t1.replace(v, "{%d}" % i, 1)
                        break
                else:
                    ok = False
                    break
            if ok and len(page_pats[pat]) >= COMMON_MIN_PAGES:
                common[pat] = t1
            elif ok:
                for pk in page_pats[pat]:
                    pat_pages.setdefault(pk, {})[pat] = t1
        (out / "common.json").write_text(json.dumps(common, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        n = 0
        for pk, strs in pages.items():
            d = {s: cache[s] for s in strs if s in cache and s not in common_keys and cache[s] != s}
            d.update(pat_pages.get(pk, {}))
            if d:
                (out / "p" / f"{pk}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                n += 1
        # the app translates hotel text with the same work: verdicts, highlights, caveats, places
        try:
            hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
        except Exception:
            hotels = []
        app = {}

        def put(v: str) -> None:
            v = norm(v)
            if not v or v in app or manual.is_guest_quote(v, quotes, qpre):
                return
            # hand-written translations come first (they are checked by a person), then the free machine ones
            t = manual.translate(lang, v, gem) or cache.get(v)
            if t and t != v:
                app[v] = t
            for sep in (" • ", " · "):
                if sep in v:
                    for part in v.split(sep):
                        put(part)

        def walk(o, key=""):
            if isinstance(o, dict):
                for k2, v2 in o.items():
                    if k2 in ("guestQuotes", "id", "thumbnail", "bookingUrl", "url", "sourceUrl", "googlePlaceId",
                              "nuiteeHotelId", "videoId", "photoCredit", "name", "brand"):
                        continue
                    walk(v2, k2)
            elif isinstance(o, list):
                for v2 in o:
                    walk(v2, key)
            elif isinstance(o, str) and re.search(r"[A-Za-z]{2}", o) and not o.startswith("http") and len(o) <= MAX_LEN:
                put(o)

        for h in hotels:
            walk(h)
        # the app's Watch tab shows the same video titles
        for t in video_titles() | video_app_strings():
            put(t)
        # the app's Collections row and screen (overwater villas, safari lodges...) read the site's collections file
        try:
            for c in json.loads((dist / "data" / "stayodds-collections.json").read_text(encoding="utf-8"))["collections"]:
                for f in ("title", "short", "sub"):
                    if c.get(f):
                        put(c[f])
        except Exception:
            pass
        (out / "hotels.json").write_text(json.dumps(app, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"[{lang}] common {len(common):,} strings, {n} page files, app {len(app):,}")


def stamp_version(dist: Path) -> None:
    """Give the translation files a version made from their contents, so browsers fetch new translations as soon as
    they are published (the files are cached for 10 minutes under the same address otherwise)."""
    import hashlib

    h = hashlib.sha1()
    for f in sorted((dist / "assets" / "i18n").rglob("*.json")):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    ver = h.hexdigest()[:10]
    js = dist / "assets" / "stayodds-i18n.js"
    if js.exists():
        text = js.read_text(encoding="utf-8")
        js.write_text(re.sub(r'var SO_I18N_V = "[^"]*";', f'var SO_I18N_V = "{ver}";', text), encoding="utf-8")
    for page in dist.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "stayodds-i18n.js?v=" in text:
            new_text = re.sub(r"stayodds-i18n\.js\?v=[\w]+", f"stayodds-i18n.js?v={ver}", text)
            if new_text != text:
                page.write_text(new_text, encoding="utf-8")
    print(f"translation files version {ver}")


def main() -> None:
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--translate":
        langs = [a for a in args[2:] if a in LANGS] or list(LANGS)
        translate(Path(args[1]), langs, int(os.environ.get("TRANSLATE_BUDGET_SECONDS", "19800")))
    elif len(args) == 2 and args[0] == "--shards":
        shards(Path(args[1]))
        stamp_version(Path(args[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
