/*
 * Rate Scout on stayodds.com hotel pages (Oliver, 9 Dec 2026: "it works without AI, put it on the website").
 * Pick 3 to 7 nights; it checks the next six weeks of stays from two sources, the standard live rate
 * (live-hotel-rates) and the WhataHotel! VIP perks rate (whatahotel-rates), converts everything to the
 * visitor's currency and lists the cheapest first. No AI: the summary line is worked out from the prices.
 * Needs <section id="soScout" data-nid data-wh-id data-wh-name data-wh-loc> on the page.
 */
(function () {
  "use strict";
  var box = document.getElementById("soScout");
  if (!box) return;
  var FN = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/";
  var nid = box.dataset.nid || "";
  var whId = box.dataset.whId || "";
  if (!nid && !whId) { box.hidden = true; return; }

  // visitor's currency from the browser's region (same list as the app)
  var EURO = "AT BE CY DE EE ES FI FR GR HR IE IT LT LU LV MT NL PT SI SK".split(" ");
  var MAP = { GB: "GBP", US: "USD", AU: "AUD", CA: "CAD", CH: "CHF", JP: "JPY", SG: "SGD", AE: "AED" };
  var SYM = { GBP: "£", USD: "$", EUR: "€", AUD: "A$", CAD: "C$", CHF: "CHF ", JPY: "¥", SGD: "S$", AED: "AED " };
  function region() {
    var langs = (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || ""]);
    for (var i = 0; i < langs.length; i++) {
      var m = String(langs[i]).match(/[-_]([A-Za-z]{2})\b/);
      if (m) return m[1].toUpperCase();
    }
    return "";
  }
  var r0 = region();
  var CUR = EURO.indexOf(r0) >= 0 ? "EUR" : MAP[r0] || "GBP";
  var LOC = navigator.language || "en-GB";
  function money(n) { return (SYM[CUR] || CUR + " ") + Math.round(n).toLocaleString(LOC); }
  function fmtD(s) { return new Date(s + "T12:00:00").toLocaleDateString(LOC, { day: "numeric", month: "short" }); }
  function iso(d) { return d.toISOString().slice(0, 10); }
  function addDays(d, n) { var x = new Date(d); x.setUTCDate(x.getUTCDate() + n); return x; }

  // exchange rates: ECB (Frankfurter), then a second free source for currencies the ECB doesn't publish
  var fxP = null;
  function fx() {
    if (fxP) return fxP;
    var out = { USD: 1, AED: 3.6725, SAR: 3.75, QAR: 3.64, OMR: 0.3845, BHD: 0.376, JOD: 0.709, MVR: 15.42, HKD: 7.8 };
    fxP = fetch("https://api.frankfurter.dev/v1/latest?from=USD").then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      .then(function (j) { var k; for (k in (j && j.rates) || {}) out[k] = Number(j.rates[k]); })
      .then(function () { return fetch("https://open.er-api.com/v6/latest/USD").then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); })
      .then(function (j) { var k; for (k in (j && j.rates) || {}) if (!out[k]) out[k] = Number(j.rates[k]); return out; });
    return fxP;
  }
  function conv(n, from, rates) {
    if (from === CUR) return n;
    if (!rates[from] || !rates[CUR]) return null;
    return (n / rates[from]) * rates[CUR];
  }

  function cleanPerks(p) {
    var s = String(p || "").replace(/WhataHotel!?/gi, "").replace(/STAYWITH/g, "Stay with").replace(/\s+/g, " ").replace(/^[\s,;:·-]+|[\s,;:·-]+$/g, "");
    if (/^(exclusive|special|member|members|vip|best|preferred)?\s*(rate|offer|package|price)s?$/i.test(s)) return "";
    return s ? s.charAt(0).toUpperCase() + s.slice(1).toLowerCase() : "";
  }

  var placeOk = "";
  function perksRate(ci, co, ad) {
    if (!whId) return Promise.resolve(null);
    var parts = String(box.dataset.whLoc || "").split(",").map(function (x) { return x.trim(); }).filter(Boolean);
    var tries = placeOk ? [placeOk] : Array.from(new Set(parts.length > 1 ? parts.slice(1).reverse().concat(parts[0]) : parts)).slice(0, 4);
    var i = 0;
    function next() {
      if (i >= tries.length) return null;
      var place = tries[i++];
      var q = new URLSearchParams({ id: whId, name: box.dataset.whName || "", city: place, checkin: ci, checkout: co, adults: ad });
      return fetch(FN + "whatahotel-rates?" + q).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }).then(function (d) {
        var rates = ((d && d.rates) || []).filter(function (x) { return x && x.total > 0; });
        if (!rates.length) return next();
        placeOk = place;
        return rates.reduce(function (a, b) { return b.total < a.total ? b : a; });
      });
    }
    return Promise.resolve(next());
  }
  function stdRate(ci, co, ad) {
    if (!nid) return Promise.resolve(null);
    var u = FN + "live-hotel-rates?hotel_ids=" + encodeURIComponent(nid) + "&checkin=" + ci + "&checkout=" + co + "&adults=" + ad + "&currency=" + CUR;
    return fetch(u, { headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      .then(function (d) { var x = d && d.rates && d.rates[nid]; return x && x.total > 0 ? Math.round(x.total) : null; });
  }

  // ---- UI ----
  var css = document.createElement("style");
  css.textContent =
    "#soScout{margin:18px 0;padding:18px;border-radius:20px;background:#fff;border:1px solid #EADCCD;color:#1B1A17}" +
    "#soScout h3{margin:0 0 4px;font-size:20px}#soScout .sc-sub{margin:0 0 12px;color:#6B6058;font-size:14.5px;line-height:1.45}" +
    "#soScout .sc-n{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}" +
    "#soScout .sc-n button{border:1px solid #E6D6C5;background:#FBF6F0;border-radius:999px;padding:7px 14px;font-weight:700;cursor:pointer;color:#1B1A17}" +
    "#soScout .sc-n button.on{background:#1B1A17;color:#fff;border-color:#1B1A17}" +
    "#soScout .sc-go{background:#E8501A;color:#fff;border:0;border-radius:14px;padding:12px 18px;font-weight:800;font-size:15px;cursor:pointer}" +
    "#soScout .sc-go:disabled{opacity:.6;cursor:default}" +
    "#soScout .sc-sum{margin:14px 0 6px;font-weight:700;font-size:15.5px;line-height:1.45}" +
    "#soScout .sc-row{display:grid;grid-template-columns:1fr auto;gap:4px 12px;padding:12px 0;border-top:1px solid #F0E6DA}" +
    "#soScout .sc-d{font-weight:700}#soScout .sc-p{font-weight:900;font-size:18px;text-align:right}#soScout .sc-row.best .sc-p{color:#0F7A5C}" +
    "#soScout .sc-pn{color:#8A7D70;font-size:13px;text-align:right}#soScout .sc-std{color:#6B6058;font-size:13.5px}" +
    "#soScout .sc-pk{grid-column:1/-1;background:#FFF3EC;border-radius:12px;padding:9px 11px;font-size:14px;line-height:1.4}" +
    "#soScout .sc-pk b{color:#C2410C}#soScout .sc-tag{display:inline-block;background:#0F7A5C;color:#fff;border-radius:6px;padding:1px 6px;font-size:11.5px;font-weight:800;margin-left:6px}" +
    "#soScout .sc-acts{grid-column:1/-1;display:flex;gap:10px;flex-wrap:wrap}" +
    "#soScout .sc-acts a,#soScout .sc-acts button{font-size:13.5px;font-weight:800;border-radius:10px;padding:7px 12px;text-decoration:none;cursor:pointer}" +
    "#soScout .sc-vip{background:#E8501A;color:#fff;border:0}#soScout .sc-use{background:#fff;color:#1B1A17;border:1px solid #E6D6C5}" +
    "#soScout .sc-note{color:#8A7D70;font-size:12.5px;line-height:1.45;margin-top:10px}" +
    "@media (prefers-color-scheme:dark){#soScout{background:#221E1B;border-color:#383029;color:#F5EDE6}#soScout .sc-sub,#soScout .sc-std{color:#B5A89C}" +
    "#soScout .sc-n button{background:#2A2420;border-color:#3E322A;color:#F5EDE6}#soScout .sc-n button.on{background:#F5EDE6;color:#1B1A17}" +
    "#soScout .sc-row{border-color:#383029}#soScout .sc-pk{background:rgba(232,80,26,.16)}#soScout .sc-use{background:#2A2420;color:#F5EDE6;border-color:#3E322A}}";
  document.head.appendChild(css);

  var nights = 4;
  box.innerHTML =
    '<h3>Rate Scout: find the cheapest dates</h3>' +
    '<p class="sc-sub">Pick how many nights. We check the next six weeks at the standard rate' + (whId ? ' and at the WhataHotel! VIP perks rate (breakfast, hotel credit, upgrades when available)' : '') + ', then list the cheapest stays first.</p>' +
    '<div class="sc-n" role="group" aria-label="Nights">' + [3, 4, 5, 6, 7].map(function (n) { return '<button type="button" data-n="' + n + '"' + (n === nights ? ' class="on" aria-pressed="true"' : ' aria-pressed="false"') + '>' + n + ' nights</button>'; }).join("") + '</div>' +
    '<button type="button" class="sc-go">Find cheapest dates</button><div class="sc-out" aria-live="polite"></div>';
  var out = box.querySelector(".sc-out"), go = box.querySelector(".sc-go");
  box.querySelectorAll(".sc-n button").forEach(function (b) {
    b.addEventListener("click", function () {
      nights = Number(b.dataset.n);
      box.querySelectorAll(".sc-n button").forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
    });
  });

  function useDates(ci, co) {
    var a = document.getElementById("detailCheckin"), b = document.getElementById("detailCheckout");
    if (!a || !b) return;
    a.value = ci; b.value = co;
    a.dispatchEvent(new Event("change", { bubbles: true })); b.dispatchEvent(new Event("change", { bubbles: true }));
    var btn = document.getElementById("detailLiveRateBtn");
    if (btn) btn.click();
    var sec = document.getElementById("so2-dates");
    if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  go.addEventListener("click", function () {
    var ad = (document.getElementById("detailAdults") || {}).value || "2";
    var start = addDays(new Date(), 21);
    var picked = (document.getElementById("detailCheckin") || {}).value;
    if (picked && new Date(picked + "T12:00:00Z") > addDays(new Date(), 1)) start = new Date(picked + "T12:00:00Z");
    var wins = [];
    for (var i = 0; i < 6; i++) { var a = addDays(start, i * 7); wins.push({ ci: iso(a), co: iso(addDays(a, nights)) }); }
    go.disabled = true; go.textContent = "Checking 6 stays…"; out.innerHTML = "";
    fx().then(function (rates) {
      return Promise.all(wins.map(function (w) {
        return Promise.all([stdRate(w.ci, w.co, ad), perksRate(w.ci, w.co, ad)]).then(function (r) {
          var std = r[0], pk = r[1];
          var pkT = pk ? conv(pk.total, pk.currency, rates) : null;
          if (pkT != null) pkT = Math.round(pkT);
          var best = std;
          if (pkT != null && (best == null || pkT < best)) best = pkT;
          return best == null ? null : { ci: w.ci, co: w.co, total: best, std: std, pk: pk, pkT: pkT };
        });
      }));
    }).then(function (rows) {
      rows = rows.filter(Boolean).sort(function (a, b) { return a.total - b.total; });
      if (!rows.length) { out.innerHTML = '<p class="sc-sum">No rooms came back for these weeks. The hotel may be full (holidays sell out first). Try a different length of stay, or pick a check-in date further ahead.</p>'; return; }
      var b0 = rows[0];
      // the summary is worked out from the prices: cheapest stay, and whether the perks rate is worth it
      var sum = "Cheapest: " + fmtD(b0.ci) + " to " + fmtD(b0.co) + " at " + money(b0.total);
      if (b0.pkT != null && b0.total === b0.pkT) sum += ", and that's the VIP perks rate, so the extras come free.";
      else if (b0.pkT != null && b0.pkT - b0.total <= b0.total * 0.08) sum += ". The VIP perks rate is only " + money(b0.pkT - b0.total) + " more, which is often less than breakfast for two.";
      else sum += ".";
      var html = '<p class="sc-sum">' + esc(sum) + "</p>";
      rows.forEach(function (r, i) {
        var n = Math.max(1, Math.round((Date.parse(r.co) - Date.parse(r.ci)) / 864e5));
        html += '<div class="sc-row' + (i === 0 ? " best" : "") + '"><div><div class="sc-d">' + esc(fmtD(r.ci) + " – " + fmtD(r.co)) + "</div>" +
          (r.std != null && r.pkT != null ? '<div class="sc-std">Standard rate ' + esc(money(r.std)) + "</div>" : "") + "</div>" +
          '<div><div class="sc-p">' + esc(money(r.total)) + '</div><div class="sc-pn">' + esc(money(r.total / n)) + "/night</div></div>";
        if (r.pk) {
          var what = cleanPerks(r.pk.perks);
          var diff = r.pkT != null && r.std != null ? r.pkT - r.std : null;
          html += '<div class="sc-pk"><b>VIP perks rate · ' + (r.pkT != null ? esc(money(r.pkT)) : "price on the booking page") + "</b>" +
            (r.pkT != null && (r.std == null || r.pkT <= r.std) ? '<span class="sc-tag">Cheapest</span>' : "") +
            (diff != null && diff > 0 ? " · " + esc(money(diff)) + " more than standard" : diff != null && diff < 0 ? " · " + esc(money(-diff)) + " less than standard" : "") +
            "<br>" + esc(what ? "Includes: " + what : "Perks for this hotel are listed on the WhataHotel! booking page.") + "</div>";
        }
        html += '<div class="sc-acts">' + (r.pk && r.pk.url ? '<a class="sc-vip" href="' + esc(r.pk.url) + '" target="_blank" rel="sponsored noopener noreferrer">Book with VIP perks ↗</a>' : "") +
          '<button type="button" class="sc-use" data-ci="' + r.ci + '" data-co="' + r.co + '">Use these dates</button></div></div>';
      });
      html += '<p class="sc-note">Prices are in your currency at today’s exchange rate, so they’re a close guide, not exact. Click through to see the exact amount before you book.' +
        (whId ? " We earn a small commission on VIP perks bookings; it doesn’t change the price you pay." : "") + "</p>";
      out.innerHTML = html;
      out.querySelectorAll(".sc-use").forEach(function (b) { b.addEventListener("click", function () { useDates(b.dataset.ci, b.dataset.co); }); });
    }).catch(function () {
      out.innerHTML = '<p class="sc-sum">Prices aren’t available right now. Please try again in a minute.</p>';
    }).then(function () { go.disabled = false; go.textContent = "Find cheapest dates"; });
  });
})();
