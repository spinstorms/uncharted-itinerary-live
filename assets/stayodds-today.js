/* StayOdds home: Score of the Day, this month's weather and prices, and Hotels near you (the same Home tiles as the apps).
 * The boxes and the next weeks' picks are in the page (scripts/build_home.py, looks in stayodds-tiles.css); the hotel list
 * the page already loads is used for hotels near you, and for the pick when the page is older than its own list.
 * Location is asked for only when the visitor taps the button, and is never stored or sent anywhere. */
(function () {
  var host = document.getElementById("todayNearSection");
  if (!host) return;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function photo(h) { var t = h.cardPhoto || h.thumbnail || ""; if (/^https?:/i.test(t)) return t; return "/" + t.replace(/^(\.\.\/|\/)+/, ""); }
  function link(h) { return "/stayodds/" + encodeURIComponent(h.id) + "/"; }
  function km(a, b, c, d) {
    var r = Math.PI / 180, x = (c - a) * r, y = (d - b) * r;
    var q = Math.sin(x / 2) * Math.sin(x / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(y / 2) * Math.sin(y / 2);
    return 6371 * 2 * Math.atan2(Math.sqrt(q), Math.sqrt(1 - q));
  }
  function guests(h) { var l = h.verifiedGuest && h.verifiedGuest.licensed; return l && l.reviewCount ? l.reviewCount : 0; }

  var KEEP = "this.onerror=function(){this.remove()};this.src=this.dataset.back";
  function img(big, small, alt) {
    return '<img class="pt-ph" src="' + esc(big || small) + '" data-back="' + esc(small) + '" alt="' + esc(alt) + '" onerror="' + KEEP + '" decoding="async" referrerpolicy="no-referrer">';
  }
  var box = document.getElementById("htPick"), data = {};
  try { data = JSON.parse(document.getElementById("htData").textContent); } catch (e) { /* the list below still gives the pick */ }
  function drawPick(p) { // [id, name, where, score, photo, saved photo, logo]
    box.innerHTML = '<a class="pt" href="/stayodds/' + encodeURIComponent(p[0]) + '/">' + img(p[4], p[5], p[1]) +
      '<span class="pt-in">' + (p[6] ? '<span class="pt-logo' + (p[7] ? " is-pale" : "") + '"><img src="' + esc(p[6]) + '" alt="" onerror="this.parentNode.remove()"></span>' : "") +
      '<span class="pt-k">Score of the Day</span><span class="pt-t">' + esc(p[1]) + '</span><span class="pt-s">' + esc(p[2]) + '</span></span>' +
      '<span class="pt-plate"><b>' + esc(p[3]) + '%</b></span></a>';
  }
  var day = Math.floor(Date.now() / 86400000), ready = data.p && data.p[day];
  if (ready) drawPick(ready);
  // the page was built in one month and may be read in another
  var mon = data.m && data.m[new Date().getMonth()];
  if (mon) [["htMonthW", mon.w, "°"], ["htMonthC", mon.c, ""]].forEach(function (x) {
    var el = document.getElementById(x[0]), v = x[1];
    if (!el) return;
    if (!v) { el.hidden = true; return; }
    if (el.querySelector(".pt-n").textContent === v[0]) return;
    el.querySelector(".pt-n").textContent = v[0];
    el.querySelector(".pt-big").textContent = v[1] + x[2];
    if (v[4]) el.querySelector(".pt-s").textContent = v[4] + "% below usual";
    var ph = el.querySelector(".pt-ph");
    if (ph) ph.outerHTML = img(v[2], v[3], "");
  });

  fetch("/data/stayodds-index.json?v=20261125a").then(function (r) { return r.json(); }).then(function (data) {
    var all = (data.hotels || data).filter(function (h) { return h && h.id && h.stayOdds && (h.cardPhoto || h.thumbnail); });
    // Today's pick: well-reviewed hotels only, one per day (same for everybody that day)
    var pool = all.filter(function (h) { return guests(h) >= 500 && h.stayOdds >= 88; });
    var pick = pool[(day * 7919) % pool.length];
    if (!ready && pick) drawPick([pick.id, pick.name, [pick.location, pick.country].filter(Boolean).join(", "), pick.stayOdds, "", photo(pick), ""]);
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
          return '<a class="pt" href="' + link(x.h) + '">' + img("", photo(x.h), x.h.name) + '<span class="pt-plate"><b>' + esc(x.h.stayOdds) + '%</b></span><span class="pt-in"><span class="pt-n">' +
            esc(x.h.name) + '</span><span class="pt-s">' + Math.round(x.d) + ' km away</span></span></a>';
        }).join("");
      }, function () { btn.disabled = false; btn.textContent = "Show hotels near me"; list.textContent = "Location was not shared, so nothing is shown. You can try again."; }, { timeout: 10000, maximumAge: 600000 });
    });
  }).catch(function () { /* the rest of the page works without this band */ });
})();
