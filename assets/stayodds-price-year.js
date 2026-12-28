/*
 * "A year of prices" on stayodds.com hotel pages, the same chart as in the app (Oliver, 26 Dec 2026). The page carries
 * only its own hotel's year (about 200 letters, added by build_stayodds_domain.py), so nothing extra is downloaded.
 * <section id="soYear" data-from data-y data-pd data-p>: 52 weekly prices in pounds, two base-36 characters each, "--"
 * when no price was found; data-p holds the VIP perks rate and the ordinary rate for one stay a month.
 */
(function () {
  "use strict";
  var box = document.getElementById("soYear");
  if (!box) return;
  var D = "0123456789abcdefghijklmnopqrstuvwxyz", MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  function dec(c) { return c.length < 2 || c === "--" ? null : 20 * Math.pow(2500, (D.indexOf(c[0]) * 36 + D.indexOf(c[1])) / 1295); }
  function add(s, n) { return new Date(Date.parse(s + "T12:00:00Z") + n * 864e5).toISOString().slice(0, 10); }
  function day(s) { return Number(s.slice(8)) + " " + MON[Number(s.slice(5, 7)) - 1]; }
  function span(w) { return day(w.from) + " - " + day(add(w.from, 6)); }
  function money(v) { var k = v >= 20000 ? 1000 : v >= 5000 ? 50 : v >= 1000 ? 10 : v >= 100 ? 5 : 1; return "£" + (Math.round(v / k) * k).toLocaleString("en-GB"); }
  var today = new Date().toISOString().slice(0, 10), y = box.dataset.y || "", weeks = [], i;
  for (i = 0; i < 52; i++) {
    var f = add(box.dataset.from, i * 7);
    if (add(f, 6) >= today) weeks.push({ from: f, gbp: dec(y.slice(i * 2, i * 2 + 2)) });
  }
  var have = weeks.filter(function (w) { return w.gbp; });
  if (have.length < 16) { box.remove(); return; }
  // fewer than half the weeks: only the stretch we know is drawn, and it says how many months that is (Oliver, 28 Dec 2026)
  var part = have.length < 26, title = "A year of prices";
  if (part) {
    weeks = weeks.slice(weeks.indexOf(have[0]), weeks.indexOf(have[have.length - 1]) + 1);
    var seen = {}; have.forEach(function (w) { seen[add(w.from, 3).slice(0, 7)] = 1; });
    title = "Prices for " + Object.keys(seen).length + " months";
  }
  var sorted = have.map(function (w) { return w.gbp; }).sort(function (a, b) { return a - b; }), h = sorted.length >> 1;
  var usual = sorted.length % 2 ? sorted[h] : (sorted[h - 1] + sorted[h]) / 2, max = sorted[sorted.length - 1];
  function band(v) { return v < usual * 0.95 ? "low" : v > usual * 1.12 ? "high" : "usual"; }
  var ahead = have.filter(function (w) { return w.from >= today; });
  var low = ahead.reduce(function (a, b) { return b.gbp < a.gbp ? b : a; }), high = ahead.reduce(function (a, b) { return b.gbp > a.gbp ? b : a; });
  // the Prices tile at the top of the page says the same
  var tile = document.querySelector(".sh-tiles .is-price");
  if (!part && tile && tile.querySelector(".pt-week")) {
    tile.querySelector(".pt-big").textContent = "~" + money(usual);
    if (high.gbp / low.gbp >= 1.15) tile.querySelector(".pt-week").textContent = span(low);
    else tile.querySelector(".pt-s").textContent = "";
  }
  // months where the VIP perks rate was cheaper than the ordinary one
  var vip = {}, pd = (box.dataset.pd || "").split(" "), p = box.dataset.p || "", known = 0;
  pd.forEach(function (d, k) {
    var a = dec(p.slice(k * 4, k * 4 + 2)), b = dec(p.slice(k * 4 + 2, k * 4 + 4));
    if (!a || !b || d <= today) return;
    known++;
    if (a / b < 0.97) vip[d.slice(0, 7)] = 1;
  });
  if (known < 4) vip = {};
  var months = [];
  weeks.forEach(function (w) {
    var k = add(w.from, 3).slice(0, 7), last = months[months.length - 1];
    if (last && last.k === k) last.n++; else months.push({ k: k, n: 1 });
  });
  var hasVip = Object.keys(vip).length > 0;

  // light only, like the rest of stayodds.com
  var css = document.createElement("style");
  css.textContent =
    "#soYear{--low:#0F7A5C;--usual:#E3D8C6;--high:#C47A12;--lowT:#0F7A5C;--highT:#8A4B0A;--ink:#1B1A17;--sub:#5F564D;--bg:#fff;--line:#DFCFC0;--soft:#FBF6F0;margin:18px 0 0;padding:18px 20px;border-radius:22px;background:var(--bg);border:1px solid var(--line);color:var(--ink)}" +
    "#soYear .y-top{display:flex;justify-content:space-between;align-items:flex-start;gap:14px}#soYear h3{margin:0;font-size:20px;line-height:1.25;color:var(--ink)}" +
    "#soYear .y-read{min-height:22px;margin-top:3px;font-size:15px;color:var(--sub)}#soYear .y-read b{color:var(--ink)}" +
    "#soYear .y-us{text-align:right;white-space:nowrap;font-size:14px;color:var(--sub)}#soYear .y-us b{display:block;font-size:26px;line-height:1.1;font-weight:900;color:var(--ink)}" +
    "#soYear .y-bars{position:relative;display:flex;align-items:flex-end;gap:2px;height:150px;margin-top:14px;direction:ltr;touch-action:pan-y;cursor:crosshair}" +
    "#soYear .y-bars i{flex:1;height:100%;display:flex;align-items:flex-end}#soYear .y-bars i>u{display:block;width:100%;min-height:3px;border-radius:3px 3px 0 0;transition:opacity .15s}" +
    "#soYear .y-bars.on i:not(.at)>u{opacity:.38}#soYear .low{background:var(--low)}#soYear .usual{background:var(--usual)}#soYear .high{background:var(--high)}" +
    "#soYear .y-line{position:absolute;left:0;right:0;border-top:2px dashed var(--ink);opacity:.55;pointer-events:none}" +
    "#soYear .y-row{display:flex;gap:2px;margin-top:5px;direction:ltr}#soYear .y-row span{flex-basis:0;min-width:0;overflow:hidden;text-align:center;font-size:13px;color:var(--sub)}" +
    "#soYear .y-vip span{height:17px;border-radius:5px;font-size:10.5px;line-height:17px;font-weight:800}#soYear .y-vip .v{background:var(--ink);color:var(--bg)}" +
    "#soYear .y-key{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:10px;font-size:14px;color:var(--sub)}#soYear .y-key span{display:inline-flex;align-items:center;gap:6px}#soYear .y-key em{width:11px;height:11px;border-radius:3px}" +
    "#soYear .y-key .v{background:var(--ink);color:var(--bg);font-style:normal;font-size:10.5px;font-weight:800;border-radius:4px;padding:1px 5px;width:auto;height:auto}" +
    "#soYear .y-ends{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}#soYear .y-ends button{font:inherit;text-align:start;cursor:pointer;border:1px solid var(--line);background:var(--soft);border-radius:16px;padding:12px 14px;color:var(--ink)}" +
    "#soYear .y-ends button:hover{border-color:var(--high)}#soYear .y-ends button:focus-visible{outline:3px solid var(--high);outline-offset:2px}" +
    "#soYear .y-ends small{display:block;font-size:14px;color:var(--sub)}#soYear .y-ends b{display:block;font-size:23px;line-height:1.2;font-weight:900}#soYear .y-ends .l b{color:var(--lowT)}#soYear .y-ends .h b{color:var(--highT)}#soYear .y-ends span{font-size:15px;font-weight:600}" +
    "#soYear .y-note{margin:12px 0 0;font-size:13.5px;line-height:1.45;color:var(--sub)}" +
    "@media (min-width:900px){#soYear .y-bars{height:180px}}";
  document.head.appendChild(css);
  var spread = high.gbp / low.gbp >= 1.15;
  box.innerHTML =
    '<div class="y-top"><div><h3>' + title + '</h3><div class="y-read" aria-live="off"></div></div><div class="y-us"><b>' + money(usual) + "</b><span>usual night</span></div></div>" +
    '<div class="y-bars" role="img" aria-label="' + title + '">' +
    weeks.map(function (w) { return "<i>" + (w.gbp ? '<u class="' + band(w.gbp) + '" style="height:' + ((w.gbp / max) * 100).toFixed(1) + '%"></u>' : "") + "</i>"; }).join("") +
    '<div class="y-line" style="bottom:' + ((usual / max) * 100).toFixed(1) + '%"></div></div>' +
    (hasVip ? '<div class="y-row y-vip" aria-hidden="true">' + months.map(function (m) { return '<span style="flex-grow:' + m.n + '"' + (vip[m.k] ? ' class="v"' : "") + ">" + (vip[m.k] && m.n > 2 ? "VIP" : "") + "</span>"; }).join("") + "</div>" : "") +
    '<div class="y-row" aria-hidden="true">' + months.map(function (m) { return '<span style="flex-grow:' + m.n + '">' + (m.n > 1 ? MON[Number(m.k.slice(5)) - 1].charAt(0) : "") + "</span>"; }).join("") + "</div>" +
    '<div class="y-key"><span><em class="low"></em>Below usual</span><span><em class="usual"></em>Usual</span><span><em class="high"></em>Above usual</span>' + (hasVip ? '<span><em class="v">VIP</em>VIP perks rate cheaper</span>' : "") + "</div>" +
    (spread ? '<div class="y-ends">' + [["l", "Cheapest week", low], ["h", "Most expensive week", high]].map(function (x) {
      return '<button type="button" class="' + x[0] + '" data-from="' + x[2].from + '"><small>' + x[1] + "</small><b>" + money(x[2].gbp) + "</b><span>" + span(x[2]) + "</span></button>";
    }).join("") + "</div>" : "") +
    '<p class="y-note">Typical prices a night for two, checked every week.' + (part ? '</p><p class="y-note">We look for the other months every day.' : have.length < weeks.length ? " A gap means no price was found." : "") + "</p>";

  // point at a week (or slide a finger along the bars) to read its price
  var bars = box.querySelector(".y-bars"), read = box.querySelector(".y-read"), cells = bars.querySelectorAll("i"), at = -1;
  function show(n) {
    if (n === at) return;
    if (at >= 0) cells[at].classList.remove("at");
    at = n;
    bars.classList.toggle("on", n >= 0);
    if (n < 0) { read.textContent = ""; return; }
    cells[n].classList.add("at");
    var w = weeks[n];
    read.innerHTML = "<span>" + span(w) + "</span> <b>" + (w.gbp ? money(w.gbp) : "-") + "</b>";
  }
  function move(e) { var r = bars.getBoundingClientRect(); show(Math.max(0, Math.min(weeks.length - 1, Math.floor(((e.clientX - r.left) / r.width) * weeks.length)))); }
  bars.addEventListener("pointermove", move);
  bars.addEventListener("pointerdown", move);
  bars.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") show(-1); });

  // tap the cheapest or most expensive week: two nights then, in the date boxes below
  box.querySelectorAll(".y-ends button").forEach(function (b) {
    b.addEventListener("click", function () {
      var a = document.getElementById("detailCheckin"), z = document.getElementById("detailCheckout"), sec = document.getElementById("so2-dates");
      if (!a || !z) return;
      a.value = b.dataset.from; z.value = add(b.dataset.from, 2);
      a.dispatchEvent(new Event("change", { bubbles: true })); z.dispatchEvent(new Event("change", { bubbles: true }));
      if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
})();
