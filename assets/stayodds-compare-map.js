/* Compare: where the two or three hotels are. The website's version of the app's comparison map (CompareMapSheet.tsx):
   the hotels on their brand logos, how far each is from the airport, town, shops, beach and sights, which is closest,
   and a line from every hotel to the place you pick. The distances come from the app's own code (stayodds-near-core.js). */
import { WORDS, distanceKm, flightBetween, fmtNearKm, fmtRoadKm, greatCircle, hotelsTogether, instantRows, nearbyRows } from "./stayodds-near-core.js?v=2";

const COLORS = ["#E8501A", "#0B7A7A", "#6D4BC3"];
const P = (d) => `<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const PLANE = '<svg viewBox="0 0 24 24" width="19" height="19" fill="currentColor" aria-hidden="true"><path d="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5z"/></svg>';
export const KIND = {
  flight: { bg: "#1F5FA8", label: "Flight from home", icon: P('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>') },
  airport: { bg: "#1F5FA8", label: "Airport", icon: PLANE },
  centre: { bg: "#3A3530", label: "Town centre", icon: P('<path d="M4 21V6l8-3v18M12 9h8v12M2 21h20M8 8v.01M8 12v.01M8 16v.01M16 13v.01M16 17v.01"/>') },
  shopping: { bg: "#A8327A", label: "Shopping", icon: P('<path d="M5 8h14l1 13H4zM8.5 8V6.5a3.5 3.5 0 0 1 7 0V8"/>') },
  beach: { bg: "#0E86A8", label: "Nearest beach", icon: P('<path d="M12 3v18M3.5 12a8.5 8.5 0 0 1 17 0zM6 21h12"/>') },
  island: { bg: "#0E86A8", label: "Private island", icon: P('<path d="M3 17h18l-2 4H5zM12 14V3l7 11zM9 14V7l-4 7z"/>') },
  sight: { bg: "#7A5A12", label: "Worth seeing", icon: P('<path d="M4 8h3.5L9 5.5h6L16.5 8H20v11H4z"/><circle cx="12" cy="13" r="3.4"/>') },
};
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const t = (s, v = {}) => {
  const w = WORDS[s]?.[document.documentElement.lang] || s;
  return w.replace(/\{(\w+)\}/g, (m, k) => (v[k] != null ? v[k] : m));
};
export const dist = (km) => (km < 1 ? fmtNearKm(km) : fmtRoadKm(km));
const flightTime = (m) => (m % 60 ? t("about {h}h {m}m", { h: Math.floor(m / 60), m: m % 60 }) : t("about {h}h", { h: m / 60 }));
/** "Vana Belle, a Luxury Collection Resort, Koh Samui" reads "Vana Belle" */
export const shortHotel = (n) => String(n || "").split(/,|\s[-–—|]\s/)[0].trim();

let logosP = null;
const logos = () => (logosP ||= fetch("/data/compare-logos.json").then((r) => (r.ok ? r.json() : null)).catch(() => null).then((j) => (id) => (j && j.h[id] != null ? j.l[j.h[id]] : null)));
let leafletP = null;
function leaflet() {
  if (window.L?.map) return Promise.resolve(window.L);
  return (leafletP ||= new Promise((ok, no) => {
    const c = document.createElement("link");
    c.rel = "stylesheet";
    c.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
    const s = document.createElement("script");
    s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    s.onload = () => ok(window.L);
    s.onerror = () => { leafletP = null; no(new Error("map")); };
    c.onload = c.onerror = () => document.head.append(s);
    document.head.append(c);
  }));
}

/** Longitudes that run on past 180 rather than jumping to the other side of the map. */
const near180 = (lng, to) => lng + Math.round((to - lng) / 360) * 360;

/** Draws the panel for these hotels in `el`. `hotels`: {id, name, lat, lng, pct, location, country}. Returns a stop function. */
export function mountCompareMap(el, all) {
  const hotels = all.map((h) => ({ ...h, lat: Number(h.lat), lng: Number(h.lng) })).filter((h) => Number.isFinite(h.lat) && Number.isFinite(h.lng) && (h.lat || h.lng));
  if (hotels.length < 2) { el.innerHTML = ""; el.hidden = true; return () => {}; }
  el.hidden = false;
  const together = hotelsTogether(hotels);
  const pins = hotels.map((h, i) => ({ ...h, short: shortHotel(h.name), color: COLORS[i] }));
  const first = instantRows(hotels);
  let more = [], loading = true, failed = false, picked = null, near = null, on = true;
  let map = null, layer = null, L = null, logoOf = () => null;
  const rows = () => [...first, ...more];

  el.innerHTML = `
    <div class="cmap-map"><div class="cmap-canvas" role="region" aria-label="${esc(t(pins.length === 3 ? "Where the three hotels are" : "Where the two hotels are"))}"></div></div>
    <div class="cmap-panel" data-no-i18n></div>`;
  const panel = el.querySelector(".cmap-panel");
  const canvas = el.querySelector(".cmap-canvas");

  function headline() {
    const r = first[0];
    if (!r || r.closest.length !== 1) return t("How far each one is from the airport, town, shops and sights");
    const w = r.closest[0];
    return r.minutes
      ? t(pins.length > 2 ? "{hotel} is the shortest flight from home, {time}" : "{hotel} is the shorter flight from home, {time}", { hotel: pins[w].short, time: flightTime(r.minutes[w]) })
      : t("{hotel} is closest to the airport, {distance} away", { hotel: pins[w].short, distance: dist(r.km[w]) });
  }

  function rowHtml(r) {
    const k = KIND[r.kind];
    const byCell = !together && !r.place;
    const sel = r.id === picked && !byCell;
    const name = r.kind === "flight" ? t("Flight from {place}", { place: r.place.name }) : r.place?.name;
    const cells = pins.map((h, i) => {
      const win = r.closest.includes(i);
      const value = r.minutes ? (r.minutes[i] != null ? flightTime(r.minutes[i]) : t("None")) : r.km[i] != null ? dist(r.km[i]) : t("None near");
      const at = byCell && near === i && picked === r.id;
      const inner = `<b>${esc(value)}</b>${!r.place && r.own?.[i] ? `<span>${esc(r.own[i].name)}</span>` : ""}${win ? `<em>${esc(r.minutes ? t("Shortest") : r.closest.length > 1 ? t("Joint closest") : t("Closest"))}</em>` : ""}`;
      const st = `class="cmap-cell${win ? " is-win" : ""}${at ? " is-on" : ""}" style="--c:${h.color}"`;
      return byCell && r.km[i] != null ? `<button type="button" ${st} data-cell="${i}" data-row="${esc(r.id)}" aria-pressed="${at}">${inner}</button>` : `<span ${st}>${inner}</span>`;
    }).join("");
    const head = `${r.photo ? `<img class="cmap-photo" src="${esc(r.photo)}" alt="" loading="lazy" />` : `<span class="cmap-icon" style="background:${k.bg}">${k.icon}</span>`}
      <span class="cmap-name"><strong>${esc(name || t(k.label))}</strong>${name && r.kind !== "flight" ? `<small>${esc(t(k.label))}</small>` : ""}</span>`;
    const body = `<span class="cmap-top">${head}</span><span class="cmap-cols">${cells}</span>`;
    return byCell ? `<div class="cmap-row">${body}</div>` : `<button type="button" class="cmap-row${sel ? " is-on" : ""}" style="--k:${k.bg}" data-row="${esc(r.id)}" aria-pressed="${sel}">${body}</button>`;
  }

  function paint() {
    if (!on) return;
    const keep = panel.scrollTop;
    const focus = panel.contains(document.activeElement) ? [document.activeElement.dataset.row, document.activeElement.dataset.cell, document.activeElement.dataset.hotel] : null;
    const pairs = pins.flatMap((a, i) => pins.slice(i + 1).map((b) => ({ a, b, km: distanceKm(a, b), fly: together ? null : flightBetween(a, b) })));
    panel.innerHTML = `
      <h3 class="cmap-title">${esc(t(pins.length === 3 ? "Where the three hotels are" : "Where the two hotels are"))}</h3>
      <p class="cmap-sub">${esc(headline())}</p>
      <div class="cmap-cols cmap-heads">${pins.map((h, i) => {
        const lg = logoOf(h.id);
        const inner = `${lg ? `<img src="${esc(lg)}" alt="" />` : ""}<strong>${esc(h.short)}</strong>${together ? "" : `<small>${esc([h.location, h.country].filter((x, n, l) => x && l.indexOf(x) === n).join(", "))}</small>`}`;
        return together ? `<div class="cmap-head" style="--c:${h.color}">${inner}</div>` : `<button type="button" class="cmap-head${near === i ? " is-on" : ""}" style="--c:${h.color}" data-hotel="${i}" aria-pressed="${near === i}" aria-label="${esc(t("Show {hotel} on the map", { hotel: h.short }))}">${inner}</button>`;
      }).join("")}</div>
      ${together ? "" : `<p class="cmap-note">${esc(near != null ? t("Tap {hotel} again to see them all.", { hotel: pins[near].short }) : t("These are far apart, so each one is measured to its own airport, town, shops and beach. Tap a hotel to fly to it."))}</p>`}
      ${rows().map(rowHtml).join("")}
      ${loading ? `<p class="cmap-wait" role="status"><i></i>${esc(t("Finding the town, shops and sights"))}</p>` : ""}
      ${failed ? `<button type="button" class="cmap-wait is-retry" data-retry>↻ ${esc(t("Some places didn't load. Tap to try again"))}</button>` : ""}
      <div class="cmap-row cmap-pairs"><strong>${esc(t("From one hotel to another"))}</strong>${pairs.map((p) => `<div><span>${esc(t("{a} to {b}", { a: p.a.short, b: p.b.short }))}</span><b>${esc(dist(p.km))}${p.fly ? `<small>${esc(t("{time} flight", { time: flightTime(p.fly) }))}</small>` : ""}</b></div>`).join("")}</div>
      <p class="cmap-note">${esc(t(together ? "Distances are in a straight line, so the drive is a little longer. Places from OpenStreetMap and Wikipedia." : "Distances are in a straight line. Flight times are estimates for a direct flight; many routes need a change. Places from OpenStreetMap."))}</p>`;
    panel.scrollTop = keep;
    if (focus && focus.some((x) => x != null)) {
      const [r, c, h] = focus;
      [...panel.querySelectorAll("button")].find((b) => b.dataset.row === r && b.dataset.cell === c && b.dataset.hotel === h)?.focus({ preventScroll: true });
    }
    draw();
  }

  /** what the map shows: the same choices as the app */
  function scene() {
    const pin = (r, p) => ({ name: p.name, lat: p.lat, lng: p.lng, bg: KIND[r.kind].bg, air: r.kind === "airport" || r.kind === "flight", sight: r.kind === "sight" });
    const placesOf = (r) => {
      const seen = new Set();
      return (r.place ? [r.place] : r.own ?? []).flatMap((p) => (p && !seen.has(p.name) && seen.add(p.name) ? [pin(r, p)] : []));
    };
    if (near != null) {
      const mine = rows().flatMap((r) => (r.own?.[near] ? [{ r, p: r.own[near] }] : []));
      const to = mine.find((m) => m.r.id === picked);
      const shown = to ? [to] : mine;
      return { places: shown.map(({ r, p }) => pin(r, p)), lines: to ? [{ path: [pins[near], to.p], color: pins[near].color }] : [], fit: [pins[near], ...shown.map((m) => m.p)] };
    }
    const row = rows().find((r) => r.id === picked);
    const between = () => pins.slice(1).map((h, i) => ({ path: greatCircle(pins[i], h), color: "#FFFFFF" }));
    if (!row) {
      const reach = Math.max(...pins.flatMap((a) => pins.map((b) => distanceKm(a, b))));
      const wide = canvas.clientWidth >= 520;
      const shown = together && wide ? rows().filter((r) => r.kind !== "beach").flatMap(placesOf).filter((p) => pins.every((h) => distanceKm(h, p) > reach * 0.1)) : [];
      return { places: shown, lines: together ? [] : between(), fit: [...pins, ...shown.filter((p) => !p.sight)] };
    }
    const to = pins.map((_, i) => row.place ?? row.own?.[i] ?? null);
    return {
      places: placesOf(row),
      lines: pins.flatMap((h, i) => (to[i] ? [{ path: row.kind === "flight" ? greatCircle(to[i], h) : [h, to[i]], color: h.color }] : [])),
      fit: [...pins, ...to.filter(Boolean)],
    };
  }

  let aimed = "";
  function draw() {
    if (!map || !on) return;
    const s = scene();
    const mid = pins[0].lng;
    const ll = (p) => [p.lat, near180(p.lng, mid)];
    layer.clearLayers();
    for (const l of s.lines) {
      let last = mid;
      const path = l.path.map((p) => { last = near180(p.lng, last); return [p.lat, last]; });
      L.polyline(path, { color: "#1F1A16", weight: 7, opacity: 0.35, interactive: false }).addTo(layer);
      L.polyline(path, { color: l.color, weight: 4, interactive: false }).addTo(layer);
    }
    const pill = (p) => L.marker(ll(p), { interactive: false, keyboard: false, zIndexOffset: 100, icon: L.divIcon({ className: "cmap-pin", iconSize: [0, 0], html: `<span class="cmap-pill" style="background:${p.bg}">${p.air ? "✈ " : ""}${esc(p.name)}</span>` }) }).addTo(layer);
    s.places.forEach(pill);
    const marks = pins.map((h) => {
      const lg = logoOf(h.id);
      return L.marker(ll(h), { zIndexOffset: 900, title: h.name, alt: h.name, keyboard: false, icon: L.divIcon({ className: "cmap-pin", iconSize: [0, 0], html: `<span class="cmap-plate" style="--c:${h.color}">${lg ? `<img src="${esc(lg)}" alt="" />` : `<strong>${esc(h.short)}</strong>`}${h.pct != null ? `<b>${h.pct}%</b>` : ""}</span>` }) }).addTo(layer);
    });
    const key = JSON.stringify(s.fit.map((p) => [p.lat.toFixed(3), p.lng.toFixed(3)])) + canvas.clientWidth;
    if (key !== aimed) {
      const move = Boolean(aimed) && !matchMedia("(prefers-reduced-motion: reduce)").matches;
      aimed = key;
      const side = Math.min(100, canvas.clientWidth * 0.16);
      map.fitBounds(L.latLngBounds(s.fit.map(ll)), { paddingTopLeft: [side, 84], paddingBottomRight: [side, 44], maxZoom: 15, animate: move });
    }
    settle(marks);
  }

  /** Two logo plates that would cover each other: the one further north stands higher. */
  let settling = 0;
  function settle(marks) {
    cancelAnimationFrame(settling);
    settling = requestAnimationFrame(() => {
      const set = [];
      for (const m of [...marks].sort((a, b) => a.getLatLng().lat - b.getLatLng().lat)) {
        const plate = m.getElement()?.querySelector(".cmap-plate");
        if (!plate) continue;
        const at = map.latLngToContainerPoint(m.getLatLng());
        const w = plate.offsetWidth, h = plate.offsetHeight + 9;
        let up = 0;
        for (const o of [...set].sort((a, b) => b.y - a.y)) if (Math.abs(o.x - at.x) < (o.w + w) / 2 + 6 && at.y - up > o.top - 6 && at.y - up - h < o.y + 6) up = Math.ceil(at.y - (o.top - 6));
        plate.style.setProperty("--up", `${up}px`);
        set.push({ x: at.x, y: at.y - up, top: at.y - up - h, w });
      }
    });
    draw.marks = marks;
  }

  el.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b || !el.contains(b)) return;
    if (b.dataset.retry != null) return void ask();
    if (b.dataset.hotel != null) { const i = Number(b.dataset.hotel); near = near === i ? null : i; picked = null; }
    else if (b.dataset.cell != null) { const i = Number(b.dataset.cell); const same = near === i && picked === b.dataset.row; near = i; picked = same ? null : b.dataset.row; }
    else if (b.dataset.row) { near = null; picked = picked === b.dataset.row ? null : b.dataset.row; }
    else return;
    paint();
    // on a phone the map is above the list: bring it back into view
    if (picked && el.querySelector(".cmap-map").getBoundingClientRect().bottom < 200) el.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  };

  function ask() {
    loading = true; failed = false; paint();
    nearbyRows(hotels, (r) => { if (on) { more = r; paint(); } })
      .then((r) => { more = r.rows; failed = !r.complete; })
      .catch(() => { failed = true; })
      .finally(() => { loading = false; paint(); });
  }

  const langs = new MutationObserver(paint);
  langs.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  const sized = new ResizeObserver(() => { if (map) { map.invalidateSize({ animate: false }); draw(); } });
  // nothing is asked of the map services until someone gets this far down the page
  const seen = new IntersectionObserver((es) => {
    if (!es.some((x) => x.isIntersecting)) return;
    seen.disconnect();
    ask();
    Promise.all([leaflet(), logos()]).then(([lib, find]) => {
      if (!on) return;
      L = lib; logoOf = find;
      map = L.map(canvas, { zoomControl: false, scrollWheelZoom: false, dragging: !matchMedia("(pointer: coarse)").matches, worldCopyJump: false, zoomSnap: 0.25 });
      L.control.zoom({ position: "bottomleft" }).addTo(map);
      map.attributionControl.setPrefix("Leaflet");
      map.setView([pins[0].lat, pins[0].lng], 3);
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 18, attribution: "Tiles &copy; Esri" }).addTo(map);
      L.tileLayer("https://basemaps.cartocdn.com/rastertiles/voyager_only_labels/{z}/{x}/{y}{r}.png?key=cb1_5db3_1_c3957b21042bb79553569521", { maxZoom: 18, attribution: "&copy; OpenStreetMap &copy; CARTO" }).addTo(map);
      layer = L.layerGroup().addTo(map);
      map.on("zoomend", () => draw.marks && settle(draw.marks));
      sized.observe(canvas);
      paint();
      // a logo that arrives later changes how wide its plate is
      canvas.addEventListener("load", () => draw.marks && settle(draw.marks), true);
    }).catch(() => { canvas.parentElement.hidden = true; });
  }, { rootMargin: "300px" });
  seen.observe(el);
  paint();
  return () => { on = false; seen.disconnect(); sized.disconnect(); langs.disconnect(); map?.remove(); };
}

/** Hotels near each other, so the map has something to say (the app's CompareExamples.tsx). */
export const NEIGHBOURS = [
  ["Koh Samui", "vana-belle-a-luxury-collection-resort", "kimpton-kitalay-samui"],
  ["Nusa Dua, Bali", "st-regis-bali", "the-apurva-kempinski-bali"],
  ["Santorini", "canaves-oia-epitome", "perivolas-lifestyle-houses"],
  ["Lake Como", "passalacqua-lake-como", "mandarin-oriental-lago-di-como"],
  ["Positano", "il-san-pietro-positano", "le-sirenuse-positano"],
  ["Phuket", "trisara-phuket", "anantara-layan-phuket-resort"],
  ["Singapore", "raffles-singapore", "the-ritz-carlton-millenia-singapore"],
  ["Paris", "la-reserve-paris", "jk-place-paris"],
];
export function neighboursHtml(hotels, current, thumb, pct) {
  const by = new Map(hotels.map((h) => [h.id, h]));
  const cards = NEIGHBOURS.flatMap(([place, a, b]) => {
    const x = by.get(a), y = by.get(b);
    if (!x || !y) return [];
    const now = current.length === 2 && current.includes(a) && current.includes(b);
    return [`<button type="button" class="h2h-quick-chip cmap-near${now ? " is-now" : ""}" aria-pressed="${now}" data-matchup-a="${a}" data-matchup-b="${b}"><span class="cmap-near-photos">${[x, y].map((h) => `<span><img src="${esc(thumb(h))}" alt="" loading="lazy" /><b>${pct(h) != null ? `${pct(h)}%` : ""}</b></span>`).join("")}</span><strong>${esc(place)}</strong><small>${esc(shortHotel(x.name))} · ${esc(shortHotel(y.name))}</small></button>`];
  });
  return `<h3 class="cmap-near-title">${esc(t("Compare neighbours"))}</h3><p class="cmap-note">${esc(t("Two great hotels in the same place. Which is closer to everything?"))}</p><div class="cmap-near-row">${cards.join("")}</div>`;
}
export const word = t;
