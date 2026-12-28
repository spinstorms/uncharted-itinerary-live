/* Hotel pages: what is around the hotel. How far the airport, town, shops and beach are, then the sights with photos.
   The same free sources and rules as the app (stayodds-near-core.js); nothing is asked until someone scrolls near it. */
const el = document.getElementById("soAround");
if (el) {
  // a hidden box is never "on screen", so show it empty (no height) and let it fill itself
  el.hidden = false;
  new IntersectionObserver((es, io) => {
    if (!es.some((e) => e.isIntersecting)) return;
    io.disconnect();
    start().catch(() => {});
  }, { rootMargin: "500px" }).observe(el);
}

async function start() {
  const [{ KIND, dist, esc, shortHotel, word }, { instantRows, isWhereYouAre, nearbyRows }] = await Promise.all([import("/assets/stayodds-compare-map.js?v=2"), import("/assets/stayodds-near-core.js?v=2")]);
  const h = { id: el.dataset.id, name: el.dataset.name, location: el.dataset.location, country: el.dataset.country, lat: Number(el.dataset.lat), lng: Number(el.dataset.lng) };
  if (!Number.isFinite(h.lat) || !Number.isFinite(h.lng) || (!h.lat && !h.lng)) return;
  const first = instantRows([h]);
  let more = [];
  const go = (p) => `https://www.google.com/maps/dir/?api=1&origin=${h.lat},${h.lng}&destination=${p.lat},${p.lng}`;
  const paint = () => {
    // the same rules as the app: the best-known sights first, a map is never a photo, and the place the hotel is in is not
    // "around" it. A sight without a photo is a line like the airport, not an empty picture.
    const seen = more.filter((r) => r.kind === "sight" && r.km[0] != null && !isWhereYouAre(r.place?.name || "", h));
    let sights = seen.filter((r) => r.photo);
    if (sights.length > 4 && sights.length < 8) sights = sights.slice(0, 4);
    if (sights.length === 1) sights = [];
    const plain = seen.filter((r) => !sights.includes(r)).slice(0, sights.length ? 2 : 4);
    const near = [...[...first, ...more].filter((r) => r.kind !== "sight" && r.kind !== "flight"), ...plain].map((r) => ({ kind: r.kind, km: r.km[0], p: r.place || r.own?.[0] })).filter((r) => r.p && r.km != null);
    if (!near.length && !sights.length) return;
    el.setAttribute("data-no-i18n", ""); // the words come translated already; names stay as they are
    el.innerHTML = `<h2 class="so2-h2">${esc(word("Around {hotel}", { hotel: shortHotel(h.name) }))}</h2>
      <div class="so-ar-near">${near.map((r) => `<a href="${esc(go(r.p))}" target="_blank" rel="noopener noreferrer"><span class="cmap-icon" style="background:${KIND[r.kind].bg}">${KIND[r.kind].icon}</span><span><strong>${esc(dist(r.km))}</strong><b>${esc(r.p.name)}</b><small>${esc(word(KIND[r.kind].label))}</small></span></a>`).join("")}</div>
      ${sights.length ? `<p class="cmap-note">${esc(word("Sights near the hotel, with how far each one is. Tap a photo for directions."))}</p>
      <div class="so-ar-sights" style="--n:${Math.min(4, sights.length)}">${sights.map((s) => `<a href="${esc(go(s.place))}" target="_blank" rel="noopener noreferrer"><img src="${esc(s.photo)}" alt="" loading="lazy" /><span class="so-ar-km">${esc(dist(s.km[0]))}</span><strong>${esc(s.place.name)}</strong></a>`).join("")}</div>
      <p class="cmap-note so-ar-credit">${esc(word("Distances are in a straight line, so the drive is a little longer. Places from OpenStreetMap and Wikipedia."))}</p>` : ""}`;
  };
  paint();
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  nearbyRows([h], (r) => { more = r; paint(); }).then((r) => { more = r.rows; paint(); }).catch(() => {});
}
