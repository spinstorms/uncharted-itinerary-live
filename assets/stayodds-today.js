/* StayOdds home: Today's pick and Hotels near you (the same two Home tiles as the apps).
 * Uses the hotel list the page already loads (cached), so it adds no new download.
 * Location is asked for only when the visitor taps the button, and is never stored or sent anywhere. */
(function () {
  var host = document.getElementById("todayNearSection");
  if (!host) return;
  var css = ".tn-wrap{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}@media(min-width:860px){.tn-wrap{grid-template-columns:minmax(0,5fr) minmax(0,7fr)}}" +
    ".tn-card{border:1px solid #E2DAD0;border-radius:20px;background:#fff;overflow:hidden;color:#1D1916}" +
    ".tn-pick{display:flex;flex-direction:column;text-decoration:none;color:inherit;position:relative;min-height:260px}" +
    ".tn-pick img{width:100%;height:100%;min-height:260px;object-fit:cover;position:absolute;inset:0}" +
    ".tn-pick:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.05) 35%,rgba(0,0,0,.72))}" +
    ".tn-pick-body{position:relative;z-index:1;margin-top:auto;padding:16px;color:#fff}" +
    ".tn-kicker{font-size:11.5px;font-weight:900;letter-spacing:.08em;text-transform:uppercase;opacity:.9}" +
    ".tn-name{font-size:20px;font-weight:800;line-height:1.2;margin:4px 0}.tn-loc{font-size:14px;opacity:.92}" +
    ".tn-score{display:inline-block;margin-top:8px;background:#F97316;color:#fff;border-radius:999px;padding:4px 12px;font-weight:900;font-size:15px}" +
    ".tn-near{padding:16px}.tn-near h3{margin:0 0 4px;font-size:18px}.tn-near p{margin:0 0 12px;font-size:14px;color:#6B5E55}" +
    ".tn-btn{border:0;border-radius:999px;background:#1D1916;color:#fff;font-weight:800;font-size:15px;padding:10px 18px;cursor:pointer}" +
    ".tn-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:12px}" +
    ".tn-item{display:block;text-decoration:none;color:inherit;border-radius:14px;overflow:hidden;border:1px solid #E2DAD0;background:#fff}" +
    ".tn-item img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover}.tn-item div{padding:8px 10px;font-size:13.5px;line-height:1.3}" +
    ".tn-item b{display:block;font-size:14px}.tn-item span{color:#6B5E55}.tn-item i{font-style:normal;font-weight:900;color:#B8400F}" +
    "@media(prefers-color-scheme:dark){.tn-card,.tn-item{background:#1E1A17;border-color:#3A322C;color:#F5EFEA}.tn-near p,.tn-item span{color:#BDB1A8}.tn-btn{background:#F5EFEA;color:#1D1916}.tn-item i{color:#FB923C}}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function photo(h) { var t = h.cardPhoto || h.thumbnail || ""; if (/^https?:/i.test(t)) return t; return "/" + t.replace(/^(\.\.\/|\/)+/, ""); }
  function link(h) { return "/stayodds/" + encodeURIComponent(h.id) + "/"; }
  function km(a, b, c, d) {
    var r = Math.PI / 180, x = (c - a) * r, y = (d - b) * r;
    var q = Math.sin(x / 2) * Math.sin(x / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(y / 2) * Math.sin(y / 2);
    return 6371 * 2 * Math.atan2(Math.sqrt(q), Math.sqrt(1 - q));
  }
  function guests(h) { var l = h.verifiedGuest && h.verifiedGuest.licensed; return l && l.reviewCount ? l.reviewCount : 0; }

  fetch("/data/stayodds-index.json?v=20261125a").then(function (r) { return r.json(); }).then(function (data) {
    var all = (data.hotels || data).filter(function (h) { return h && h.id && h.stayOdds && (h.cardPhoto || h.thumbnail); });
    // Today's pick: well-reviewed hotels only, one per day (same for everybody that day)
    var pool = all.filter(function (h) { return guests(h) >= 500 && h.stayOdds >= 88; });
    var day = Math.floor(Date.now() / 86400000);
    var pick = pool[(day * 7919) % pool.length];
    var pickHtml = pick ? '<a class="tn-card tn-pick" href="' + link(pick) + '"><img src="' + esc(photo(pick)) + '" alt="' + esc(pick.name) + '" loading="lazy" decoding="async">' +
      '<div class="tn-pick-body"><div class="tn-kicker">Score of the Day</div><div class="tn-name">' + esc(pick.name) + '</div><div class="tn-loc">' +
      esc([pick.location, pick.country].filter(Boolean).join(", ")) + '</div><span class="tn-score">' + esc(pick.stayOdds) + '% StayOdds</span></div></a>' : "";
    host.innerHTML = '<div class="container"><div class="tn-wrap">' + pickHtml +
      '<div class="tn-card tn-near"><h3>Hotels near you</h3><p>Tap to see the best-scoring hotels around where you are. Your location stays in your browser.</p>' +
      '<button type="button" class="tn-btn" id="tnNearBtn">Show hotels near me</button><div class="tn-list" id="tnNearList" aria-live="polite"></div></div></div></div>';
    host.hidden = false;
    var btn = document.getElementById("tnNearBtn"), list = document.getElementById("tnNearList");
    btn.addEventListener("click", function () {
      if (!navigator.geolocation) { list.textContent = "Your browser can't share a location."; return; }
      btn.disabled = true; btn.textContent = "Finding your location…";
      navigator.geolocation.getCurrentPosition(function (pos) {
        var la = pos.coords.latitude, lo = pos.coords.longitude;
        var near = all.filter(function (h) { return typeof h.lat === "number" && typeof h.lng === "number"; })
          .map(function (h) { return { h: h, d: km(la, lo, h.lat, h.lng) }; })
          .filter(function (x) { return x.d <= 250; })
          .sort(function (a, b) { return a.d - b.d; }).slice(0, 12)
          .sort(function (a, b) { return b.h.stayOdds - a.h.stayOdds; }).slice(0, 6);
        btn.hidden = true;
        if (!near.length) { list.textContent = "No StayOdds hotels within 250 km of you yet. Try the world map."; return; }
        list.innerHTML = near.map(function (x) {
          return '<a class="tn-item" href="' + link(x.h) + '"><img src="' + esc(photo(x.h)) + '" alt="' + esc(x.h.name) + '" loading="lazy" decoding="async"><div><b>' + esc(x.h.name) +
            '</b><span>' + Math.round(x.d) + ' km away</span> · <i>' + esc(x.h.stayOdds) + '%</i></div></a>';
        }).join("");
      }, function () { btn.disabled = false; btn.textContent = "Show hotels near me"; list.textContent = "Location was not shared, so nothing is shown. You can try again."; }, { timeout: 10000, maximumAge: 600000 });
    });
  }).catch(function () { /* the rest of the page works without this band */ });
})();
