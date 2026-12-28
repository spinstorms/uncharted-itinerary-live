#!/usr/bin/env python3
"""uncharteditinerary.com home page: our own written content first (Dec 2026, AdSense "thin content" fix).

Writes three blocks into index.html between markers, as plain HTML that is there before any script runs:

  <!-- HOME_INTRO_START -->   who we are and how we score (fixed text, below)
  <!-- HOME_REVIEWS_START --> the newest written hotel reviews: photo, score, 3-4 full sentences of the review's
                              own Quick Verdict, "Read the full review", then "See all written reviews".
                              A hotel film whose review isn't written yet takes its place in the same row by date,
                              linking to the film and the hotel page, so a new film is never missing (28 Dec 2026)
  <!-- HOME_GUIDES_START -->  every travel guide: title and its opening paragraph in full, with a link

Nothing here is new writing except the intro: verdicts and guide openings are copied from reviews/posts/*.md and
guides/posts/*.md. Scores are the same average shown on /reviews/ (from data/stayodds-visited.json).
It also writes window.__VIDEO_REVIEWS (YouTube id -> review slug) so assets/videos.js can link video cards to
their written review. Run after build_reviews.py / build_guides.py; sync-and-deploy.yml runs it on every sync.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_reviews import parse_frontmatter, site_scores  # noqa: E402
from check_film_reviews import missing_reviews  # noqa: E402

INDEX = ROOT / "index.html"
N_REVIEWS = 6
GUIDES_LAST = {"westfield-london-christmas-shopping", "winter-wonderland-london-evening"}

INTRO = (
    "The Uncharted Itinerary is Oliver and Novi, two travellers based in the UK who review luxury hotels. "
    "We pay for our own stays, film them, and write up what each one was really like. "
    "Every hotel is scored in six categories: Value, Room, Facilities, Resort Feel, Food, and Service &amp; "
    "Communication. The same scores feed StayOdds, our hotel comparison site, and its "
    '<a href="https://stayodds.com/methodology/">methodology page</a> explains how they\'re worked out.'
)

CSS = """<style id="home-content-css">
.hc-sec{padding:30px 0 8px}
.hc-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:0 0 18px}
.hc-head h2{margin:0;font-size:clamp(22px,3vw,30px);letter-spacing:-.015em;line-height:1.15}
.hc-head p{margin:6px 0 0;color:var(--ink-secondary,#4a4844);font-size:15px;line-height:1.6;max-width:680px}
.hc-all{font-weight:700;color:#c2410c;text-decoration:none;white-space:nowrap}
.hc-all:hover{text-decoration:underline}
.hc-reviews{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:20px}
.hc-rev{display:flex;flex-direction:column;background:#fff;border:1px solid #ece0d3;border-radius:20px;overflow:hidden;box-shadow:0 8px 22px rgba(31,26,22,.06)}
.hc-rev .ph{position:relative;aspect-ratio:16/9;background:#eadfd3;overflow:hidden}
.hc-rev .ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.hc-rev .sc{position:absolute;right:12px;top:12px;background:#fff;color:#c2410c;font-weight:800;font-size:15px;border-radius:999px;padding:5px 12px;box-shadow:0 4px 12px rgba(0,0,0,.15)}
.hc-rev .tx{padding:16px 18px 18px;display:flex;flex-direction:column;gap:8px;flex:1}
.hc-rev .where{font-size:12.5px;font-weight:700;color:#e8501a;text-transform:uppercase;letter-spacing:.05em}
.hc-rev h3{margin:0;font-size:19px;line-height:1.25}
.hc-rev h3 a{color:inherit;text-decoration:none}
.hc-rev p{margin:0;font-size:15px;line-height:1.65;color:#3d3833}
.hc-rev .go{margin-top:auto;padding-top:6px;font-weight:700;color:#c2410c;text-decoration:none}
.hc-rev .go:hover{text-decoration:underline}
.hc-guides{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:18px}
.hc-guide{background:#FAF6F0;border:1px solid #E7DDD0;border-radius:18px;overflow:hidden;display:flex;flex-direction:column}
.hc-guide .ph{display:block;position:relative;aspect-ratio:16/9;background:#eadfd3}
.hc-guide .ph small{position:absolute;right:8px;bottom:6px;font-size:10.5px;color:#fff;background:rgba(0,0,0,.45);padding:2px 6px;border-radius:6px}.hc-guide .ph img{width:100%;height:100%;object-fit:cover;display:block}
.hc-guide .gx{padding:16px 20px 18px;display:flex;flex-direction:column;gap:8px;flex:1}
.hc-guide .k{font-size:12px;font-weight:700;color:#c2410c;text-transform:uppercase;letter-spacing:.05em}
.hc-guide h3{margin:0;font-size:17.5px;line-height:1.3}
.hc-guide h3 a{color:inherit;text-decoration:none}
.hc-guide p{margin:0;font-size:15px;line-height:1.65;color:#3d3833}
.hc-guide .go{margin-top:auto;font-weight:700;color:#c2410c;text-decoration:none}
.hc-watch{padding:34px 0 0}
.page-intro .hero-banner-card{position:relative}
.hc-qr{display:none}
.hc-app-btn{display:inline-flex;margin-top:14px;background:#fff;color:#141210!important;font-weight:800;font-size:14.5px;padding:10px 16px;border-radius:999px;text-decoration:none!important}
@media (min-width:1000px){.hc-app-btn{display:none}}
@media (min-width:1000px){
.page-intro .page-lead{max-width:600px}
.hc-qr{display:flex;flex-direction:column;align-items:center;gap:10px;position:absolute;right:32px;top:50%;transform:translateY(-50%);width:200px;padding:16px 16px 14px;background:#fff;border-radius:20px;box-shadow:0 14px 36px rgba(0,0,0,.28);text-decoration:none;color:#141210;text-align:center}
.hc-qr img{width:132px;height:132px;display:block;image-rendering:pixelated}
.hc-qr .t b{display:block;font-size:14.5px;line-height:1.25;color:#141210}
.hc-qr .t small{display:block;font-size:12px;line-height:1.4;color:#5b524a;margin-top:4px}
.hc-qr:hover{transform:translateY(-50%) scale(1.02)}}
.hc-app-pill{display:inline-flex;align-items:center;gap:7px;background:#141210;color:#fff!important;border-radius:999px;padding:9px 15px;font-weight:700;font-size:14px;text-decoration:none!important;white-space:nowrap;position:relative}
.hc-app-pill:hover{background:#2a2420}
.hc-app-pill .pop{display:none}
@media (hover:hover) and (min-width:900px){.hc-app-pill:hover .pop,.hc-app-pill:focus-visible .pop{display:flex}
.hc-app-pill .pop{position:absolute;right:0;top:calc(100% + 10px);z-index:50;flex-direction:column;align-items:center;gap:8px;width:190px;padding:14px;background:#fff;border-radius:18px;box-shadow:0 16px 40px rgba(0,0,0,.25);color:#141210;font-size:12.5px;font-weight:600;white-space:normal;text-align:center}
.hc-app-pill .pop img{width:150px;height:150px;image-rendering:pixelated}}
@media (max-width:640px){.hc-app-pill{padding:7px 11px;font-size:13px}.hc-app-pill .long{display:none}}
@media (min-width:641px){.hc-app-pill .short{display:none}}
.card-review-link{display:inline-block;margin-top:10px;font-weight:700;font-size:13.5px;color:#c2410c;text-decoration:none}
.card-review-link:hover{text-decoration:underline}
.hc-rev .vid{font-size:13.5px;font-weight:600;color:#5b524a;text-decoration:none}
.page-intro .page-lead a{color:inherit;text-decoration:underline;text-underline-offset:3px;font-weight:600}
@media (max-width:640px){.hc-reviews,.hc-guides{grid-template-columns:1fr}.hc-sec{padding:22px 0 4px}.page-intro .hero-emblem{display:none}.page-intro .page-title{font-size:30px;line-height:1.1}.page-intro .page-lead{font-size:14.5px;line-height:1.55}.hc-head p{font-size:14px}}
</style>"""


def _plain(md: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = re.sub(r"\*\*|__|\*|`", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _paragraphs(body: str, heading: str = "Quick Verdict") -> list[str]:
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s|\Z)", body, re.M)
    block = m.group(1) if m else body
    paras = [p.strip() for p in re.split(r"\n\s*\n", block) if p.strip()]
    return [_plain(p) for p in paras if not p.lstrip().startswith(("#", "-", "*", "|", ">", "!"))]


_SENT = re.compile(r"(?<=[.!?])[\"”’)]?\s+(?=[A-Z0-9\"“‘(£€$])")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text) if s.strip()]


def verdict(body: str, lo: int = 3, hi: int = 4) -> str:
    """Three or four whole sentences from the review's Quick Verdict, never cut mid-sentence."""
    out: list[str] = []
    for p in _paragraphs(body):
        for s in _sentences(p):
            out.append(s)
            if len(out) >= hi:
                break
        if len(out) >= lo:
            break
    return " ".join(out[:hi])


def _score(stayodds_slug: str) -> float | None:
    own = site_scores(stayodds_slug)
    vals = [float(own[k]) for k in ("value", "rooms", "grounds", "food", "service") if own.get(k) is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def _photo(slug: str) -> str:
    try:
        for h in json.loads((ROOT / "data" / "stayodds-index.json").read_text(encoding="utf-8"))["hotels"]:
            if h.get("id") == slug:
                t = h.get("cardPhoto") or h.get("thumbnail") or ""
                if t and "placeholder" not in t:
                    return t if t.startswith("http") else "/" + t.lstrip("/")
    except Exception:  # noqa: BLE001
        pass
    return ""


def _video_dates() -> dict[str, str]:
    try:
        d = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
        vids = d.get("videos", d) if isinstance(d, dict) else d
        return {str(v.get("id")): str(v.get("publishedDate") or v.get("publishedAt") or "")[:10] for v in vids}
    except Exception:  # noqa: BLE001
        return {}


def reviews() -> tuple[list[dict], dict[str, str]]:
    rows, by_video = [], {}
    vdates = _video_dates()
    for md in sorted((ROOT / "reviews" / "posts").glob("*.md")):
        raw = md.read_text(encoding="utf-8")
        if "[CONFIRM" in raw:
            continue
        fm, body = parse_frontmatter(raw)
        slug = str(fm.get("slug") or md.stem).strip()
        if not (ROOT / "reviews" / slug / "index.html").exists():
            continue
        so = str(fm.get("stayodds_slug") or slug).strip()
        yt = str(fm.get("youtube_video_id") or "").strip()
        if yt:
            by_video[yt] = slug
        rows.append({"slug": slug, "name": str(fm.get("hotel_name") or slug), "where": str(fm.get("destination") or ""),
                     "date": str(fm.get("published_date") or ""), "updated": str(fm.get("updated_date") or ""),
                     "stay": vdates.get(yt, ""),
                     "score": _score(so), "photo": _photo(so), "verdict": verdict(body), "yt": yt})
    # newest first: when the review was published, then when the stay's video came out (most reviews were
    # published together on 2 Dec 2026, so the video date is what tells them apart)
    rows.sort(key=lambda r: (r["date"], r["stay"], r["name"]), reverse=True)
    return rows, by_video


def films_without_review() -> list[dict]:
    """Hotel films with no written review yet, as cards for the same row: only text already on the site."""
    index = {h.get("id"): h for h in json.loads((ROOT / "data" / "stayodds-index.json").read_text(encoding="utf-8"))["hotels"]}
    rows = []
    for m in missing_reviews():
        v, h = m["video"], m["hotel"] or {}
        so = str(h.get("id") or "")
        listed = index.get(so) or {}
        text = listed.get("verdict") or h.get("verdict") or (v.get("summary") or {}).get("tldr") or ""
        rows.append({"slug": "", "name": str(h.get("name") or v.get("title") or ""),
                     "where": ", ".join(x for x in (h.get("location"), h.get("country")) if x) or str(v.get("location") or ""),
                     "date": str(v.get("publishedDate") or ""), "stay": str(v.get("publishedDate") or ""),
                     "score": _score(so) if so else None, "photo": (_photo(so) if so else "") or str(v.get("thumbnail") or ""),
                     "verdict": _plain(str(text)), "yt": v["id"], "hotel": so if listed else ""})
    return rows


def guides() -> list[dict]:
    rows = []
    # a photo of the place, not the video thumbnail (Oliver, 6 Dec): data/guide-photos.json, Wikimedia Commons, credited
    try:
        gphotos = json.loads((ROOT / "data" / "guide-photos.json").read_text(encoding="utf-8")).get("guides") or {}
    except Exception:  # noqa: BLE001
        gphotos = {}
    for md in sorted((ROOT / "guides" / "posts").glob("*.md")):
        fm, body = parse_frontmatter(md.read_text(encoding="utf-8"))
        slug = str(fm.get("slug") or md.stem).strip()
        if not (ROOT / "guides" / slug / "index.html").exists():
            continue
        paras = _paragraphs(body)
        ph = gphotos.get(slug) or {}
        rows.append({"slug": slug, "photo": ph.get("url", ""), "credit": ph.get("credit", ""), "title": str(fm.get("title") or slug), "kicker": str(fm.get("kicker") or "Travel guide"),
                     "date": str(fm.get("published_date") or ""), "opening": paras[0] if paras else str(fm.get("summary") or "")})
    rows.sort(key=lambda r: (r["date"], r["title"]), reverse=True)
    # Oliver (6 Dec): the two London Christmas guides are the oldest and least interesting, so they go last
    rows.sort(key=lambda r: r["slug"] in GUIDES_LAST)
    return rows


def esc(s: str) -> str:
    return html.escape(s, quote=True)


APP_URL = "https://stayodds.com/app/"
APP_STORE = "https://apps.apple.com/app/id6839838086"


def intro_html() -> str:
    # the StayOdds app: a QR card at the right of the intro on wide screens (scan with a phone camera);
    # phones get the "Get the app" button in the header instead (you can't scan your own screen)
    qr = (
        f'<a class="hc-qr" href="{APP_URL}" aria-label="Download the StayOdds app">'
        '<img src="/assets/stayodds-app-qr.png" alt="QR code: download the StayOdds app" width="132" height="132" loading="lazy">'
        '<span class="t"><b>Download the StayOdds app</b><small>Scan with your phone camera. Free on iPhone, iPad, Mac, Apple Watch and Android.</small></span></a>'
        f'<a class="hc-app-btn" href="{APP_URL}">Download the StayOdds app &rarr;</a>'
    )
    return (
        '<h1 class="page-title">Hotel reviews from our own stays</h1>\n'
        f'          <p class="page-lead">{INTRO}</p>\n          {qr}'
    )


def reviews_html(rows: list[dict], total: int) -> str:
    cards = []
    for r in rows[:N_REVIEWS]:
        film = not r["slug"]  # no written review yet: the card opens the film
        url = f"https://www.youtube.com/watch?v={esc(r['yt'])}" if film else f"/reviews/{esc(r['slug'])}/"
        tab = ' target="_blank" rel="noopener noreferrer"' if film else ""
        img = (f'<img src="{esc(r["photo"])}" alt="{esc(r["name"])}" width="640" height="360" loading="lazy" decoding="async">'
               if r["photo"] else "")
        sc = f'<span class="sc">{r["score"]:g} / 5</span>' if r["score"] is not None else ""
        vid = (f' <a class="vid" href="https://www.youtube.com/watch?v={esc(r["yt"])}" target="_blank" rel="noopener noreferrer">'
               "Watch the stay on YouTube &nearr;</a>") if r["yt"] else ""
        go = "Read the full review &rarr;"
        if film:
            go = "Watch our film &nearr;"
            vid = (f' <a class="vid" href="https://stayodds.com/stayodds/{esc(r["hotel"])}/" target="_blank" rel="noopener">'
                   "See the hotel on StayOdds &nearr;</a>") if r["hotel"] else ""
        cards.append(
            f'<article class="hc-rev"><a class="ph" href="{url}"{tab} tabindex="-1" aria-hidden="true">{img}{sc}</a>'
            f'<div class="tx"><span class="where">{esc(r["where"])}</span>'
            f'<h3><a href="{url}"{tab}>{esc(r["name"])}</a></h3>'
            f'<p>{esc(r["verdict"])}</p>'
            f'<a class="go" href="{url}"{tab}>{go}</a>{vid}</div></article>'
        )
    return (
        '<section class="hc-sec" id="written-reviews" aria-labelledby="hc-rev-h"><div class="container">'
        '<div class="hc-head"><div><h2 id="hc-rev-h">Our latest hotel reviews</h2>'
        "<p>Newest first, each with the score we gave the hotel out of five.</p></div>"
        f'<a class="hc-all" href="/reviews/">See all {total} written reviews &rarr;</a></div>'
        f'<div class="hc-reviews">{"".join(cards)}</div></div></section>'
    )


def guides_html(rows: list[dict]) -> str:
    items = [
        f'<article class="hc-guide">'
        + (f'<a class="ph" href="/guides/{esc(g["slug"])}/" tabindex="-1" aria-hidden="true"><img src="{esc(g["photo"])}" alt="" '
           f'width="640" height="360" loading="lazy" decoding="async" referrerpolicy="no-referrer"><small>{esc(g["credit"].split("Photo: ")[-1].replace(", via Wikimedia Commons", ""))}</small></a>'
           if g["photo"] else "")
        + f'<div class="gx"><span class="k">{esc(g["kicker"])}</span>'
        f'<h3><a href="/guides/{esc(g["slug"])}/">{esc(g["title"])}</a></h3>'
        f'<p>{esc(g["opening"])}</p>'
        f'<a class="go" href="/guides/{esc(g["slug"])}/">Read the guide &rarr;</a></div></article>'
        for g in rows
    ]
    return (
        '<section class="hc-sec" id="travel-guides" aria-labelledby="hc-guide-h"><div class="container">'
        '<div class="hc-head"><div><h2 id="hc-guide-h">Travel guides</h2>'
        "<p>Islands, day trips, long layovers and the flights in between.</p></div>"
        '<a class="hc-all" href="/guides/">All travel guides &rarr;</a></div>'
        f'<div class="hc-guides">{"".join(items)}</div></div></section>'
    )


def put(doc: str, name: str, block: str) -> str:
    a, b = f"<!-- {name}_START -->", f"<!-- {name}_END -->"
    if a not in doc:
        raise SystemExit(f"index.html has no {a} marker")
    return re.sub(re.escape(a) + r"[\s\S]*?" + re.escape(b), lambda _: f"{a}\n{block}\n{b}", doc, count=1)


def main() -> None:
    doc = INDEX.read_text(encoding="utf-8")
    rv, by_video = reviews()
    doc = put(doc, "HOME_INTRO", intro_html())
    # stable sort: written reviews keep their own order, a film not written up yet slots in by its date
    row = sorted(rv + films_without_review(), key=lambda r: (r["date"], r["stay"], r["name"]), reverse=True)
    doc = put(doc, "HOME_REVIEWS", reviews_html(row, len(rv)))
    doc = put(doc, "HOME_GUIDES", guides_html(guides()))
    doc = put(doc, "HOME_VIDEO_REVIEWS",
              f"<script>window.__VIDEO_REVIEWS={json.dumps(by_video, separators=(',', ':'))};</script>")
    if 'id="home-content-css"' not in doc:
        doc = doc.replace("</head>", CSS + "\n</head>", 1)
    else:
        doc = re.sub(r'<style id="home-content-css">[\s\S]*?</style>', lambda _: CSS, doc, count=1)
    INDEX.write_text(doc, encoding="utf-8")
    print(f"home page: {min(N_REVIEWS, len(rv))} of {len(rv)} reviews, {len(guides())} guides, {len(by_video)} video links")


if __name__ == "__main__":
    main()
