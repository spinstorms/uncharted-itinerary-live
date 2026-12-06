#!/usr/bin/env python3
"""Statically pre-render featured video cards & first-hand stay summaries into
uncharteditinerary.com/index.html so search engines & AdSense crawlers see
700+ authentic static words immediately, while assets/videos.js seamlessly
replaces/hydrates #featuredContainer and #videoGrid on load.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "index.html"
VIDEOS_PATH = ROOT / "data" / "videos.json"
HOTELS_PATH = ROOT / "data" / "hotels.json"


def summary_text(v: dict, limit: int) -> str:
    """The video's short summary as plain text (the summary is a {tldr, ...} object since Dec 2026), cut at a word."""
    s = v.get("summary")
    if isinstance(s, dict):
        s = s.get("tldr") or s.get("summary") or ""
    s = str(s or v.get("description") or "").strip()
    if len(s) > limit:
        # end on a whole sentence rather than "…" (AdSense reviewers read cut-off text as thin content)
        cut = max(s.rfind(". ", 0, limit), s.rfind("! ", 0, limit), s.rfind("? ", 0, limit))
        if cut > 60:
            s = s[: cut + 1]
    return s


def build_static_featured(videos: list[dict]) -> str:
    if not videos:
        return ""
    v = videos[0]
    vid = html.escape(str(v.get("id") or ""))
    title = html.escape(str(v.get("title") or "Latest Episode"))
    desc = html.escape(summary_text(v, 280))
    cat = html.escape(str(v.get("category") or "Hotel Review"))
    pub = html.escape(str(v.get("publishedAt") or "")[:10])
    return (
        f'<article class="featured-card" data-ssr="1" style="padding:22px 24px;">'
        f'<div class="featured-meta"><span class="pill">{cat}</span> <span>{pub}</span></div>'
        f'<h2 style="margin:8px 0 10px;font-size:22px;">{title}</h2>'
        f'<p style="margin:0 0 14px;line-height:1.65;color:#475569;">{desc}</p>'
        f'<a class="btn btn-primary" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener noreferrer">Watch Episode on YouTube &nearr;</a>'
        f"</article>"
    )


def _review_by_video() -> dict[str, str]:
    """YouTube id -> written review slug (reviews/posts/*.md frontmatter)."""
    out: dict[str, str] = {}
    for md in (ROOT / "reviews" / "posts").glob("*.md"):
        t = md.read_text(encoding="utf-8")
        y = re.search(r'^youtube_video_id:\s*"?([^"\n]+)"?', t, re.M)
        sl = re.search(r'^slug:\s*"?([^"\n]+)"?', t, re.M)
        if y and sl and (ROOT / "reviews" / sl.group(1).strip() / "index.html").exists():
            out[y.group(1).strip()] = sl.group(1).strip()
    return out


def build_static_grid(videos: list[dict], hotels: list[dict]) -> str:
    cards: list[str] = []
    rv = _review_by_video()
    # 1. Latest YouTube episodes (static crawlable cards replaced cleanly when videos.js hydrates)
    for v in videos[1:13]:
        vid = html.escape(str(v.get("id") or ""))
        title = html.escape(str(v.get("title") or ""))
        desc = html.escape(summary_text(v, 190))
        cat = html.escape(str(v.get("category") or "Travel"))
        if not title:
            continue
        cards.append(
            f'<article class="video-card" data-ssr="1" style="padding:16px 18px;">'
            f'<span class="video-cat">{cat}</span>'
            f'<h3 style="margin:6px 0 8px;font-size:16px;"><a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener noreferrer">{title}</a></h3>'
            f'<p style="margin:0;font-size:13.5px;line-height:1.58;color:#475569;">{desc}</p>'
            + (f'<p style="margin:10px 0 0;font-size:13.5px;font-weight:700;"><a href="/reviews/{html.escape(rv[v.get("id")])}/">Read the written review &rarr;</a></p>'
               if v.get("id") in rv else "")
            + "</article>"
        )
    return "\n".join(cards)


def build_editorial_section(hotels: list[dict]) -> str:
    visited = [h for h in hotels if h.get("visitedByUs") and h.get("verdict")][:8]
    items = []
    for h in visited:
        slug = html.escape(str(h.get("id") or ""))
        name = html.escape(str(h.get("name") or ""))
        loc = html.escape(str(h.get("location") or h.get("country") or ""))
        verdict = html.escape(str(h.get("verdict") or "").strip())
        standout = html.escape(str(h.get("standout") or "").strip())
        extra = f" Standout: {standout}" if standout else ""
        items.append(
            f'<li style="margin-bottom:10px;"><strong><a href="https://stayodds.com/stayodds/{slug}/">{name}</a> ({loc}):</strong> {verdict}{extra}</li>'
        )
    return (
        '<!-- SSR_EDITORIAL_START -->\n'
        '    <section class="editorial-hub-summary" aria-label="First-Hand Hotel Verdicts & Editorial Standards" style="padding:26px 0 12px;">\n'
        '      <div class="container">\n'
        '        <div class="detail-panel" style="padding:24px 26px;">\n'
        '          <span class="faq-kicker is-orange">Independent Luxury Hotel Reviews</span>\n'
        '          <h2 style="margin:6px 0 10px;font-size:1.35rem;">First-Hand Stay Verdicts From The Uncharted Itinerary</h2>\n'
        '          <p style="color:var(--text-secondary);line-height:1.7;margin:0 0 14px;">Every hotel featured on The Uncharted Itinerary is evaluated from real, self-funded stays across six practical categories: <strong>Value</strong>, <strong>Room</strong>, <strong>Facilities</strong>, <strong>Resort Feel</strong>, <strong>Food</strong>, and <strong>Service &amp; Communication</strong>. Alongside our full YouTube room tours, you can compare critic vs. guest scores on <a href="https://stayodds.com/">StayOdds.com</a> or read our <a href="./reviews/">Written Hotel Reviews</a>.</p>\n'
        f'          <ul style="color:var(--text-secondary);line-height:1.68;padding-left:20px;margin:0 0 14px;">{"".join(items)}</ul>\n'
        '          <p style="margin:0;font-size:14px;font-weight:600;"><a href="./reviews/">Browse Written Reviews &rarr;</a> &middot; <a href="https://stayodds.com/methodology/">Scoring Methodology &nearr;</a> &middot; <a href="./about/">About Us &rarr;</a> &middot; <a href="./terms/">Terms &amp; Disclosure &rarr;</a></p>\n'
        '        </div>\n'
        '      </div>\n'
        '    </section>\n'
        '    <!-- SSR_EDITORIAL_END -->'
    )


def main() -> None:
    videos_raw = json.loads(VIDEOS_PATH.read_text(encoding="utf-8"))
    videos = videos_raw.get("videos", videos_raw) if isinstance(videos_raw, dict) else videos_raw
    hotels_raw = json.loads(HOTELS_PATH.read_text(encoding="utf-8"))
    hotels = hotels_raw.get("hotels", hotels_raw) if isinstance(hotels_raw, dict) else hotels_raw

    doc = INDEX_PATH.read_text(encoding="utf-8")

    # 1. Populate #featuredContainer statically (videos.js overwrites innerHTML on boot)
    feat_html = build_static_featured(videos)
    doc = re.sub(
        r'<div id="featuredContainer">[\s\S]*?</div>\s*</div>\s*</section>',
        f'<div id="featuredContainer">{feat_html}</div>\n      </div>\n    </section>',
        doc,
        count=1,
    )

    # 2. Populate #videoGrid statically (videos.js overwrites innerHTML on boot)
    grid_html = build_static_grid(videos, hotels)
    doc = re.sub(
        r'<div class="video-grid" id="videoGrid">[\s\S]*?</div>',
        f'<div class="video-grid" id="videoGrid">{grid_html}</div>',
        doc,
        count=1,
    )

    # 3. Insert or refresh persistent static editorial summary right before </main>
    ed_block = build_editorial_section(hotels)
    if False and "<!-- SSR_EDITORIAL_START -->" in doc:
        doc = re.sub(
            r"<!-- SSR_EDITORIAL_START -->[\s\S]*?<!-- SSR_EDITORIAL_END -->",
            ed_block,
            doc,
            count=1,
        )
    elif False:
        doc = doc.replace("</main>", f"\n    {ed_block}\n  </main>", 1)

    # 4. Ensure footer links to /reviews/ and /terms/
    if 'href="./terms/"' not in doc and 'href="privacy/"' in doc:
        doc = doc.replace(
            '<a href="privacy/">Privacy Policy</a>',
            '<a href="reviews/">Written Reviews</a>\n          <a href="privacy/">Privacy Policy</a>\n          <a href="terms/">Terms of Use</a>',
            1,
        )

    INDEX_PATH.write_text(doc, encoding="utf-8")
    print(f"Pre-rendered index.html with {len(videos[:13])} episodes + {min(8, len(hotels))} first-hand stay verdicts.")


if __name__ == "__main__":
    main()
