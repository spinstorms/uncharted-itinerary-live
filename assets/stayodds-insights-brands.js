/* Insights page: tabs for each hotel brand and hotel group (Marriott, Hilton, Hyatt, IHG, Accor).
   "All hotels" is the page as it was; a brand tab swaps in that brand's own insights, loaded from
   /insights/brands/<key>.json. The address keeps the tab (#brand=four-seasons) so links and shares open it. */
(function () {
  var wrap = document.querySelector(".gi .wrap");
  var header = wrap && wrap.querySelector("header");
  if (!wrap || !header) return;
  var BASE = "/insights/brands/";
  var general = [].slice.call(wrap.querySelectorAll("section.panel"));
  var css = document.createElement("style");
  css.textContent =
    ".gi .wrap>header{background:#1D1916!important;border:1px solid #2E2722!important;border-radius:26px!important;padding:28px 32px!important;color:#FFFFFF!important}" +
    ".gi .wrap>header .eyebrow{color:#FF8C5A!important;-webkit-text-fill-color:#FF8C5A!important}" +
    ".gi .wrap>header h1,.gi .wrap>header h1 *{color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important}" +
    ".gi .wrap>header p,.gi .wrap>header p *{color:rgba(255,255,255,.88)!important;-webkit-text-fill-color:rgba(255,255,255,.88)!important}" +
    ".so-btabs{display:flex;flex-direction:column;gap:8px;margin:6px 0 6px;min-width:0;max-width:100%}" +
    ".so-btabs-row{display:flex;flex-wrap:nowrap;overflow-x:auto;gap:12px;align-items:flex-start;min-width:0;max-width:100%;padding:6px 2px 10px;scrollbar-width:none}" +
    ".so-btabs-row::-webkit-scrollbar{display:none}" +
    ".so-btab{flex:none;display:inline-flex;flex-direction:column;align-items:center;gap:5px;border:0;background:transparent;color:var(--ink);padding:4px 6px;width:78px;font:700 11.5px/1.2 inherit;cursor:pointer;text-align:center;transition:transform .15s ease}" +
    ".so-btab:hover{transform:translateY(-2px)}" +
    ".so-btab-ring{width:58px;height:58px;border-radius:50%;padding:3px;border:2px solid #DFCFC0;background:#FFFFFF;display:flex;align-items:center;justify-content:center;overflow:hidden;box-shadow:0 4px 12px rgba(27,26,23,.06);transition:border-color .15s ease,box-shadow .15s ease}" +
    ".so-btab-ring.is-all{background:#1D1916;color:#FF8C5A;font-size:20px}" +
    ".so-btab-ring img{width:42px;height:42px;object-fit:contain;display:block}" +
    ".so-btab-mono{width:44px;height:44px;border-radius:50%;background:#1D1916;color:#FF8C5A;display:flex;align-items:center;justify-content:center;font:900 13px/1 inherit;letter-spacing:.04em}" +
    ".so-btab-lbl{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;max-width:86px;overflow:hidden;white-space:normal;text-align:center;line-height:1.2;color:#1B1A17;font-weight:700}" +
    ".so-btab small{font-weight:600;color:var(--muted);font-size:10.5px;line-height:1}" +
    ".so-btab[aria-selected=true] .so-btab-ring{border-color:#E8501A;border-width:2.5px;box-shadow:0 6px 16px rgba(232,80,26,.25)}" +
    ".so-btab[aria-selected=true] .so-btab-lbl{color:#E8501A;font-weight:800}" +
    ".so-bsep{width:1px;height:46px;align-self:center;background:var(--line);margin:0 2px;flex:none}.so-bpicked:empty{display:none}" +
    ".so-ball{flex:none;display:inline-flex;flex-direction:column;align-items:center;gap:5px;border:0;background:transparent;color:#C2410C;padding:4px 6px;width:78px;font:800 11.5px/1.2 inherit;cursor:pointer;text-align:center}" +
    ".so-ball-ring{width:58px;height:58px;border-radius:50%;border:2px solid #E8501A;background:#FFEFE4;color:#E8501A;display:flex;align-items:center;justify-content:center;font:900 13px/1 inherit}" +
    ".so-ball[aria-expanded=true] .so-ball-ring{background:#E8501A;color:#FFFFFF}" +
    ".so-bpanel{background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:0 16px 40px rgba(0,0,0,.12);padding:16px;margin-top:6px}" +
    ".so-bpanel-head{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}" +
    ".so-bpanel input{flex:1;max-width:360px;border:1.5px solid var(--line);border-radius:10px;padding:10px 12px;font:500 15px inherit}" +
    ".so-bclose{border:0;background:none;font:600 14px inherit;color:var(--ink2);cursor:pointer;padding:8px}" +
    ".so-bgrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2px 18px}" +
    ".so-bitem{display:flex;justify-content:space-between;gap:8px;text-align:left;border:0;border-bottom:1px solid #F3ECE2;background:none;padding:8px 2px;font:500 14.5px inherit;color:var(--ink);cursor:pointer}" +
    ".so-bitem:hover{color:#C2410C}.so-bitem small{color:var(--muted);font-weight:700}.so-bitem[hidden]{display:none}.so-bnone{color:var(--ink2);margin:8px 2px}" +
    "@media (max-width:900px){.so-bgrid{grid-template-columns:repeat(2,minmax(0,1fr))}}" +
    // phones: groups + "All N brands" only; the list opens as a full-screen sheet
    "@media (max-width:760px){.so-btop,.so-bsep{display:none}" +
    ".so-bpanel{position:fixed;inset:0;z-index:1000;margin:0;border-radius:0;overflow-y:auto;padding:16px 16px 40px}" +
    ".so-bpanel-head{position:sticky;top:-16px;background:#fff;padding:12px 0;margin-top:-12px}.so-bgrid{grid-template-columns:1fr}}" +
    "body.so-sheet-open{overflow:hidden}" +
    ".so-brand{display:grid;gap:22px;grid-template-columns:minmax(0,1fr);min-width:0;max-width:100%}.so-brand>section{min-width:0}.so-row[hidden]{display:none}" +
    ".so-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}" +
    ".so-stat{border:1px solid var(--line);border-radius:14px;padding:14px 16px}" +
    ".so-stat b{display:block;font-weight:800;font-size:28px;line-height:1.05}.so-stat span{font-size:13px;color:var(--ink2)}" +
    ".so-rows{display:grid;gap:6px}" +
    ".so-row{display:grid;grid-template-columns:28px minmax(0,1fr) 120px 44px;align-items:center;gap:10px;font-size:14px}" +
    ".so-row .r{color:var(--muted);font-weight:700;text-align:right}.so-row a{color:var(--ink);font-weight:600;text-decoration:none}.so-row a:hover{color:#C2410C}" +
    ".so-row .w{display:block;font-size:12px;color:var(--ink2);font-weight:400}" +
    ".so-row .bar{height:10px;background:var(--track);border-radius:6px;position:relative}.so-row .bar i{position:absolute;left:0;top:0;bottom:0;border-radius:6px;background:#E8501A}" +
    ".so-row .s{font-weight:800;text-align:right}" +
    ".so-chip{display:inline-block;font-size:11px;font-weight:600;padding:2px 7px;border-radius:99px;background:var(--accent-soft);margin:3px 4px 0 0}" +
    ".so-chip.k{background:#EEF2F6}" +
    ".so-more{margin-top:10px;border:1.5px solid var(--line);background:#fff;border-radius:999px;padding:8px 14px;font:600 13px inherit;cursor:pointer}" +
    ".so-vrow{display:grid;grid-template-columns:28px minmax(0,1fr) 80px 140px 48px;align-items:center;gap:10px;font-size:14px}" +
    ".so-vrow .p{text-align:right;color:var(--ink2);font-weight:600}.so-vrow .s{font-weight:800;text-align:right}" +
    ".so-dv{position:relative;height:10px}.so-dv:before{content:'';position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--line)}" +
    ".so-dv i{position:absolute;top:0;bottom:0;border-radius:5px}.so-dv i.up{background:#1F8A4C}.so-dv i.dn{background:#E8501A}" +
    ".so-vhead{display:grid;grid-template-columns:28px minmax(0,1fr) 80px 140px 48px;gap:10px;font-size:11.5px;color:var(--muted);font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px}" +
    ".so-vhead span:nth-child(3),.so-vhead span:nth-child(5){text-align:right}" +
    "@media (max-width:560px){.so-vrow,.so-vhead{grid-template-columns:22px minmax(0,1fr) 62px 44px}.so-vrow .so-dv,.so-vhead span:nth-child(4){display:none}}" +
    "@media (max-width:560px){.so-row{grid-template-columns:24px minmax(0,1fr) 40px}.so-row .bar{display:none}}";
  document.head.appendChild(css);

  var tabsBox = document.createElement("div"); tabsBox.className = "so-btabs";
  tabsBox.setAttribute("role", "tablist"); tabsBox.setAttribute("aria-label", "Insights by brand");
  header.parentNode.insertBefore(tabsBox, header.nextSibling);
  var view = document.createElement("div"); view.className = "so-brand"; view.hidden = true;
  tabsBox.parentNode.insertBefore(view, tabsBox.nextSibling);

  var idx = null, btns = {};
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ord(n) { var s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function fmt(x) { return String(Number((+x).toFixed(1))); }
  function n(x) { return (+x).toLocaleString("en-GB"); }
  function hotels(k) { return k + (k === 1 ? " hotel" : " hotels"); }
  function link(h) { return '<a href="/stayodds/' + esc(h.id) + '/">' + esc(h.name) + "</a>"; }
  function bar(v, lo) { lo = lo || 70; var p = Math.max(2, Math.min(100, (v - lo) / (100 - lo) * 100)); return '<span class="bar"><i style="width:' + p.toFixed(1) + '%"></i></span>'; }
  function sgn(x) { return (x > 0 ? "+" : x < 0 ? "\u2212" : "") + fmt(Math.abs(x)); }
  function dv(x) { var w = Math.min(50, Math.abs(x) / 6 * 50); return '<span class="so-dv"><i class="' + (x >= 0 ? "up" : "dn") + '" style="' + (x >= 0 ? "left:50%" : "right:50%") + ";width:" + w.toFixed(1) + '%"></i></span>'; }
  function gbp(x) { return "\u00a3" + n(x); }
  var VHEAD = '<div class="so-vhead"><span></span><span></span><span>Typical price</span><span>vs same price</span><span>Points</span></div>';
  function vrow(i, label, sub, price, vs) {
    return '<div class="so-vrow"><span class="r" style="color:var(--muted);font-weight:700;text-align:right">' + (i || "") + "</span><span>" + label + (sub ? '<span class="w" style="display:block;font-size:12px;color:var(--ink2)">' + sub + "</span>" : "") +
      '</span><span class="p">' + gbp(price) + "</span>" + dv(vs) + '<span class="s">' + sgn(vs) + "</span></div>";
  }
  var STRIP = "";
  function stripOf(logos) {
    var seen = {}, out = [];
    (logos || []).forEach(function (u) { if (u && !seen[u] && out.length < 5) { seen[u] = 1; out.push(u); } });
    return out.length ? '<div class="gi-brandstrip">' + out.map(function (u) {
      return '<span><img src="' + esc(u) + '" alt="" loading="lazy" decoding="async" onerror="this.parentNode.remove()"></span>';
    }).join("") + "</div>" : "";
  }
  function mini(u) { return u ? '<img src="' + esc(u) + '" alt="" loading="lazy" style="display:inline-block;height:24px;width:auto;max-width:84px;object-fit:contain;vertical-align:middle;background:#fff;border:1px solid #EFE4D8;border-radius:6px;padding:2px 5px;margin-right:8px">' : ""; }
  function panel(eyebrow, title, sub, body, id) {
    return '<section class="panel" data-brand-panel="1">' + STRIP + '<div class="eyebrow" id="' + id + '">' + esc(eyebrow) + "</div><h2>" + esc(title) +
      "</h2>" + (sub ? '<p class="sub">' + sub + "</p>" : "") + body + "</section>";
  }

  function render(key, d) {
    var nm = d.name.replace(" (all brands)", ""), out = [];
    var group = d.kind === "group";
    STRIP = stripOf([d.logo].concat(group && d.members ? d.members.map(function (m) { return m.logo; }) : []));
    // 1. at a glance
    var stats = '<div class="so-stats">' +
      '<div class="so-stat"><b>' + fmt(d.median) + '</b><span>typical guest score (median of ' + d.n + " hotels)</span></div>" +
      (d.place ? '<div class="so-stat"><b>' + ord(d.place.rank) + '</b><span>of ' + d.place.of + " brands on StayOdds, by typical guest score</span></div>" : "") +
      '<div class="so-stat"><b>' + d.min + "–" + d.max + '</b><span>lowest to highest-rated hotel</span></div>' +
      (d.local && d.local.n ? '<div class="so-stat"><b>' + d.local.topQuarter + " of " + d.local.n + '</b><span>hotels in the top quarter of their own area</span></div>' : "") +
      (d.water ? '<div class="so-stat"><b>' + Math.round(d.water.free / d.water.n * 100) + '%</b><span>give free bottled water (' + d.water.free + " of " + d.water.n + " checked)</span></div>" : "") +
      "</div>";
    var aw = d.awards || {};
    var awNote = aw["with"] && aw.without ? '<p class="note"><b>Awards:</b> ' + aw["with"].n + " award-winning " + esc(nm) + " hotels have a typical guest score of " + fmt(aw["with"].median) +
      ", against " + fmt(aw.without.median) + " for its " + aw.without.n + " hotels without a major award.</p>" : "";
    out.push(panel(group ? "Hotel group" : "Brand", nm + ": how guests rate it", "Every number uses " + esc(nm) + " hotels with a guest score from 20 or more reviews.", stats + awNote, "b-" + key + "-overview"));
    // 1b. value for money
    var v = d.value;
    if (v) {
      var vsTxt = v.vs > 0 ? "score " + fmt(v.vs) + " points higher than" : v.vs < 0 ? "score " + fmt(-v.vs) + " points lower than" : "score the same as";
      out.push(panel("Price and quality", "Is " + esc(nm) + " worth what it costs?",
        "A typical " + esc(nm) + " night costs " + gbp(v.price) + ". On average its hotels " + vsTxt + " other StayOdds hotels at the same price level, and " + v.beats + " of " + v.n + " beat their price level." + (v.of > v.n ? " " + v.n + " of its " + v.of + " rated hotels had a price on our latest nightly price check; the others are left out here." : " Prices are indicative, from our latest nightly price check."),
        '<div class="ideas"><div class="idea"><h3>Best value</h3><p><a href="/stayodds/' + esc(v.best.id) + '/">' + esc(v.best.name) + "</a><br>Guests " + v.best.g + " · from " + gbp(v.best.gbp) + " · " + sgn(v.best.vs) + " vs its price level</p></div>" +
        '<div class="idea"><h3>Least for the money</h3><p><a href="/stayodds/' + esc(v.worst.id) + '/">' + esc(v.worst.name) + "</a><br>Guests " + v.worst.g + " · from " + gbp(v.worst.gbp) + " · " + sgn(v.worst.vs) + " vs its price level</p></div></div>",
        "b-" + key + "-value"));
    }
    // 2. group members
    if (group && d.members) {
      out.push(panel("Brands in " + nm, "Which " + esc(nm) + " brand do guests rate highest?", "Typical guest score of each brand in the group.",
        '<div class="so-rows">' + d.members.map(function (m, i) {
          return '<div class="so-row"><span class="r">' + (i + 1) + "</span><span>" + mini(m.logo) + esc(m.brand) + '<span class="w">' + hotels(m.n) + " · " + m.min + "–" + m.max + "</span></span>" + bar(m.median) + '<span class="s">' + fmt(m.median) + "</span></div>";
        }).join("") + "</div>", "b-" + key + "-members"));
      var mv = d.members.filter(function (m) { return m.value; }).sort(function (a, b) { return b.value.vs - a.value.vs; });
      if (mv.length >= 2) out.push(panel("Price and quality", "Which " + esc(nm) + " brand gives the most for the money?",
        "Each brand's typical nightly price, and how far its hotels score above or below other StayOdds hotels at the same price level. Only hotels with a price on our latest nightly price check count here, so a brand can show fewer hotels than in the guest-score chart. A pricier brand isn't always the better-rated one.",
        VHEAD + '<div class="so-rows">' + mv.map(function (m, i) {
          return vrow(i + 1, mini(m.logo) + esc(m.brand), (m.value.of > m.value.n ? m.value.n + " of " + m.value.of + " hotels priced" : hotels(m.value.n) + ", all priced") + " · guests " + fmt(m.median), m.value.price, m.value.vs);
        }).join("") + "</div>", "b-" + key + "-value-brands"));
    }
    // 3. league table
    var rows = d.hotels.map(function (h, i) {
      var chips = (h.local ? '<button type="button" class="so-chip k" data-rank-hotel="' + esc(h.id) + '" title="See the full list" style="border:0;cursor:pointer;font:inherit;font-size:11px;font-weight:600">' + ord(h.local.rank) + " of " + h.local.of + " in " + esc(h.local["in"]) + " \u203a</button>" : "") +
        (h.awards || []).map(function (a) {
          if (typeof a === "string") return '<span class="so-chip">' + esc(a) + "</span>";
          return a.href ? '<a class="so-chip" href="' + esc(a.href) + '" style="text-decoration:none;color:inherit">' + esc(a.t) + "</a>" : '<span class="so-chip">' + esc(a.t) + "</span>";
        }).join("") +
        (h.ours != null ? '<span class="so-chip">Our stay ' + h.ours + "</span>" : "");
      return '<div class="so-row"' + (i >= 15 ? ' data-more hidden' : "") + '><span class="r">' + (i + 1) + "</span><span>" + link(h) + '<span class="w">' + esc(h.where) + " · " + n(h.rc) + " reviews" + (group ? " · " + esc(h.brand) : "") + "</span>" + chips + "</span>" + bar(h.g) + '<span class="s">' + h.g + "</span></div>";
    }).join("");
    var more = d.hotels.length > 15 ? '<button type="button" class="so-more" data-more-btn>Show all ' + d.hotels.length + " hotels</button>" : "";
    out.push(panel("Every hotel", "Every " + esc(nm) + " hotel, ranked by guests", "Guest score out of 100. The grey tag is where it ranks among all StayOdds hotels in its area.", '<div class="so-rows">' + rows + "</div>" + more, "b-" + key + "-ranked"));
    // 4. countries
    if (d.countries && d.countries.length >= 2) {
      out.push(panel("Destinations", "Where " + esc(nm) + " guests are happiest", "Typical guest score by country (countries with 2 or more rated hotels).",
        '<div class="so-rows">' + d.countries.map(function (c, i) {
          return '<div class="so-row"><span class="r">' + (i + 1) + "</span><span>" + esc(c.country) + '<span class="w">' + hotels(c.n) + "</span></span>" + bar(c.median) + '<span class="s">' + fmt(c.median) + "</span></div>";
        }).join("") + "</div>", "b-" + key + "-countries"));
    }
    // 5. price
    if (d.bands && d.bands.length >= 2) {
      out.push(panel("Price and value", "Does a pricier " + esc(nm) + " mean happier guests?", "Typical guest score at each price level (from our latest nightly price checks).",
        '<div class="so-rows">' + d.bands.map(function (b) {
          return '<div class="so-row"><span class="r"></span><span>' + esc(b.band) + '<span class="w">' + hotels(b.n) + "</span></span>" + bar(b.median) + '<span class="s">' + fmt(b.median) + "</span></div>";
        }).join("") + "</div>", "b-" + key + "-price"));
    }
    // 6. nearby hotels rated higher
    if (d.beaten && d.beaten.length) {
      var bt = d.beaten.slice().sort(function (a, b) { return (b.beaten.g - b.g) - (a.beaten.g - a.g); }).slice(0, 8);
      out.push(panel("Local rivals", "Where a nearby hotel beats " + esc(nm), d.beaten.length + " of " + d.n + " " + esc(nm) + " hotels have a hotel nearby, at the same price or less, that guests rate at least 2 points higher. The biggest gaps:",
        '<div class="ideas">' + bt.map(function (h) {
          return '<div class="idea"><h3>' + (h.beaten.g - h.g) + ' points</h3><p>' + link(h) + " " + h.g + '<br><span style="color:#64748B">Beaten by</span> <a href="/stayodds/' + esc(h.beaten.id) + '/">' + esc(h.beaten.name) + "</a> " + h.beaten.g + "</p></div>";
        }).join("") + "</div>", "b-" + key + "-rivals"));
    }
    // 7. our stays
    if (d.ours && d.ours.length) {
      out.push(panel("Our stays vs guests", "The " + esc(nm) + " hotels we filmed", "Our own score from the stay next to the guests' score.",
        '<div class="so-rows">' + d.ours.map(function (h, i) {
          var gap = h.ours - h.g;
          return '<div class="so-row"><span class="r">' + (i + 1) + "</span><span>" + link(h) + '<span class="w">Guests ' + h.g + " · us " + h.ours + "</span></span>" + bar(h.ours) + '<span class="s">' + (gap > 0 ? "+" : "") + gap + "</span></div>";
        }).join("") + "</div>", "b-" + key + "-ours"));
    }
    // 8. Telegraph
    if (d.tel && d.tel.length) {
      out.push(panel("The critics", "The Telegraph vs guests on " + esc(nm), "The Telegraph's score (out of 10, shown ×10) next to the guests'.",
        '<div class="so-rows">' + d.tel.map(function (h, i) {
          var gap = h.tel - h.g;
          return '<div class="so-row"><span class="r">' + (i + 1) + "</span><span>" + link(h) + '<span class="w">Guests ' + h.g + " · Telegraph " + h.tel / 10 + "/10</span></span>" + bar(h.tel) + '<span class="s">' + (gap > 0 ? "+" : "") + gap + "</span></div>";
        }).join("") + "</div>", "b-" + key + "-telegraph"));
    }
    view.innerHTML = out.join("");
    var mb = view.querySelector("[data-more-btn]");
    if (mb) mb.addEventListener("click", function () {
      [].forEach.call(view.querySelectorAll("[data-more]"), function (r) { r.hidden = false; }); mb.remove();
    });
    if (window.soAddInsightShare) [].forEach.call(view.querySelectorAll("section.panel"), function (s) {
      window.soAddInsightShare(s, location.origin + "/insights/#brand=" + key);
    });
  }

  function addAllValue(d) {
    if (!d.value || !d.value.length || document.getElementById("brand-value")) return;
    var host = document.getElementById("brands-chart"); host = host && host.closest("section");
    var sec = document.createElement("div");
    var rows = d.value.map(function (v, i) {
      return '<div' + (i >= 12 ? ' data-vmore hidden' : "") + '>' + vrow(i + 1, mini(v.logo) + '<a href="#brand=' + esc(v.key) + '" data-go="' + esc(v.key) + '" style="color:var(--ink);font-weight:600;text-decoration:none">' + esc(v.brand) + "</a>",
        (v.of > v.n ? v.n + " of " + v.of + " hotels priced" : hotels(v.n) + ", all priced") + (v.group ? " · " + esc(v.group) : ""), v.price, v.vs) + "</div>";
    }).join("");
    var keep = STRIP; STRIP = stripOf(d.value.map(function (v) { return v.logo; }));
    sec.innerHTML = panel("Price and quality", "Which luxury brands give the most for the money?",
      "Each brand's typical nightly price, and how far its hotels score above or below other StayOdds hotels at the same price level (brands with 3 or more priced hotels). Prices are indicative, from our latest nightly price check.",
      VHEAD + '<div class="so-rows">' + rows + "</div>" + (d.value.length > 12 ? '<button type="button" class="so-more" data-vmore-btn>Show all ' + d.value.length + " brands</button>" : ""), "brand-value");
    STRIP = keep;
    var el = sec.firstChild; el.removeAttribute("data-brand-panel");
    if (host) host.parentNode.insertBefore(el, host.nextSibling); else wrap.appendChild(el);
    general.push(el);
    var mb = el.querySelector("[data-vmore-btn]");
    if (mb) mb.addEventListener("click", function () { [].forEach.call(el.querySelectorAll("[data-vmore]"), function (r) { r.hidden = false; }); mb.remove(); });
    [].forEach.call(el.querySelectorAll("[data-go]"), function (a) { a.addEventListener("click", function (e) { e.preventDefault(); select(a.getAttribute("data-go"), true); window.scrollTo(0, 0); }); });
    if (window.soAddInsightShare) window.soAddInsightShare(el, location.origin + "/insights/#brand-value");
  }
  function select(key, push) {
    Object.keys(btns).forEach(function (k) { btns[k].setAttribute("aria-selected", k === key ? "true" : "false"); });
    var all = key === "all";
    general.forEach(function (s) { s.hidden = !all; });
    view.hidden = all;
    if (push) history.replaceState(null, "", all ? location.pathname : "#brand=" + key);
    if (all) return;
    view.innerHTML = '<section class="panel"><p class="sub">Loading…</p></section>';
    fetch(BASE + key + ".json").then(function (r) { return r.json(); }).then(function (d) { render(key, d); },
      function () { view.innerHTML = '<section class="panel"><p class="sub">Couldn’t load this brand. Please try again.</p></section>'; });
  }
  function logoForKey(k) {
    // the build already names each brand's logo file (index.json tabs[k].logo): use it, so brands whose file name
    // differs from the key (The Oberoi, Taj, Sandals, LXR, Barceló…) still show their logo
    if (idx && idx.tabs && idx.tabs[k] && idx.tabs[k].logo) return idx.tabs[k].logo;
    var clean = String(k || "").replace(/^group-/, "");
    var map = {
      accor: "accor",
      hilton: "hilton-honors",
      hyatt: "world-of-hyatt",
      ihg: "ihg-one-rewards",
      marriott: "marriott-bonvoy",
      "four-seasons": "four-seasons",
      "ritz-carlton": "ritz-carlton",
      "st-regis": "st-regis",
      "mandarin-oriental": "mandarin-oriental",
      aman: "aman",
      rosewood: "rosewood",
      bulgari: "bulgari-hotels",
      "park-hyatt": "park-hyatt",
      "six-senses": "six-senses",
      belmond: "belmond",
      oneandonly: "oneandonly"
    };
    return "/assets/brand-logos/" + (map[clean] || clean) + ".png";
  }
  function initialsFor(name) {
    var words = String(name || "").replace(/[^A-Za-z0-9\s&]/g, "").trim().split(/\s+/).filter(Boolean);
    if (!words.length) return "H";
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }
  function makeRing(key, label) {
    var ring = document.createElement("span");
    ring.className = "so-btab-ring" + (key === "all" ? " is-all" : "");
    if (key === "all") {
      ring.textContent = "✦";
      return ring;
    }
    var img = document.createElement("img");
    img.src = logoForKey(key);
    img.alt = label;
    img.loading = "lazy";
    img.onerror = function () {
      ring.innerHTML = '<span class="so-btab-mono">' + esc(initialsFor(label)) + "</span>";
    };
    ring.appendChild(img);
    return ring;
  }
  function chip(key, label, count, cls) {
    var b = document.createElement("button"); b.type = "button"; b.className = "so-btab" + (cls ? " " + cls : ""); b.setAttribute("role", "tab");
    b.appendChild(makeRing(key, label));
    var lbl = document.createElement("span"); lbl.className = "so-btab-lbl"; lbl.textContent = label; b.appendChild(lbl);
    if (count) { var s = document.createElement("small"); s.textContent = count; b.appendChild(s); }
    b.addEventListener("click", function () { closeAll(); select(key, true); });
    btns[key] = b; return b;
  }
  // Layout B (Nov 2026): one row: All hotels, the groups, the biggest brands, then "All N brands" which opens
  // a panel listing every brand with search (a full-screen sheet on phones).
  var allBtn, panelEl, searchEl, picked;
  function closeAll() { if (panelEl) { panelEl.hidden = true; allBtn.setAttribute("aria-expanded", "false"); document.body.classList.remove("so-sheet-open"); } }
  function build(d) {
    var r = document.createElement("div"); r.className = "so-btabs-row";
    r.appendChild(chip("all", "All hotels"));
    d.groups.forEach(function (k) { r.appendChild(chip(k, d.tabs[k].name.replace(" (all brands)", ""), d.tabs[k].n)); });
    var sep = document.createElement("span"); sep.className = "so-bsep"; r.appendChild(sep);
    var top = d.order.slice(0, 4);
    top.forEach(function (k) { r.appendChild(chip(k, d.tabs[k].name, d.tabs[k].n, "so-btop")); });
    picked = document.createElement("span"); picked.className = "so-bpicked"; r.appendChild(picked);
    allBtn = document.createElement("button"); allBtn.type = "button"; allBtn.className = "so-ball";
    allBtn.setAttribute("aria-expanded", "false");
    allBtn.innerHTML = '<span class="so-ball-ring">+' + d.order.length + '</span><span class="so-btab-lbl">All brands</span>';
    r.appendChild(allBtn);
    tabsBox.appendChild(r);
    // the panel: search + every brand in columns
    panelEl = document.createElement("div"); panelEl.className = "so-bpanel"; panelEl.hidden = true;
    panelEl.setAttribute("role", "dialog"); panelEl.setAttribute("aria-label", "All brands");
    var head = document.createElement("div"); head.className = "so-bpanel-head";
    searchEl = document.createElement("input"); searchEl.type = "search"; searchEl.placeholder = "Search " + d.order.length + " brands…";
    searchEl.setAttribute("aria-label", "Search brands");
    var close = document.createElement("button"); close.type = "button"; close.className = "so-bclose"; close.textContent = "Close ✕";
    close.addEventListener("click", closeAll);
    head.appendChild(searchEl); head.appendChild(close);
    var grid = document.createElement("div"); grid.className = "so-bgrid";
    var items = d.order.slice().sort(function (a, b) { return d.tabs[a].name.localeCompare(d.tabs[b].name); }).map(function (k) {
      var b = document.createElement("button"); b.type = "button"; b.className = "so-bitem";
      b.innerHTML = "<span>" + esc(d.tabs[k].name) + "</span><small>" + d.tabs[k].n + "</small>";
      b.addEventListener("click", function () { closeAll(); select(k, true); window.scrollTo({ top: tabsBox.getBoundingClientRect().top + scrollY - 90, behavior: "smooth" }); });
      grid.appendChild(b); return { k: k, el: b, name: d.tabs[k].name.toLowerCase() };
    });
    var none = document.createElement("p"); none.className = "so-bnone"; none.textContent = "No brand matches that."; none.hidden = true;
    searchEl.addEventListener("input", function () {
      var q = searchEl.value.trim().toLowerCase(), shown = 0;
      items.forEach(function (it) { var ok = !q || it.name.indexOf(q) >= 0; it.el.hidden = !ok; if (ok) shown++; });
      none.hidden = shown > 0;
    });
    panelEl.appendChild(head); panelEl.appendChild(grid); panelEl.appendChild(none);
    tabsBox.appendChild(panelEl);
    allBtn.addEventListener("click", function () {
      var open = panelEl.hidden;
      if (!open) return closeAll();
      panelEl.hidden = false; allBtn.setAttribute("aria-expanded", "true");
      if (window.matchMedia("(max-width:760px)").matches) document.body.classList.add("so-sheet-open");
      searchEl.value = ""; searchEl.dispatchEvent(new Event("input"));
      setTimeout(function () { searchEl.focus(); }, 30);
    });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeAll(); });
    document.addEventListener("click", function (e) { if (!panelEl.hidden && !panelEl.contains(e.target) && !allBtn.contains(e.target)) closeAll(); });
  }
  // a brand that isn't in the row shows as its own chip beside "All N brands" while it's open
  var baseSelect = select;
  select = function (key, push) {
    if (picked) {
      picked.innerHTML = "";
      if (idx && key !== "all" && idx.order.indexOf(key) >= 4 && idx.tabs[key]) {
        var c = document.createElement("button"); c.type = "button"; c.className = "so-btab"; c.setAttribute("aria-selected", "true");
        c.appendChild(makeRing(key, idx.tabs[key].name));
        var lbl = document.createElement("span"); lbl.className = "so-btab-lbl"; lbl.textContent = idx.tabs[key].name; c.appendChild(lbl);
        var sm = document.createElement("small"); sm.textContent = idx.tabs[key].n; c.appendChild(sm);
        picked.appendChild(c);
      }
    }
    baseSelect(key, push);
  };
  fetch(BASE + "index.json").then(function (r) { return r.json(); }).then(function (d) {
    idx = d;
    addAllValue(d);
    build(d);
    var m = location.hash.match(/brand=([a-z0-9-]+)/);
    select(m && d.tabs[m[1]] ? m[1] : "all", false);
  }).catch(function () { tabsBox.remove(); view.remove(); });
})();
