"""Build https://stayodds.com/trips/ — Web Trip Builder mirroring iOS & Android Trip Builder v2."""
from __future__ import annotations

import re
from pathlib import Path

TRIPS_CSS = """
<style>
.tb-wrap{max-width:1400px;margin:0 auto;padding:24px 18px 64px}
.tb-head{margin-bottom:18px}
.tb-head .tb-kicker{font-size:11.5px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#C2410C}
.tb-head h1{font-size:clamp(26px,4vw,36px);font-weight:900;letter-spacing:-.03em;margin:4px 0 6px;color:#1B1A17}
.tb-head p{color:#4A443C;margin:0;font-size:15px}
.tb-tabs{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.tb-trip-pill{display:inline-flex;align-items:center;gap:7px;padding:9px 15px;border-radius:999px;border:1px solid #F2D7C3;background:#FFEFE4;color:#1B1A17;font-weight:800;font-size:13.5px;cursor:pointer}
.tb-trip-pill.on{background:#E8501A;border-color:#E8501A;color:#FFFFFF}
.tb-cnt{background:#FFFFFF;color:#C2410C;padding:1px 7px;border-radius:999px;font-size:11.5px;font-weight:800}
.tb-trip-pill.on .tb-cnt{background:rgba(255,255,255,.22);color:#FFFFFF}
.tb-trip-new{padding:9px 15px;border-radius:999px;border:1.5px solid #E8501A;background:#FFFFFF;color:#E8501A;font-weight:800;font-size:13.5px;cursor:pointer}
.tb-summary{background:#FFEFE4;border:1px solid #F2D7C3;border-radius:24px;padding:20px;margin-bottom:18px;display:grid;gap:12px}
.tb-sum-top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.tb-sum-top h2{margin:2px 0 0;font-size:24px;font-weight:900;color:#1B1A17;letter-spacing:-.02em}
.tb-kicker{font-size:10.5px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#C2410C}
.tb-avg{text-align:right}
.tb-avg strong{display:block;font-size:34px;line-height:1;font-weight:900;color:#E8501A;letter-spacing:-.04em}
.tb-avg small{font-size:9.5px;font-weight:800;letter-spacing:.08em;color:#C2410C}
.tb-meta-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.tb-date-pill,.tb-stat-pill{display:inline-flex;align-items:center;gap:6px;padding:7px 12px;border-radius:999px;background:#FFFFFF;border:1px solid #F2D7C3;font-size:13px;font-weight:700;color:#1B1A17}
.tb-date-pill input{border:0;background:transparent;font:inherit;font-weight:800;color:#1B1A17;cursor:pointer}
.tb-months{display:flex;flex-wrap:wrap;gap:6px}
.tb-m{padding:6px 12px;border-radius:999px;border:1px solid #F2D7C3;background:#FFFFFF;color:#1B1A17;font-size:12.5px;font-weight:800;cursor:pointer}
.tb-m.on{background:#E8501A;border-color:#E8501A;color:#FFFFFF}
.tb-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.tb-btn-primary,.tb-btn-deep,.tb-btn-outline,.tb-btn-icon{padding:10px 16px;border-radius:14px;font-size:13.5px;font-weight:800;cursor:pointer;border:1px solid transparent}
.tb-btn-primary{background:#E8501A;color:#FFFFFF}
.tb-btn-deep{background:#C2410C;color:#FFFFFF}
.tb-btn-outline{background:#FFFFFF;border-color:#F2D7C3;color:#1B1A17}
.tb-btn-icon{background:#FFFFFF;border-color:#F2D7C3;color:#6B6257;padding:10px 12px}
.tb-btn-primary:disabled,.tb-btn-deep:disabled,.tb-btn-outline:disabled{opacity:.45;cursor:not-allowed}
.tb-toast{font-size:13px;font-weight:800;color:#C2410C}
.tb-grid{display:grid;grid-template-columns:minmax(0,1.38fr) minmax(0,1fr);gap:22px;align-items:start}
@media (max-width:960px){.tb-grid{grid-template-columns:1fr}}
.tb-left{display:grid;gap:14px;position:sticky;top:84px}
@media (max-width:960px){.tb-left{position:static}}
.tb-map-card{position:relative;border-radius:24px;overflow:hidden;border:1px solid #F2D7C3;background:#F3ECE2}
.tb-map{width:100%;height:min(68vh,660px);min-height:520px}
@media (max-width:960px){.tb-map{height:390px;min-height:360px}}
.tb-map-strip{position:absolute;left:12px;right:12px;bottom:12px;z-index:450;background:rgba(255,239,228,.96);border:1px solid #F2D7C3;border-radius:14px;padding:9px 14px;text-align:center;font-size:13px;font-weight:800;color:#1B1A17}
.tb-pin{width:32px;height:32px;border-radius:50%;background:#E8501A;color:#FFFFFF;border:2.5px solid #FFFFFF;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:13px;box-shadow:0 4px 12px rgba(27,26,23,.25)}
.tb-budget{background:#FFEFE4;border:1px solid #F2D7C3;border-radius:20px;padding:16px;display:grid;gap:8px}
.tb-b-row{display:flex;justify-content:space-between;font-size:13.5px;color:#4A443C}
.tb-b-row strong{color:#1B1A17}
.tb-b-tot{border-top:1px solid #F2D7C3;padding-top:8px;margin-top:2px;font-weight:900;color:#1B1A17}
.tb-b-tot strong{color:#E8501A;font-size:18px}
.tb-stop{background:#FFEFE4;border:1px solid #F2D7C3;border-radius:22px;padding:16px;display:grid;gap:12px}
.tb-stop-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tb-stop-badge{background:#E8501A;color:#FFFFFF;padding:3px 10px;border-radius:999px;font-size:10.5px;font-weight:900;letter-spacing:.08em}
.tb-stop-dates{font-size:12.5px;font-weight:800;color:#C2410C}
.tb-stop-main{display:flex;gap:14px;align-items:center}
.tb-thumb{width:80px;height:68px;border-radius:13px;object-fit:cover;background:#FFFFFF;flex-shrink:0}
.tb-stop-info{flex:1;min-width:0}
.tb-stop-name{font-size:16.5px;font-weight:800;color:#1B1A17;text-decoration:none;display:block}
.tb-stop-name:hover{color:#E8501A}
.tb-stop-loc{font-size:13px;color:#4A443C;margin-top:2px}
.tb-rate-wrap{font-size:12.5px;font-weight:700;color:#C2410C;margin-top:5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.tb-rate-lbl{display:inline-flex;align-items:center;gap:2px;background:#FFFFFF;border:1px solid #F2D7C3;border-radius:999px;padding:2px 8px}
.tb-rate-inp{width:64px;border:0;background:transparent;font:inherit;font-weight:800;color:#1B1A17;outline:none}
.tb-stop-odds{text-align:right;min-width:64px}
.tb-stop-odds strong{display:block;font-size:28px;line-height:1;font-weight:900;color:#E8501A;letter-spacing:-.04em}
.tb-stop-odds small{font-size:9px;font-weight:800;letter-spacing:.08em;color:#C2410C}
.tb-stop-foot{display:flex;justify-content:space-between;align-items:center;border-top:1px solid #F2D7C3;padding-top:10px}
.tb-stepper{display:inline-flex;align-items:center;gap:10px;background:#FFFFFF;border:1px solid #F2D7C3;border-radius:999px;padding:4px 8px;font-size:13px;font-weight:800}
.tb-stepper button,.tb-move button{border:0;background:transparent;font-weight:900;cursor:pointer;padding:4px 8px;border-radius:8px;color:#1B1A17}
.tb-move{display:flex;gap:6px}
.tb-move button{background:#FFFFFF;border:1px solid #F2D7C3}
.tb-move button:disabled{opacity:.35;cursor:not-allowed}
.tb-conn{display:flex;flex-direction:column;align-items:center;padding:0 16px}
.tb-conn-line{width:2px;height:12px;background:#F2D7C3}
.tb-leg{width:100%;display:flex;align-items:center;gap:12px;padding:11px 14px;border-radius:16px;border:1px solid #F2D7C3;background:#FFFFFF;cursor:pointer;text-align:left}
.tb-leg.has-leg{border-color:#E8501A}
.tb-leg-ico{width:34px;height:34px;border-radius:50%;background:#FFEFE4;display:flex;align-items:center;justify-content:center;font-size:16px;flex-shrink:0}
.tb-leg-body{flex:1;min-width:0}
.tb-leg-body strong{display:block;font-size:13.5px;color:#1B1A17}
.tb-leg-body strong.tb-leg-add{color:#C2410C}
.tb-leg-body small{display:block;font-size:12px;color:#6B6257;margin-top:2px}
.tb-leg-arr{font-size:18px;color:#6B6257}
.tb-transfers{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin:8px 0}
.tb-transfer{display:inline-flex;align-items:center;gap:6px;padding:7px 12px;border-radius:999px;border:0;background:#FFEFE4;color:#C2410C;font-weight:700;font-size:13px;cursor:pointer;font-family:inherit}
.tb-transfer:hover{background:#FFE1CC}
.tb-airline{display:inline-flex;align-items:center;background:#FFFFFF;border:1px solid #E8DDD0;border-radius:999px;padding:3px 9px;margin-bottom:4px}
.tb-airline img{height:16px;max-width:110px;object-fit:contain;display:block}
.tb-empty,.tb-empty-stops{background:#FFEFE4;border:1px solid #F2D7C3;border-radius:24px;padding:30px 22px;text-align:center}
.tb-empty-ico{font-size:32px;margin-bottom:6px}
.tb-empty h2{margin:0 0 8px;font-size:22px;font-weight:900;color:#1B1A17}
.tb-empty p{color:#4A443C;max-width:480px;margin:0 auto 16px;font-size:14.5px;line-height:1.55}
.tb-starter-kicker{font-size:11px;font-weight:800;letter-spacing:.12em;color:#C2410C;margin:20px 0 10px}
.tb-starters{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;max-width:760px;margin:0 auto}
@media (max-width:700px){.tb-starters{grid-template-columns:1fr}}
.tb-starter{background:#FFFFFF;border:1px solid #F2D7C3;border-radius:16px;padding:14px;text-align:left;cursor:pointer;display:grid;gap:4px}
.tb-starter:hover{border-color:#E8501A}
.tb-starter strong{font-size:15px;color:#1B1A17}
.tb-starter span{font-size:12.5px;color:#4A443C}
.tb-starter em{font-style:normal;font-size:12.5px;font-weight:800;color:#E8501A;margin-top:4px}
.tb-modal{position:fixed;inset:0;z-index:1000;background:rgba(20,18,16,.58);display:none;align-items:center;justify-content:center;padding:20px}
.tb-modal-card{background:#FAF6F0;border:1px solid #F2D7C3;border-radius:24px;padding:20px;width:100%;max-width:540px;max-height:85vh;display:flex;flex-direction:column;gap:12px}
.tb-modal-head{display:flex;justify-content:space-between;align-items:center;gap:10px}
.tb-modal-head h3{margin:0;font-size:20px;font-weight:900;color:#1B1A17}
.tb-inp{width:100%;box-sizing:border-box;padding:11px 14px;border-radius:14px;border:1px solid #F2D7C3;background:#FFFFFF;font-size:14.5px;color:#1B1A17}
.tb-pick-list{overflow-y:auto;display:grid;gap:8px;max-height:55vh}
.tb-pick-row{display:flex;align-items:center;gap:10px;padding:10px;border-radius:16px;border:1px solid #F2D7C3;background:#FFFFFF;cursor:pointer;text-align:left}
.tb-pick-row.on{background:#FFEFE4;border-color:#E8501A}
.tb-pick-row img,.tb-pick-ph{width:54px;height:46px;border-radius:10px;object-fit:cover;background:#FFEFE4;flex-shrink:0}
.tb-pick-info{flex:1;min-width:0}
.tb-pick-info strong{display:block;font-size:14px;color:#1B1A17}
.tb-pick-info small{display:block;font-size:12px;color:#4A443C}
.tb-pick-btn{padding:6px 12px;border-radius:999px;background:#FFEFE4;color:#C2410C;font-size:12px;font-weight:800}
.tb-pick-row.on .tb-pick-btn{background:#E8501A;color:#FFFFFF}
</style>
"""


def write_trips(dist: Path, shell_html: str) -> list[str]:
    """Generate /trips/index.html inside .stayodds-dist/ using the shared site header/footer."""
    m_head = re.search(r"([\s\S]*?</header>)", shell_html)
    m_foot = re.search(r"(<footer[\s\S]*)", shell_html)
    if not m_head or not m_foot:
        raise RuntimeError("Could not extract header/footer from hotels template for /trips/")

    head_part = m_head.group(1)
    foot_part = m_foot.group(1)

    head_part = re.sub(
        r"<title>[\s\S]*?</title>",
        "<title>Trip Builder &amp; Route Map | StayOdds.</title>",
        head_part,
        count=1,
    )
    head_part = re.sub(
        r'<meta name="description" content="[^"]*"\s*/?>',
        '<meta name="description" content="Plan multi-hotel luxury itineraries, plot stops on an interactive route map, log flights and transfers, and save straight to Calendar (.ics)." />',
        head_part,
        count=1,
    )
    head_part = head_part.replace('class="active"', "")
    extra_trips_css = (
        ".tb-select-pill{display:inline-flex;align-items:center;gap:5px;padding:6px 11px;border-radius:999px;background:#FAF5EE;border:1px solid #DFCFC0;font-size:13px;font-weight:800;color:#141210}"
        ".tb-select-pill select{border:0;background:transparent;font:inherit;font-weight:800;color:#141210;cursor:pointer;outline:none}"
        ".tb-summary,.tb-stop,.tb-budget,.tb-empty,.tb-empty-stops{background:#FFFFFF!important;border-color:#DFCFC0!important;box-shadow:0 8px 22px rgba(27,26,23,.05)}"
        ".tb-live-pill{display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border-radius:999px;background:#DCFCE7;border:1px solid #86EFAC;color:#166534;font-size:12px;font-weight:800}"
        ".tb-live-pill.is-loading{background:#FFF4EC;border-color:#F2D7C3;color:#9A3412}"
        ".tb-btn-live{padding:10px 15px;border-radius:14px;font-size:13px;font-weight:800;cursor:pointer;border:1.5px solid #16A34A;background:#ECFDF5;color:#166534}"
        ".tb-btn-live:disabled{opacity:.55;cursor:wait}"
        "\n</style>"
    )
    head_part = head_part.replace("</head>", TRIPS_CSS.replace("</style>", extra_trips_css) + "\n</head>", 1)

    # Strip hotels.js from footer so only stayodds-trips.js mounts on /trips/
    foot_part = re.sub(r'<script[^>]*hotels\.js[^>]*></script>', "", foot_part)
    leaflet_tag = (
        ""
        if "leaflet.js" in foot_part
        else '  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>\n'
    )
    foot_part = foot_part.replace(
        "</body>",
        leaflet_tag + '  <script src="/assets/stayodds-trips.js?v=9" defer></script>\n</body>',
        1,
    )

    body_html = """
  <main class="tb-wrap">
    <div class="tb-head">
      <div class="tb-kicker">Trip Builder</div>
      <h1>Plan &amp; Map Your Luxury Trip</h1>
      <p>Pick hotels, plot them on the route map, add flights or transfers between stops, then save directly to Calendar (.ics) or export your itinerary.</p>
    </div>
    <div id="tbApp">
      <div class="tb-empty"><p>Loading StayOdds Trip Builder…</p></div>
    </div>

    <section class="tb-summary" aria-label="About the StayOdds Trip Planner" style="margin-top:28px;">
      <div class="tb-kicker">How Trip Planning Works on StayOdds</div>
      <h2 style="margin:0;font-size:20px;font-weight:800;color:#1B1A17;">Map Multi-Hotel Luxury Itineraries With Real StayOdds Scores</h2>
      <p style="margin:0;font-size:14.5px;line-height:1.68;color:#4A443C;">Luxury trips rarely stop at a single hotel &mdash; whether you are pairing Bangkok with Koh Samui, Tokyo with Kyoto and Okinawa, or splitting a Maldives escape across two atolls. The StayOdds Trip Planner lets you combine any of our 3,967 luxury properties onto one satellite route map, track your average trip StayOdds percentage, estimate nightly room and transfer budgets, and export your confirmed stops straight to Apple or Google Calendar (.ics).</p>
      <p style="margin:0;font-size:14.5px;line-height:1.68;color:#4A443C;">Every hotel added to your itinerary carries its verified guest consensus, official award status, and (where we have personally stayed) our six-category scorecard covering Value, Room, Facilities, Resort Feel, Food, and Service &amp; Communication. Start from a popular regional guide or review our <a href="/methodology/" style="color:#C2410C;font-weight:700;">scoring methodology</a>:</p>
      <div class="tb-meta-row" style="margin-top:4px;">
        <a class="tb-stat-pill" href="/destinations/thailand/" style="text-decoration:none;">Thailand Luxury Hotels &rarr;</a>
        <a class="tb-stat-pill" href="/destinations/maldives/" style="text-decoration:none;">Maldives Resorts &rarr;</a>
        <a class="tb-stat-pill" href="/destinations/japan/" style="text-decoration:none;">Japan Hotels &amp; Ryokans &rarr;</a>
        <a class="tb-stat-pill" href="/destinations/italy/" style="text-decoration:none;">Italy Luxury Stays &rarr;</a>
        <a class="tb-stat-pill" href="/destinations/bali-indonesia/" style="text-decoration:none;">Bali &amp; Indonesia &rarr;</a>
        <a class="tb-stat-pill" href="/hotels/" style="text-decoration:none;">Full World Map &rarr;</a>
      </div>
    </section>
  </main>

  <div id="tbPickerModal" class="tb-modal" role="dialog" aria-modal="true" aria-label="Pick hotels">
    <div class="tb-modal-card">
      <div class="tb-modal-head">
        <h3>Pick Hotels</h3>
        <button type="button" id="tbPickerClose" class="tb-btn-primary">Done</button>
      </div>
      <input type="search" id="tbPickerSearch" class="tb-inp" placeholder="Search 3,967 luxury hotels, cities, brands…" />
      <div id="tbPickerList" class="tb-pick-list"></div>
    </div>
  </div>

  <div id="tbLegModal" class="tb-modal" role="dialog" aria-modal="true" aria-label="Transport details">
    <div class="tb-modal-card">
      <div class="tb-modal-head">
        <div>
          <div class="tb-kicker">TRANSPORT BETWEEN STOPS</div>
          <h3 id="tbLegRoute">Transfer</h3>
        </div>
        <button type="button" id="tbLegClose" class="tb-btn-icon">✕</button>
      </div>
      <div id="tbLegModes" class="tb-months"></div>
      <input type="text" id="tbLegCarrier" class="tb-inp" placeholder="Flight / Carrier (e.g. Bangkok Airways PG125)" />
      <div style="display:flex;gap:10px">
        <input type="text" id="tbLegDuration" class="tb-inp" placeholder="Duration (e.g. 1h 05m)" />
        <input type="number" id="tbLegCost" class="tb-inp" style="max-width:140px" placeholder="Cost ($)" />
      </div>
      <div id="tbLegAirports" style="display:flex;gap:10px">
        <input type="text" id="tbLegFromCode" class="tb-inp" maxlength="3" autocapitalize="characters" placeholder="Departure airport (e.g. LHR)" />
        <input type="text" id="tbLegToCode" class="tb-inp" maxlength="3" autocapitalize="characters" placeholder="Arrival airport (e.g. DPS)" />
      </div>
      <input type="text" id="tbLegNotes" class="tb-inp" placeholder="Notes (e.g. Private airport transfer included)" />
      <div style="display:flex;gap:8px">
        <button type="button" id="tbLegSave" class="tb-btn-primary" style="flex:1">Save Transport</button>
        <button type="button" id="tbLegClear" class="tb-btn-outline">Clear</button>
      </div>
    </div>
  </div>
"""

    out_dir = dist / "trips"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(head_part + body_html + foot_part, encoding="utf-8")
    return ["/trips/"]
