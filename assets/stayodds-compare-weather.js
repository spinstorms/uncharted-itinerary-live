/* Compare: weather and price by month, hotel against hotel. The website's version of the app's
   components/CompareWeatherYear.tsx (same figures, same best months as lib/climateMath.ts: change both).
   Weather: data/climate-year.json; prices: data/price-year.json, each hotel against its own usual price. */
import { getBestMonthsMeta } from "./stayodds-insights.js?v=12";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const D = "0123456789abcdefghijklmnopqrstuvwxyz";
const mid = (v) => { const s = [...v].sort((a, b) => a - b), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };
const files = {};
const file = (n) => (files[n] ||= fetch(`/data/${n}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null));

/** each month against the hotel's usual price; null for a month with fewer than two weeks */
function ratiosOf(f, id) {
  const s = f?.h?.[id], today = new Date().toISOString().slice(0, 10);
  if (!s || s.length < 104) return null;
  const by = Array.from({ length: 12 }, () => []), have = [];
  for (let i = 0; i < 52; i++) {
    const c = s.slice(i * 2, i * 2 + 2), at = Date.parse(`${f.from}T12:00:00Z`) + i * 7 * 864e5;
    if (c === "--" || new Date(at + 6 * 864e5).toISOString().slice(0, 10) < today) continue;
    const v = 20 * Math.pow(2500, (D.indexOf(c[0]) * 36 + D.indexOf(c[1])) / 1295);
    have.push(v);
    by[new Date(at + 3 * 864e5).getUTCMonth()].push(v);
  }
  if (have.length < 26) return null;
  const usual = mid(have);
  return by.map((x) => (x.length >= 2 ? mid(x) / usual : null));
}
function goodOf(h, T, R) {
  const m6 = [...R].sort((a, b) => a - b)[6];
  return getBestMonthsMeta(h).months.map((m) => m - 1).filter((m) => !(R[m] > 150 && R[m] > m6 * 1.5 && T[m] > 8)).sort((a, b) => a - b);
}
function bestOf(good, ratios) {
  const p = good.filter((m) => ratios?.[m] != null).map((m) => ({ m, r: ratios[m] })).sort((a, b) => a.r - b.r);
  if (!p.length) return good.length && good.length < 10 ? { kind: "weather", months: good } : null;
  const low = p.filter((x) => x.r <= 1).slice(0, 6), take = low.length ? low : p.filter((x) => x.r <= p[0].r + 0.05).slice(0, 3);
  return { kind: low.length ? "both" : "least", months: take.map((x) => x.m).sort((a, b) => a - b) };
}
function sharedOf(rows) {
  const every = (ls) => ls[0].filter((m) => ls.every((l) => l.includes(m)));
  if (rows.every((r) => r.best?.kind === "both")) { const b = every(rows.map((r) => r.best.months)); if (b.length) return { kind: "both", months: b }; }
  const g = every(rows.map((r) => r.good));
  return g.length && g.length < 10 ? { kind: "weather", months: g } : null;
}
/** hotels near each other share one weather (the app's sameWeather in lib/climateMath.ts: within 40 km, never over 2 degrees apart) */
function sameWeather(rows) {
  const out = [], R = Math.PI / 180;
  const near = (a, b) => {
    const [p, q] = [a.h, b.h].map((h) => [h.lat, h.lng].map((x) => (x == null || x === "" ? NaN : +x)));
    if (!a.w || !b.w || [...p, ...q].some(Number.isNaN)) return false;
    const x = Math.sin(((q[0] - p[0]) * R) / 2) ** 2 + Math.cos(p[0] * R) * Math.cos(q[0] * R) * Math.sin(((q[1] - p[1]) * R) / 2) ** 2;
    return 12742 * Math.asin(Math.min(1, Math.sqrt(x))) <= 40 && a.w[0].every((t, m) => Math.abs(t - b.w[0][m]) <= 2);
  };
  rows.forEach((r) => { const g = out.find((l) => l.every((x) => near(x, r))); if (g) g.push(r); else out.push([r]); });
  const mean = (l) => l[0].map((_, m) => Math.round(l.reduce((t, x) => t + x[m], 0) / l.length));
  return out.map((l) => ({ rows: l, w: l.length === 1 ? l[0].w : [mean(l.map((r) => r.w[0])), mean(l.map((r) => r.w[1])), ...(l.some((r) => r.w[2]) ? [mean(l.flatMap((r) => (r.w[2] ? [r.w[2]] : [])))] : [])] }));
}
function runs(ms, wrap) {
  const out = [];
  ms.forEach((m) => { const l = out[out.length - 1]; if (l && l[1] === m - 1) l[1] = m; else out.push([m, m]); });
  if (wrap && out.length > 1 && out[0][0] === 0 && out[out.length - 1][1] === 11) { const e = out.pop(); out[0] = [e[0], out[0][1]]; out.push(out.shift()); }
  return out;
}

// month names in the page's own language (stayodds-i18n.js: the saved choice, else the browser's)
const KNOWN = ["en", "es", "pt-BR", "fr", "de", "it", "ar", "ja", "id", "fa", "zh-Hans", "ko"];
let lang = null;
try { lang = localStorage.getItem("stayodds-lang"); } catch {}
if (!lang) { const nav = (navigator.language || "en").toLowerCase(); lang = KNOWN.find((k) => nav.startsWith(k.slice(0, 2))) || "en"; }
const loc = lang === "en" ? "en-GB" : lang === "fa" ? "fa-u-ca-gregory" : lang === "ar" ? "ar-u-ca-gregory" : lang;
const name = (m, how) => new Date(Date.UTC(2027, m, 15)).toLocaleDateString(loc, { month: how, timeZone: "UTC" });
const join = (a) => { try { return new Intl.ListFormat(loc, { type: "conjunction" }).format(a); } catch { return a.join(", "); } };
const names = (ms) => join(runs(ms, true).flatMap(([a, z]) => {
  const n = ((z - a + 12) % 12) + 1;
  return n === 1 ? [name(a, "long")] : n === 2 ? [name(a, "long"), name(z, "long")] : [name(a, "long") + (lang === "en" ? " to " : " - ") + name(z, "long")];
}));
const heat = (c) => (c < 8 ? "#CFE3F2" : c < 16 ? "#E3EEF0" : c < 24 ? "#F3E9D6" : c < 30 ? "#FBDDB0" : c < 34 ? "#F8C08A" : "#F29A66");
const water = (c) => (c < 12 ? "#DDE9F2" : c < 18 ? "#CCE2EE" : c < 23 ? "#BCE0E6" : c < 27 ? "#A8DDDC" : "#90D8CF"); // the hotel page's colours
const tint = (r) => (r == null ? "transparent" : r < 0.95 ? "#1F8C7B" : r > 1.12 ? "#E8501A" : "#E3D8C6");
const us = /-(US|BS|BZ|KY|PW|LR)$/i.test(navigator.language || "");
const temp = (c) => Math.round(us ? (c * 9) / 5 + 32 : c) + "°";
const rain = (mm) => (us ? (mm / 25.4).toFixed(1) : String(mm));

const CSS = `.cwx{margin:0 0 18px;padding:18px 20px;border-radius:22px;background:#fff;border:1px solid #DFCFC0;color:#1B1A17;text-align:start}.cwx h3{margin:0;font-size:20px;line-height:1.25;color:#1B1A17}
.cwx .w-best{display:flex;gap:12px;align-items:center;margin-top:14px;padding:12px 14px;border-radius:16px;background:#E2F1ED;font-size:16px;line-height:1.3}.cwx .w-best svg{flex:none}.cwx .w-best b{display:block;font-size:19px;color:#14705F}
.cwx p{margin:10px 0 0;font-size:14px;line-height:1.45;color:#5F564D}.cwx .c-n{margin:20px 0 0;font-size:16px;font-weight:700;color:#1B1A17}.cwx .c-b{margin:1px 0 0}.cwx .c-b b{color:#14705F}
.cwx .w-box{position:relative;margin:14px 0 4px;direction:ltr}.cwx .w-band{position:absolute;top:-5px;bottom:-5px;box-sizing:border-box;background:#E2F1ED;border:2px solid #1F8C7B;border-radius:11px}
.cwx .w-g{position:relative;display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:3px;text-align:center}.cwx .w-g i{font-style:normal;min-width:0}
.cwx .w-t i{padding:7px 0;border-radius:7px;font-size:13px;line-height:1.2;font-weight:700;letter-spacing:-.4px}.cwx .w-r{align-items:end;margin-top:6px}
.cwx .w-r em{display:block;font-style:normal;font-size:12px;line-height:1.2;font-weight:600;letter-spacing:-.3px;margin-bottom:2px}.cwx .w-r u{display:block;background:#4F93B8;border-radius:4px 4px 0 0}
.cwx .w-s{position:relative;margin:9px 0 4px;font-size:14px}.cwx .w-p{margin-top:5px}.cwx .w-p i{height:12px;border-radius:4px}.cwx .w-m i{font-size:13px;color:#5F564D;padding-top:4px}.cwx .w-m .on{font-weight:800;color:#14705F}
.cwx .c-k{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:14px;font-size:14px;color:#5F564D}.cwx .c-k span{display:flex;align-items:center;gap:6px}.cwx .c-k u{width:11px;height:11px;border-radius:3px}
@media (max-width:480px){.cwx{padding:16px 12px}.cwx .w-g{gap:2px}.cwx .w-t i{font-size:11.5px;letter-spacing:-.5px}.cwx .w-r em{font-size:10.5px;letter-spacing:-.4px}.cwx .w-m i{font-size:12px}}
@media (min-width:700px){.cwx .w-g{gap:6px}.cwx .w-t i{font-size:16px;padding:10px 0}.cwx .w-r em{font-size:14.5px}.cwx .w-m i{font-size:15px}}`;

let now = 0;
export async function mountCompareWeather(el, hotels) {
  const mine = ++now;
  const [C, Y] = await Promise.all([file("climate-year"), file("price-year")]);
  if (mine !== now) return;
  const rows = hotels.map((h) => {
    const w = C?.h?.[h.id], ratios = ratiosOf(Y, h.id), good = w ? goodOf(h, w[0], w[1]) : [];
    return { h, w, ratios, good, best: w ? bestOf(good, ratios) : null };
  });
  const have = rows.filter((r) => r.w);
  el.hidden = !have.length || rows.length < 2;
  if (el.hidden) { el.innerHTML = ""; return; }
  if (!document.getElementById("cwxCss")) { const s = document.createElement("style"); s.id = "cwxCss"; s.textContent = CSS; document.head.append(s); }
  const shared = have.length === rows.length ? sharedOf(rows) : null, three = rows.length > 2, priced = have.some((r) => r.ratios);
  const max = Math.max(1, ...have.flatMap((r) => r.w[1]));
  const unit = us ? "F" : "C", mm = us ? "inches" : "mm";
  const groups = sameWeather(rows), twelve = [...Array(12).keys()];
  const head = ({ h, best }) => `<div class="c-n" translate="no">${esc(h.name)}</div>` +
    (best ? `<p class="c-b"><span>${best.kind === "both" ? "Best for price and weather" : best.kind === "least" ? "Cheapest months with good weather" : "Best months for weather"}</span>: <b>${names(best.months)}</b></p>` : "");
  const none = ({ w, ratios }) => (w && !ratios && priced ? `<p>We do not have a year of prices for this hotel yet.</p>` : "");
  // twelve columns: the weather, the prices, or both, over the months, with the best months outlined
  const strips = (on, w, ratios) =>
    `<div class="w-box">${runs(on).map((r) => `<div class="w-band" data-a="${r[0]}" data-z="${r[1]}"></div>`).join("")}` +
    (w ? `<div class="w-g w-t">${w[0].map((x) => `<i style="background:${heat(x)}">${temp(x)}</i>`).join("")}</div>` +
      `<div class="w-g w-r">${w[1].map((x) => `<i><em>${rain(x)}</em><u style="height:${Math.max(3, (x / max) * 40).toFixed(0)}px"></u></i>`).join("")}</div>` +
      (w[2] ? `<div class="w-s"><b>Sea</b></div><div class="w-g w-t">${w[2].map((x) => `<i style="background:${water(x)}">${temp(x)}</i>`).join("")}</div>` : "") : "") +
    (ratios ? `<div class="w-g w-p"${w ? "" : ' style="margin-top:0"'}>${ratios.map((r) => `<i style="background:${tint(r)}${w ? "" : ";height:16px"}"></i>`).join("")}</div>` : "") +
    `<div class="w-g w-m">${twelve.map((m) => `<i${on.includes(m) ? ' class="on"' : ""} aria-label="${name(m, "long")}">${name(m, "narrow")}</i>`).join("")}</div></div>`;
  el.className = "cwx";
  if (lang === "ar" || lang === "fa") el.dir = "rtl"; // the months keep running left to right, as in the hotel page's card
  el.innerHTML = `<h3>Weather and price by month</h3>` +
    (shared ? `<div class="w-best"><svg width="26" height="26" viewBox="0 0 24 24" fill="#1F8C7B" aria-hidden="true"><path d="M12 2l2.9 6.3 6.8.7-5.1 4.6 1.5 6.8L12 16.9 5.9 20.4l1.5-6.8L2.3 9l6.8-.7z"/></svg><div><span>${shared.kind === "both" ? (three ? "Good for price and weather at all three" : "Good for price and weather at both") : three ? "Good weather at all three" : "Good weather at both"}</span><b>${names(shared.months)}</b></div></div>` : "") +
    groups.map((g, i) => {
      const one = g.rows.length === 1 ? g.rows[0] : null, all = one ? one.best : sharedOf(g.rows);
      const intro = !one ? `<p>Much the same weather at ${g.rows.length > 2 ? "all three" : "both"}, so here it is once: afternoon high (°${unit}) and rain (${mm}).</p>`
        : i === groups.findIndex((x) => x.rows.length === 1) ? `<p>${priced ? `From the top: afternoon high (°${unit}), rain (${mm}) and price.` : `From the top: afternoon high (°${unit}) and rain (${mm}).`}</p>` : "";
      return (!one && groups.length > 1 ? `<div class="c-n" translate="no">${g.rows.map((r) => esc(r.h.name)).join(", ")}</div>` : "") + intro + (one ? head(one) : "") +
        (g.w ? strips(all ? all.months : [], g.w, one ? one.ratios : null) : `<p>We do not have the weather by month for this hotel yet.</p>`) +
        (one ? none(one) : g.rows.map((r) => head(r) + (r.ratios ? strips(r.best ? r.best.months : [], null, r.ratios) : "") + none(r)).join(""));
    }).join("") +
    (priced ? `<div class="c-k"><span><u style="background:#1F8C7B"></u><em style="font-style:normal">Below usual</em></span><span><u style="background:#E3D8C6"></u><em style="font-style:normal">Usual</em></span><span><u style="background:#E8501A"></u><em style="font-style:normal">Above usual</em></span></div>` : "") +
    `<p>Typical weather from past years. Check the forecast before you travel.</p>` + (priced ? `<p style="margin-top:4px">Price colours are against each hotel’s own usual price.</p>` : "");
  const place = () => el.querySelectorAll(".w-box").forEach((b) => {
    const c = b.querySelectorAll(".w-m i");
    b.querySelectorAll(".w-band").forEach((x) => { const a = c[+x.dataset.a], z = c[+x.dataset.z]; x.style.left = a.offsetLeft - 3 + "px"; x.style.width = z.offsetLeft + z.offsetWidth - a.offsetLeft + 6 + "px"; });
  });
  place();
  if (!el.dataset.ro) { el.dataset.ro = "1"; if (window.ResizeObserver) new ResizeObserver(() => place()).observe(el); }
}
