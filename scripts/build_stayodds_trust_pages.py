"""Build first-party trust pages for https://stayodds.com:
  /about/, /methodology/, /contact/, /privacy/, /terms/

Uses the shared StayOdds header/footer shell so light/dark mode, navigation,
and Poppins typography stay 100% consistent with the rest of stayodds.com.
"""
from __future__ import annotations

from count_sync import over_thousands
from site_look import hero, page_photo

import re
from pathlib import Path

TRUST_CSS = """
<style>
.so-trust-wrap{max-width:920px;margin:0 auto;padding:32px 20px 68px}
.so-trust-wrap .pg-hero{margin-bottom:16px}
.so-trust-card{background:#fff;border-radius:24px;padding:26px 28px;margin-bottom:14px}
.so-trust-card h2{margin:0 0 10px;font-size:26px;font-weight:800;letter-spacing:-.03em;line-height:1.15;color:#0F2B33}
.so-trust-card h3{margin:18px 0 6px;font-size:19px;font-weight:800;color:#0F2B33}
.so-trust-card p,.so-trust-card li{font-size:17px;line-height:1.6;color:#3B352E}
.so-trust-card ul,.so-trust-card ol{margin:8px 0 0;padding-left:20px;display:grid;gap:10px}
.so-trust-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:16px}
.so-cat-box{border-radius:20px;padding:18px;background:#FBDCC4}
.so-cat-box:nth-child(2){background:#CFE7F5}.so-cat-box:nth-child(3){background:#CDEBE6}.so-cat-box:nth-child(4){background:#FFE3B8}.so-cat-box:nth-child(5){background:#F9D3D3}.so-cat-box:nth-child(6){background:#DDF0D2}
.so-cat-box strong{display:block;font-size:21px;font-weight:800;letter-spacing:-.02em;line-height:1.15;color:#0F2B33;margin-bottom:6px}
.so-cat-box span{display:block;font-size:15.5px;line-height:1.45;color:#2B3A3E}
.so-trust-links{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
.so-trust-links a{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:9px 18px;border-radius:999px;background:#FFEFE4;color:#C2410C;font-size:16px;font-weight:800;text-decoration:none}
.so-trust-links a:hover{background:#E8501A;color:#fff}
@media (max-width:760px){.so-trust-wrap{padding:16px 16px 48px}.so-trust-grid{grid-template-columns:1fr 1fr}.so-trust-card{padding:22px 20px}.so-trust-card h2{font-size:23px}}
@media (max-width:430px){.so-trust-grid{grid-template-columns:1fr}}
</style>
"""

PAGES: dict[str, dict[str, str]] = {
    "about": {
        "title": "About StayOdds: Independent Luxury Hotel Comparisons",
        "description": "Who runs StayOdds, how our self-funded stays with The Uncharted Itinerary work, and why we compare luxury hotels across critics, guests, and first-hand visits.",
        "schema_type": "AboutPage",
        "body": """
    <div class="so-trust-wrap">
      <section class="so-trust-hero">
        <span class="so-trust-kicker">About StayOdds.</span>
        <h1>Critics, real guests and the stays we pay for ourselves</h1>
        <p>StayOdds is an independent luxury hotel guide made by Oliver and the team behind <a href="https://uncharteditinerary.com/">The Uncharted Itinerary</a>. We built it because awards rarely tell you whether a $1,500-a-night resort is worth it for the people who actually pay to stay there.</p>
      </section>

      <section class="so-trust-card">
        <h2>Why We Built StayOdds</h2>
        <p>Choosing a luxury hotel usually means ten open tabs: MICHELIN Keys and Forbes Five-Star lists, magazine reviews, Google and Tripadvisor scores, loyalty perks and YouTube room tours. StayOdds puts the public ratings, the awards and our own filmed stays on one page for each of <strong>{{TOTAL_HOTELS}} luxury hotels</strong> worldwide.</p>
        <p>Each hotel page shows what critics and awards say next to what guests say, and the gap between the two, so you can see where a hotel's reputation holds up and where it doesn't.</p>
      </section>

      <section class="so-trust-card">
        <h2>Independence and self-funded stays</h2>
        <ul>
          <li>Hotels can't pay to rank higher, to remove bad guest reviews or to change their StayOdds percentage.</li>
          <li>Hotels marked <em>Uncharted Verified</em> are stays we paid for, filmed and published on <a href="https://www.youtube.com/@TheUnchartedItinerary" target="_blank" rel="noopener noreferrer">@TheUnchartedItinerary</a>. If a hotel ever gives us a media rate or anything free, we say so in the review.</li>
          <li>We only show scores that exist. If a source has no rating for a hotel, the space stays blank.</li>
        </ul>
      </section>

      <section class="so-trust-card">
        <h2>How we check the numbers</h2>
        <p>Every guest score on StayOdds is copied from the site that publishes it, with the number of reviews behind it: Google, Tripadvisor, Booking.com, Expedia and other booking sites. We only use a listing when it is the exact hotel you would book. If a resort shares one listing with a separate villa or tower, that part gets no guest score rather than borrowing one. When a hotel is renamed or rebuilt, its older reviews are not carried over.</p>
        <p>Critic scores come from published reviews that give a number, such as Forbes or LaListe. Awards like MICHELIN Keys are listed by name and linked to the source, but never turned into points. Prices are real nightly rates from our own checks, dated, and never estimated.</p>
        <p>Hotels close, reopen and change hands. When we learn a hotel has closed for good, it leaves the list. When it is closed for a renovation or a rebuild, its page says so, with the reopening plans the owners have published.</p>
      </section>

      <section class="so-trust-card">
        <h2>Our own stays</h2>
        <p>Oliver and Novi pay for their own rooms, film the stay and score it out of 25 across six categories: value, the room, facilities, resort feel, food, and service. Those scores, and the written reviews that go with them, make up the first-hand part of StayOdds. Where we have stayed, our score counts for 70% of the hotel's StayOdds percentage, and guests and critics make up the rest.</p>
      </section>

      <section class="so-trust-card">
        <h2>The StayOdds app and The Uncharted Itinerary</h2>
        <p>StayOdds is available on the web at <a href="https://stayodds.com/">stayodds.com</a> and in the <a href="https://apps.apple.com/app/id6839838086" target="_blank" rel="noopener noreferrer">iPhone app</a> and the <a href="https://play.google.com/store/apps/details?id=com.stayodds.app" target="_blank" rel="noopener noreferrer">Android app</a>. For full room tours and written reviews, visit <a href="https://uncharteditinerary.com/">uncharteditinerary.com</a>.</p>
        <div class="so-trust-links">
          <a href="/methodology/">Read Our Scoring Methodology &rarr;</a>
          <a href="/hotels/">Explore the World Map &rarr;</a>
          <a href="/brands/">View Brand Leaderboard &rarr;</a>
          <a href="/contact/">Contact Us &rarr;</a>
        </div>
      </section>
    </div>
""",
    },
    "methodology": {
        "title": "StayOdds Methodology — How We Score & Compare Luxury Hotels",
        "description": "How the StayOdds percentage, Hype vs. Reality Opinion Gap, official award signals, and our 6-category first-hand hotel scorecard are calculated.",
        "schema_type": "WebPage",
        "body": """
    <div class="so-trust-wrap">
      <section class="so-trust-hero">
        <span class="so-trust-kicker">Scoring Methodology</span>
        <h1>How StayOdds Calculates Every Hotel Score</h1>
        <p>Every StayOdds score is built from ratings you can check yourself, and no hotel pays for its place. This page explains how we work out the StayOdds percentage, the Opinion Gap and the six-category scorecard we use on our own stays.</p>
      </section>

      <section class="so-trust-card">
        <h2>1. The StayOdds Percentage (0&ndash;100%)</h2>
        <p>Each hotel&rsquo;s StayOdds score blends only the verified numeric signals available for that property:</p>
        <ul>
          <li><strong>Verified Guest Consensus:</strong> Normalized guest ratings from public review platforms (Google Reviews and Tripadvisor, weighted by review volume where available, with no single site counting for more than 40% of the guest score) so real paying travellers carry primary weight.</li>
          <li><strong>Sourced Editorial Critics &amp; Official Awards:</strong> Direct, linked ratings from established hotel critics alongside official distinctions including MICHELIN Keys (1, 2, or 3 Keys), Forbes Travel Guide Star Awards, The World&rsquo;s 50 Best Hotels, La Liste, and Travel + Leisure World&rsquo;s Best.</li>
          <li><strong>First-Hand Uncharted Stay Score:</strong> For the {{VISITED_HOTELS}} properties we have personally stayed at and filmed, our own scored stay is blended directly into the StayOdds percentage and clearly badged as <em>First-Hand Verified</em>.</li>
        </ul>
      </section>

      <section class="so-trust-card">
        <h2>2. Our 6-Category First-Hand Scorecard</h2>
        <p>When we personally stay at a hotel and publish a full scored review, we evaluate six practical pillars that actually determine whether a luxury stay feels worth the nightly rate:</p>
        <div class="so-trust-grid">
          <div class="so-cat-box">
            <strong>1. Value</strong>
            <span>Does the total experience justify the real cash or points rate, resort fees, transfer costs, and dining prices?</span>
          </div>
          <div class="so-cat-box">
            <strong>2. Room</strong>
            <span>Suite or villa layout, privacy, soundproofing, bed comfort, bathroom design, maintenance, and natural light.</span>
          </div>
          <div class="so-cat-box">
            <strong>3. Facilities</strong>
            <span>Pools, beach access and swimability, gym, spa, kids&rsquo; clubs, boats/water sports, and practical on-property amenities.</span>
          </div>
          <div class="so-cat-box">
            <strong>4. Resort Feel</strong>
            <span>Atmosphere, landscaping, sense of place, crowd density, visual design, and whether the property feels genuinely special.</span>
          </div>
          <div class="so-cat-box">
            <strong>5. Food</strong>
            <span>Breakfast quality, restaurant variety, execution, pricing fairness, and in-villa or poolside dining consistency.</span>
          </div>
          <div class="so-cat-box">
            <strong>6. Service &amp; Communication</strong>
            <span>Pre-arrival coordination, butler or concierge responsiveness, warmth, pacing, and how smoothly issues are resolved.</span>
          </div>
        </div>
        <p style="margin-top:14px;"><em>Note on earlier reviews:</em> Earlier filmed stays in our archive recorded Facilities and Resort Feel together under a single Grounds / Vibe score out of 5. We display those legacy stays honestly as recorded and never invent or split numbers retroactively.</p>
      </section>

      <section class="so-trust-card">
        <h2>3. Hype vs. Reality (Opinion Gap)</h2>
        <p>We compare critic and award prestige against real guest ratings. When guest scores run significantly higher than critic expectations, a hotel is flagged as a strong real-world performer; when prestige outpaces guest satisfaction, we highlight the gap so you can check recent guest feedback before booking.</p>
      </section>

      <section class="so-trust-card">
        <h2>4. Data Accuracy &amp; Corrections</h2>
        <p>Hotel ownership, brand affiliations, loyalty perk programs (such as Four Seasons Preferred Partner, Marriott STARS, Virtuoso, or Hyatt Priv&eacute;), and guest scores evolve over time. If you spot an outdated fact or broken link, please <a href="/contact/">contact us</a> and we will verify and update it.</p>
        <div class="so-trust-links">
          <a href="/">Compare Hotels Side-by-Side &rarr;</a>
          <a href="/insights/">Explore Guest Insights &rarr;</a>
          <a href="/about/">About StayOdds &rarr;</a>
        </div>
      </section>
    </div>
""",
    },
    "contact": {
        "title": "Contact Us: Corrections, Methodology & Press | StayOdds",
        "description": "Contact the StayOdds and The Uncharted Itinerary team for hotel data corrections, resort requests, methodology questions, or press inquiries.",
        "schema_type": "ContactPage",
        "body": """
    <div class="so-trust-wrap">
      <section class="so-trust-hero">
        <span class="so-trust-kicker">Contact StayOdds.</span>
        <h1>Get in Touch With the StayOdds Team</h1>
        <p>Questions about a hotel score, a resort you want added to the database, or a factual correction? We read every message directly.</p>
      </section>

      <section class="so-trust-card">
        <h2>Direct Email</h2>
        <p>Email us at <a href="mailto:hello@uncharteditinerary.com"><strong>hello@uncharteditinerary.com</strong></a>. We typically reply within 2&ndash;4 business days (a little longer when we are filming on location).</p>
        <h3>Best reasons to write</h3>
        <ul>
          <li><strong>Hotel data corrections:</strong> Renovations, brand changes, loyalty perk updates, or map pin corrections.</li>
          <li><strong>Resort requests:</strong> Suggest a luxury property to add to StayOdds (you can also use the <em>+ Request a Resort</em> button in the footer).</li>
          <li><strong>Methodology &amp; press:</strong> Questions about our scoring formula, guest insights datasets, or media quotes.</li>
          <li><strong>Privacy &amp; legal requests:</strong> Data inquiries, copyright questions, or policy clarifications.</li>
        </ul>
      </section>

      <section class="so-trust-card">
        <h2>Editorial Boundaries</h2>
        <p>Please note that we do not accept paid placements, sponsored score boosts, or requests to hide verified public guest ratings. All reviews and scores remain editorially independent.</p>
        <div class="so-trust-links">
          <a href="/methodology/">Scoring Methodology &rarr;</a>
          <a href="/about/">About StayOdds &rarr;</a>
          <a href="/privacy/">Privacy Policy &rarr;</a>
          <a href="/terms/">Terms of Use &rarr;</a>
        </div>
      </section>
    </div>
""",
    },
    "privacy": {
        "title": "Privacy Policy | StayOdds",
        "description": "Privacy Policy for stayodds.com and the StayOdds app explaining what the app stores and sends, analytics, Google AdSense advertising cookies, affiliate links, local browser storage, and your privacy choices.",
        "schema_type": "WebPage",
        "body": """
    <div class="so-trust-wrap">
      <section class="so-trust-hero">
        <span class="so-trust-kicker">Privacy Policy</span>
        <h1>StayOdds Privacy &amp; Cookie Policy</h1>
        <p>Effective date: 25 December 2026 &bull; Applies to <strong>stayodds.com</strong> and the <strong>StayOdds app</strong> (operated by The Uncharted Itinerary).</p>
      </section>

      <section class="so-trust-card">
        <h2>1. Information We Collect</h2>
        <p>StayOdds does not require account registration or login to browse, compare hotels, or build trip itineraries.</p>
        <ul>
          <li><strong>Local browser storage:</strong> Your saved hotel shortlists, Trip Planner itineraries, and language/display preferences are stored locally in your browser&rsquo;s <code>localStorage</code> and are not sent to our servers unless you open or edit a shared trip, submit a resort request or email us.</li>
          <li><strong>Contact emails:</strong> If you email <a href="mailto:hello@uncharteditinerary.com">hello@uncharteditinerary.com</a>, we use your email address solely to respond to your inquiry.</li>
          <li><strong>Analytics:</strong> We use privacy-focused GoatCounter and Google Analytics 4 (GA4) to understand aggregate page traffic, popular destinations, and site performance, and Microsoft Clarity for heatmaps and recordings of how pages are used, so we can fix layout problems.</li>
        </ul>
      </section>

      <section class="so-trust-card">
        <h2>2. Advertising &amp; Google AdSense</h2>
        <p>StayOdds uses Google AdSense to display advertisements. Third-party vendors, including Google, use cookies to serve ads based on a user&rsquo;s prior visits to this website or other websites.</p>
        <p>Google&rsquo;s use of advertising cookies enables it and its partners to serve ads to you based on your visit to StayOdds and/or other sites on the Internet. You may opt out of personalized advertising at any time by visiting <a href="https://adssettings.google.com/" target="_blank" rel="noopener noreferrer">Google Ads Settings</a> or <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener noreferrer">aboutads.info</a>.</p>
      </section>

      <section class="so-trust-card">
        <h2>3. Affiliate Partners &amp; Outbound Links</h2>
        <p>Some outbound links to hotel booking platforms (such as Booking.com, Expedia, Hotels.com, Agoda, Trip.com), flights, tours, eSIMs, and travel cards are affiliate links managed via partners including Travelpayouts. When you click an outbound link, that partner&rsquo;s own privacy and cookie policy applies.</p>
      </section>

      <section class="so-trust-card" id="app">
        <h2>4. The StayOdds App (iPhone, iPad &amp; Android)</h2>
        <ul>
<!--APP_PRIVACY-->        </ul>
      </section>

      <section class="so-trust-card">
        <h2>5. Your Rights &amp; Contact</h2>
        <p>Depending on your region (including UK/EEA GDPR and California CCPA), you may request access to, correction of, or deletion of personal data you have directly shared with us. Contact <a href="mailto:hello@uncharteditinerary.com">hello@uncharteditinerary.com</a> for any privacy request.</p>
      </section>
    </div>
""",
    },
    "terms": {
        "title": "Terms of Use & Affiliate Disclosure | StayOdds",
        "description": "Terms of Use, editorial independence statement, pricing disclaimer, and affiliate disclosure for the StayOdds app and stayodds.com.",
        "schema_type": "WebPage",
        "body": """
    <div class="so-trust-wrap">
      <section class="so-trust-hero">
        <span class="so-trust-kicker">Terms of Use</span>
        <h1>StayOdds Terms of Use &amp; Disclosures</h1>
        <p>Effective date: 29 December 2026 &bull; These terms cover the <strong>StayOdds app</strong> (iPhone, iPad, Apple Watch, Android and Wear OS) and <strong>stayodds.com</strong>. By using either, you agree to them.</p>
      </section>

      <section class="so-trust-card">
        <h2>1. Informational &amp; Editorial Purpose</h2>
        <p>StayOdds provides luxury hotel comparisons, aggregated public rating snapshots, award references, and first-hand travel commentary for general informational purposes. Hotel rates, room availability, loyalty perks, renovation status, and transfer policies change frequently &mdash; always confirm final booking terms directly with the hotel or your booking provider before paying.</p>
      </section>

      <section class="so-trust-card">
        <h2>2. Affiliate &amp; Advertising Disclosure</h2>
        <p>StayOdds is free to use. The app shows no ads; the website shows display advertising (Google AdSense). We also earn affiliate commissions when people book hotels, flights, tours, eSIMs, or travel products through partner links in the app or on the website. This comes at zero extra cost to you and <strong>never</strong> influences our StayOdds percentages, brand rankings, or first-hand hotel scores.</p>
      </section>

      <section class="so-trust-card">
        <h2>3. The StayOdds App</h2>
        <p>You may install the app on your own devices and use it for your own travel. The app is free. If we ever add a paid feature, the price will be shown before you pay, and Apple or Google will take the payment under their own terms.</p>
        <p><strong>Flights:</strong> times, gates, delays and plane positions come from airlines, airports and public flight receivers. They can be late, wrong or missing. Always check with your airline or the airport screens, and never rely on the app alone to catch a flight.</p>
        <p><strong>Prices:</strong> a &ldquo;usual price&rdquo; is a guide, not an offer. The price you pay is the one shown by the hotel or booking site when you book.</p>
        <p><strong>Alerts, widgets and maps:</strong> these depend on your phone, its settings and your connection, so they may arrive late or not at all.</p>
        <p><strong>Shared trips:</strong> anyone with the link to a trip you share can see and change it. Only share it with people you trust, and only add details you are happy for them to see.</p>
        <p><strong>Fair use:</strong> do not copy our data in bulk, break into the service or use it for anything unlawful.</p>
        <p>How the app handles your data is in our <a href="/privacy/">Privacy Policy</a>. If you got the app from Apple, Apple&rsquo;s <a href="https://www.apple.com/legal/internet-services/itunes/dev/stdeula/">standard licence agreement</a> applies as well.</p>
      </section>

      <section class="so-trust-card">
        <h2>4. Intellectual Property</h2>
        <p>Original StayOdds copy, scoring methodology presentation, custom graphics, and first-hand reviews belong to The Uncharted Itinerary / StayOdds. Third-party hotel names, brand trademarks, and official award designations (such as MICHELIN Keys or Forbes Five-Star) belong to their respective owners and are referenced strictly for editorial identification.</p>
      </section>

      <section class="so-trust-card">
        <h2>5. Limitation of Liability</h2>
        <p>We strive for accuracy across all hotel profiles, but StayOdds is provided &ldquo;as is&rdquo; without warranties of any kind. We are not a travel agency or booking merchant and are not responsible for reservations, cancellations, or experiences fulfilled by third-party hotels or booking platforms. Nothing in these terms limits rights you have under consumer law.</p>
      </section>

      <section class="so-trust-card">
        <h2>6. Contact</h2>
        <p>StayOdds is run by Oliver Khademi, trading as The Uncharted Itinerary, 3-5 Carlisle Road, Eastbourne BN21 4BT, United Kingdom.</p>
        <p>Questions about these terms can be sent to <a href="mailto:hello@uncharteditinerary.com">hello@uncharteditinerary.com</a>.</p>
      </section>
    </div>
""",
    },
}


def app_privacy_items() -> str:
    """The app's list, read from privacy/index.html (uncharteditinerary.com/privacy), so both pages always say the same."""
    html = (Path(__file__).resolve().parent.parent / "privacy" / "index.html").read_text(encoding="utf-8")
    section = html[html.index("6. The StayOdds App"):]
    items = section[section.index("<ul"):section.index("</ul>")]
    found = re.findall(r"<li>.*?</li>", items, re.S)
    if len(found) < 10:
        raise SystemExit("privacy/index.html: the StayOdds app list was not found")
    return "".join(f"          {x}\n" for x in found)


def write_stayodds_trust_pages(
    dist: Path,
    shell_html: str,
    total_hotels: int,
    visited_hotels: int,
) -> list[str]:
    """Generate /about/, /methodology/, /contact/, /privacy/, /terms/ inside dist."""
    m_head = re.search(r"([\s\S]*?</header>)", shell_html)
    m_foot = re.search(r"(<footer[\s\S]*)", shell_html)
    if not m_head or not m_foot:
        raise RuntimeError("Could not extract header/footer shell for StayOdds trust pages")

    head_tpl = m_head.group(1)
    foot_tpl = m_foot.group(1)
    # Remove page-specific scripts/active markers from shell
    head_tpl = re.sub(r' class="active" aria-current="page"', "", head_tpl)
    head_tpl = re.sub(r' aria-current="page"', "", head_tpl)
    foot_tpl = re.sub(r'<script[^>]+src="[^"]*(?:hotels|compare|brands)\.js[^"]*"[^>]*></script>\s*', "", foot_tpl)

    created: list[str] = []
    for slug, cfg in PAGES.items():
        url = f"https://stayodds.com/{slug}/"
        h = head_tpl
        h = re.sub(r"<title>[\s\S]*?</title>", f"<title>{cfg['title']}</title>", h, count=1)
        h = re.sub(
            r'<meta name="description" content="[^"]*"\s*/?>',
            f'<meta name="description" content="{cfg["description"]}" />',
            h,
            count=1,
        )
        h = re.sub(
            r'<link rel="canonical" href="[^"]*"\s*/?>',
            f'<link rel="canonical" href="{url}" />',
            h,
            count=1,
        )
        h = re.sub(
            r'<meta property="og:title" content="[^"]*"\s*/?>',
            f'<meta property="og:title" content="{cfg["title"]}" />',
            h,
            count=1,
        )
        h = re.sub(
            r'<meta property="og:description" content="[^"]*"\s*/?>',
            f'<meta property="og:description" content="{cfg["description"]}" />',
            h,
            count=1,
        )
        h = re.sub(
            r'<meta property="og:url" content="[^"]*"\s*/?>',
            f'<meta property="og:url" content="{url}" />',
            h,
            count=1,
        )
        # Replace page-specific JSON-LD with clean trust page JSON-LD
        ld_json = (
            '<script type="application/ld+json">\n'
            "  {\n"
            '    "@context": "https://schema.org",\n'
            f'    "@type": "{cfg["schema_type"]}",\n'
            f'    "name": "{cfg["title"]}",\n'
            f'    "url": "{url}",\n'
            '    "publisher": {\n'
            '      "@type": "Organization",\n'
            '      "name": "StayOdds by The Uncharted Itinerary",\n'
            '      "url": "https://stayodds.com/"\n'
            "    }\n"
            "  }\n"
            "  </script>"
        )
        h = re.sub(r'<script type="application/ld\+json">[\s\S]*?</script>', ld_json, h, count=1)
        h = h.replace("</head>", f"{TRUST_CSS}\n</head>", 1)

        body = (
            cfg["body"].replace("<!--APP_PRIVACY-->", app_privacy_items() if slug == "privacy" else "")
            .replace("{{TOTAL_HOTELS}}", over_thousands(total_hotels))
            .replace("{{VISITED_HOTELS}}", f"{visited_hotels:,}")
        )
        # the plain title box becomes a photo with the same words
        img, credit = page_photo(slug)
        body = re.sub(r'<section class="so-trust-hero">\s*<span class="so-trust-kicker">(.*?)</span>\s*<h1>(.*?)</h1>\s*<p>(.*?)</p>\s*</section>',
                      lambda m: hero(img, m[1], m[2], m[3], credit=credit), body, count=1, flags=re.S)
        page_html = f"{h}\n  <main>\n{body}\n  </main>\n\n  {foot_tpl}"
        out_dir = dist / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(page_html, encoding="utf-8")
        created.append(f"/{slug}/")

    return created
