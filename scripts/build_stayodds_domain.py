#!/usr/bin/env python3
"""
Build the standalone https://stayodds.com static site bundle into .stayodds-dist/
directly from the single-source-of-truth files in uncharted-itinerary-live.

IMPORTANT:
- Strictly READ-ONLY on uncharted-itinerary-live's live site files (never modifies
  uncharteditinerary.com pages, assets, or sitemap.xml).
- Rewrites StayOdds routes (/ comparator root, /compare/ alias, /hotels/, /brands/,
  /stayodds/<slug>/, /destinations/<slug>/) with:
    * https://stayodds.com canonicals, OG URLs, JSON-LD, robots.txt & sitemap.xml
    * Root-absolute /assets/ and /data/ paths (safe at every route depth)
    * Seamless cross-domain nav: StayOdds tabs stay on stayodds.com, Hub tabs
      (Videos, Cameras, Deals & Gear, About, FAQ, Contact, Privacy) link directly
      to https://uncharteditinerary.com/...
    * Automatic ?import_saved= shortlist migration support for zero-loss cutover.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_TEMPLATES = ROOT / "stayodds-src"
DIST = ROOT / ".stayodds-dist"
HUB_URL = "https://uncharteditinerary.com"
STAYODDS_URL = "https://stayodds.com"
STAYODDS_GA4_ID = "G-NR74H0P96J"

STAYODDS_GA4_SNIPPET = f"""  <!-- Google tag (gtag.js) — StayOdds.com -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={STAYODDS_GA4_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{STAYODDS_GA4_ID}');
  </script>"""

# Travelpayouts project whose Drive script runs on every stayodds.com page (name -> (script code, project id)).
# Booking.com, Trip.com, Agoda, Expedia, Viator and GetYourGuide are only approved for the "live" project; the
# "stayodds" project was declined for traffic, so Drive earns nothing from those programs under its own code.
# To go back to the stayodds project's own code, set TP_DRIVE_PROJECT = "stayodds".
TP_PROJECTS = {
    "live": ("NjA0NzQ3", 604747),
    "stayodds": ("NjA2MTYz", 606163),
}
TP_DRIVE_PROJECT = "live"

_DRIVE_TEMPLATE = """  <script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
    (function () {
        var script = document.createElement("script");
        script.async = 1;
        script.setAttribute("data-cmp-ab","2");
        script.src = 'https://emrld.ltd/__CODE__.js?t=__ID__';
        document.head.appendChild(script);
    })();
  </script>"""
_TP_CODE, _TP_ID = TP_PROJECTS[TP_DRIVE_PROJECT]
STAYODDS_DRIVE_SNIPPET = _DRIVE_TEMPLATE.replace("__CODE__", _TP_CODE).replace("__ID__", str(_TP_ID))
# Same affiliate wrapping as the apps (lib/affiliate.ts): partner booking links become tp.media tracked links
# on click, even when an ad blocker stops Drive's Switch Links. Patterns from data/travelpayouts-programs.json.
STAYODDS_DRIVE_SNIPPET += """
  <script>
    (function () {
      var M = "809581", T = "604747", P = [
        [/(^|\\.)booking\\.com$/, "2076", "84"], [/(^|\\.)agoda\\.com$/, "2854", "104"],
        [/(^|\\.)hotels\\.com$/, "9123", "637"], [/(^|\\.)expedia\\.[a-z.]+$/, "8645", "594"],
        [/(^|\\.)trip\\.com$/, "8980", "121"], [/(^|\\.)klook\\.com$/, "4110", "137"],
        [/(^|\\.)getyourguide\\.[a-z.]+$/, "3965", "108"], [/(^|\\.)airalo\\.com$/, "8310", "541"],
        [/(^|\\.)kiwitaxi\\.[a-z.]+$/, "647", "1"],
        [/(^|\\.)aviasales\\.com$/, "4114", "100"],
        [/(^|\\.)airhelp\\.com$/, "9139", "120"],
        [/(^|\\.)compensair\\.com$/, "4129", "86"],
        [/(^|\\.)viator\\.com$/, "1922", "47"],
        [/(^|\\.)tiqets\\.com$/, "2074", "89"],
        [/(^|\\.)tripadvisor\\.[a-z.]+$/, "4456", "149"],
        [/(^|\\.)yesim\\.(app|tech)$/, "5998", "224"],
        [/(^|\\.)welcomepickups\\.com$/, "8919", "627"],
        [/(^|\\.)gettransfer\\.com$/, "4439", "147"],
        [/(^|\\.)discovercars\\.com$/, "3555", "117"],
        [/(^|\\.)localrent\\.com$/, "2043", "87"],
        [/(^|\\.)economybookings\\.com$/, "2018", "10"],
        [/(^|\\.)omio\\.[a-z.]+$/, "2078", "91"],
        [/(^|\\.)12go\\.(asia|com)$/, "1764", "44"],
        [/(^|\\.)kiwi\\.com$/, "4136", "111"],
        [/(^|\\.)radicalstorage\\.com$/, "5867", "209"],
        [/(^|\\.)hostelworld\\.com$/, "3518", "93"],
        [/(^|\\.)vrbo\\.com$/, "4398", "145"],
        [/(^|\\.)wegotrip\\.com$/, "4487", "150"],
        [/(^|\\.)gocity\\.com$/, "1942", "62"],
        [/(^|\\.)traveloka\\.com$/, "9048", "632"]];
      document.addEventListener("click", function (e) {
        var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
        if (!a || !/^https?:/i.test(a.href)) return;
        var h = a.hostname.toLowerCase();
        if (/(^|\\.)tpx\\.lu$/.test(h)) return; // tracked already
        for (var i = 0; i < P.length; i++) if (P[i][0].test(h)) {
          a.href = "https://tp.media/r?marker=" + M + "&trs=" + T + "&p=" + P[i][1] + "&campaign_id=" + P[i][2] + "&u=" + encodeURIComponent(a.href);
          return;
        }
      }, true);
    })();
  </script>"""

EMRLD_SCRIPT_RE = re.compile(
    r'<script\b[^>]*>(?:(?!</script>)[\s\S])*?emrld\.ltd/(?:(?!</script>)[\s\S])*?</script>',
    re.IGNORECASE,
)


def with_i18n(html: str) -> str:
    """Pages copied as they are (guide, app, join) still need the language script, or they stay English in every
    language even though their translations exist (Oliver, 6 Dec 2026)."""
    if "stayodds-i18n.js" not in html and "</head>" in html:
        html = html.replace("</head>", '  <script src="/assets/stayodds-i18n.js?v=10" defer></script>\n</head>', 1)
    return html


# Links to other sites open in a new tab (Oliver, 11 Dec 2026: "I don't want them pulling anyone away from the
# website"). Static <a> tags get target="_blank" in the HTML itself; the small script catches links that pages add
# later with JavaScript (rate buttons, booking links, cards drawn from data).
_SAME_SITE_HOSTS = ("stayodds.com", "www.stayodds.com")
_NEW_TAB_SCRIPT = (
    '<script id="so-new-tab">(function(){var H=location.hostname;function ext(a){try{var u=new URL(a.href,location.href);'
    'return(u.protocol==="http:"||u.protocol==="https:")&&u.hostname!==H&&u.hostname!=="www."+H&&"www."+u.hostname!==H}catch(e){return false}}'
    'function mark(a){if(a.hasAttribute("download")||a.getAttribute("target"))return;if(ext(a)){a.target="_blank";'
    'var r=(a.getAttribute("rel")||"");if(!/noopener/.test(r))a.setAttribute("rel",(r+" noopener").trim())}}'
    'document.addEventListener("click",function(e){var a=e.target&&e.target.closest?e.target.closest("a[href]"):null;'
    'if(a&&a.getAttribute("target")!=="_blank"&&!a.hasAttribute("download")&&ext(a)){a.target="_blank";'
    'var r=(a.getAttribute("rel")||"");if(!/noopener/.test(r))a.setAttribute("rel",(r+" noopener").trim())}},true);'
    'document.addEventListener("DOMContentLoaded",function(){document.querySelectorAll("a[href]").forEach(mark)})})();</script>'
)
_A_TAG = re.compile(r"<a\b[^>]*>", re.I)


def external_links_new_tab(html: str) -> str:
    def fix(m: re.Match) -> str:
        tag = m.group(0)
        hm = re.search(r'\bhref\s*=\s*"(https?://[^"]+)"', tag, re.I)
        if not hm or re.search(r"\btarget\s*=", tag, re.I) or re.search(r"\bdownload\b", tag, re.I):
            return tag
        host = re.sub(r"^https?://", "", hm.group(1), flags=re.I).split("/")[0].split("?")[0].split("#")[0].split(":")[0].lower()
        if host in _SAME_SITE_HOSTS:
            return tag
        rel = re.search(r'\brel\s*=\s*"([^"]*)"', tag, re.I)
        if rel:
            if "noopener" not in rel.group(1):
                tag = tag[: rel.start(1)] + (rel.group(1) + " noopener").strip() + tag[rel.end(1):]
            return tag[:-1].rstrip("/").rstrip() + ' target="_blank">' if not tag.endswith("/>") else tag[:-2] + ' target="_blank" />'
        return tag[:-1].rstrip() + ' target="_blank" rel="noopener">'
    # only touch the page body (not <link>/<meta> in the head, which aren't <a> tags anyway)
    out = _A_TAG.sub(fix, html)
    if "so-new-tab" not in out:
        out = out.replace("</body>", _NEW_TAB_SCRIPT + "\n</body>", 1)
    return out


def with_price_year(html: str, slug: str, year: dict) -> str:
    """The app's "A year of prices" chart above the dates (Oliver, 26 Dec 2026). Each page carries only its own hotel's
    year, so a visitor never downloads the whole file. Drawn by assets/stayodds-price-year.js."""
    weeks = (year.get("h") or {}).get(slug, "")
    spot = '<section class="so2-dates" id="so2-dates"'
    if len(weeks) < 104 or spot not in html or 'id="soYear"' in html:
        return html
    perks = (year.get("p") or {}).get(slug, "")
    extra = f' data-pd="{" ".join(year.get("pd") or [])}" data-p="{perks}"' if perks else ""
    html = html.replace(spot, f'<section id="soYear" aria-label="A year of prices" data-from="{year["from"]}" data-y="{weeks[:104]}"{extra}></section>\n          {spot}', 1)
    return html.replace("</body>", '  <script src="/assets/stayodds-price-year.js?v=6" defer></script>\n</body>', 1)


_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def good_months(label: str, high: list, rain: list) -> list:
    """The months we call best for this place, without any the records show to be very wet (0 = January). The same rule as
    goodMonths and monthsFromLabel in the app (lib/climateMath.ts, lib/insights.ts)."""
    if re.search("year-round", label, re.I):
        best = set(range(12))
    else:
        best = set()
        for a, b in re.findall(r"([A-Z][a-z]{2})\s*[–-]\s*([A-Z][a-z]{2})", label):
            if a.lower() in _MONTHS and b.lower() in _MONTHS:
                k, end = _MONTHS.index(a.lower()), _MONTHS.index(b.lower())
                best.add(k)
                while k != end:
                    k = (k + 1) % 12
                    best.add(k)
        best = best or {2, 3, 4, 8, 9, 10}
    mid = sorted(rain)[6]
    return [m for m in sorted(best) if not (rain[m] > 150 and rain[m] > mid * 1.5 and high[m] > 8)]


def with_weather_year(html: str, hotel: dict, climate: dict) -> str:
    """The app's "Weather through the year" under the year of prices (Oliver, 26 Dec 2026). Only this hotel's own
    figures: highs, rain and, by the sea, its temperature. Drawn by assets/stayodds-weather-year.js, which has to run before the price chart's script."""
    row = climate.get(hotel["id"])
    spot = '<section class="so2-dates" id="so2-dates"'
    if not row or spot not in html or 'id="soWx"' in html:
        return html
    from build_stayodds_site import get_best_months_py

    nums = lambda v: ",".join(map(str, v))  # noqa: E731
    best = nums(good_months(get_best_months_py(hotel)[0], *row[:2]))
    sea = f' data-s="{nums(row[2])}"' if len(row) > 2 else ""
    html = html.replace(spot, f'<section id="soWx" aria-label="Weather through the year" data-t="{nums(row[0])}" data-r="{nums(row[1])}" data-b="{best}"{sea}></section>\n          {spot}', 1)
    script = '  <script src="/assets/stayodds-weather-year.js?v=3" defer></script>\n'
    price = '  <script src="/assets/stayodds-price-year.js'
    return html.replace(price, script + price, 1) if price in html else html.replace("</body>", script + "</body>", 1)


def rewrite_html_for_stayodds(html: str, page_kind: str) -> str:
    """
    Transform a StayOdds HTML page into its standalone stayodds.com counterpart.
    page_kind: 'root_compare' | 'hotels' | 'brands' | 'detail' | 'destination'
    """
    # 1. Canonical / OG / JSON-LD domain swaps for StayOdds routes
    html = html.replace(f"{HUB_URL}/compare/", f"{STAYODDS_URL}/")
    html = html.replace(f"{HUB_URL}/hotels/", f"{STAYODDS_URL}/hotels/")
    html = html.replace(f"{HUB_URL}/brands/", f"{STAYODDS_URL}/brands/")
    html = html.replace(f"{HUB_URL}/stayodds/", f"{STAYODDS_URL}/stayodds/")
    html = html.replace(f"{HUB_URL}/destinations/", f"{STAYODDS_URL}/destinations/")
    html = html.replace(f"{HUB_URL}/assets/", f"{STAYODDS_URL}/assets/")
    html = html.replace("stayodds_v5_og_hero_1200x630.png", "stayodds_v7_hotel_flight_tracker_1200x630.jpg")
    html = html.replace("stayodds_v3_bright_og_hero_1200x630.png", "stayodds_v7_hotel_flight_tracker_1200x630.jpg")
    html = html.replace("stayodds_v4_bright_og_hero_1200x630.png", "stayodds_v7_hotel_flight_tracker_1200x630.jpg")

    # languages: one small script + per-language JSON, no per-language page copies
    if ("so2-details-jump" in html or "so2-share-pills" in html) and "stayodds-hotel-tabs.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="/assets/stayodds-hotel-tabs.js?v=8" defer></script>\n</body>', 1)
    if 'id="guest-rank"' in html and "stayodds-rank-list.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="/assets/stayodds-rank-list.js?v=1" defer></script>\n</body>', 1)
    if "so2-photos" in html and "stayodds-photo-viewer.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="/assets/stayodds-photo-viewer.js?v=3" defer></script>\n</body>', 1)
    if 'id="soAround"' in html and "stayodds-around.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script type="module" src="/assets/stayodds-around.js?v=2"></script>\n</body>', 1)
    if "stayodds-bands.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="/assets/stayodds-bands.js?v=1" defer></script>\n</body>', 1)
    if "stayodds-trip-nav.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="/assets/stayodds-trip-nav.js?v=4" defer></script>\n</body>', 1)
    if "stayodds-light.css" not in html and "</head>" in html:
        html = html.replace("</head>", '  <link rel="stylesheet" href="/assets/stayodds-light.css?v=37" />\n</head>', 1)
    if "stayodds-i18n.js" not in html and "</head>" in html:
        html = html.replace("</head>", '  <script src="/assets/stayodds-i18n.js?v=10" defer></script>\n</head>', 1)
    # 2. Root-absolute assets, favicons, data preloads & banner CSS vars
    html = re.sub(r'((?:href|src)=["\'])(?:\.\./)+assets/', r'\1/assets/', html)
    html = re.sub(r'((?:href|src)=["\'])(?:\.\./)+data/', r'\1/data/', html)
    html = re.sub(r'((?:href|src)=["\'])(?:\.\./)+favicon\.ico(?:\?v=\d+)?', r'\1/favicon.ico?v=5', html)
    # stayodds.com has its own Sun & Key icons (the Uncharted Itinerary site keeps its own)
    html = re.sub(r'/assets/favicon\.svg(\?v=\d+)?', '/assets/stayodds-favicon.svg?v=5', html)
    html = re.sub(r'/assets/favicon-32\.png(\?v=\d+)?', '/assets/stayodds-favicon-32.png?v=5', html)
    html = re.sub(r'/assets/apple-touch-icon\.png(\?v=\d+)?', '/assets/stayodds-apple-touch-icon.png?v=5', html)
    # Google shows the site icon in search results and keeps its own copy for weeks; give it the key at sizes it
    # prefers (multiples of 48 px) under new names, so it fetches the current logo rather than the old "SO." badge
    if "stayodds-key-icon-48.png" not in html and "</head>" in html:
        html = html.replace(
            "</head>",
            '  <link rel="icon" type="image/png" sizes="48x48" href="/assets/stayodds-key-icon-48.png?v=5" />\n'
            '  <link rel="icon" type="image/png" sizes="96x96" href="/assets/stayodds-key-icon-96.png?v=5" />\n'
            '  <link rel="icon" type="image/png" sizes="192x192" href="/assets/stayodds-key-icon-192.png?v=5" />\n</head>',
            1,
        )
    html = re.sub(r"url\(['\"]?(?:\.\./)+assets/", "url('/assets/", html)
    html = re.sub(r'data-hero-base=["\'](?:\.\./)+assets/', 'data-hero-base="/assets/', html)
    html = html.replace('import("../../assets/stayodds-share-card.js', 'import("/assets/stayodds-share-card.js')
    html = re.sub(r'styles\.min\.css\?v=\d+', 'styles.min.css?v=48', html)

    # 3. Cross-domain navigation links to The Uncharted Itinerary Hub
    for hub_section in ("cameras", "links", "faq", "reviews"):
        html = re.sub(
            rf'href=["\'](?:\.\./)+{hub_section}/["\']',
            f'href="{HUB_URL}/{hub_section}/"',
            html,
        )
    # First-party StayOdds trust & methodology pages stay on stayodds.com
    for trust_section in ("about", "methodology", "contact", "privacy", "terms"):
        html = re.sub(
            rf'href=["\'](?:(?:\.\./)+|{re.escape(HUB_URL)}/){trust_section}/["\']',
            f'href="/{trust_section}/"',
            html,
        )
    # Ensure every stayodds.com footer links to /methodology/ and /terms/ locally
    if 'href="/privacy/"' in html and 'href="/methodology/"' not in html[max(html.find("<footer"), 0):]:
        cut = max(html.find("<footer"), 0)
        html = html[:cut] + html[cut:].replace(
            '<a href="/privacy/">Privacy Policy</a>',
            '<a href="/methodology/">Methodology</a>\n          <a href="/privacy/">Privacy Policy</a>\n          <a href="/terms/">Terms of Use</a>',
            1,
        )
    # Relative links pointing back to the Hub home ("../" or "../../")
    html = re.sub(r'href=["\'](?:\.\./)+["\']', f'href="{HUB_URL}/"', html)

    # 4. StayOdds internal links -> clean root-absolute paths
    html = re.sub(r'href=["\'](?:\.\./)+compare/\?', 'href="/?', html)
    html = re.sub(r'href=["\'](?:\.\./)+compare/["\']', 'href="/"', html)
    html = re.sub(r'href=["\'](?:\.\./)+hotels/', 'href="/hotels/', html)
    html = re.sub(r'href=["\'](?:\.\./)+brands/', 'href="/brands/', html)
    html = re.sub(r'href=["\'](?:\.\./)+insights/', 'href="/insights/', html)
    html = re.sub(r'href=["\'](?:\.\./)+holidays/', 'href="/holidays/', html)
    html = re.sub(r'href=["\'](?:\.\./)+stayodds/', 'href="/stayodds/', html)
    html = re.sub(r'href=["\'](?:\.\./)+destinations/', 'href="/destinations/', html)
    html = re.sub(r'href=["\'](?:\.\./)+lists/', 'href="/lists/', html)
    html = re.sub(r'href=["\'](?:\.\./)+collections/', 'href="/collections/', html)
    html = re.sub(r'href=["\'](?:\.\./)+trips/', 'href="/trips/', html)

    # On root_compare (/index.html), replace "./" self-links with "/"
    if page_kind == "root_compare":
        html = html.replace('href="./"', 'href="/"')
        html = html.replace('href="./?', 'href="/?')

    # On detail pages (/stayodds/<slug>/), update inline breadcrumb JS routes too
    if page_kind == "detail":
        html = html.replace('"../../hotels/"', '"/hotels/"')
        html = html.replace('"../../hotels/?region="', '"/hotels/?region="')
        html = html.replace('"../../compare/?region="', '"/?region="')
        html = html.replace('"../../compare/?embed=1"', '"/?embed=1"')
        html = html.replace('href="../', 'href="/stayodds/')
        html = html.replace('href="../../compare/"', 'href="/"')

    # On destination pages (/destinations/<slug>/), fix sibling guide links & compare links
    if page_kind == "destination":
        html = re.sub(r'href="\.\./([a-z0-9-]+)/"', r'href="/destinations/\1/"', html)

    # 5. Swap Travelpayouts Drive/Emerald script to the project chosen by TP_DRIVE_PROJECT (the approved "live" one)
    if EMRLD_SCRIPT_RE.search(html):
        html = EMRLD_SCRIPT_RE.sub(lambda _m: STAYODDS_DRIVE_SNIPPET.strip(), html, count=1)
    elif "</head>" in html:
        html = html.replace("</head>", f"{STAYODDS_DRIVE_SNIPPET}\n</head>", 1)

    # 6. Inject StayOdds.com Google Analytics 4 tag (G-NR74H0P96J)
    if STAYODDS_GA4_ID not in html and "</head>" in html:
        html = html.replace("</head>", f"{STAYODDS_GA4_SNIPPET}\n</head>", 1)

    return html


def rewrite_js_for_stayodds(assets_dir: Path) -> None:
    """Rewrite relative paths & share URLs inside .stayodds-dist/assets/*.js."""
    # 1. compare.js
    cmp_path = assets_dir / "compare.js"
    cmp = cmp_path.read_text(encoding="utf-8")
    cmp = cmp.replace('`../stayodds/${encodeURIComponent(h.id)}/?embed=1`', '`/stayodds/${encodeURIComponent(h.id)}/?embed=1`')
    cmp = cmp.replace('`../stayodds/${encodeURIComponent(h.id)}/`', '`/stayodds/${encodeURIComponent(h.id)}/`')
    cmp = cmp.replace('"../assets/placeholders/default-stayodds.webp?v=169"', '"/assets/placeholders/default-stayodds.webp?v=169"')
    cmp = cmp.replace('`../${thumb}`', '`/${thumb}`')
    cmp = cmp.replace('`../?video=${encodeURIComponent(h.videoId)}`', f'`{HUB_URL}/?video=${{encodeURIComponent(h.videoId)}}`')
    cmp = cmp.replace('href="../brands/"', 'href="/brands/"')
    cmp = cmp.replace(f'{HUB_URL}/compare/?a=', f'{STAYODDS_URL}/?a=')
    cmp = cmp.replace(f'{HUB_URL}/compare/?scope=saved&saved=', f'{STAYODDS_URL}/?scope=saved&saved=')
    cmp = cmp.replace('`../data/stayodds-index.json', '`/data/stayodds-index.json')

    # Inject automatic ?import_saved=slug1,slug2 shortlist handoff right inside boot()
    import_snippet = """  // Seamless cross-domain shortlist import when redirected from uncharteditinerary.com
  const importSavedRaw = params.get("import_saved");
  if (importSavedRaw) {
    const incoming = importSavedRaw.split(",").map((s) => s.trim()).filter(Boolean).slice(0, 60);
    if (incoming.length) {
      const merged = Array.from(new Set([...getShortlistIds(), ...incoming]));
      try { localStorage.setItem(SHORTLIST_KEY, JSON.stringify(merged)); } catch (_) {}
      window.stayOddsShortlist?.syncButtons?.();
    }
    try {
      const cleanUrl = new URL(window.location.href);
      cleanUrl.searchParams.delete("import_saved");
      window.history.replaceState({}, "", cleanUrl.toString());
    } catch (_) {}
  }
"""
    anchor = '  const savedParam = (params.get("saved") || "").trim();'
    if anchor not in cmp:
        raise RuntimeError("Could not find savedParam anchor in compare.js for import_saved injection")
    if "import_saved" not in cmp:
        cmp = cmp.replace(anchor, import_snippet + "\n" + anchor, 1)
    cmp_path.write_text(cmp, encoding="utf-8")

    # 2. hotels.js
    hot_path = assets_dir / "hotels.js"
    hot = hot_path.read_text(encoding="utf-8")
    hot = hot.replace('`../stayodds/${encodeURIComponent(h.id)}/?${q.toString()}`', '`/stayodds/${encodeURIComponent(h.id)}/?${q.toString()}`')
    hot = hot.replace('"../assets/placeholders/default-stayodds.webp?v=169"', '"/assets/placeholders/default-stayodds.webp?v=169"')
    hot = hot.replace('`../${thumb}`', '`/${thumb}`')
    hot = hot.replace('`../?video=${encodeURIComponent(h.videoId)}`', f'`{HUB_URL}/?video=${{encodeURIComponent(h.videoId)}}`')
    hot = hot.replace('href="../compare/?a=', 'href="/?a=')
    hot = hot.replace('`../data/stayodds-index.json', '`/data/stayodds-index.json')
    hot_path.write_text(hot, encoding="utf-8")

    # Data version: the browser's saved copy of the hotel index (and its ?v= URL) changes whenever the data does,
    # so visitors get new hotels/filters straight away but nothing is re-downloaded while the data is unchanged.
    import hashlib
    _idx = ROOT / "data" / "stayodds-index.json"
    _ver = hashlib.sha1(_idx.read_bytes()).hexdigest()[:10] if _idx.exists() else "20261125a"
    for _js in ("hotels.js", "compare.js", "brands.js"):
        _p = assets_dir / _js
        if _p.exists():
            _p.write_text(_p.read_text(encoding="utf-8").replace("20261125a", _ver), encoding="utf-8")

    # 3. brands.js
    br_path = assets_dir / "brands.js"
    br = br_path.read_text(encoding="utf-8")
    br = br.replace('href="../compare/?brand=', 'href="/?brand=')
    br = br.replace('href="../compare/?a=', 'href="/?a=')
    br = br.replace('href="../stayodds/', 'href="/stayodds/')
    br = br.replace('`../data/stayodds-index.json', '`/data/stayodds-index.json')
    br_path.write_text(br, encoding="utf-8")

    # 4. stayodds-share-card.js
    sc_path = assets_dir / "stayodds-share-card.js"
    sc = sc_path.read_text(encoding="utf-8")
    sc = sc.replace(f'{HUB_URL}/compare/?a=', f'{STAYODDS_URL}/?a=')
    sc = sc.replace(f'{HUB_URL}/stayodds/', f'{STAYODDS_URL}/stayodds/')
    sc = sc.replace('**[uncharteditinerary.com](https://uncharteditinerary.com)**', '**[stayodds.com](https://stayodds.com)**')
    sc = sc.replace('Explore at https://uncharteditinerary.com', 'Explore at https://stayodds.com')
    sc = sc.replace('"uncharteditinerary.com"', '"stayodds.com"')
    sc = sc.replace('(uncharteditinerary.com)', '(stayodds.com)')
    sc_path.write_text(sc, encoding="utf-8")

    # 5. stayodds-feedback.js
    fb_path = assets_dir / "stayodds-feedback.js"
    fb = fb_path.read_text(encoding="utf-8")
    fb = fb.replace('|| "../assets/banners/"', '|| "/assets/banners/"')
    fb_path.write_text(fb, encoding="utf-8")


def write_compare_alias_redirect(out_dir: Path) -> None:
    """Keep https://stayodds.com/compare/?a=...&b=... working cleanly by redirecting to / with query preserved."""
    cmp_dir = out_dir / "compare"
    cmp_dir.mkdir(parents=True, exist_ok=True)
    (cmp_dir / "index.html").write_text(
        """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Compare Luxury Hotels Side by Side | StayOdds</title>
  <meta name="robots" content="noindex, follow" />
  <link rel="canonical" href="https://stayodds.com/" />
  <script>
    (function () {
      var target = "/" + (window.location.search || "") + (window.location.hash || "");
      window.location.replace(target);
    })();
  </script>
  <noscript><meta http-equiv="refresh" content="0;url=https://stayodds.com/" /></noscript>
</head>
<body>
  <p>Redirecting to <a href="https://stayodds.com/">StayOdds.</a>…</p>
</body>
</html>
""",
        encoding="utf-8",
    )


def write_404_page(out_dir: Path) -> None:
    from site_look import hero, page_photo

    (out_dir / "404.html").write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light only" />
  <title>Page Not Found | StayOdds</title>
  <link rel="icon" type="image/svg+xml" href="/assets/stayodds-favicon.svg?v=5" />
  <link rel="stylesheet" href="/assets/styles.min.css?v=48" />
{STAYODDS_GA4_SNIPPET}
  <link rel="stylesheet" href="/assets/stayodds-light.css?v=37" />
  <script src="/assets/stayodds-i18n.js?v=10" defer></script>
</head>
<body>
  <main class="pg-lost">
    <header class="pg-top"><a class="pg-brand" href="/"><img src="/assets/stayodds-logo.png?v=5" alt="" width="40" height="40" /><span translate="no">StayOdds<i>.</i></span></a></header>
    {hero(page_photo("lost")[0], "", "This page isn&rsquo;t here", "The link may be old, or the hotel may have a new name.",
          '<div class="pg-btns"><a class="pt-btn" href="/">Find a hotel</a><a class="pt-btn is-soft" href="/hotels/">Open the map</a></div>', credit=page_photo("lost")[1])}
    <nav class="al-tabs" aria-label="More pages"><a href="/top-10/">Top 10</a><a href="/collections/">Collections</a><a href="/destinations/">Destinations</a><a href="/brands/">Brands</a><a href="/flight-tracker/">Track a flight</a><a href="/guide/">App guide</a></nav>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def write_apple_app_site_association(out_dir: Path) -> None:
    """stayodds.com/.well-known/apple-app-site-association (Dec 2026, app 1.3.5): lets the StayOdds App Clip
    (com.stayodds.app.Clip) open from hotel links, QR codes and NFC tags, and lets the full app open hotel pages as
    universal links. No file extension, as Apple asks; the Pages deploy (upload-pages-artifact@v3) keeps the dot
    folder, and Pages is deployed by a workflow, so there is no Jekyll step to drop it."""
    team = "28FL3NRRMJ"
    aasa = {
        "applinks": {
            "details": [
                {
                    "appIDs": [f"{team}.com.stayodds.app"],
                    "components": [
                        {"/": "/stayodds/?*", "comment": "hotel pages: the app opens the hotel"},
                        {"/": "/hotel/?*", "comment": "older share links from the app"},
                        {"/": "/flight/", "?": {"f": "?*"}, "comment": "a shared flight: the app offers to follow it"},
                        {"/": "/link", "comment": "Sync my devices QR code: the app links the two devices"},
                    ],
                }
            ]
        },
        "appclips": {"apps": [f"{team}.com.stayodds.app.Clip"]},
    }
    wk = out_dir / ".well-known"
    wk.mkdir(parents=True, exist_ok=True)
    (wk / "apple-app-site-association").write_text(json.dumps(aasa, indent=2) + "\n", encoding="utf-8")
    # Android App Links (20 Dec 2026, app 1.5.8): the Sync QR (/link) and hotel pages open the Android app straight
    # away instead of a browser page. The fingerprint is a PUBLIC certificate hash: Google Play's app signing key
    # (what Play installs carry), from Play Console > Test and release > App integrity > App signing.
    assetlinks = [
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": "com.stayodds.app",
                "sha256_cert_fingerprints": [
                    "87:E1:85:F5:F8:7D:4C:C7:CD:4E:70:A6:D6:81:0E:F4:E1:FA:A5:66:D1:8D:16:29:33:8A:C7:05:3C:29:C2:75",
                ],
            },
        }
    ]
    (wk / "assetlinks.json").write_text(json.dumps(assetlinks, indent=2) + "\n", encoding="utf-8")


def write_pages_workflow(out_dir: Path) -> None:
    wf_dir = out_dir / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "deploy-pages.yml").write_text(
        """name: Deploy StayOdds to GitHub Pages

on:
  push:
    branches:
      - main
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: "stayodds-pages"
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Configure Pages
        uses: actions/configure-pages@v5
      - name: Upload site artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: "."

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
""",
        encoding="utf-8",
    )


def main() -> None:
    # Run repeatable brand & loyalty audit gate before assembling stayodds.com
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from audit_brands_and_loyalty import audit_hotels, format_audit_summary
    from build_stayodds_site import render_static_pages_from_directory

    dir_data = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))
    hotels = dir_data.get("hotels", [])
    errs, warns = audit_hotels(hotels)
    print(format_audit_summary(hotels, errs, warns))
    if errs:
        raise RuntimeError(f"Brand audit failed with {len(errs)} error(s); aborting stayodds.com bundle build.")

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # 1. Domain config & static root files
    (DIST / "CNAME").write_text("stayodds.com\n", encoding="utf-8")
    (DIST / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {STAYODDS_URL}/sitemap.xml\n",
        encoding="utf-8",
    )
    write_apple_app_site_association(DIST)
    if (ROOT / "ads.txt").exists():
        shutil.copy2(ROOT / "ads.txt", DIST / "ads.txt")
    # stayodds.com's own favicon.ico (Sun & Key), not the Uncharted Itinerary one
    if (ROOT / "assets" / "stayodds-favicon.ico").exists():
        shutil.copy2(ROOT / "assets" / "stayodds-favicon.ico", DIST / "favicon.ico")
    else:
        for fav in ("favicon.ico", "favicon.ico?v=2"):
            if (ROOT / fav).exists():
                shutil.copy2(ROOT / fav, DIST / "favicon.ico")
                break

    # 2. Copy assets/ and required data/ JSONs
    from brand_logo_map import write_browser_map

    write_browser_map()
    shutil.copytree(ROOT / "assets", DIST / "assets")
    # pictures nothing uses stay in this repository but off the live site, which is close to GitHub's 1 GB limit
    off_site = ROOT / "data" / "not-on-site.txt"
    if off_site.exists():
        for line in off_site.read_text(encoding="utf-8").splitlines():
            if line.startswith("assets/"):
                (DIST / line.strip()).unlink(missing_ok=True)
    # the old "SO." badge files still sit at their old addresses (the Uncharted Itinerary site uses them); on
    # stayodds.com those addresses now give the key too, so anything that cached the old address sees the new logo
    for old_name, new_name in (
        ("favicon.svg", "stayodds-favicon.svg"),
        ("favicon-32.png", "stayodds-favicon-32.png"),
        ("favicon-192.png", "stayodds-key-icon-192.png"),
        ("apple-touch-icon.png", "stayodds-apple-touch-icon.png"),
    ):
        if (DIST / "assets" / new_name).exists():
            shutil.copy2(DIST / "assets" / new_name, DIST / "assets" / old_name)
    (DIST / "data").mkdir(parents=True, exist_ok=True)
    for jf in ("stayodds-index.json", "stayodds-directory.json", "stayodds-visited.json", "price-snapshots.json", "price-year.json", "climate-year.json", "airline-logo-files.json", "country-photos.json", "app-flags.json"):
        src = ROOT / "data" / jf
        if src.exists():
            shutil.copy2(src, DIST / "data" / jf)

    # what's inside the big airports (scripts/build_airport_places.py): the apps' "Lounges, coffee and shops"
    if (ROOT / "data" / "airports").is_dir():
        shutil.copytree(ROOT / "data" / "airports", DIST / "data" / "airports", dirs_exist_ok=True)
    if (ROOT / "data" / "airport-maps").is_dir():
        shutil.copytree(ROOT / "data" / "airport-maps", DIST / "data" / "airport-maps", dirs_exist_ok=True)

    # 3. Rewrite JS files inside .stayodds-dist/assets/ for stayodds.com
    rewrite_js_for_stayodds(DIST / "assets")

    # 4. Root comparator (/index.html) + /compare/ alias + /hotels/ + /brands/
    from count_sync import sync_counts

    total_hotels = len(hotels)
    visited_hotels = sum(1 for h in hotels if h.get("tier") in ("first_hand_verified", "short_preview"))

    def load_template(rel: str) -> str:
        t_path = SRC_TEMPLATES / rel
        if not t_path.is_file():
            t_path = ROOT / rel
        return sync_counts(t_path.read_text(encoding="utf-8"), total_hotels, visited_hotels)

    (DIST / "index.html").write_text(
        rewrite_html_for_stayodds(load_template("compare/index.html"), "root_compare"),
        encoding="utf-8",
    )
    write_compare_alias_redirect(DIST)

    # Shared-trip page (stayodds.com/join?c=..&k=..): opens a trip someone shared from the app
    join_src = SRC_TEMPLATES / "join" / "index.html"
    if join_src.is_file():
        (DIST / "join").mkdir(parents=True, exist_ok=True)
        (DIST / "join" / "index.html").write_text(with_i18n(join_src.read_text(encoding="utf-8")), encoding="utf-8")

    # Shared flight page (stayodds.com/flight/?f=BA117&..., Oliver 25 Dec 2026, "just like you get with Flighty"): the
    # flight is inside the link. It has its own words (assets/flight/words.json), so no site language script.
    flight_src = SRC_TEMPLATES / "flight" / "index.html"
    if flight_src.is_file():
        (DIST / "flight").mkdir(parents=True, exist_ok=True)
        (DIST / "flight" / "index.html").write_text(flight_src.read_text(encoding="utf-8"), encoding="utf-8")
    # Hotel vote link (stayodds.com/vote/#hotel,hotel, Oliver, 26 Dec 2026): works in any chat, nothing stored
    vote_src = SRC_TEMPLATES / "vote" / "index.html"
    if vote_src.is_file():
        (DIST / "vote").mkdir(parents=True, exist_ok=True)
        (DIST / "vote" / "index.html").write_text(vote_src.read_text(encoding="utf-8"), encoding="utf-8")
    # Track a flight (Oliver, 26 Dec 2026): a flight number typed in on the website leads to the same page
    track_src = SRC_TEMPLATES / "flight-tracker" / "index.html"
    if track_src.is_file():
        (DIST / "flight-tracker").mkdir(parents=True, exist_ok=True)
        (DIST / "flight-tracker" / "index.html").write_text(track_src.read_text(encoding="utf-8"), encoding="utf-8")

    # Device-link page (stayodds.com/link?c=..&k=..): the Sync my devices QR code. iPhones open the app straight from
    # it (universal link); Android cameras open this page, whose button opens the app (Oliver 18 Dec: the old
    # stayodds:// QR did nothing when scanned on Android)
    link_src = SRC_TEMPLATES / "link" / "index.html"
    if link_src.is_file():
        (DIST / "link").mkdir(parents=True, exist_ok=True)
        (DIST / "link" / "index.html").write_text(with_i18n(link_src.read_text(encoding="utf-8")), encoding="utf-8")

    # User guide (stayodds.com/guide/): opened from Home › Guide in both apps
    guide_src = SRC_TEMPLATES / "guide" / "index.html"
    if guide_src.is_file():
        (DIST / "guide").mkdir(parents=True, exist_ok=True)
        (DIST / "guide" / "index.html").write_text(with_i18n(guide_src.read_text(encoding="utf-8")), encoding="utf-8")

    # App page (stayodds.com/app/): QR code target from the YouTube advert; features + coming soon
    app_src = SRC_TEMPLATES / "app" / "index.html"
    if app_src.is_file():
        (DIST / "app").mkdir(parents=True, exist_ok=True)
        (DIST / "app" / "index.html").write_text(with_i18n(app_src.read_text(encoding="utf-8")), encoding="utf-8")

    # Rate Scout page (stayodds.com/rate-scout/): cheapest dates from two price sources + WhataHotel! VIP perks
    scout_src = SRC_TEMPLATES / "rate-scout" / "index.html"
    if scout_src.is_file():
        (DIST / "rate-scout").mkdir(parents=True, exist_ok=True)
        (DIST / "rate-scout" / "index.html").write_text(with_i18n(scout_src.read_text(encoding="utf-8")), encoding="utf-8")
    # Connect your AI (stayodds.com/connect/): add the StayOdds connector to Claude, ChatGPT, Gemini or Grok (15 Dec 2026)
    connect_src = SRC_TEMPLATES / "connect" / "index.html"
    if connect_src.exists():
        (DIST / "connect").mkdir(parents=True, exist_ok=True)
        (DIST / "connect" / "index.html").write_text(with_i18n(connect_src.read_text(encoding="utf-8")), encoding="utf-8")

    for section in ("hotels", "brands"):
        sec_dir = DIST / section
        sec_dir.mkdir(parents=True, exist_ok=True)
        (sec_dir / "index.html").write_text(
            rewrite_html_for_stayodds(load_template(f"{section}/index.html"), section),
            encoding="utf-8",
        )

    # 5 & 6. Render all hotel SEO pages + 19 destination guides straight from directory JSON into DIST
    hotel_count, dest_slugs = render_static_pages_from_directory(hotels, DIST, write_root_sitemap=False)
    price_year = json.loads((ROOT / "data" / "price-year.json").read_text(encoding="utf-8"))
    climate = json.loads((ROOT / "data" / "climate-year.json").read_text(encoding="utf-8"))["h"]
    for h in hotels:
        pfile = DIST / "stayodds" / h["id"] / "index.html"
        if pfile.is_file():
            page = rewrite_html_for_stayodds(pfile.read_text(encoding="utf-8"), "detail")
            pfile.write_text(with_weather_year(with_price_year(page, h["id"], price_year), h, climate), encoding="utf-8")
    from build_stayodds_site import compute_stayodds_py
    from site_look import destination_page, photo_header

    by_id = {h["id"]: h for h in hotels}
    for dslug in dest_slugs:
        dfile = DIST / "destinations" / dslug / "index.html"
        if dfile.is_file():
            page = rewrite_html_for_stayodds(dfile.read_text(encoding="utf-8"), "destination")
            dfile.write_text(destination_page(page, dslug, by_id, lambda h: compute_stayodds_py(h)["greatStayOdds"]), encoding="utf-8")

    # 6b. Ordered award list pages (World's 50 Best 1-100, MICHELIN 3 Keys / 2 Keys)
    from build_award_lists import write_award_lists

    list_paths = write_award_lists(DIST, hotels, load_template("hotels/index.html"))
    from build_insights import write_insights
    from build_stayodds_site import compute_stayodds_py

    list_paths += write_insights(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    from build_press import write_press

    list_paths += write_press(DIST, hotels, load_template("hotels/index.html"))
    from build_credits import write_credits

    list_paths += write_credits(DIST, load_template("hotels/index.html"))
    from build_collections import write_collections

    list_paths += write_collections(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    # /top-10/, /guest-favourites/ and /top-10/<country>/ (Oliver, 11 Dec 2026); also the first two collections in the apps
    from build_top_lists import write_top_lists

    list_paths += write_top_lists(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    # the photo tiles on the home page: after the lists, whose first hotel and counts they show
    from build_home import write_home

    write_home(DIST, hotels, compute_stayodds_py)
    from build_collections import write_destinations_index

    list_paths += write_destinations_index(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    # SEO plan (Dec 2026): head-to-head matchups (/compare/a-vs-b/, /matchups/) and best-of pages (/best/...)
    from build_matchups import write_matchups
    list_paths += write_matchups(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    from build_best_pages import write_best_pages
    list_paths += write_best_pages(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    # /perks/: hotels bookable with free VIP perks through travel-agent partners (WhataHotel! first)
    from build_perks_page import write_perks_page
    list_paths += write_perks_page(DIST, hotels, load_template("hotels/index.html"), compute_stayodds_py)
    # Compare's map: each hotel's logo (its own, else its brand's), a short list of files and which hotel uses which
    from brand_logo_map import logo_for_hotel

    files: list[str] = []
    which: dict[str, int] = {}
    for h in hotels:
        lg = logo_for_hotel(h.get("brand"), h.get("id"), h.get("name") or "")
        if lg:
            if lg[0] not in files:
                files.append(lg[0])
            which[h["id"]] = files.index(lg[0])
    (DIST / "data" / "compare-logos.json").write_text(json.dumps({"l": files, "h": which}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    # share cards (website and apps): every hotel's sources, ranks, price and photo in one small file
    from build_insights import share_facts
    from build_stayodds_site import get_best_months_py

    (DIST / "data" / "share-facts.json").write_text(
        json.dumps(share_facts(hotels, compute_stayodds_py, get_best_months_py, ROOT), separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    from build_higher_lower import write_higher_lower

    list_paths += write_higher_lower(DIST, hotels, load_template("hotels/index.html"), json.loads((DIST / "data" / "share-facts.json").read_text(encoding="utf-8")))
    from build_holidays import write_holidays

    list_paths += write_holidays(DIST, hotels, load_template("hotels/index.html"))
    from build_trips import write_trips

    list_paths += write_trips(DIST, load_template("hotels/index.html"))

    from build_stayodds_trust_pages import write_stayodds_trust_pages

    list_paths += write_stayodds_trust_pages(DIST, load_template("hotels/index.html"), total_hotels, visited_hotels)
    # merged duplicates: their old page URL forwards to the hotel we kept
    try:
        merges = json.loads((ROOT / "data" / "property-corrections.json").read_text(encoding="utf-8")).get("merge") or {}
    except Exception:
        merges = {}
    try:
        _merge_slugs = json.loads((ROOT / "data" / "property-corrections.json").read_text(encoding="utf-8")).get("page_slug") or {}
    except Exception:
        _merge_slugs = {}
    for dup, keep in merges.items():
        d = DIST / "stayodds" / dup
        if (d / "index.html").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        # straight to the kept hotel's final page (its renamed address, if it has one), not via a second forward
        url = f"{STAYODDS_URL}/stayodds/{_merge_slugs.get(keep, keep)}/"
        (d / "index.html").write_text(
            f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Moved</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={url}">'
            f'<meta name="robots" content="noindex"></head><body><a href="{url}">This hotel has moved here</a></body></html>\n',
            encoding="utf-8")
    # closed hotels: their old page points people to the hotel list
    try:
        removed = json.loads((ROOT / "data" / "property-corrections.json").read_text(encoding="utf-8")).get("remove") or {}
    except Exception:
        removed = {}
    for rid, why in removed.items():
        d = DIST / "stayodds" / rid
        d.mkdir(parents=True, exist_ok=True)
        url = f"{STAYODDS_URL}/hotels/"
        (d / "index.html").write_text(
            f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Closed</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="3; url={url}">'
            f'<meta name="robots" content="noindex"></head><body><p>This hotel has closed ({why}).</p>'
            f'<a href="{url}">See all StayOdds hotels</a></body></html>\n',
            encoding="utf-8")
    # renamed hotels get a page address that matches the new name (property-corrections.json "page_slug": {id: slug}):
    # the page moves to /stayodds/<slug>/ and the old address, plus /hotels/<id>/ and /hotels/<slug>/, forward to it.
    # GitHub Pages can't send a real 301, so these are instant meta-refresh pages with a canonical link (Google treats
    # them as permanent redirects). Oliver, 6 Dec 2026: The Halcyon (ex Raffles Maldives Meradhoo).
    try:
        page_slugs = json.loads((ROOT / "data" / "property-corrections.json").read_text(encoding="utf-8")).get("page_slug") or {}
    except Exception:
        page_slugs = {}

    def _forward(d: Path, url: str) -> None:
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(
            f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Moved</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={url}">'
            f'<meta name="robots" content="noindex"></head><body><a href="{url}">This page has moved here</a></body></html>\n',
            encoding="utf-8")

    for pid, pslug in page_slugs.items():
        src = DIST / "stayodds" / pid
        if not (src / "index.html").exists() or not pslug or pslug == pid:
            continue
        dst = DIST / "stayodds" / pslug
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        for f in dst.rglob("*.html"):
            f.write_text(f.read_text(encoding="utf-8").replace(f"/stayodds/{pid}/", f"/stayodds/{pslug}/"), encoding="utf-8")
        new_url = f"{STAYODDS_URL}/stayodds/{pslug}/"
        shutil.rmtree(src)
        _forward(src, new_url)
        _forward(DIST / "hotels" / pid, new_url)
        _forward(DIST / "hotels" / pslug, new_url)
    for lp in list_paths:
        lfile = DIST / lp.strip("/") / "index.html"
        lfile.write_text(photo_header(rewrite_html_for_stayodds(lfile.read_text(encoding="utf-8"), "destination"), lp), encoding="utf-8")

    # 7. Dedicated stayodds.com sitemap.xml
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls: list[tuple[str, str, str]] = [
        (f"{STAYODDS_URL}/", "1.0", "daily"),
        (f"{STAYODDS_URL}/hotels/", "0.9", "weekly"),
        (f"{STAYODDS_URL}/brands/", "0.9", "weekly"),
        (f"{STAYODDS_URL}/guide/", "0.6", "monthly"),
        (f"{STAYODDS_URL}/app/", "0.8", "monthly"),
        (f"{STAYODDS_URL}/rate-scout/", "0.7", "monthly"),
        (f"{STAYODDS_URL}/connect/", "0.6", "monthly"),
        (f"{STAYODDS_URL}/flight-tracker/", "0.8", "monthly"),
    ]
    for lp in list_paths:
        urls.append((f"{STAYODDS_URL}{lp}", "0.9", "weekly"))
    for dslug in dest_slugs:
        urls.append((f"{STAYODDS_URL}/destinations/{dslug}/", "0.9", "weekly"))
    for h in hotels:
        prio = "0.9" if h.get("tier") == "first_hand_verified" else "0.8"
        urls.append((f"{STAYODDS_URL}/stayodds/{page_slugs.get(h['id'], h['id'])}/", prio, "weekly"))

    sm_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, prio, freq in urls:
        sm_lines.append(
            f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        )
    sm_lines.append("</urlset>\n")
    (DIST / "sitemap.xml").write_text("\n".join(sm_lines), encoding="utf-8")

    # 8. 404.html + GitHub Pages deploy workflow for spinstorms/stayodds-live
    write_404_page(DIST)
    for fixed in (DIST / "404.html", DIST / "assets" / "stayodds-share-card.js", DIST / "trips" / "index.html"):
        if fixed.exists():
            fixed.write_text(sync_counts(fixed.read_text(encoding="utf-8"), total_hotels, visited_hotels), encoding="utf-8")
    print(f"Counts: {total_hotels} hotels, {visited_hotels} first-hand stays written into page text")
    # Hotel scorecards link to their head-to-head pages (built by build_matchups.py)
    try:
        mu_pairs = json.loads((DIST / "data" / "stayodds-matchups.json").read_text(encoding="utf-8"))["pairs"]
    except (OSError, ValueError, KeyError):
        mu_pairs = []
    names = {h["id"]: re.sub(r"\s+[-–|]\s+Google\s+Hot\w*$", "", h["name"]) for h in hotels}
    vs_of: dict[str, list[dict]] = {}
    for pr in mu_pairs:
        vs_of.setdefault(pr["a"], []).append(pr)
        vs_of.setdefault(pr["b"], []).append(pr)
    for hid, prs in vs_of.items():
        hp = DIST / "stayodds" / page_slugs.get(hid, hid) / "index.html"
        if not hp.is_file():
            continue
        txt = hp.read_text(encoding="utf-8")
        if "so-vs-links" in txt:
            continue
        links = "".join(
            f'<li><a href="/compare/{pr["slug"]}/" style="display:block;padding:11px 14px;border:1px solid #EDE7DF;border-radius:14px;'
            f'text-decoration:none;font-weight:700;color:inherit">{html.escape(names.get(hid, hid))} vs '
            f'{html.escape(names.get(pr["b"] if pr["a"] == hid else pr["a"], ""))} &rarr;</a></li>' for pr in prs[:6])
        block = ('<section class="so-vs-links" style="margin:24px 0"><h2 class="section-title">Head-to-head</h2>'
                 '<ul style="list-style:none;padding:0;margin:10px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px">'
                 + links + "</ul></section>")
        marker = '<h2 class="section-title">Compare Nearby Luxury Stays</h2>'
        if marker in txt:
            i = txt.index(marker)
            j = txt.rfind("<section", 0, i)
            j = j if j != -1 and i - j < 600 else i
            txt = txt[:j] + block + txt[j:]
        elif "</main>" in txt:
            txt = txt.replace("</main>", block + "</main>", 1)
        else:
            continue
        hp.write_text(txt, encoding="utf-8")
    # Every page: Apple Smart App Banner (iOS shows its own dismissible bar) and campaign tracking.
    banner = '<meta name="apple-itunes-app" content="app-id=6839838086" />'
    utm = '<script src="/assets/stayodds-utm.js?v=1" defer></script>'
    n_tagged = 0
    for page in DIST.rglob("*.html"):
        try:
            txt = page.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "</head>" not in txt or 'http-equiv="refresh"' in txt:
            continue
        add = ("" if "apple-itunes-app" in txt else banner + "\n") + ("" if "stayodds-utm.js" in txt else utm + "\n")
        if add:
            page.write_text(txt.replace("</head>", add + "</head>", 1), encoding="utf-8")
            n_tagged += 1
    print(f"App banner + campaign tracking added to {n_tagged} pages")
    write_pages_workflow(DIST)
    # pages copied as they are (app, guide, compare, join, 404) get the same search-result icons
    icon_links = (
        '  <link rel="icon" type="image/png" sizes="48x48" href="/assets/stayodds-key-icon-48.png?v=5" />\n'
        '  <link rel="icon" type="image/png" sizes="96x96" href="/assets/stayodds-key-icon-96.png?v=5" />\n'
        '  <link rel="icon" type="image/png" sizes="192x192" href="/assets/stayodds-key-icon-192.png?v=5" />\n'
    )
    for page in DIST.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "stayodds-key-icon-48" in text or "</head>" not in text or 'http-equiv="refresh"' in text:
            continue
        page.write_text(text.replace("</head>", icon_links + "</head>", 1), encoding="utf-8")

    # every link to another site opens in a new tab, so nobody is taken off StayOdds (Oliver, 11 Dec 2026)
    n_new_tab = 0
    for page in DIST.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "</body>" not in text or 'http-equiv="refresh"' in text:
            continue
        # pages that only exist on uncharteditinerary.com (shared menus/footers linked them on stayodds.com: 404s, 11 Dec 2026)
        text = re.sub(r'href="(?:/[a-z]{2}(?:-[A-Za-z]{2,4})?)?/(guides|reviews|cameras|links|faq|contact)/"',
                      r'href="https://uncharteditinerary.com/\1/"', text)
        text = text.replace('<a href="/">Latest Videos</a>', '<a href="https://uncharteditinerary.com/">Latest Videos</a>')
        new_text = external_links_new_tab(text)
        if new_text != text:
            page.write_text(new_text, encoding="utf-8")
            n_new_tab += 1
    print(f"Outside links set to open in a new tab on {n_new_tab} pages")

    # every page: a prominent "Get the app" pill in the header, and Get the app / User guide / Press kit in the
    # footer (Oliver, 6 Dec 2026: some footers had neither the press kit nor the guide)
    apple = ('<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M16.37 12.6c-.02-2.2 '
             '1.8-3.26 1.88-3.31-1.02-1.5-2.62-1.7-3.19-1.72-1.36-.14-2.65.8-3.34.8-.69 0-1.75-.78-2.88-.76-1.48.02-2.85.86-3.61 '
             '2.19-1.54 2.67-.39 6.62 1.11 8.79.73 1.06 1.6 2.25 2.75 2.21 1.1-.04 1.52-.71 2.85-.71 1.33 0 1.71.71 2.88.69 1.19-.02 '
             '1.94-1.08 2.66-2.15.84-1.23 1.19-2.42 1.21-2.48-.03-.01-2.32-.89-2.34-3.55zM14.17 6.13c.61-.74 1.02-1.76.91-2.78-.88.04-1.94.59-2.57 '
             '1.32-.56.65-1.06 1.69-.93 2.69.98.08 1.98-.5 2.59-1.23z"/></svg>')
    app_css = ('<style id="so-app-pill-css">.nav-app-pill{display:inline-flex;align-items:center;gap:6px;background:#141210;color:#fff!important;'
               'border-radius:999px;padding:9px 15px;font-weight:800;font-size:14px;text-decoration:none!important;white-space:nowrap;'
               'margin-right:8px;box-shadow:0 4px 12px rgba(20,18,16,.18)}.nav-app-pill:hover{background:#E8501A}'
               '.nav-app-pill .so-apple-ic{display:inline-flex}.nav-app-pill .so-play-ic{display:none;height:15px;width:auto}'
               '.so-android .nav-app-pill .so-apple-ic{display:none}.so-android .nav-app-pill .so-play-ic{display:block}'
               '@media (max-width:640px){.nav-app-pill{padding:8px 11px;font-size:13px;margin-right:6px}.nav-app-pill .t-long{display:none}}'
               '@media (min-width:641px) and (max-width:1399px){.nav-app-pill .t-long{display:none}}@media (min-width:1400px),(max-width:640px){.nav-app-pill .t-short{display:none}}'
               '.so-foot-app{display:flex;flex-wrap:wrap;gap:10px 18px;justify-content:center;margin:14px auto 0;font-weight:700}'
               '.so-foot-app a{color:inherit}</style>\n  <link rel="stylesheet" href="/assets/stayodds-bar.css?v=1" />')
    # Android phones see the Google Play logo (cut from Google's official badge), everyone else Apple's (Oliver, 19 Dec 2026)
    play = '<img class="so-play-ic" src="/assets/app-page/store/google-play-logo.webp?v=1" width="43" height="48" alt="" />'
    pill = (f'<a class="nav-app-pill" href="/app/"><span class="so-apple-ic">{apple}</span>{play}<span class="t-long">Get the app</span><span class="t-short">App</span></a>'
            '<script>if(/Android/i.test(navigator.userAgent))document.documentElement.classList.add("so-android")</script>')
    _H2H_ICO = ('<svg class="so-ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4l-4 4 4 4M3 8h12M17 12l4 4-4 4M21 16H9"/></svg>')
    _PERKS_ICO = ('<svg class="so-ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
                  'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="8" width="18" height="4" rx="1"/>'
                  '<path d="M12 8v13M19 12v9H5v-9M7.5 8a2.5 2.5 0 0 1 0-5C11 3 12 8 12 8s1-5 4.5-5a2.5 2.5 0 0 1 0 5"/></svg>')
    _H2H_LANGS = {"it", "ar", "ja", "id", "fa", "zh-Hans", "ko", "es", "pt-BR", "fr", "de"}
    foot_links = [("/flight-tracker/", "Track a flight"), ("/app/", "Get the app"), ("/guide/", "User guide"), ("/press/", "Press kit"), ("/top-10/", "Top 10 hotels")]
    for page in DIST.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "</body>" not in text or 'http-equiv="refresh"' in text or "window.location.replace" in text[:3000]:
            continue
        orig = text
        # Head-to-head (the /matchups/ pages) in the header menu, after Compare (Oliver, 8 Dec 2026)
        if "stayodds-clean-nav" in text and 'href="/matchups/"' not in text.split("</header>", 1)[0]:
            lang = page.relative_to(DIST).parts[0] if len(page.relative_to(DIST).parts) > 1 else ""
            _act = ' class="active"' if "/matchups/" in str(page) or "-vs-" in str(page) else ""
            pre = f"/{lang}" if lang in _H2H_LANGS and (DIST / lang / "matchups").is_dir() else ""
            text = re.sub(r'(<nav class="nav-links stayodds-clean-nav"[^>]*>.*?<a [^>]*(?:navStayOddsLink|mode=compare)[^>]*>.*?</a>)',
                          lambda mm: mm.group(1) + f'\n        <a href="{pre}/matchups/"{_act}>\n          {_H2H_ICO}\n          Head-to-head\n        </a>', text, count=1, flags=re.S)
            text = re.sub(r'(<nav class="mobile-nav" id="mobileNav"[^>]*>.*?<a [^>]*mode=compare[^>]*>[^<]*</a>)',
                          lambda mm: mm.group(1) + f'\n      <a href="{pre}/matchups/">Head-to-head</a>', text, count=1, flags=re.S)
        # VIP perks (/perks/) in the header menu, after Head-to-head (Oliver, 8 Dec 2026: people need to find it)
        if "stayodds-clean-nav" in text and 'href="/perks/"' not in text.split("</header>", 1)[0]:
            _pact = ' class="active"' if page.parts[-2:-1] == ("perks",) else ""
            text = re.sub(r'(<nav class="nav-links stayodds-clean-nav"[^>]*>.*?<a href="[^"]*/matchups/"[^>]*>.*?</a>)',
                          lambda mm: mm.group(1) + f'\n        <a href="/perks/"{_pact}>\n          {_PERKS_ICO}\n          VIP Perks\n        </a>', text, count=1, flags=re.S)
            text = re.sub(r'(<nav class="mobile-nav" id="mobileNav"[^>]*>.*?<a href="[^"]*/matchups/">[^<]*</a>)',
                          lambda mm: mm.group(1) + '\n      <a href="/perks/">VIP Perks</a>', text, count=1, flags=re.S)
        # StayOdds Top 10 lists in the header menu, after VIP Perks (Oliver, 11 Dec 2026: "I'd like to see our top 10 lists on the website")
        if "stayodds-clean-nav" in text and 'href="/top-10/"' not in text.split("</header>", 1)[0]:
            _tact = ' class="active"' if "top-10" in page.parts or "guest-favourites" in page.parts else ""
            _TOP_ICO = ('<svg class="so-ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
                        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/>'
                        '<path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/></svg>')
            text = re.sub(r'(<nav class="nav-links stayodds-clean-nav"[^>]*>.*?<a href="/perks/"[^>]*>.*?</a>)',
                          lambda mm: mm.group(1) + f'\n        <a href="/top-10/"{_tact}>\n          {_TOP_ICO}\n          Top 10\n        </a>', text, count=1, flags=re.S)
            text = re.sub(r'(<nav class="mobile-nav" id="mobileNav"[^>]*>.*?<a href="/perks/">[^<]*</a>)',
                          lambda mm: mm.group(1) + '\n      <a href="/top-10/">Top 10 hotels</a>', text, count=1, flags=re.S)
        if 'id="mobileNav"' in text and 'href="/flight-tracker/"' not in text.split("</header>", 1)[0]:
            text = re.sub(r'(<nav class="mobile-nav" id="mobileNav"[^>]*>)', r'\1<a href="/flight-tracker/">Track a flight</a>', text, count=1)
        if 'class="header-actions">' in text and "nav-app-pill" not in text:
            text = text.replace('class="header-actions">', 'class="header-actions">' + pill, 1)
            if 'id="mobileNav"' in text:
                text = re.sub(r'(<nav class="mobile-nav" id="mobileNav"[^>]*>)', r'\1<a href="/app/">Get the StayOdds app</a>', text, count=1)
        missing = [(h, t) for h, t in foot_links if f'href="{h}"' not in text.split("<footer", 1)[-1]] if "<footer" in text else foot_links
        if missing:
            links = "".join(f'<a href="{h}" data-t>{t}</a>' for h, t in missing)
            if '<div class="footer-links">' in text:
                text = text.replace('<div class="footer-links">', '<div class="footer-links">' + links, 1)
            elif "</footer>" in text:
                text = text.replace("</footer>", f'<nav class="so-foot-app" aria-label="StayOdds">{links}</nav></footer>', 1)
            else:
                text = text.replace("</body>", f'<footer class="so-foot-min" style="padding:22px 16px 30px;border-top:1px solid #E6D6C5;font-size:14px">'
                                    f'<nav class="so-foot-app" aria-label="StayOdds">{links}</nav></footer></body>', 1)
        if text != orig:
            if "so-app-pill-css" not in text and "</head>" in text:
                text = text.replace("</head>", app_css + "</head>", 1)
            page.write_text(text, encoding="utf-8")

    # every page: a slim "better in the app" bar at the very top with the official store badges (Oliver, 19 Dec 2026:
    # the best experience is the app). Phones see only their own store's badge, computers both; iPhone Safari already
    # shows Apple's own Smart App Banner (apple-itunes-app above), so the bar stays hidden there. Hidden in ?embed=1
    # views (the app opens some pages inside itself) and for the rest of the visit once closed.
    # Its own colour, so it reads as a second thing above the orange menu bar (Oliver, 2 Jan 2027: "not like all molded into one")
    app_bar = (
        '<style id="so-appbar-css">.so-appbar{display:flex;align-items:center;gap:10px;justify-content:center;flex-wrap:wrap;'
        'background:#0B6E73;color:#fff;padding:10px 44px 10px 16px;position:relative;font:600 15px/1.3 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;z-index:60}'
        '.so-appbar{box-sizing:border-box;max-width:100vw}.so-appbar[hidden]{display:none}.so-appbar .so-appbar-t{margin-right:4px}.so-appbar .so-appbar-t b{font-weight:800}'
        '.so-appbar .so-appbar-t span{color:#fff;font-weight:600}'
        '.so-appbar a.so-appbar-more{display:inline;line-height:inherit;color:#fff;font-weight:800;text-decoration:underline;'
        'text-underline-offset:3px;white-space:nowrap;margin-left:6px}.so-appbar a.so-appbar-more:hover{color:#FFE3D3}'
        '.so-appbar a{display:block;line-height:0;border-radius:7px}.so-appbar img{display:block;height:40px;width:auto}'
        '.so-appbar button{position:absolute;right:8px;top:50%;transform:translateY(-50%);width:32px;height:32px;border:0;border-radius:999px;'
        'background:transparent;color:#fff;opacity:.9;font-size:22px;line-height:1;cursor:pointer}.so-appbar button:hover{opacity:1}'
        '@media (max-width:640px){.so-appbar{justify-content:space-between;flex-wrap:nowrap;font-size:14px;padding-left:12px}.so-appbar .so-appbar-t span{display:none}'
        '.so-appbar .so-appbar-t{display:flex;flex-direction:column;gap:2px}.so-appbar a.so-appbar-more{margin-left:0;font-size:13px}}'
        '@media (max-width:640px){.so-appbar{gap:8px!important;padding-right:38px}.so-appbar .so-appbar-t{min-width:0}.so-appbar img{height:34px}}'
        '</style>'
        '<div class="so-appbar" id="soAppBar" role="region" aria-label="Get the StayOdds app" hidden>'
        '<span class="so-appbar-t"><b>StayOdds is better in the app.</b> <span>Free on iPhone, iPad and Android.</span>'
        # Oliver 19 Dec 2026: a way to see what the app does before downloading it (the guide)
        ' <a class="so-appbar-more" href="/guide/">See what it can do</a></span>'
        '<a class="so-ab-ios" href="https://apps.apple.com/app/id6839838086" target="_blank" rel="noopener">'
        '<img src="/assets/app-page/store/badge-app-store.webp?v=1" width="479" height="160" alt="Download on the App Store" /></a>'
        '<a class="so-ab-android" href="https://play.google.com/store/apps/details?id=com.stayodds.app" target="_blank" rel="noopener">'
        '<img src="/assets/app-page/store/badge-google-play.webp?v=1" width="538" height="160" alt="Get it on Google Play" /></a>'
        '<button type="button" aria-label="Close">&times;</button></div>'
        '<script>(function(){var b=document.getElementById("soAppBar");if(!b)return;var u=navigator.userAgent,'
        'ios=/iPhone|iPad|iPod/.test(u)||(/Macintosh/.test(u)&&navigator.maxTouchPoints>1),and=/Android/i.test(u),'
        'safari=ios&&!/CriOS|FxiOS|EdgiOS|OPiOS|GSA\//.test(u),closed=false;'
        'try{closed=sessionStorage.getItem("soAppBarClosed")==="1"}catch(e){}'
        'if(closed||safari||/[?&]embed=1/.test(location.search))return;'
        'if(/^\\/guide\\//.test(location.pathname)){var m=b.querySelector(".so-appbar-more");if(m)m.remove()}'
        'if(ios)b.querySelector(".so-ab-android").remove();if(and)b.querySelector(".so-ab-ios").remove();b.hidden=false;'
        'b.querySelector("button").addEventListener("click",function(){b.remove();try{sessionStorage.setItem("soAppBarClosed","1")}catch(e){}});})();</script>'
    )
    n_bar = 0
    for page in DIST.rglob("*.html"):
        rel = page.relative_to(DIST).as_posix()
        if rel.split("/")[0] in ("app", "link", "flight", "flight-tracker", "vote") or rel.split("/")[1:2] in (["app"], ["link"], ["flight"], ["flight-tracker"], ["vote"]):
            continue  # the app page has the badges at the top already; /link is the app's sync hand-off; /flight has its own store buttons
        text = page.read_text(encoding="utf-8")
        if "so-appbar" in text or 'http-equiv="refresh"' in text:
            continue
        m_body = re.search(r"<body\b[^>]*>", text)
        if not m_body:
            continue
        text = text[: m_body.end()] + "\n" + app_bar + text[m_body.end():]
        page.write_text(text, encoding="utf-8")
        n_bar += 1
    print(f"App bar added to {n_bar} pages")

    # last of all: our own orange and green, and light for everybody whatever the device is set to (scripts/build_night.py)
    from build_night import apply as apply_night
    print(f"Light for everybody: {apply_night(DIST)} files")

    print(
        f"BUILT STAYODDS.COM BUNDLE -> {DIST}\n"
        f"  Root comparator: /index.html + /compare/ alias\n"
        f"  Hub views: /hotels/ + /brands/\n"
        f"  Hotel SEO pages: {hotel_count} -> /stayodds/<slug>/\n"
        f"  Destination guides: {len(dest_slugs)} -> /destinations/<slug>/\n"
        f"  Sitemap URLs: {len(urls)} -> /sitemap.xml\n"
        f"  Tracking: GA4 {STAYODDS_GA4_ID} + Travelpayouts Drive {_TP_CODE} (project {_TP_ID}) + AdSense"
    )


if __name__ == "__main__":
    main()
