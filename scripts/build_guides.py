#!/usr/bin/env python3
"""Build long-form travel guides from guides/posts/*.md into guides/<slug>/index.html and a /guides/ hub.

Frontmatter: slug, title, summary, youtube_video_id, published_date, updated_date, kicker (e.g. "Bali travel guide").
Body: Markdown (same subset as the reviews). Written only from Oliver & Novi's own videos.
"""
from __future__ import annotations

import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_reviews import HUB_URL, md_to_html, page_shell, parse_frontmatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "guides"
POSTS = GUIDES / "posts"


# airports used in flight guides (lat, lng, name) for the route map
AIRPORTS = {
    "LHR": (51.4700, -0.4543, "London Heathrow"),
    "SIN": (1.3644, 103.9915, "Singapore Changi"),
    "DPS": (-8.7482, 115.1670, "Bali (Denpasar)"),
    "KUL": (2.7456, 101.7072, "Kuala Lumpur (KLIA)"),
    "SYD": (-33.9399, 151.1753, "Sydney"),
    "HNL": (21.3187, -157.9225, "Honolulu"),
    "SFO": (37.6213, -122.3790, "San Francisco"),
    "JED": (21.6796, 39.1565, "Jeddah"),
}


def _km(a: str, b: str) -> int:
    import math
    la, lo, _ = AIRPORTS[a]
    lb, lob, _ = AIRPORTS[b]
    la, lo, lb, lob = map(math.radians, (la, lo, lb, lob))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lob - lo) / 2) ** 2
    return round(6371 * 2 * math.asin(math.sqrt(h)))


def route_map(route: str, slug: str) -> str:
    """A route map (Leaflet + CARTO tiles, nothing hosted by us) with great-circle lines, plus the legs as text so
    the route reads without scripts. route = "SIN-DPS" or "DPS-SYD-HNL-SFO-LHR"."""
    codes = [c.strip().upper() for c in route.split("-") if c.strip().upper() in AIRPORTS]
    if len(codes) < 2:
        return ""
    legs = "".join(
        f"<li><b>{html.escape(AIRPORTS[a][2])} ({a}) &rarr; {html.escape(AIRPORTS[b][2])} ({b})</b>: about {_km(a, b):,} km "
        f"({round(_km(a, b) * 0.621371):,} miles)</li>"
        for a, b in zip(codes, codes[1:])
    )
    pts = json.dumps([[AIRPORTS[c][0], AIRPORTS[c][1], AIRPORTS[c][2], c] for c in codes])
    mid = f"gmap-{html.escape(slug)}"
    return f"""
      <section class="rev-card">
        <h2 style="margin:0 0 10px;font-size:20px;">The route</h2>
        <div id="{mid}" style="height:340px;border-radius:16px;overflow:hidden;background:#dfe9f0" role="img" aria-label="Route map"></div>
        <ul style="margin:12px 0 0;padding-left:20px;color:#334155;font-size:14.5px;line-height:1.65">{legs}</ul>
        <p class="rev-credit">Distances are straight-line (great-circle) between the airports. Map: &copy; OpenStreetMap contributors, &copy; CARTO.</p>
      </section>
      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
      <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" defer></script>
      <script>
      addEventListener("load", function () {{
        if (!window.L) return;
        var p = {pts}, R = Math.PI / 180, all = [];
        // unwrap longitudes so a route across the Pacific draws as one line
        for (var i = 1; i < p.length; i++) {{ while (p[i][1] - p[i - 1][1] > 180) p[i][1] -= 360; while (p[i][1] - p[i - 1][1] < -180) p[i][1] += 360; }}
        function arc(a, b) {{
          var la1 = a[0] * R, lo1 = a[1] * R, la2 = b[0] * R, lo2 = b[1] * R, out = [];
          var d = 2 * Math.asin(Math.sqrt(Math.pow(Math.sin((la2 - la1) / 2), 2) + Math.cos(la1) * Math.cos(la2) * Math.pow(Math.sin((lo2 - lo1) / 2), 2)));
          for (var t = 0; t <= 1.0001; t += 1 / 48) {{
            var A = Math.sin((1 - t) * d) / Math.sin(d), B = Math.sin(t * d) / Math.sin(d);
            var x = A * Math.cos(la1) * Math.cos(lo1) + B * Math.cos(la2) * Math.cos(lo2), y = A * Math.cos(la1) * Math.sin(lo1) + B * Math.cos(la2) * Math.sin(lo2), z = A * Math.sin(la1) + B * Math.sin(la2);
            var lo = Math.atan2(y, x) / R; while (lo - a[1] > 180) lo -= 360; while (lo - a[1] < -180) lo += 360;
            out.push([Math.atan2(z, Math.sqrt(x * x + y * y)) / R, lo]);
          }}
          return out;
        }}
        var m = L.map("{mid}", {{ scrollWheelZoom: false, worldCopyJump: true }});
        L.tileLayer("{TILE}", {{ maxZoom: 10 }}).addTo(m);
        for (var j = 1; j < p.length; j++) {{ var seg = arc(p[j - 1], p[j]); all = all.concat(seg); L.polyline(seg, {{ color: "#E8501A", weight: 3, dashArray: "6 6" }}).addTo(m); }}
        p.forEach(function (q) {{ L.circleMarker([q[0], q[1]], {{ radius: 6, color: "#fff", weight: 2, fillColor: "#141210", fillOpacity: 1 }}).addTo(m).bindTooltip(q[3] + " · " + q[2], {{ permanent: true, direction: "top", offset: [0, -6] }}); }});
        m.fitBounds(L.latLngBounds(all), {{ padding: [30, 30] }});
      }});
      </script>"""


TILE = "https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=cb1_5db3_1_c3957b21042bb79553569521"


def guide_photo(slug: str) -> dict:
    try:
        return (json.loads((ROOT / "data" / "guide-photos.json").read_text(encoding="utf-8")).get("guides") or {}).get(slug) or {}
    except Exception:  # noqa: BLE001
        return {}


def places_map(places: list, slug: str) -> str:
    """Numbered pins for the places a guide visits ("Name | lat | lng" in the frontmatter), listed as text too."""
    pts = []
    for row in places or []:
        parts = [x.strip() for x in str(row).split("|")]
        if len(parts) == 3:
            try:
                pts.append([float(parts[1]), float(parts[2]), parts[0]])
            except ValueError:
                pass
    if len(pts) < 2:
        return ""
    items = "".join(f"<li>{html.escape(n)}</li>" for _, _, n in pts)
    mid = f"pmap-{html.escape(slug)}"
    data = json.dumps(pts, ensure_ascii=False)
    return f"""
      <section class="rev-card">
        <h2 style="margin:0 0 10px;font-size:20px;">Map of the places in this guide</h2>
        <div id="{mid}" style="height:380px;border-radius:16px;overflow:hidden;background:#dfe9f0" role="img" aria-label="Map of the places in this guide"></div>
        <ol style="margin:12px 0 0;padding-left:22px;color:#334155;font-size:14.5px;line-height:1.7;columns:2 240px;column-gap:28px">{items}</ol>
        <p class="rev-credit">Pins show roughly where each place is. Map: &copy; OpenStreetMap contributors, &copy; CARTO.</p>
      </section>
      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
      <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" defer></script>
      <script>
      addEventListener("load", function () {{
        if (!window.L) return;
        var p = {data};
        var m = L.map("{mid}", {{ scrollWheelZoom: false }});
        L.tileLayer("{TILE}".replace("{{z}}", "{{z}}"), {{ maxZoom: 16 }}).addTo(m);
        p.forEach(function (q, i) {{
          L.marker([q[0], q[1]], {{ icon: L.divIcon({{ className: "", iconSize: [26, 26], iconAnchor: [13, 13],
            html: '<div style="width:26px;height:26px;border-radius:50%;background:#E8501A;color:#fff;font:800 12px/26px Poppins,sans-serif;text-align:center;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.3)">' + (i + 1) + '</div>' }}) }})
            .addTo(m).bindTooltip((i + 1) + ". " + q[2], {{ direction: "top", offset: [0, -12] }});
        }});
        m.fitBounds(L.latLngBounds(p.map(function (q) {{ return [q[0], q[1]]; }})), {{ padding: [34, 34] }});
      }});
      </script>"""


def build_post(md: Path) -> dict:
    fm, body = parse_frontmatter(md.read_text(encoding="utf-8"))
    slug = str(fm.get("slug") or md.stem)
    title = str(fm.get("title") or slug)
    summary = str(fm.get("summary") or "")
    kicker = str(fm.get("kicker") or "Travel guide")
    yt = str(fm.get("youtube_video_id") or "")
    pub = str(fm.get("published_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    upd = str(fm.get("updated_date") or pub)
    url = f"{HUB_URL}/guides/{slug}/"
    video = (
        f'<div class="rev-video-wrap"><iframe src="https://www.youtube-nocookie.com/embed/{html.escape(yt)}" '
        f'title="{html.escape(title)}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; '
        'gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
        if yt else ""
    )
    ph = guide_photo(slug)
    photo_html = (
        f'<img class="rev-hero" src="{html.escape(ph["url"])}" alt="{html.escape(ph["credit"].split(". Photo:")[0])}" '
        f'width="1280" height="640" loading="eager" decoding="async">'
        f'<p class="rev-credit" style="margin:-8px 0 14px"><a href="{html.escape(ph.get("page") or ph["url"])}" target="_blank" rel="noopener">{html.escape(ph["credit"])}</a></p>'
        if ph.get("url") else ""
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "description": summary,
        "datePublished": pub,
        "dateModified": upd,
        "author": {"@type": "Person", "name": "Oliver (The Uncharted Itinerary)"},
        "publisher": {"@type": "Organization", "name": "The Uncharted Itinerary", "url": f"{HUB_URL}/"},
        "url": url,
    }
    body_html = f"""
    <div class="rev-wrap">
      <div class="rev-card">
        <span class="faq-kicker is-orange">{html.escape(kicker)}</span>
        <h1 style="margin:6px 0 10px;font-size:clamp(26px,4vw,38px);line-height:1.18;">{html.escape(title)}</h1>
        <p style="font-size:15.5px;color:#475569;line-height:1.68;margin:0 0 14px;">{html.escape(summary)}</p>
        {photo_html}
        {video}
      </div>
      {route_map(str(fm.get("route") or ""), slug)}
      {places_map(fm.get("places") or [], slug)}
      <article class="rev-card rev-prose">
        {md_to_html(body)}
        <p style="margin-top:24px;padding-top:16px;border-top:1px solid #e2e8f0;font-size:14px;">
          More from us: <a href="../">all travel guides &rarr;</a> &middot; <a href="../../reviews/">written hotel reviews &rarr;</a>
        </p>
      </article>
    </div>
"""
    out = GUIDES / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        page_shell(f"{title} | The Uncharted Itinerary", summary, url, json.dumps(ld, indent=2), body_html, depth=2),
        encoding="utf-8",
    )
    return {"slug": slug, "title": title, "summary": summary, "kicker": kicker, "pub": pub}


def build_index(posts: list[dict]) -> None:
    cards = "".join(
        f'<a class="rev-stay-card" href="{html.escape(p["slug"])}/"><span style="font-size:12px;font-weight:800;color:#c2410c;">'
        f'{html.escape(p["kicker"])}</span><strong style="font-size:17px;">{html.escape(p["title"])}</strong>'
        f'<span style="font-size:14px;color:#475569;line-height:1.55;">{html.escape(p["summary"])}</span></a>'
        for p in sorted(posts, key=lambda x: x["pub"], reverse=True)
    )
    body = f"""
    <div class="rev-wrap">
      <div class="rev-card">
        <span class="faq-kicker is-orange">Travel guides</span>
        <h1 style="margin:6px 0 10px;font-size:clamp(26px,4vw,38px);">Travel Guides From Our Own Trips</h1>
        <p style="font-size:15.5px;color:#475569;line-height:1.68;margin:0;">Practical, first-hand guides from the places we've filmed: islands, day trips, flights and city stopovers, with real costs and honest tips.</p>
      </div>
      <section class="rev-card"><div class="rev-grid">{cards}</div></section>
    </div>
"""
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Travel Guides", "url": f"{HUB_URL}/guides/"}
    (GUIDES / "index.html").write_text(
        page_shell("Travel Guides From Our Own Trips | The Uncharted Itinerary",
                   "First-hand travel guides from The Uncharted Itinerary's own trips.",
                   f"{HUB_URL}/guides/", json.dumps(ld), body, depth=1),
        encoding="utf-8",
    )


def main() -> None:
    posts = [build_post(p) for p in sorted(POSTS.glob("*.md"))]
    build_index(posts)
    print(f"Built /guides/ hub + {len(posts)} guide(s)")


if __name__ == "__main__":
    main()
