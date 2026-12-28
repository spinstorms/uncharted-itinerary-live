/*
 * "Weather through the year" on stayodds.com hotel pages, the same card and the same rules as the app's
 * (lib/climateMath.ts, components/WeatherYearCard.tsx: change both). The page carries only its own hotel's figures:
 * <section id="soWx" data-t="12 afternoon highs in C" data-r="12 months of rain in mm" data-b="months with good weather,
 * 0 = January" data-s="12 months of sea in C, only for hotels by the sea">. Prices come from #soYear beside it, so this script runs before stayodds-price-year.js.
 */
(function () {
  "use strict";
  var box = document.getElementById("soWx");
  if (!box) return;
  function list(s) { return s ? s.split(",").map(Number) : []; }
  var T = list(box.dataset.t), R = list(box.dataset.r), S = list(box.dataset.s), good = list(box.dataset.b), D = "0123456789abcdefghijklmnopqrstuvwxyz";
  if (T.length !== 12 || R.length !== 12) { box.remove(); return; }
  function mid(v) { var s = v.slice().sort(function (a, b) { return a - b; }), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; }

  // each month against the usual price (null with fewer than two weeks), from the year of prices
  var ratios = null, usual = 0, yr = document.getElementById("soYear"), today = new Date().toISOString().slice(0, 10);
  if (yr) {
    var have = [], by = T.map(function () { return []; });
    for (var i = 0; i < 52; i++) {
      var c = (yr.dataset.y || "").slice(i * 2, i * 2 + 2), at = Date.parse(yr.dataset.from + "T12:00:00Z") + i * 7 * 864e5;
      if (c.length < 2 || c === "--" || new Date(at + 6 * 864e5).toISOString().slice(0, 10) < today) continue;
      var v = 20 * Math.pow(2500, (D.indexOf(c[0]) * 36 + D.indexOf(c[1])) / 1295);
      have.push(v); by[new Date(at + 3 * 864e5).getUTCMonth()].push(v);
    }
    if (have.length >= 26) {
      usual = mid(have);
      ratios = by.map(function (x) { return x.length >= 2 ? mid(x) / usual : null; });
    }
  }
  var best = null, priced = good.filter(function (m) { return ratios && ratios[m] != null; }).map(function (m) { return { m: m, r: ratios[m] }; }).sort(function (a, b) { return a.r - b.r; });
  if (!priced.length) { if (good.length && good.length < 10) best = { kind: "weather", months: good, diff: 0 }; }
  else {
    var low = priced.filter(function (x) { return x.r <= 1; }).slice(0, 6), take = low.length ? low : priced.filter(function (x) { return x.r <= priced[0].r + 0.05; }).slice(0, 3);
    best = { kind: low.length ? "both" : "least", months: take.map(function (x) { return x.m; }).sort(function (a, b) { return a - b; }), diff: take.reduce(function (s, x) { return s + x.r; }, 0) / take.length - 1 };
  }
  function runs(ms, wrap) {
    var out = [];
    ms.forEach(function (m) { var l = out[out.length - 1]; if (l && l[1] === m - 1) l[1] = m; else out.push([m, m]); });
    if (wrap && out.length > 1 && out[0][0] === 0 && out[out.length - 1][1] === 11) { var e = out.pop(); out[0] = [e[0], out[0][1]]; out.push(out.shift()); }
    return out;
  }

  // month names in the page's own language (stayodds-i18n.js: the saved choice, else the browser's)
  var KNOWN = ["en", "es", "pt-BR", "fr", "de", "it", "ar", "ja", "id", "fa", "zh-Hans", "ko"], lang = null;
  try { lang = localStorage.getItem("stayodds-lang"); } catch (e) {}
  if (!lang) { var nav = (navigator.language || "en").toLowerCase(); lang = KNOWN.filter(function (k) { return nav.indexOf(k.slice(0, 2)) === 0; })[0] || "en"; }
  var loc = lang === "en" ? "en-GB" : lang === "fa" ? "fa-u-ca-gregory" : lang === "ar" ? "ar-u-ca-gregory" : lang;
  function name(m, how) { return new Date(Date.UTC(2027, m, 15)).toLocaleDateString(loc, { month: how, timeZone: "UTC" }); }
  function join(a) { try { return new Intl.ListFormat(loc, { type: "conjunction" }).format(a); } catch (e) { return a.join(", "); } }
  function names(ms) {
    return join([].concat.apply([], runs(ms, true).map(function (r) {
      var n = ((r[1] - r[0] + 12) % 12) + 1;
      return n === 1 ? [name(r[0], "long")] : n === 2 ? [name(r[0], "long"), name(r[1], "long")] : [name(r[0], "long") + (lang === "en" ? " to " : " - ") + name(r[1], "long")];
    })));
  }
  function money(v) { var k = v >= 20000 ? 1000 : v >= 5000 ? 50 : v >= 1000 ? 10 : v >= 20 ? 5 : 1; return "£" + (Math.round(v / k) * k).toLocaleString("en-GB"); }
  function heat(c) { return c < 8 ? "#CFE3F2" : c < 16 ? "#E3EEF0" : c < 24 ? "#F3E9D6" : c < 30 ? "#FBE3A6" : c < 34 ? "#F9C74F" : "#F2A541"; }
  function water(c) { return c < 12 ? "#DDE9F2" : c < 18 ? "#CCE2EE" : c < 23 ? "#BCE0E6" : c < 27 ? "#A3D0E8" : "#8CC4E2"; }
  var us = /-(US|BS|BZ|KY|PW|LR)$/i.test(navigator.language || "");
  function temp(c) { return Math.round(us ? c * 9 / 5 + 32 : c) + "°"; }
  function rain(mm) { return us ? (mm / 25.4).toFixed(1) : String(mm); }

  var css = document.createElement("style");
  css.textContent =
    "#soWx{margin:14px 0 0;padding:18px 20px;border-radius:22px;background:#fff;border:1px solid #DFCFC0;color:#1B1A17}#soWx h3{margin:0;font-size:20px;line-height:1.25;color:#1B1A17}" +
    "#soWx .w-best{display:flex;gap:12px;align-items:center;margin-top:14px;padding:12px 14px;border-radius:16px;background:#F7F0E3;font-size:16px;line-height:1.3}#soWx .w-best svg{flex:none}#soWx .w-best b{display:block;font-size:19px;color:#1B1A17}" +
    "#soWx .w-why{margin:12px 0 0;font-size:15px;line-height:1.4;color:#5F564D}#soWx .w-cols{position:relative;margin-top:4px;direction:ltr}" +
    "#soWx .w-box{position:relative}#soWx .w-band{position:absolute;top:-5px;bottom:-5px;box-sizing:border-box;background:#FFF6DC;border:2px solid #E0A526;border-radius:11px}#soWx .w-g{position:relative}" +
    "#soWx .w-lab{display:flex;justify-content:space-between;padding:16px 0 9px;font-size:15px}#soWx .w-lab span{color:#5F564D}" +
    "#soWx .w-g{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:3px;text-align:center}#soWx .w-g i{font-style:normal;min-width:0}" +
    "#soWx .w-t i{padding:9px 0;border-radius:7px;font-size:13px;line-height:1.2;font-weight:700;letter-spacing:-.4px}#soWx .w-r{align-items:end;border-bottom:1px solid #DFCFC0}" +
    "#soWx .w-r em{display:block;font-style:normal;font-size:12px;line-height:1.2;font-weight:600;letter-spacing:-.3px;margin-bottom:3px}#soWx .w-r u{display:block;background:#74B4D8;border-radius:4px 4px 0 0}" +
    "#soWx .w-m i{font-size:13px;color:#5F564D;padding-top:5px}#soWx .w-m .on{font-weight:800;color:#1B1A17}#soWx .w-note{margin:14px 0 0;font-size:13.5px;line-height:1.45;color:#5F564D}" +
    "@media (min-width:700px){#soWx .w-g{gap:6px}#soWx .w-t i{font-size:17px;padding:12px 0}#soWx .w-r em{font-size:15px}#soWx .w-m i{font-size:15px}}";
  document.head.appendChild(css);
  var max = Math.max.apply(null, R.concat(1)), on = best ? best.months : [];
  var why = !best || best.kind === "weather" ? "" : Math.abs(best.diff) < 0.04 ? "Good weather, at about the usual price."
    : best.kind === "both" ? "Good weather, and about " + money(-best.diff * usual) + " a night less than usual." : "Good weather costs more here: about " + money(best.diff * usual) + " a night above usual.";
  // outlined row by row, so the outline never runs through a label
  var bands = runs(on).map(function (r) { return '<div class="w-band" data-a="' + r[0] + '" data-z="' + r[1] + '"></div>'; }).join("");
  box.innerHTML = "<h3>Weather through the year</h3>" +
    (best ? '<div class="w-best"><svg width="26" height="26" viewBox="0 0 24 24" fill="#E0A526" aria-hidden="true"><path d="M12 2l2.9 6.3 6.8.7-5.1 4.6 1.5 6.8L12 16.9 5.9 20.4l1.5-6.8L2.3 9l6.8-.7z"/></svg><div><span>' +
      (best.kind === "both" ? "Best for price and weather" : best.kind === "least" ? "Cheapest months with good weather" : "Best months for weather") + "</span><b>" + names(best.months) + "</b></div></div>" : "") +
    (why ? '<p class="w-why">' + why + "</p>" : "") +
    '<div class="w-cols"><div class="w-lab"><b>Afternoon high</b><span>' + (us ? "°F" : "°C") + '</span></div><div class="w-box">' + bands + '<div class="w-g w-t">' + T.map(function (t) { return '<i style="background:' + heat(t) + '">' + temp(t) + "</i>"; }).join("") + "</div></div>" +
    (S.length === 12 ? '<div class="w-lab"><b>Sea</b><span>' + (us ? "°F" : "°C") + '</span></div><div class="w-box">' + bands + '<div class="w-g w-t">' + S.map(function (t) { return '<i style="background:' + water(t) + '">' + temp(t) + "</i>"; }).join("") + "</div></div>" : "") +
    '<div class="w-lab"><b>' + (Math.min.apply(null, T) <= 3 ? "Rain and snow" : "Rain") + "</b><span>" + (us ? "inches in the month" : "mm in the month") + '</span></div><div class="w-box">' + bands + '<div class="w-g w-r">' +
    R.map(function (r) { return "<i><em>" + rain(r) + '</em><u style="height:' + Math.max(3, (r / max) * 84).toFixed(0) + 'px"></u></i>'; }).join("") + "</div>" +
    '<div class="w-g w-m">' + T.map(function (_, m) { return "<i" + (on.indexOf(m) >= 0 ? ' class="on"' : "") + ' aria-label="' + name(m, "long") + '">' + name(m, "narrow") + "</i>"; }).join("") + "</div></div></div>" +
    '<p class="w-note">Typical weather from past years. Check the forecast before you travel.</p>';
  function place() {
    var c = box.querySelectorAll(".w-m i");
    box.querySelectorAll(".w-band").forEach(function (b) {
      var a = c[+b.dataset.a], z = c[+b.dataset.z];
      b.style.left = a.offsetLeft - 3 + "px"; b.style.width = z.offsetLeft + z.offsetWidth - a.offsetLeft + 6 + "px";
    });
  }
  place();
  if (window.ResizeObserver) new ResizeObserver(place).observe(box); else window.addEventListener("resize", place);
})();
