#!/usr/bin/env python3
"""Build /reviews/ index and /reviews/<slug>/index.html pages on uncharteditinerary.com.

Reads published Markdown files from reviews/posts/*.md (zero external dependencies:
parses YAML-like frontmatter + standard Markdown headings/lists/paragraphs).
Also updates sitemap.xml to include /reviews/, /terms/, and all published review URLs.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REVIEWS_DIR = ROOT / "reviews"
POSTS_DIR = REVIEWS_DIR / "posts"
HUB_URL = "https://uncharteditinerary.com"
STAYODDS_URL = "https://stayodds.com"

REVIEW_CSS = """
<style>
.rev-wrap{max-width:960px;margin:0 auto;padding:28px 20px 64px}
.rev-card{background:#fff;border:1px solid #e2e8f0;border-radius:20px;padding:26px 28px;margin-bottom:20px;box-shadow:0 8px 24px rgba(15,23,42,.05)}
.rev-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
@media (max-width:740px){.rev-grid{grid-template-columns:1fr}}
.rev-score-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px}
@media (max-width:680px){.rev-score-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.rev-score-box{background:#faf6f0;border:1px solid #f2d7c3;border-radius:14px;padding:12px 14px}
.rev-score-box span{display:block;font-size:12px;font-weight:700;color:#64748b}
.rev-score-box strong{display:block;font-size:20px;font-weight:800;color:#e8501a;margin-top:2px}
.rev-score-box.is-total{background:#c2410c;border-color:#c2410c}.rev-score-box.is-total span,.rev-score-box.is-total strong{color:#fff}
.rev-video-wrap{position:relative;padding-bottom:56.25%;height:0;overflow:hidden;border-radius:16px;background:#0f172a;margin:16px 0}
.rev-video-wrap iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.rev-logistics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px}
@media (max-width:700px){.rev-logistics{grid-template-columns:1fr}}
.rev-log-item{background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px;padding:12px 14px}
.rev-log-item strong{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#c2410c;margin-bottom:4px}
.rev-log-item span{font-size:14px;line-height:1.55;color:#334155}
.rev-prose h2{margin:24px 0 8px;font-size:21px;font-weight:800;color:#0f172a}
.rev-prose p,.rev-prose li{font-size:15.2px;line-height:1.75;color:#334155}
.rev-prose ul{padding-left:20px;display:grid;gap:6px}
.rev-pill-row{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.rev-pill{display:inline-flex;align-items:center;gap:6px;padding:7px 13px;border-radius:999px;background:#ffefe4;border:1px solid #f2d7c3;color:#c2410c;font-size:12.5px;font-weight:700;text-decoration:none}
.rev-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:14px}
@media (max-width:640px){.rev-facts{grid-template-columns:1fr}}
.rev-fact{background:#faf6f0;border:1px solid #f2d7c3;border-radius:14px;padding:11px 14px}
.rev-fact.wide{grid-column:1/-1}
.rev-fact b{display:block;font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:#c2410c;margin-bottom:3px}
.rev-fact span{font-size:14.5px;line-height:1.55;color:#334155}
.rev-hero{width:100%;aspect-ratio:16/8;object-fit:cover;border-radius:18px;display:block;margin:0 0 16px;background:#eadfd3}
.rev-gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
@media (max-width:640px){.rev-gallery{grid-template-columns:repeat(2,minmax(0,1fr))}}
.rev-gallery img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:12px;display:block;background:#eadfd3}
.rev-credit{font-size:12px;color:#64748b;margin:8px 0 0}
.rev-stay-card{background:#fff;border:1px solid #e2e8f0;border-radius:18px;padding:18px 20px;display:flex;flex-direction:column;gap:8px;text-decoration:none;color:inherit}
.rev-stay-card:hover{border-color:#ff5d22}
.rev-photo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:18px}
.rev-photo-card{display:flex;flex-direction:column;background:#fff;border:1px solid #ece0d3;border-radius:20px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 8px 22px rgba(31,26,22,.06);transition:transform .15s ease,box-shadow .15s ease}
.rev-photo-card:hover{transform:translateY(-3px);box-shadow:0 14px 30px rgba(31,26,22,.12)}
.rev-photo-card .ph{position:relative;aspect-ratio:4/3;background:#f2e8dd center/cover no-repeat}
.rev-photo-card .ph img{width:100%;height:100%;object-fit:cover;display:block}
.rev-photo-card .sc{position:absolute;left:12px;bottom:12px;background:#e8501a;color:#fff;font-weight:900;font-size:15px;padding:5px 11px;border-radius:999px;box-shadow:0 4px 12px rgba(0,0,0,.25)}
.rev-photo-card .tx{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px}
.rev-photo-card .where{font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#c2410c}
.rev-photo-card strong{font-size:18px;color:#1f1a16;line-height:1.25}
.rev-photo-card .sum{font-size:14px;color:#5b524a;line-height:1.5;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.rev-photo-card .go{font-size:13.5px;font-weight:800;color:#e8501a;margin-top:2px}
.rev-wrap.wide{max-width:1180px}
</style>
"""


def parse_frontmatter(md_text: str) -> tuple[dict[str, Any], str]:
    """Minimal zero-dependency parser for our review Markdown frontmatter."""
    m = re.match(r"^---\s*\n([\s\S]*?)\n---\s*\n([\s\S]*)$", md_text)
    if not m:
        raise ValueError("Review Markdown missing --- frontmatter ---")
    raw_fm, body = m.group(1), m.group(2).strip()
    data: dict[str, Any] = {}
    cur_section: str | None = None
    for line in raw_fm.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.startswith("  - "):
            if cur_section is None:
                continue
            if not isinstance(data.get(cur_section), list):
                data[cur_section] = []
            val = line[4:].strip().strip('"').strip("'")
            data[cur_section].append(val)
        elif line.startswith("  ") and ":" in line:
            if cur_section is None:
                continue
            if not isinstance(data.get(cur_section), dict):
                data[cur_section] = {}
            k, v = line.strip().split(":", 1)
            v = v.strip().strip('"').strip("'")
            if v.lower() in ("null", "none", ""):
                data[cur_section][k.strip()] = None
            else:
                try:
                    data[cur_section][k.strip()] = float(v) if "." in v else int(v)
                except ValueError:
                    data[cur_section][k.strip()] = v
        elif ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if v == "":
                cur_section = k
                data[k] = {}
            else:
                cur_section = None
                data[k] = None if v.lower() in ("null", "none") else v
    return data, body


def md_to_html(md_body: str) -> str:
    """Convert headings, bullet lists, bold/italic, links, and paragraphs to HTML."""
    lines = md_body.splitlines()
    out: list[str] = []
    in_ul = False

    def inline_fmt(txt: str) -> str:
        s = html.escape(txt)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
        s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+|/[^)]+)\)", r'<a href="\2">\1</a>', s)
        return s

    for line in lines:
        s = line.strip()
        if not s:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            continue
        if s.startswith("## "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<h2>{inline_fmt(s[3:])}</h2>")
        elif s.startswith("### "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<h3>{inline_fmt(s[4:])}</h3>")
        elif s.startswith("- "):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline_fmt(s[2:])}</li>")
        else:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<p>{inline_fmt(s)}</p>")
    if in_ul:
        out.append("</ul>")
    return "\n".join(out)


def page_shell(title: str, desc: str, canonical: str, ld_json: str, body: str, depth: int = 1) -> str:
    prefix = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light only" />
  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg" />
  <link rel="icon" type="image/png" sizes="32x32" href="{prefix}assets/favicon-32.png" />
  <link rel="shortcut icon" href="{prefix}favicon.ico" />
  <link rel="apple-touch-icon" sizes="180x180" href="{prefix}assets/apple-touch-icon.png" />
  <meta name="google-adsense-account" content="ca-pub-4618281487216833" />
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4618281487216833" crossorigin="anonymous"></script>
  <script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
    (function () {{
        var script = document.createElement("script");
        script.async = 1;
        script.setAttribute("data-cmp-ab","2");
        script.src = 'https://emrld.ltd/NjA0NzQ3.js?t=604747';
        document.head.appendChild(script);
    }})();
  </script>
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}" />
  <link rel="canonical" href="{canonical}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{html.escape(title)}" />
  <meta property="og:description" content="{html.escape(desc)}" />
  <meta property="og:url" content="{canonical}" />
  <script type="application/ld+json">
  {ld_json}
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" media="print" onload="this.media='all'" />
  <noscript><link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet" /></noscript>
  <style>.site-header{{background:#ff5d22!important;}}</style>
  <link rel="stylesheet" href="{prefix}assets/styles.min.css?v=42" />
  {REVIEW_CSS}
  <script data-goatcounter="https://stayodds.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-K119RR6RC7"></script>
  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-K119RR6RC7');</script>
  <meta name="apple-itunes-app" content="app-id=6839838086" />
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{prefix}">
        <img class="brand-logo" src="{prefix}assets/logo.jpg" alt="The Uncharted Itinerary" width="44" height="44" />
        <span class="brand-text">
          <span class="brand-name">The Uncharted Itinerary</span>
          <span class="brand-sub">Luxury Stays &amp; Savvy Travel Guides</span>
        </span>
      </a>
      <nav class="nav-links" aria-label="Main site navigation">
        <a href="{prefix}">Home</a>
        <a href="{prefix}reviews/" class="active" aria-current="page">Hotel Reviews</a>
        <a href="{prefix}guides/">Guides</a>
        <a href="{STAYODDS_URL}/">StayOdds.</a>
        <a href="{STAYODDS_URL}/hotels/">Hotel Map</a>
        <a href="{prefix}about/">About</a>
        <a href="{prefix}faq/">FAQ</a>
        <a href="{prefix}contact/">Contact</a>
      </nav>
      <div class="header-actions">
        <a class="ui-app-btn" href="https://stayodds.com/app/"><img src="/assets/stayodds-key-icon-48.png?v=5" alt="" width="24" height="24" /><span>Get the <i>StayOdds </i>app</span></a>
        <a class="btn btn-primary" href="https://www.youtube.com/@TheUnchartedItinerary?sub_confirmation=1" target="_blank" rel="noopener noreferrer">Subscribe</a>
      </div>
    </div>
  </header>

  <main>
    {body}
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div>
          <div class="footer-brand">The Uncharted Itinerary</div>
          <p class="footer-muted">Honest, first-hand reviews of luxury resorts, boutique villas, flights, and travel gear around the world.</p>
        </div>
        <div class="footer-links">
          <a href="{HUB_URL}/">Latest Videos</a>
          <a href="{prefix}reviews/">Hotel Reviews</a>
          <a href="{prefix}guides/">Travel Guides</a>
          <a href="{STAYODDS_URL}/">StayOdds.</a>
          <a href="{STAYODDS_URL}/hotels/">Hotel Map &amp; Scores</a>
          <a href="{prefix}cameras/">Camera Reviews</a>
          <a href="{prefix}links/">Deals &amp; Gear</a>
          <a href="{prefix}about/">About</a>
          <a href="{prefix}faq/">FAQ</a>
          <a href="{prefix}contact/">Contact</a>
          <a href="{prefix}privacy/">Privacy Policy</a>
          <a href="{prefix}terms/">Terms of Use</a>
        </div>
      </div>
      <div class="footer-bottom">
        <span>&copy; <span id="yearNow"></span> The Uncharted Itinerary &amp; StayOdds.</span>
        <span>Disclosure: We use Google AdSense &amp; affiliate links that may earn a commission at no extra cost to you.</span>
      </div>
    </div>
  </footer>
  <script>document.getElementById('yearNow').textContent=new Date().getFullYear();</script>
</body>
</html>
"""


def _hotel_media(hid: str) -> tuple[str, list[str]]:
    """Hero photo (our card photo) and up to 6 gallery photos for a hotel id."""
    hero = ""
    try:
        for h in json.loads((ROOT / "data" / "stayodds-index.json").read_text(encoding="utf-8"))["hotels"]:
            if h.get("id") == hid:
                t = h.get("cardPhoto") or h.get("thumbnail") or ""
                if t and "placeholder" not in t:
                    hero = t if t.startswith("http") else "../../" + t.lstrip("/")
                break
    except Exception:  # noqa: BLE001
        pass
    gal: list[str] = []
    try:
        g = json.loads((ROOT / "data" / "hotel-gallery.json").read_text(encoding="utf-8"))
        entry = (g.get("matchedByName") or {}).get(hid) or (g.get("hotels") or {}).get(hid) or {}
        gal = [p.get("u") for p in entry.get("photos") or [] if p.get("u")][1:7]
    except Exception:  # noqa: BLE001
        pass
    return hero, gal


def site_scores(hid: str) -> dict[str, Any]:
    """Oliver's own scores for a hotel. stayodds-visited.json only lists a hotel once its film is attached in the
    database, which can be days after the film is out, so the full index is the second place to look."""
    for name in ("stayodds-visited.json", "stayodds-index.json"):
        try:
            for h in json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))["hotels"]:
                if h.get("id") == hid and h.get("scores"):
                    return h["scores"]
        except Exception:  # noqa: BLE001
            continue
    return {}


def total_score(own: dict[str, Any]) -> tuple[str, float, int] | None:
    """Our score is the TOTAL of the five parts, "24 / 25", as in StayOdds, never an average out of 5 (Oliver, 29 Dec 2026).
    A part we didn't score (no food at Aluka) takes its 5 points off the total too: "16 / 20"."""
    vals = [float(own[k]) for k in ("value", "rooms", "grounds", "food", "service") if own.get(k) is not None]
    return (f"{sum(vals):g} / {5 * len(vals)}", sum(vals), 5 * len(vals)) if vals else None


def build_post(md_path: Path) -> dict[str, Any]:
    raw = md_path.read_text(encoding="utf-8")
    if "[CONFIRM" in raw:
        raise RuntimeError(f"Refusing to publish {md_path.name}: unverified [CONFIRM ...] placeholder still present.")
    fm, body_md = parse_frontmatter(raw)
    slug = str(fm.get("slug") or md_path.stem).strip()
    hotel_name = str(fm.get("hotel_name") or slug).strip()
    stayodds_slug = str(fm.get("stayodds_slug") or slug).strip()
    dest = str(fm.get("destination") or "").strip()
    yt_id = str(fm.get("youtube_video_id") or "").strip()
    summary = str(fm.get("summary") or "").strip()
    pub_date = str(fm.get("published_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    upd_date = str(fm.get("updated_date") or pub_date)

    # Scores always come from Oliver's existing StayOdds scores on the website (never re-scored from the review)
    own_scores = site_scores(stayodds_slug)
    cat_map = [
        ("Value", "value"),
        ("Rooms", "rooms"),
        ("Facilities &amp; Resort Feel", "grounds"),
        ("Food", "food"),
        ("Service", "service"),
    ]
    score_boxes = []
    for label, key in cat_map:
        val = own_scores.get(key)
        if val is not None:
            fval = float(val)
            score_boxes.append(
                f'<div class="rev-score-box"><span>{label}</span><strong>{fval:g} / 5</strong></div>'
            )
    total = total_score(own_scores)
    if total:
        score_boxes.insert(0, f'<div class="rev-score-box is-total"><span>Our score</span><strong>{total[0]}</strong></div>')

    # map of the places the review mentions (frontmatter `places:` "Name | lat | lng"), same as the travel guides
    from build_guides import places_map  # local import: build_guides imports this module
    places_html = places_map(fm.get("places") or [], slug)

    logistics = fm.get("logistics") or {}
    log_items = []
    for lbl, key in [
        ("Transfer & Access", "transfer"),
        ("Beach Entry & Water Depth", "beach_and_water"),
        ("Wi-Fi & Connectivity", "wifi_and_work"),
        ("Best For", "best_for"),
        ("Skip If", "skip_if"),
    ]:
        if logistics.get(key):
            log_items.append(
                f'<div class="rev-log-item"><strong>{lbl}</strong><span>{html.escape(str(logistics[key]))}</span></div>'
            )

    pros_html = "".join(f"<li>{html.escape(str(x))}</li>" for x in (fm.get("pros") or []))
    cons_html = "".join(f"<li>{html.escape(str(x))}</li>" for x in (fm.get("cons") or []))

    video_block = ""
    if yt_id:
        video_block = (
            '<div class="rev-video-wrap">'
            f'<iframe src="https://www.youtube-nocookie.com/embed/{html.escape(yt_id)}" '
            f'title="{html.escape(hotel_name)} Video Review" loading="lazy" '
            'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>'
            "</div>"
        )

    hero, gal = _hotel_media(stayodds_slug)
    hero_block = f'<img class="rev-hero" src="{html.escape(hero)}" alt="{html.escape(hotel_name)}" loading="eager">' if hero else ""
    gallery_block = (
        '<section class="rev-card"><h2 style="margin:0 0 4px;font-size:20px;">Around the hotel</h2>'
        f'<div class="rev-gallery">{"".join(f"<img src=\"{html.escape(u)}\" alt=\"{html.escape(hotel_name)}\" loading=\"lazy\">" for u in gal)}</div>'
        '<p class="rev-credit">Photos: the hotel. Our own footage is in the video above.</p></section>'
    ) if gal else ""

    url = f"{HUB_URL}/reviews/{slug}/"
    stayodds_url = f"{STAYODDS_URL}/stayodds/{stayodds_slug}/"

    ld_obj: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Review",
        "headline": f"{hotel_name} Review — Honest First-Hand Stay",
        "description": summary,
        "datePublished": pub_date,
        "dateModified": upd_date,
        "author": {"@type": "Person", "name": "Oliver (The Uncharted Itinerary)"},
        "publisher": {"@type": "Organization", "name": "The Uncharted Itinerary", "url": f"{HUB_URL}/"},
        "itemReviewed": {"@type": "Hotel", "name": hotel_name, "url": stayodds_url},
        "url": url,
    }
    if total:
        ld_obj["reviewRating"] = {
            "@type": "Rating",
            "ratingValue": total[1],
            "bestRating": total[2],
            "worstRating": 0,
        }

    body_html = f"""
    <div class="rev-wrap">
      <div class="rev-card">
        <span class="faq-kicker is-orange">First-Hand Hotel Review &bull; {html.escape(dest)}</span>
        <h1 style="margin:6px 0 10px;font-size:clamp(26px,4vw,38px);line-height:1.18;">{html.escape(hotel_name)} Review</h1>
        <p style="font-size:15.5px;color:#475569;line-height:1.68;margin:0 0 14px;">{html.escape(summary)}</p>
        {hero_block}
        <div class="rev-facts">
          <div class="rev-fact"><b>When we stayed</b><span>{html.escape(str(fm.get("stay_dates") or ("Filmed for our " + pub_date[:4] + " video")))}{(" &middot; " + html.escape(str(fm.get("nights_stayed")))) if fm.get("nights_stayed") else ""}</span></div>
          <div class="rev-fact"><b>Who paid</b><span>{html.escape(str(fm.get("paid_or_hosted") or "Self-funded"))}</span></div>
          <div class="rev-fact wide"><b>Room &amp; booking</b><span>{html.escape(str(fm.get("room_booked") or "See the review"))}</span></div>
        </div>
        <div class="rev-pill-row">
          <a class="rev-pill" href="{stayodds_url}" target="_blank" rel="noopener">See the StayOdds % &amp; live prices &nearr;</a>
        </div>
        {video_block}
        {f'<div class="rev-score-grid">{"".join(score_boxes)}</div>' if score_boxes else ''}
      </div>

      {f'<section class="rev-card"><h2 style="margin:0 0 8px;font-size:20px;">Practical Stay Logistics</h2><div class="rev-logistics">{"".join(log_items)}</div></section>' if log_items else ''}

      {places_html}

      {gallery_block}

      {(f'<section class="rev-card rev-grid"><div><h2 style="margin:0 0 8px;font-size:18px;color:#15803d;">What We Loved</h2><ul>{pros_html}</ul></div><div><h2 style="margin:0 0 8px;font-size:18px;color:#b91c1c;">Honest Trade-Offs</h2><ul>{cons_html}</ul></div></section>') if (pros_html or cons_html) else ''}

      <article class="rev-card rev-prose">
        {md_to_html(body_md)}
        <p style="margin-top:24px;padding-top:16px;border-top:1px solid #e2e8f0;font-size:14px;">
          <strong>Compare {html.escape(hotel_name)}:</strong> View verified guest consensus, MICHELIN/Forbes awards, and nearby luxury alternatives on <a href="{stayodds_url}">StayOdds.com &nearr;</a> or browse <a href="../">all written reviews &rarr;</a>.
        </p>
      </article>
    </div>
"""
    out_dir = REVIEWS_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(
        page_shell(
            f"{hotel_name} Review — Honest First-Hand Stay | The Uncharted Itinerary",
            summary or f"Honest first-hand luxury hotel review of {hotel_name} in {dest}.",
            url,
            json.dumps(ld_obj, indent=2),
            body_html,
            depth=2,
        ),
        encoding="utf-8",
    )
    return {
        "slug": slug,
        "hotel_name": hotel_name,
        "destination": dest,
        "summary": summary,
        "published_date": pub_date,
        "score": total[0] if total else "",
        "stayodds_url": stayodds_url,
        # card photo for the /reviews/ index (one level up from the post page)
        "hero": (hero[3:] if hero.startswith("../../") else hero),
    }


def build_index(posts: list[dict[str, Any]]) -> None:
    """Build /reviews/index.html listing published long-form reviews + filmed first-hand stays."""
    hotels_data = json.loads((ROOT / "data" / "hotels.json").read_text(encoding="utf-8"))
    visited = [h for h in hotels_data.get("hotels", []) if h.get("visitedByUs")]

    published_cards = ""
    if posts:
        cards = []
        for p in sorted(posts, key=lambda x: x["published_date"], reverse=True):
            score = p["score"]
            img = (f'<img src="{html.escape(p["hero"])}" alt="{html.escape(p["hotel_name"])}" loading="lazy" decoding="async">'
                   if p.get("hero") else "")
            cards.append(
                f'<a class="rev-photo-card" href="./{html.escape(p["slug"])}/">'
                f'<div class="ph">{img}{f"<span class=sc>{score}</span>" if score else ""}</div>'
                f'<div class="tx"><span class="where">{html.escape(p["destination"])}</span>'
                f'<strong>{html.escape(p["hotel_name"])}</strong>'
                f'<span class="sum">{html.escape(p["summary"])}</span>'
                f'<span class="go">Read the review &rarr;</span></div>'
                "</a>"
            )
        published_cards = f'<section style="margin-bottom:28px"><div class="rev-photo-grid">{"".join(cards)}</div></section>'

    filmed_cards = []
    for h in visited[:18]:
        slug = h.get("id", "")
        name = h.get("name", "")
        loc = h.get("location") or h.get("country") or ""
        verdict = (h.get("verdict") or "").strip()
        if not name or not verdict:
            continue
        filmed_cards.append(
            f'<a class="rev-stay-card" href="{STAYODDS_URL}/stayodds/{html.escape(slug)}/">'
            f'<span style="font-size:12px;font-weight:700;color:#e8501a;">{html.escape(loc)} &bull; Filmed First-Hand Stay</span>'
            f'<strong style="font-size:17px;color:#0f172a;">{html.escape(name)}</strong>'
            f'<span style="font-size:13.8px;color:#475569;line-height:1.55;">{html.escape(verdict)}</span>'
            f'<span style="font-size:13px;font-weight:700;color:#c2410c;">View Full StayOdds Scorecard &amp; Video &nearr;</span>'
            "</a>"
        )

    body = f"""
    <div class="rev-wrap wide">
      <section style="padding:10px 2px 22px">
        <span class="faq-kicker is-orange">Hotel Reviews</span>
        <h1 style="margin:6px 0 10px;font-size:clamp(30px,4.6vw,48px);letter-spacing:-.02em;line-height:1.05;">We Stayed. Here&rsquo;s the Honest Verdict.</h1>
        <p style="font-size:16.5px;color:#5b524a;line-height:1.6;margin:0;max-width:720px;">Every hotel here is one we checked into and filmed ourselves. Each review scores the room, the grounds, the food, the service and the value, with the practical bits that matter: transfers, the beach, Wi-Fi and the honest trade-offs.</p>
      </section>
      {published_cards}
      <section class="rev-card">
        <h2 style="margin:0 0 6px;font-size:21px;">Filmed First-Hand Stays &amp; StayOdds Scorecards ({len(visited)} Properties)</h2>
        <p style="margin:0 0 16px;color:#475569;font-size:14.5px;line-height:1.6;">Explore our personally stayed luxury resorts below with real verdicts, video tours, and critic vs. guest scores on <a href="{STAYODDS_URL}/">StayOdds.com</a>. Full long-form written editions are added here as each transcript and stay log is published.</p>
        <div class="rev-grid">{"".join(filmed_cards)}</div>
      </section>
    </div>
"""
    ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "Written Luxury Hotel Reviews — The Uncharted Itinerary",
            "url": f"{HUB_URL}/reviews/",
            "publisher": {"@type": "Organization", "name": "The Uncharted Itinerary", "url": f"{HUB_URL}/"},
        },
        indent=2,
    )
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    (REVIEWS_DIR / "index.html").write_text(
        page_shell(
            "Hotel Reviews: We Stayed, Here\u2019s the Honest Verdict | The Uncharted Itinerary",
            "Honest, self-funded written luxury hotel reviews covering Value, Room, Facilities, Resort Feel, Food, Service & Communication, transfers, and real pros & cons.",
            f"{HUB_URL}/reviews/",
            ld,
            body,
            depth=1,
        ),
        encoding="utf-8",
    )


def update_sitemap(posts: list[dict[str, Any]]) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base_urls = [
        (f"{HUB_URL}/", "daily", "1.0"),
        (f"{HUB_URL}/reviews/", "weekly", "0.95"),
        (f"{HUB_URL}/cameras/", "monthly", "0.85"),
        (f"{HUB_URL}/links/", "weekly", "0.85"),
        (f"{HUB_URL}/about/", "monthly", "0.85"),
        (f"{HUB_URL}/faq/", "monthly", "0.85"),
        (f"{HUB_URL}/contact/", "monthly", "0.80"),
        (f"{HUB_URL}/privacy/", "monthly", "0.60"),
        (f"{HUB_URL}/terms/", "monthly", "0.60"),
    ]
    for p in posts:
        base_urls.append((f"{HUB_URL}/reviews/{p['slug']}/", "monthly", "0.90"))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, prio in base_urls:
        lines.append(
            f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        )
    lines.append("</urlset>\n")
    (ROOT / "sitemap.xml").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    posts: list[dict[str, Any]] = []
    for md_file in sorted(POSTS_DIR.glob("*.md")):
        posts.append(build_post(md_file))
    build_index(posts)
    update_sitemap(posts)
    print(f"Built /reviews/ hub + {len(posts)} written review page(s) and updated sitemap.xml")


if __name__ == "__main__":
    main()
