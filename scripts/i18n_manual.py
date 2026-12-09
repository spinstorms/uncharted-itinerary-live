#!/usr/bin/env python3
"""Hand-written translations for stayodds.com and the app (no Gemini, no Supabase).

Files in data/i18n-manual/:
  <lang>.json       exact English -> translation (write-ups, summaries, short phrases)
  templates.json    English with numbers replaced by {0}, {1}... -> {lang: translation}
                    e.g. "{0} reviews · {1} km away" covers every hotel at once
  vocab.json        months, traveller types, places, languages, ... -> {lang: translation}

translate(lang, text, known) tries, in order: an exact match (manual file, then `known`, the Gemini cache), a
number template, the special rules below, text with nothing to translate (hotel names, numbers, symbols), and
finally splitting on " · ", " • ", " + ", " = " or sentences and translating each part. A string is only returned
when every part is translated, so a page never shows half-English text from here.

Guest review quotes are left in their own words on purpose.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "data" / "i18n-manual"
LANGS = ["it", "ar", "ja", "id", "fa", "zh-Hans", "ko", "es", "pt-BR", "fr", "de"]
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
EDGE = re.compile(r"^([\s↗→←✕›‹»«·•|:\-–—]*)(.*?)([\s↗→←✕›‹»«·•|:\-–—]*)$", re.S)


def _load(name: str) -> dict:
    f = DIR / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=None)
def exact(lang: str) -> dict[str, str]:
    return _load(f"{lang}.json")


@lru_cache(maxsize=None)
def templates() -> dict[str, dict[str, str]]:
    return _load("templates.json")


@lru_cache(maxsize=None)
def slot_templates() -> list[tuple["re.Pattern[str]", list[str], str]]:
    """Templates with a "{s}" name slot ("Part of {s}", "Approx. {0} minutes from {s}"), longest first."""
    out = []
    for k in templates():
        if "{s}" not in k or k.startswith("@"):
            continue
        slots: list[str] = []

        def rep(m):
            slots.append(m.group(1))
            return r"(.+?)" if m.group(1) == "s" else r"(\d[\d,]*(?:\.\d+)?)"

        rx = re.sub(r"\\\{(s|\d+)\\\}", rep, re.escape(k))
        out.append((re.compile("^" + rx + "$"), slots, k))
    out.sort(key=lambda x: -len(x[2]))
    return out


@lru_cache(maxsize=None)
def _sorted_exact(lang: str) -> list[str]:
    return sorted(exact(lang))


def truncated(lang: str, s: str) -> str | None:
    """A card shows the start of a long write-up with "…": cut the full translation to the same share."""
    import bisect
    head = s[:-1].rstrip()
    if len(head) < 40:
        return None
    keys = _sorted_exact(lang)
    i = bisect.bisect_left(keys, head)
    if i < len(keys) and keys[i].startswith(head) and len(keys[i]) > len(head):
        full, tr = keys[i], exact(lang)[keys[i]]
        n = max(1, round(len(tr) * len(head) / len(full)))
        return re.sub(r"\{\d*$", "", tr[:n]).rstrip(" ,،、;") + "…"
    return None


def fill_slots(lang: str, s: str, known: dict[str, str], depth: int) -> str | None:
    for rx, slots, k in slot_templates():
        m = rx.match(s)
        if not m:
            continue
        t = templates()[k].get(lang)
        if not t:
            return None
        for name, val in zip(slots, m.groups()):
            if name == "s":
                tv = translate(lang, val, known, depth + 1) if depth < 4 else None
                if tv is None and ", " in val and depth < 4:
                    parts = [translate(lang, p, known, depth + 1) or p for p in val.split(", ")]
                    sep = "、" if lang in ("ja", "zh-Hans") else ("، " if lang in ("ar", "fa") else ", ")
                    tv = sep.join(parts)
                val = tv if tv is not None else val
            t = t.replace("{" + name + "}", val, 1)
        return t
    return None


@lru_cache(maxsize=None)
def vocab() -> dict[str, dict[str, dict[str, str]]]:
    return _load("vocab.json")


@lru_cache(maxsize=None)
def names() -> frozenset[str]:
    out: set[str] = {"StayOdds", "The Uncharted Itinerary", "Uncharted Itinerary", "Tripadvisor", "Google",
                     "Booking.com", "Expedia", "Agoda", "Trip.com", "MICHELIN", "YouTube"}
    try:
        hotels = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))["hotels"]
        for h in hotels:
            for k in ("name", "brand"):
                if h.get(k):
                    out.add(re.sub(r"\s+", " ", str(h[k])).strip())
            for r in h.get("editorialRatings") or []:
                if r.get("sourceName"):
                    out.add(str(r["sourceName"]).strip())
            for r in h.get("youtubeReviews") or []:
                if r.get("creatorName"):
                    out.add(str(r["creatorName"]).strip())
    except Exception:
        pass
    for v in vocab().get("keep", {}):
        out.add(v)
    return frozenset(out)


def v(kind: str, word: str, lang: str) -> str | None:
    """A vocabulary word. Places with no entry stay as written (most city names read the same)."""
    e = vocab().get(kind, {}).get(word)
    if e and e.get(lang):
        return e[lang]
    if kind == "place" and word not in vocab().get("place", {}):
        return word
    return None


def numify(s: str) -> tuple[str, list[str]]:
    nums: list[str] = []

    def rep(m):
        nums.append(m.group(0))
        return "{%d}" % (len(nums) - 1)

    return NUM.sub(rep, s), nums


def fill(t: str, nums: list[str]) -> str:
    for i, n in enumerate(nums):
        t = t.replace("{%d}" % i, n)
    return t


def nothing_to_translate(s: str) -> bool:
    if s in names():
        return True
    if not re.search(r"[A-Za-z]{2}", s):
        return True
    # "Hotel Name: 91%", "Hotel Name (95)", "10/10"
    m = re.match(r"^(.+?)(?::\s*[\d.,]+%?|\s*\([\d.,]+\))$", s)
    if m and m.group(1).strip() in names():
        return True
    return False


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
MON3 = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"


def date_full(d: str, mon: str, y: str, lang: str) -> str | None:
    mm = v("month", mon, lang)
    if not mm:
        return None
    i = MONTHS.split("|").index(mon) + 1
    if lang in ("ja", "zh-Hans"):
        return f"{y}年{i}月{d}日"
    if lang == "ko":
        return f"{y}년 {i}월 {d}일"
    return f"{d} {mm} {y}"


def date_short(mon: str, y: str, lang: str) -> str | None:
    full = MONTHS.split("|")[MON3.split("|").index(mon)]
    i = MON3.split("|").index(mon) + 1
    if lang in ("ja", "zh-Hans"):
        return f"{y}年{i}月"
    if lang == "ko":
        return f"{y}년 {i}월"
    mm = v("month", full, lang)
    return f"{mm} {y}" if mm else None


def T(key: str, lang: str, **kw) -> str | None:
    """A sentence pattern from templates.json with named holes."""
    e = templates().get(key)
    if not e or not e.get(lang):
        return None
    s = e[lang]
    for k, val in kw.items():
        s = s.replace("{" + k + "}", str(val))
    return s


def rules(s: str, lang: str, known: dict[str, str]) -> str | None:
    m = re.match(r"^(.+?)\s*, open photo (\d+)$", s)
    if m:
        return T("@open_photo", lang, name=m.group(1), n=m.group(2))
    m = re.match(r"^Save (.+) to shortlist$", s)
    if m:
        return T("@save_shortlist", lang, name=m.group(1))
    m = re.match(r"^Compare with (.+?) →$", s)
    if m:
        return T("@compare_with", lang, name=m.group(1))
    m = re.match(r"^Play (.+?) video review of (.+)$", s)
    if m:
        return T("@play_review", lang, who=m.group(1), name=m.group(2))
    m = re.match(r"^(.+?) — StayOdds Score \((\d+%|Live)\) & Honest Review \| Worth It\?$", s)
    if m:
        sc = m.group(2) if m.group(2) != "Live" else (T("@live", lang) or "Live")
        return T("@seo_title", lang, name=m.group(1), score=sc)
    m = re.match(r'^Video: (".*")$', s)
    if m:
        title = m.group(1)
        inner = exact(lang).get(title[1:-1])
        return T("@video", lang, title=f'"{inner}"' if inner else title)
    m = re.match(r"^(.+?) (hotel )?review$", s)
    if m and m.group(1) in names():
        return T("@hotel_review" if m.group(2) else "@review_of", lang, name=m.group(1))
    m = re.match(r"^Review: (.+)$", s)
    if m:
        return T("@review_colon", lang, name=m.group(1))
    m = re.match(r"^Top: (.+) \((\d+)\)$", s)
    if m:
        return T("@top", lang, name=m.group(1), n=m.group(2))
    m = re.match(r"^First-hand hotel verdict \(([\d.]+/\d+)\): Review: (.+)$", s)
    if m:
        return T("@firsthand", lang, score=m.group(1), name=m.group(2))
    m = re.match(r"^(\d{1,2}) (" + MONTHS + r") (\d{4})$", s)
    if m:
        return date_full(m.group(1), m.group(2), m.group(3), lang)
    m = re.match(r"^(" + MONTHS + r") (\d{4})$", s)
    if m:
        return date_short(m.group(1)[:3], m.group(2), lang)
    m = re.match(r"^written in (\w+)$", s)
    if m:
        w = v("language", m.group(1), lang)
        return T("@written_in", lang, language=w) if w else None
    # traveller types and other single words
    for kind in ("traveller", "word", "place", "region"):
        if s in vocab().get(kind, {}):
            w = v(kind, s, lang)
            if w:
                return w
    m = re.match(r"^([\d.]+)% (above|below) the (.+) luxury median \(£([\d,]+)/nt across (\d+) priced stays\)\.$", s)
    if m:
        return T("@median_" + m.group(2), lang, p=m.group(1), place=v("place", m.group(3), lang), price=m.group(4), n=m.group(5))
    m = re.match(r"^(Nearest airport code): ([A-Z]{3})$", s)
    if m:
        return T("@airport_code", lang, code=m.group(2))
    m = re.match(r"^(.+?) · (\d) MICHELIN Stars?$", s) or re.match(r"^(.+?): (\d) MICHELIN Stars?$", s)
    if m:
        return T("@michelin_stars", lang, name=m.group(1), n=m.group(2))
    m = re.match(r"^(.+?) \((\d) MICHELIN Stars?\)\. Source: MICHELIN Guide\.$", s)
    if m:
        return T("@michelin_src", lang, name=m.group(1), n=m.group(2))
    m = re.match(r"^(.+), (.+?) • (£[\d,]+\+?(?:–£[\d,]+)?)/night$", s)
    if m:
        a = place_line(m.group(1) + ", " + m.group(2), lang)
        return f"{a} • {T('@per_night', lang, price=m.group(3))}" if a else None
    # "A great stay, rated 94/100 by guests, but Montenegro has better-rated options at this price."
    m = re.match(r"^(A (.+?) stay|Mixed reviews)(, with caveats)?(.*), but (.+) has better-rated options at this price\.$", s)
    if m:
        q = v("quality", m.group(2), lang) if m.group(2) else None
        head = T("@stay_q", lang, q=q) if q else (T("@mixed", lang) if m.group(1) == "Mixed reviews" else None)
        if not head:
            return None
        if m.group(3):
            head = T("@with_caveats", lang, head=head)
        mid = m.group(4)
        mm = re.match(r"^, rated (\d+/\d+) by guests$", mid)
        if mm:
            mid_t = T("@rated_by_guests", lang, score=mm.group(1))
        else:
            mid_t = T("@mid" + mid, lang) if mid else ""
        if mid_t is None or head is None:
            return None
        return T("@better_options", lang, head=head, mid=mid_t, place=v("place", m.group(5), lang))
    # "The Telegraph scored it 9/10 Guests rate it 9.2/10 from 1,234 reviews."
    m = re.match(r"^(.+?) scored it ([\d.]+/\d+)(?: \(Breakfast ([\d.]+/\d+)\))?\.? Guests rate it ([\d.]+/\d+) from ([\d,]+) reviews\.$", s)
    if m:
        crit = T("@scored_it", lang, who=m.group(1), score=m.group(2))
        if m.group(3):
            crit = T("@scored_it_bf", lang, who=m.group(1), score=m.group(2), bf=m.group(3))
        g = T("Guests rate it {0} from {1} reviews.", lang) and fill(templates()["Guests rate it {0} from {1} reviews."][lang], [m.group(4), m.group(5)])
        return (crit + ("" if lang in ("ja", "zh-Hans") else " ") + g) if crit and g else None
    m = re.match(r"^The Telegraph's (\d{4}) review scored it ([\d.]+/\d+)\.?$", s)
    if m:
        return T("@telegraph_year", lang, y=m.group(1), score=m.group(2))
    m = re.match(r"^(Yes|Likely yes)\. (.+?) gives guests free bottled water in the rooms \((?:(\d+) independent sources|one source so far), last checked (" + MON3 + r") (\d{4})\)\.(.*) Source:$", s)
    if m:
        src = T("@n_sources", lang, n=m.group(3)) if m.group(3) else T("@one_source", lang)
        when = date_short(m.group(4), m.group(5), lang)
        head = T("@water_" + ("yes" if m.group(1) == "Yes" else "likely"), lang, name=m.group(2), src=src, when=when)
        extras = []
        for part in [p.strip() for p in m.group(6).strip().rstrip(".").split(" · ") if p.strip()]:
            pm = re.match(r"^(Pool|Gym): Free \((\d+) (guest )?reports?, (" + MON3 + r") (\d{4})\)\.?$", part)
            if not pm:
                return None
            extras.append(T("@free_" + pm.group(1).lower(), lang, n=pm.group(2), when=date_short(pm.group(4), pm.group(5), lang)))
        if None in extras or not head:
            return None
        cjk = lang in ("ja", "zh-Hans")
        sp, dot = ("", "。") if cjk else (" ", ".")
        tail = (sp + " · ".join(extras) + dot if extras else "")
        return head + tail + sp + T("@source", lang)
    m = re.match(r"^Condé Nast Readers' Choice (\d{4}): #(\d+) Top Hotels in (.+)$", s)
    if m:
        return T("@cn_rc", lang, y=m.group(1), n=m.group(2), place=v("place", m.group(3), lang))
    return None


def place_line(s: str, lang: str) -> str | None:
    """'Onna, Okinawa, Japan' -> each part through the place list."""
    parts = [p.strip() for p in s.split(",")]
    sep = "، " if lang in ("ar", "fa") else ("、" if lang in ("ja", "zh-Hans") else ", ")
    return sep.join(v("place", p, lang) or p for p in parts)


def _rule_or_template(lang: str, s: str, known: dict[str, str]) -> str | None:
    try:
        r = rules(s, lang, {k: x for k, x in known.items() if k != s})
        if r and r != s:
            return r
        a, core, b = EDGE.match(s).groups()
        tpl, nums = numify(core)
        te = templates().get(tpl)
        if te and te.get(lang):
            return a + fill(te[lang], nums) + b
    except Exception:
        return None
    return None


SPLITS = [" · ", " • ", " + ", " = ", " | "]
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def translate(lang: str, s: str, known: dict[str, str] | None = None, depth: int = 0) -> str | None:
    known = known or {}
    if not s:
        return s
    ex = exact(lang)
    if s in ex:
        return ex[s]
    if s in known:
        if known[s] != s:
            return known[s]
        # Gemini kept the English: a template or place rule may still translate it (LaListe lines, "£550+/night",
        # "Athens hotels on StayOdds"); otherwise keep it as it was (guests' own words stay as written)
        return _rule_or_template(lang, s, known) or s
    r = rules(s, lang, known)
    if r:
        return r
    a, core, b = EDGE.match(s).groups()
    if core != s and core:
        if core in ex:
            return a + ex[core] + b
        if core in known:
            return a + known[core] + b
    tpl, nums = numify(core)
    te = templates().get(tpl)
    if te and te.get(lang):
        return a + fill(te[lang], nums) + b
    if nums and tpl in ex:
        return a + fill(ex[tpl], nums) + b
    if core.endswith("…"):
        tpl_core = numify(core)[0]
        r = truncated(lang, tpl_core)
        if r is not None:
            return a + fill(r, numify(core)[1]) + b
    r = fill_slots(lang, core, known, depth)
    if r is not None:
        return a + r + b
    r = rules(core, lang, known)
    if r:
        return a + r + b
    if nothing_to_translate(core):
        return s
    # "The Flip-Flop Traveller 9/10 (Breakfast 8/10)": a name, then something to translate
    words = core.split(" ")
    for i in range(min(len(words) - 1, 8), 0, -1):
        head = " ".join(words[:i])
        sep = " "
        if head.endswith(":"):
            head, sep = head[:-1], ": "
        if head in names():
            rest = translate(lang, " ".join(words[i:]), known, depth + 1)
            if rest is not None:
                return a + head + sep + rest + b
            break
    if depth > 4:
        return None
    for sp in SPLITS:
        if sp == " + " and ("Travel + Leisure" in core or re.search(r"[a-z)] \+ [a-z]", core)):
            continue
        if sp in core:
            parts = core.split(sp)
            out = [translate(lang, p.strip(), known, depth + 1) for p in parts]
            if all(o is not None for o in out):
                return a + sp.join(out) + b
            return None
    sents = SENT.split(core)
    if len(sents) > 1:
        out = [translate(lang, p, known, depth + 1) for p in sents]
        if all(o is not None for o in out):
            j = "" if lang in ("ja", "zh-Hans") else " "
            return a + j.join(out) + b
    return None


def guest_quotes() -> set[str]:
    """Every guest review quote we hold: left in the guest's own words."""
    out: set[str] = set()

    def walk(o, key=None):
        if isinstance(o, dict):
            for k, val in o.items():
                walk(val, k)
        elif isinstance(o, list):
            for val in o:
                walk(val, key)
        elif isinstance(o, str) and key in ("headline", "liked", "disliked", "text", "quote", "body", "review", "snippet", "excerpt"):
            if len(o) > 3:
                out.add(re.sub(r"\s+", " ", o).strip())

    for f in ("guest-quotes.json", "community-mentions.json", "browser-extra-sources.json"):
        try:
            walk(json.loads((ROOT / "data" / f).read_text(encoding="utf-8")))
        except Exception:
            pass
    return out


def is_guest_quote(s: str, quotes: set[str], prefixes: set[str]) -> bool:
    return s in quotes or s[:50] in prefixes
