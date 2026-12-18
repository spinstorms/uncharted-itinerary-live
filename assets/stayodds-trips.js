/* Searching for a country shows hotels in that country only (Oliver 10 Dec 2026: "Iceland" found Maldives hotels whose
 * write-ups mention Iceland). Same rule as the app's lib/countrySearch.ts. */
var SO_COUNTRY_ALIASES = { usa: 'united states', us: 'united states', america: 'united states', 'united states of america': 'united states', uae: 'united arab emirates', emirates: 'united arab emirates', uk: 'united kingdom', britain: 'united kingdom', 'great britain': 'united kingdom', england: 'united kingdom', scotland: 'united kingdom', wales: 'united kingdom', 'northern ireland': 'united kingdom', holland: 'netherlands', 'the netherlands': 'netherlands', turkiye: 'turkey', 'the maldives': 'maldives', 'the bahamas': 'bahamas', 'st barts': 'saint barthelemy', 'st barths': 'saint barthelemy', 'st barth': 'saint barthelemy', 'saint barths': 'saint barthelemy', 'st lucia': 'saint lucia', 'turks and caicos': 'turks and caicos islands', 'turks caicos': 'turks and caicos islands', czechia: 'czech republic', korea: 'south korea' };
var SO_COUNTRY_AMBIGUOUS = { jordan: 1, chile: 1, turkey: 1, us: 1 };
var SO_COUNTRY_FILLER = { hotel: 1, hotels: 1, resort: 1, resorts: 1, 'in': 1, luxury: 1, best: 1, the: 1, stay: 1, stays: 1, villa: 1, villas: 1 };
function soCountryNorm(x) { return String(x || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
function soCanonicalCountry(c) { var n = soCountryNorm(c); return SO_COUNTRY_ALIASES[n] || n; }
var __soCountryCacheFor = null, __soCountryNames = [];
function soCountryFilter(query, hotels) {
  var all = { keep: function () { return true; }, rest: String(query || ''), country: null };
  var q = ' ' + soCountryNorm(query) + ' ';
  if (q.trim().length < 2 || !hotels) return all;
  if (__soCountryCacheFor !== hotels) {
    var set = {};
    hotels.forEach(function (h) { var n = soCountryNorm(h.country); if (n) set[n] = 1; });
    var canon = {}; Object.keys(set).forEach(function (n) { canon[soCanonicalCountry(n)] = 1; });
    Object.keys(SO_COUNTRY_ALIASES).forEach(function (a) { if (canon[SO_COUNTRY_ALIASES[a]]) set[a] = 1; });
    __soCountryNames = Object.keys(set).sort(function (a, b) { return b.length - a.length; });
    __soCountryCacheFor = hotels;
  }
  for (var i = 0; i < __soCountryNames.length; i++) {
    var name = __soCountryNames[i];
    if (name === 'georgia') continue; // also a US state: left to the normal search
    if ((name.length < 3 || SO_COUNTRY_AMBIGUOUS[name]) && q.trim() !== name) continue;
    if (q.indexOf(' ' + name + ' ') === -1) continue;
    var country = soCanonicalCountry(name);
    var rest = q.replace(' ' + name + ' ', ' ').split(' ').filter(function (w) { return w && !SO_COUNTRY_FILLER[w]; }).join(' ');
    return {
      country: country,
      rest: rest,
      keep: function (h) { return soCanonicalCountry(h.country) === country || (' ' + soCountryNorm(h.location) + ' ').indexOf(' ' + country + ' ') !== -1; },
    };
  }
  return all;
}

/* StayOdds Web Trip Builder v2 — Interactive Route Map, Transport Legs, Dates/Budget, Calendar (.ics) & Export */
(function () {
  var STORAGE_KEY = 'stayodds_web_trips_v1';
  var CURRENCY_KEY = 'stayodds_web_trip_currency_v1';
  var CURRENCIES = [
    { code: 'GBP', sym: '£', label: '£ GBP' },
    { code: 'EUR', sym: '€', label: '€ EUR' },
    { code: 'USD', sym: '$', label: '$ USD' },
    { code: 'AUD', sym: 'A$', label: 'A$ AUD' },
    { code: 'CAD', sym: 'C$', label: 'C$ CAD' },
    { code: 'CHF', sym: 'CHF ', label: 'CHF' },
    { code: 'JPY', sym: '¥', label: '¥ JPY' },
    { code: 'SGD', sym: 'S$', label: 'S$ SGD' },
    { code: 'AED', sym: 'AED ', label: 'AED' },
  ];
  var fxRates = { USD: 1, GBP: 0.79, EUR: 0.92, AUD: 1.54, CAD: 1.40, CHF: 0.88, JPY: 152, SGD: 1.34, AED: 3.6725 };
  var activeCurrency = (function () {
    try {
      var saved = localStorage.getItem(CURRENCY_KEY);
      if (saved && CURRENCIES.some(function (c) { return c.code === saved; })) return saved;
    } catch (_) {}
    return 'GBP';
  })();

  function curSym() {
    var c = CURRENCIES.find(function (x) { return x.code === activeCurrency; });
    return c ? c.sym : '£';
  }
  function fromUsd(usd) {
    return Math.round(usd * (fxRates[activeCurrency] || 1));
  }
  function toUsd(localAmt) {
    return Math.round(localAmt / (fxRates[activeCurrency] || 1));
  }
  function fmtMoney(usd) {
    return curSym() + fromUsd(usd).toLocaleString();
  }
  function setCurrency(code) {
    activeCurrency = code;
    try { localStorage.setItem(CURRENCY_KEY, code); } catch (_) {}
    render();
  }
  function loadFxRates() {
    fetch('https://api.frankfurter.app/latest?from=USD&to=GBP,EUR,AUD,CAD,CHF,JPY,SGD')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (d && d.rates) {
          Object.keys(d.rates).forEach(function (k) {
            var v = Number(d.rates[k]);
            if (isFinite(v) && v > 0) fxRates[k] = v;
          });
          if (allHotels.length) render();
        }
      })
      .catch(function () {});
  }

  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var MODES = [
    { key: 'flight', label: 'Flight', emoji: '✈' },
    { key: 'seaplane', label: 'Seaplane', emoji: '🛩' },
    { key: 'boat', label: 'Boat / Ferry', emoji: '⛴' },
    { key: 'train', label: 'Train', emoji: '🚄' },
    { key: 'transfer', label: 'Private Car', emoji: '🚘' },
  ];
  var STARTERS = [
    { name: 'Thailand Escape', month: 1, subtitle: 'Jan · Bangkok, Samui & Phuket', query: 'thailand' },
    { name: 'Maldives Luxury', month: 2, subtitle: 'Feb · Overwater villas', query: 'maldives' },
    { name: 'Japan Highlights', month: 10, subtitle: 'Oct · Kyoto & Tokyo', query: 'japan' },
  ];

  var allHotels = [];
  var byId = new Map();
  var store = loadStore();
  var map = null;
  var mapLayerGroup = null;
  var editingLeg = null;
  var pickerOpen = false;
  var pickerQuery = '';

  // Live multi-night hotel rates via StayOdds Supabase Edge Function (LiteAPI real-time feed)
  var LIVE_RATES_URL = 'https://yfupehkygkkccybefuam.supabase.co/functions/v1/live-hotel-rates';
  var liveRateCache = Object.create(null); // key -> { status: 'ok', total, perNight, nights, currency, refundable } | { status: 'none' }
  var liveFetchSeq = 0;
  var fetchingLive = false;
  var lastFetchedSig = '';

  function liveRateKey(nid, checkIn, checkOut, currency) {
    return nid + '|' + checkIn + '|' + checkOut + '|' + currency;
  }

  function fmtLocal(amt) {
    return curSym() + Math.round(amt).toLocaleString();
  }

  function createStarterByQuery(queryStr) {
    var q = String(queryStr || '').toLowerCase();
    var tpl = STARTERS.find(function (s) { return s.query === q; });
    if (!tpl) return false;
    var picks = allHotels.filter(function (h) {
      return (h.location + ' ' + h.country + ' ' + (h.region || '')).toLowerCase().indexOf(tpl.query) !== -1;
    }).sort(function (a, b2) { return (oddsFor(b2) || 0) - (oddsFor(a) || 0); }).slice(0, 3);
    if (!picks.length) return false;
    var nights = {};
    picks.forEach(function (h) { nights[h.id] = 4; });
    var t = {
      id: 'trip-' + Date.now(),
      name: tpl.name,
      month: tpl.month,
      startDate: defaultStartDate(tpl.month),
      hotelIds: picks.map(function (h) { return h.id; }),
      nightsByHotel: nights,
      rateByHotel: {},
      legsByPair: {},
    };
    store.trips.unshift(t);
    store.activeId = t.id;
    saveStore();
    return true;
  }

  async function fetchLiveRatesForSchedule(schedule, force) {
    if (!schedule || !schedule.length) return;
    var targets = schedule.filter(function (s) {
      var nid = s.hotel && s.hotel.nuiteeHotelId;
      if (!nid) return false;
      var k = liveRateKey(nid, s.checkIn, s.checkOut, activeCurrency);
      return force || !liveRateCache[k];
    });
    if (!targets.length) return;

    var seq = ++liveFetchSeq;
    fetchingLive = true;
    var cur = activeCurrency;
    var btn = document.getElementById('tbLiveRatesBtn');
    if (btn) { btn.disabled = true; btn.textContent = 'Checking live prices…'; }

    // Fetch up to 3 stops concurrently so the trip totals populate rapidly
    var queue = targets.slice();
    async function worker() {
      while (queue.length && seq === liveFetchSeq) {
        var s = queue.shift();
        var nid = s.hotel.nuiteeHotelId;
        var k = liveRateKey(nid, s.checkIn, s.checkOut, cur);
        try {
          var url =
            LIVE_RATES_URL +
            '?hotel_ids=' + encodeURIComponent(nid) +
            '&checkin=' + encodeURIComponent(s.checkIn) +
            '&checkout=' + encodeURIComponent(s.checkOut) +
            '&adults=2&currency=' + encodeURIComponent(cur);
          var res = await fetch(url);
          var data = res.ok ? await res.json() : null;
          var r = data && data.rates && data.rates[nid];
          if (r && typeof r.total === 'number' && r.total > 0) {
            liveRateCache[k] = {
              status: 'ok',
              total: Math.round(r.total),
              perNight: Math.round(r.perNight || r.total / Math.max(1, s.nights)),
              nights: Number(r.nights || s.nights),
              currency: String(r.currency || cur),
              refundable: Boolean(r.refundable),
            };
          } else {
            liveRateCache[k] = { status: 'none' };
          }
        } catch (_) {
          liveRateCache[k] = { status: 'none' };
        }
      }
    }

    await Promise.all([worker(), worker(), worker()]);
    if (seq === liveFetchSeq) {
      fetchingLive = false;
      render(true);
    }
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function loadStore() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.trips)) return parsed;
      }
    } catch (_) {}
    return { activeId: null, trips: [] };
  }

  function saveStore() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
      window.dispatchEvent(new Event('storage'));
    } catch (_) {}
  }

  function activeTrip() {
    if (!store.trips.length) return null;
    return store.trips.find(function (t) { return t.id === store.activeId; }) || store.trips[0];
  }

  function oddsFor(h) {
    // Prefer the real StayOdds % (critics + guests + our stays), exactly as shown on the hotel page
    if (h && typeof h.stayOdds === 'number' && isFinite(h.stayOdds)) return Math.round(h.stayOdds);
    var g = h && h.verifiedGuest && h.verifiedGuest.licensed && h.verifiedGuest.licensed.normalized100;
    if (typeof g === 'number' && isFinite(g)) return Math.round(g);
    if (typeof h.overall === 'number' && isFinite(h.overall)) return Math.round(h.overall * 20);
    return null;
  }

  function parseRate(h) {
    if (h && h.priceSnapshot && typeof h.priceSnapshot.nightlyGbp === 'number') {
      return Math.round(h.priceSnapshot.nightlyGbp * 1.25);
    }
    var m = String((h && h.priceRange) || '').replace(/,/g, '').match(/(\d{2,5})/);
    if (!m) return null;
    var n = Number(m[1]);
    return isFinite(n) && n >= 50 && n <= 25000 ? n : null;
  }

  // Airline logos linked straight from Wikimedia Commons (no bandwidth of ours), looked up by IATA code or name
  var AIRLINES = null;
  try {
    fetch('/data/airline-logo-files.json').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (j && j.files) { AIRLINES = j; if (typeof render === 'function') { try { render(true); } catch (e) {} } }
    }).catch(function () {});
  } catch (e) {}
  function airlineLogoHtml(carrier) {
    if (!AIRLINES || !carrier) return '';
    var s = String(carrier).toUpperCase();
    var m = s.match(/\b([A-Z][A-Z0-9]|[0-9][A-Z])\s?-?\d{1,4}[A-Z]?\b/);
    var code = m ? m[1] : (/^([A-Z][A-Z0-9]|[0-9][A-Z])$/.test(s.trim()) ? s.trim() : '');
    if (!code) {
      var low = String(carrier).trim().toLowerCase();
      code = AIRLINES.names[low] || '';
      if (!code) for (var n in AIRLINES.names) { if (low.indexOf(n + ' ') === 0) { code = AIRLINES.names[n]; break; } }
    }
    var file = code && AIRLINES.files[code];
    if (!file) return '';
    var src = 'https://commons.wikimedia.org/wiki/Special:FilePath/' + encodeURIComponent(file.replace(/ /g, '_')) + '?width=200';
    return '<span class="tb-airline"><img src="' + src + '" alt="' + esc(code) + ' logo" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></span>';
  }

  function thumbUrl(h) {
    var u = (h && (h.cardPhoto || h.thumbnail)) || '';
    if (!u) return '';
    return /^https?:\/\//i.test(u) ? u : '/' + u.replace(/^\/+/, '');
  }

  function distKm(a, b) {
    if (typeof a.lat !== 'number' || typeof a.lng !== 'number' || typeof b.lat !== 'number' || typeof b.lng !== 'number') return null;
    var r = Math.PI / 180;
    var dLat = (b.lat - a.lat) * r;
    var dLng = (b.lng - a.lng) * r;
    var x = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return Math.round(2 * 6371 * Math.asin(Math.min(1, Math.sqrt(x))));
  }

  /* Airport to hotel (same as the app, stayscore-app 5aacaac8, lib/directions.ts chooseTransfer): for a flight leg,
     a button and an orange map line between each airport and its hotel, offering public transport, drive or taxi,
     and walking when it is under 3 km. Each opens Google Maps directions from the airport (reversed for the way back). */
  var AIRPORTS = null; // IATA code -> [lat, lng, name], the app's list (lib/airports.ts)
  // smaller second airports of a city count as this much further away, so the main airport comes first (as the app)
  var SECONDARY_KM = { DMK: 60, LGW: 40, STN: 50, LTN: 50, LCY: 30, ORY: 35, LIN: 40 };
  function exactKm(aLat, aLng, bLat, bLng) {
    var r = Math.PI / 180;
    var h = Math.pow(Math.sin(((bLat - aLat) * r) / 2), 2) + Math.cos(aLat * r) * Math.cos(bLat * r) * Math.pow(Math.sin(((bLng - aLng) * r) / 2), 2);
    return 12742 * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function airportByCode(code) {
    if (!AIRPORTS || !code) return null;
    var c = String(code).trim().toUpperCase(), a = AIRPORTS[c];
    return a ? { code: c, lat: a[0], lng: a[1], name: a[2] } : null;
  }
  function nearestAirport(lat, lng, maxKm) {
    if (!AIRPORTS || typeof lat !== 'number' || typeof lng !== 'number') return null;
    var best = null, bestRank = Infinity;
    Object.keys(AIRPORTS).forEach(function (c) {
      var a = AIRPORTS[c], d = exactKm(lat, lng, a[0], a[1]);
      if (d >= (maxKm || 220)) return;
      var rank = d + (SECONDARY_KM[c] || 0);
      if (rank < bestRank) { bestRank = rank; best = { code: c, lat: a[0], lng: a[1], name: a[2] }; }
    });
    return best;
  }
  function hasGeo(h) { return h && typeof h.lat === 'number' && typeof h.lng === 'number' && isFinite(h.lat) && isFinite(h.lng); }
  /* The airport transfers of a trip: for each flight between two stops, hotel to the departure airport and the arrival
     airport to the next hotel. Airports come from the leg's codes, else the nearest listed airport to the hotel. */
  function tripTransfers(trip, schedule) {
    var out = [];
    if (!AIRPORTS || !trip || !trip.legsByPair) return out;
    schedule.forEach(function (s, idx) {
      var nx = schedule[idx + 1];
      if (!nx) return;
      var key = pairKey(s.hotel.id, nx.hotel.id), leg = trip.legsByPair[key];
      if (!leg || leg.mode !== 'flight') return;
      var dep = airportByCode(leg.fromCode) || (hasGeo(s.hotel) ? nearestAirport(s.hotel.lat, s.hotel.lng) : null);
      var arr = airportByCode(leg.toCode) || (hasGeo(nx.hotel) ? nearestAirport(nx.hotel.lat, nx.hotel.lng) : null);
      if (dep && arr && dep.code === arr.code) return; // a flight that starts and ends at one airport tells us nothing
      if (dep && hasGeo(s.hotel)) out.push({ key: key, dir: 'out', airport: dep, hotel: s.hotel, label: s.hotel.name + ' to the airport' });
      if (arr && hasGeo(nx.hotel)) out.push({ key: key, dir: 'in', airport: arr, hotel: nx.hotel, label: 'Airport to ' + nx.hotel.name });
    });
    return out;
  }
  function chooseTransfer(tr) {
    var ap = { lat: tr.airport.lat, lng: tr.airport.lng }, ho = { lat: tr.hotel.lat, lng: tr.hotel.lng };
    var from = tr.dir === 'in' ? ap : ho, to = tr.dir === 'in' ? ho : ap;
    var km = exactKm(from.lat, from.lng, to.lat, to.lng);
    var dist = km < 10 ? km.toFixed(1) : String(Math.round(km));
    var url = function (mode) {
      return 'https://www.google.com/maps/dir/?api=1&origin=' + from.lat + ',' + from.lng + '&destination=' + to.lat + ',' + to.lng + '&travelmode=' + mode;
    };
    var btn = 'display:block;border-radius:999px;padding:12px 16px;text-decoration:none;font-weight:800;margin-top:8px;';
    var opts = [['transit', 'Public transport'], ['driving', 'Drive or taxi']];
    if (km <= 3) opts.push(['walking', 'Walk']);
    var old = document.getElementById('tbTransferModal'); if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'tbTransferModal';
    m.setAttribute('role', 'dialog');
    m.setAttribute('aria-modal', 'true');
    m.style.cssText = 'position:fixed;inset:0;z-index:9999;background:rgba(20,18,16,.6);display:flex;align-items:center;justify-content:center;padding:20px';
    m.innerHTML =
      '<div style="background:#FFFDF9;color:#1B1A17;border-radius:22px;max-width:380px;width:100%;padding:24px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.3);font-family:inherit">' +
        '<h3 style="margin:0 0 4px;font-size:20px;line-height:1.25">' + esc(tr.label) + '</h3>' +
        '<div style="font-size:13px;font-weight:700;color:#E8501A;margin-bottom:8px">' + esc(tr.airport.name + ' (' + tr.airport.code + ')') + '</div>' +
        '<p style="margin:0 0 8px;color:#4A443C;font-size:14px;line-height:1.45">' + esc(dist + ' km. Pick how you want to get there; Google Maps shows the times.') + '</p>' +
        opts.map(function (o, i) {
          return '<a href="' + esc(url(o[0])) + '" target="_blank" rel="noopener" data-transfer-go="1" style="' + btn +
            (i === 0 ? 'background:#E8501A;color:#fff' : 'background:#fff;color:#C2410C;border:1px solid #E8501A') + '">' + esc(o[1]) + '</a>';
        }).join('') +
        '<button type="button" id="tbTransferClose" style="margin-top:12px;background:none;border:0;color:#6B6257;font-weight:700;cursor:pointer">Cancel</button>' +
      '</div>';
    document.body.appendChild(m);
    var close = function () { m.remove(); };
    m.addEventListener('click', function (e) { if (e.target === m) close(); });
    document.getElementById('tbTransferClose').addEventListener('click', close);
    m.querySelectorAll('[data-transfer-go]').forEach(function (a) { a.addEventListener('click', function () { setTimeout(close, 0); }); });
  }
  function loadAirports() {
    fetch('/assets/stayodds-airports.json?v=1')
      .then(function (r) { return r.json(); })
      .then(function (d) { AIRPORTS = d || {}; if (allHotels.length) render(true); })
      .catch(function () {});
  }

  function defaultStartDate(month) {
    var now = new Date();
    var m = month && month >= 1 && month <= 12 ? month : ((now.getMonth() + 1) % 12) + 1;
    var y = m <= now.getMonth() + 1 ? now.getFullYear() + 1 : now.getFullYear();
    return y + '-' + String(m).padStart(2, '0') + '-10';
  }

  function addDays(iso, days) {
    var p = iso.split('-').map(Number);
    var dt = new Date(Date.UTC(p[0], (p[1] || 1) - 1, (p[2] || 1) + days));
    return dt.getUTCFullYear() + '-' + String(dt.getUTCMonth() + 1).padStart(2, '0') + '-' + String(dt.getUTCDate()).padStart(2, '0');
  }

  function shortDate(iso) {
    var p = iso.split('-').map(Number);
    return MONTHS[(p[1] || 1) - 1] + ' ' + (p[2] || 1);
  }

  function pairKey(a, b) { return a + '__' + b; }

  /* "Open in the app": the whole trip goes inside a link (no server, no bandwidth). On a phone it opens the app
     straight away; on a computer it shows a QR code to scan with the phone. The app adds or refreshes the trip. */
  function tripLinkToken(trip) {
    var p = { v: 1, id: trip.id, n: trip.name || 'My trip', h: trip.hotelIds || [] };
    if (trip.month) p.m = trip.month;
    if (trip.startDate) p.s = trip.startDate;
    if (trip.nightsByHotel && Object.keys(trip.nightsByHotel).length) p.nt = trip.nightsByHotel;
    if (trip.rateByHotel && Object.keys(trip.rateByHotel).length) p.r = trip.rateByHotel;
    if (trip.legsByPair && Object.keys(trip.legsByPair).length) {
      p.l = {};
      Object.keys(trip.legsByPair).forEach(function (k) {
        var l = trip.legsByPair[k] || {}, o = {};
        ['mode', 'carrier', 'duration', 'cost', 'notes', 'date', 'departTime', 'arriveTime', 'fromCode', 'toCode'].forEach(function (f) { if (l[f] != null && l[f] !== '' && l[f] !== 0) o[f] = l[f]; });
        if (o.mode) p.l[k] = o;
      });
    }
    var bytes = new TextEncoder().encode(JSON.stringify(p)), bin = '';
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function openInApp(trip) {
    if (!trip || !(trip.hotelIds || []).length) return;
    var tk = tripLinkToken(trip);
    var appUrl = 'stayodds://import-trip?t=' + tk;
    var webUrl = 'https://stayodds.com/join/?t=' + tk;
    var phone = /iPhone|iPad|Android/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
    var old = document.getElementById('tbAppModal'); if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'tbAppModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:9999;background:rgba(20,18,16,.6);display:flex;align-items:center;justify-content:center;padding:20px';
    m.innerHTML =
      '<div style="background:#FFFDF9;color:#1B1A17;border-radius:22px;max-width:380px;width:100%;padding:24px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.3);font-family:inherit">' +
        '<div style="font-size:12px;font-weight:800;letter-spacing:.08em;color:#E8501A">OPEN IN THE APP</div>' +
        '<h3 style="margin:6px 0 4px;font-size:22px">' + esc(trip.name || 'My trip') + '</h3>' +
        '<p style="margin:0 0 14px;color:#4A443C;font-size:14px;line-height:1.45">' + (phone ? 'Adds this trip to the StayOdds app on this phone, with its hotels, nights, dates and flights.' : 'Scan with your phone\'s camera, then tap the link. The trip arrives with its hotels, nights, dates and flights.') + '</p>' +
        (phone ? '' : '<div id="tbAppQr" style="display:flex;justify-content:center;margin:4px 0 14px;min-height:200px;align-items:center;color:#6B6257;font-size:13px">Making the code…</div>') +
        '<a href="' + esc(phone ? appUrl : webUrl) + '" style="display:block;background:#E8501A;color:#fff;font-weight:800;border-radius:999px;padding:13px 16px;text-decoration:none">' + (phone ? 'Open in StayOdds' : 'Open the link') + '</a>' +
        '<button type="button" id="tbAppCopy" style="margin-top:10px;background:none;border:1px solid #E7DCC8;border-radius:999px;padding:10px 16px;font-weight:700;cursor:pointer;width:100%">Copy link</button>' +
        '<p style="margin:12px 0 0;font-size:12px;color:#6B6257">No app yet? <a href="https://apps.apple.com/app/id6839838086" target="_blank" rel="noopener">App Store</a> · <a href="https://play.google.com/store/apps/details?id=com.stayodds.app" target="_blank" rel="noopener">Google Play</a>. Opening the link again later updates the same trip.</p>' +
        '<button type="button" id="tbAppClose" aria-label="Close" style="margin-top:12px;background:none;border:0;color:#6B6257;font-weight:700;cursor:pointer">Close</button>' +
      '</div>';
    document.body.appendChild(m);
    m.addEventListener('click', function (e) { if (e.target === m) m.remove(); });
    document.getElementById('tbAppClose').addEventListener('click', function () { m.remove(); });
    document.getElementById('tbAppCopy').addEventListener('click', function () {
      try { navigator.clipboard.writeText(webUrl); this.textContent = 'Copied'; } catch (e) {}
    });
    if (!phone) {
      var draw = function () {
        var box = document.getElementById('tbAppQr'); if (!box) return;
        try {
          var qr = window.qrcode(0, 'L'); qr.addData(webUrl); qr.make();
          box.innerHTML = qr.createSvgTag({ cellSize: 3, margin: 2, scalable: true });
          var svg = box.querySelector('svg'); if (svg) { svg.style.width = '220px'; svg.style.height = '220px'; }
        } catch (e) { box.textContent = 'Use "Copy link" and open it on your phone.'; }
      };
      if (window.qrcode) draw();
      else {
        var sc = document.createElement('script');
        sc.src = 'https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js';
        sc.onload = draw; sc.onerror = function () { var b = document.getElementById('tbAppQr'); if (b) b.textContent = 'Use "Copy link" and open it on your phone.'; };
        document.head.appendChild(sc);
      }
    }
  }

  // A hotel can be a stop more than once (e.g. Bangkok → Samui → back to Bangkok).
  // Repeat stays are stored as '<hotelId>~r<n>' (same as the apps); links and lookups use the base id.
  var REPEAT_SEP = '~r';
  function baseId(id) { var i = String(id).indexOf(REPEAT_SEP); return i > 0 ? String(id).slice(0, i) : String(id); }
  function stopHotel(id) {
    var h = byId.get(baseId(id));
    if (!h || id === h.id) return h;
    return Object.assign({}, h, { id: id });
  }

  function computeSchedule(trip) {
    var start = trip.startDate || defaultStartDate(trip.month);
    var cursor = start;
    var out = [];
    (trip.hotelIds || []).forEach(function (id, idx) {
      var h = stopHotel(id);
      if (!h) return;
      var nights = Math.max(1, (trip.nightsByHotel && trip.nightsByHotel[id]) || 3);
      var checkIn = cursor;
      var checkOut = addDays(cursor, nights);
      cursor = checkOut;
      var custom = trip.rateByHotel && trip.rateByHotel[id];
      var liveEntry = h.nuiteeHotelId ? liveRateCache[liveRateKey(h.nuiteeHotelId, checkIn, checkOut, activeCurrency)] : null;
      var liveRate = liveEntry && liveEntry.status === 'ok' ? liveEntry : null;
      var rate = custom > 0 ? custom : liveRate ? toUsd(liveRate.perNight) : parseRate(h);
      var costUsd = custom > 0 ? custom * nights : liveRate ? toUsd(liveRate.total) : rate != null ? rate * nights : null;
      var costLocal = custom > 0 ? fromUsd(custom * nights) : liveRate ? liveRate.total : costUsd != null ? fromUsd(costUsd) : null;
      var rateLocal = custom > 0 ? fromUsd(custom) : liveRate ? liveRate.perNight : rate != null ? fromUsd(rate) : null;
      out.push({
        hotel: h,
        stopNumber: idx + 1,
        nights: nights,
        checkIn: checkIn,
        checkOut: checkOut,
        rangeLabel: shortDate(checkIn) + ' – ' + shortDate(checkOut),
        rate: rate,
        cost: costUsd,
        costLocal: costLocal,
        rateLocal: rateLocal,
        isLive: Boolean(!custom && liveRate),
        liveRate: liveRate,
      });
    });
    return out;
  }

  function showToast(msg) {
    var el = document.getElementById('tbToast');
    if (!el) return;
    el.textContent = '✓ ' + msg;
    el.style.display = 'block';
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.style.display = 'none'; }, 2800);
  }

  function downloadFile(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function exportIcs(trip, schedule) {
    if (!schedule.length) return;
    function escIcs(s) { return String(s || '').replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n'); }
    function dStr(iso) { return iso.replace(/-/g, ''); }
    var stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//StayOdds//Trip Builder//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:' + escIcs(trip.name)];
    schedule.forEach(function (s, idx) {
      var h = s.hotel;
      var o = oddsFor(h);
      var url = 'https://stayodds.com/stayodds/' + encodeURIComponent(h.id) + '/';
      var desc = [
        'Trip: ' + trip.name + ' (Stop ' + s.stopNumber + ' of ' + schedule.length + ')',
        'Stay: ' + s.nights + ' nights (' + s.rangeLabel + ')',
        o != null ? 'StayOdds: ' + o + '%' : '',
        s.cost != null ? 'Estimated Rate: ' + fmtMoney(s.rate) + '/night (Total ~' + fmtMoney(s.cost) + ')' : '',
        'Breakdown & live prices: ' + url,
      ].filter(Boolean).join('\n');
      lines.push(
        'BEGIN:VEVENT',
        'UID:stayodds-stop-' + h.id + '-' + dStr(s.checkIn) + '@stayodds.com',
        'DTSTAMP:' + stamp,
        'DTSTART;VALUE=DATE:' + dStr(s.checkIn),
        'DTEND;VALUE=DATE:' + dStr(s.checkOut),
        'SUMMARY:' + escIcs('🏨 ' + h.name + ' (' + s.nights + 'n)'),
        'LOCATION:' + escIcs(h.name + ', ' + h.location + ', ' + h.country),
        'DESCRIPTION:' + escIcs(desc),
        'URL:' + url,
        'END:VEVENT'
      );
      var next = schedule[idx + 1];
      if (next && trip.legsByPair) {
        var leg = trip.legsByPair[pairKey(h.id, next.hotel.id)];
        if (leg) {
          var mo = MODES.find(function (x) { return x.key === leg.mode; }) || MODES[0];
          var d = distKm(h, next.hotel);
          var ld = [
            mo.emoji + ' ' + mo.label + ': ' + h.location + ' → ' + next.hotel.location,
            leg.carrier ? 'Carrier: ' + leg.carrier : '',
            leg.duration ? 'Duration: ' + leg.duration : '',
            d != null ? 'Distance: ~' + d.toLocaleString() + ' km' : '',
            leg.cost ? 'Cost: ' + fmtMoney(leg.cost) : '',
            leg.notes ? 'Notes: ' + leg.notes : '',
          ].filter(Boolean).join('\n');
          lines.push(
            'BEGIN:VEVENT',
            'UID:stayodds-leg-' + h.id + '-' + next.hotel.id + '-' + dStr(s.checkOut) + '@stayodds.com',
            'DTSTAMP:' + stamp,
            'DTSTART;VALUE=DATE:' + dStr(s.checkOut),
            'DTEND;VALUE=DATE:' + dStr(addDays(s.checkOut, 1)),
            'SUMMARY:' + escIcs(mo.emoji + ' Transfer: ' + h.location + ' → ' + next.hotel.location + (leg.carrier ? ' (' + leg.carrier + ')' : '')),
            'DESCRIPTION:' + escIcs(ld),
            'END:VEVENT'
          );
        }
      }
    });
    lines.push('END:VCALENDAR');
    var slug = trip.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'trip';
    downloadFile('stayodds-' + slug + '.ics', lines.join('\r\n'), 'text/calendar;charset=utf-8');
    showToast('Calendar file (.ics) downloaded — open to import into Apple or Google Calendar');
  }

  function exportText(trip, schedule) {
    if (!schedule.length) return;
    var hSum = 0, tSum = 0;
    var totalNights = schedule.reduce(function (a, b) { return a + b.nights; }, 0);
    var out = ['✈️ ' + trip.name.toUpperCase() + ' — StayOdds Itinerary', schedule.length + ' stops · ' + totalNights + ' nights · Currency: ' + activeCurrency, ''];
    schedule.forEach(function (s, idx) {
      var h = s.hotel;
      var o = oddsFor(h);
      if (s.cost != null) hSum += s.cost;
      out.push('STOP ' + s.stopNumber + ': ' + h.name + ' (' + h.location + ', ' + h.country + ')');
      out.push('  Dates: ' + s.rangeLabel + ' (' + s.nights + ' nights)');
      out.push('  StayOdds: ' + (o != null ? o + '%' : '—') + (s.cost != null ? ' · Est. ' + fmtMoney(s.cost) + ' (' + fmtMoney(s.rate) + '/nt)' : ''));
      out.push('  Link: https://stayodds.com/stayodds/' + encodeURIComponent(h.id) + '/');
      var next = schedule[idx + 1];
      if (next) {
        var leg = trip.legsByPair && trip.legsByPair[pairKey(h.id, next.hotel.id)];
        var d = distKm(h, next.hotel);
        if (leg) {
          if (leg.cost) tSum += leg.cost;
          var mo = MODES.find(function (x) { return x.key === leg.mode; }) || MODES[0];
          out.push('  ↳ ' + mo.emoji + ' ' + mo.label + ': ' + [leg.carrier, leg.duration, d != null ? '~' + d + ' km' : '', leg.cost ? fmtMoney(leg.cost) : ''].filter(Boolean).join(' · '));
        } else if (d != null) {
          out.push('  ↳ Transfer: ~' + d.toLocaleString() + ' km to ' + next.hotel.location);
        }
      }
      out.push('');
    });
    if (hSum > 0 || tSum > 0) {
      out.push('Estimated Total (' + activeCurrency + '): ' + fmtMoney(hSum + tSum) + (tSum > 0 ? ' (Hotels ' + fmtMoney(hSum) + ' + Transport ' + fmtMoney(tSum) + ')' : ''));
    }
    var top = schedule.slice(0, 3).map(function (s) { return s.hotel.id; });
    var cmp = top.length >= 2 ? 'https://stayodds.com/?' + top.map(function (id, i) { return ['a', 'b', 'c'][i] + '=' + encodeURIComponent(id); }).join('&') : 'https://stayodds.com/';
    out.push('Compare side by side: ' + cmp);
    var txt = out.join('\n');
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).catch(function () {});
    var slug = trip.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'trip';
    downloadFile('stayodds-' + slug + '-itinerary.txt', txt, 'text/plain;charset=utf-8');
    showToast('Itinerary downloaded & copied to clipboard');
  }

  function loadImg(url) {
    return new Promise(function (resolve) {
      if (!url) { resolve(null); return; }
      var img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = function () { resolve(img); };
      img.onerror = function () { resolve(null); };
      img.src = url;
    });
  }

  function rrPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  var CARTO_KEY = 'cb1_5db3_1_c3957b21042bb79553569521';

  function lat2tileY(lat, z) {
    var rad = (lat * Math.PI) / 180;
    return ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * Math.pow(2, z);
  }
  function lng2tileX(lng, z) {
    return ((lng + 180) / 360) * Math.pow(2, z);
  }

  async function drawRouteMapCanvas(ctx, geo, mx, my, mw, mh) {
    ctx.save();
    rrPath(ctx, mx, my, mw, mh, 22);
    ctx.clip();
    ctx.fillStyle = '#E8EEF2';
    ctx.fillRect(mx, my, mw, mh);

    if (geo.length) {
      var lats = geo.map(function (s) { return s.hotel.lat; });
      var lngs = geo.map(function (s) { return s.hotel.lng; });
      var minLat = Math.min.apply(null, lats), maxLat = Math.max.apply(null, lats);
      var minLng = Math.min.apply(null, lngs), maxLng = Math.max.apply(null, lngs);
      var cLat = (minLat + maxLat) / 2;
      var cLng = (minLng + maxLng) / 2;
      var spanLat = Math.max(0.18, (maxLat - minLat) * 1.45);
      var spanLng = Math.max(0.24, (maxLng - minLng) * 1.45);
      var z = 9;
      for (var cand = 11; cand >= 2; cand--) {
        var pxX = (lng2tileX(cLng + spanLng / 2, cand) - lng2tileX(cLng - spanLng / 2, cand)) * 256;
        var pxY = Math.abs(lat2tileY(cLat - spanLat / 2, cand) - lat2tileY(cLat + spanLat / 2, cand)) * 256;
        if (pxX <= mw * 0.86 && pxY <= mh * 0.82) { z = cand; break; }
        z = cand;
      }
      if (geo.length === 1) z = 9;
      var cxT = lng2tileX(cLng, z);
      var cyT = lat2tileY(cLat, z);
      var nTiles = Math.pow(2, z);
      var tMinX = Math.floor(cxT - mw / 512) - 1;
      var tMaxX = Math.ceil(cxT + mw / 512) + 1;
      var tMinY = Math.max(0, Math.floor(cyT - mh / 512) - 1);
      var tMaxY = Math.min(nTiles - 1, Math.ceil(cyT + mh / 512) + 1);
      var jobs = [];
      for (var tx = tMinX; tx <= tMaxX; tx++) {
        for (var ty = tMinY; ty <= tMaxY; ty++) {
          var wrapX = ((tx % nTiles) + nTiles) % nTiles;
          var url = 'https://basemaps.cartocdn.com/rastertiles/voyager/' + z + '/' + wrapX + '/' + ty + '@2x.png?key=' + CARTO_KEY;
          jobs.push({ tx: tx, ty: ty, p: loadImg(url) });
        }
      }
      var tiles = await Promise.all(jobs.map(function (j) { return j.p; }));
      jobs.forEach(function (j, idx) {
        var im = tiles[idx];
        if (!im) return;
        var dx = mx + mw / 2 + (j.tx - cxT) * 256;
        var dy = my + mh / 2 + (j.ty - cyT) * 256;
        ctx.drawImage(im, dx, dy, 256, 256);
      });

      var pts = geo.map(function (s) {
        return {
          stopNumber: s.stopNumber,
          loc: s.hotel.location,
          x: mx + mw / 2 + (lng2tileX(s.hotel.lng, z) - cxT) * 256,
          y: my + mh / 2 + (lat2tileY(s.hotel.lat, z) - cyT) * 256,
        };
      });

      if (pts.length >= 2) {
        ctx.save();
        ctx.strokeStyle = '#E8501A';
        ctx.lineWidth = 5;
        ctx.setLineDash([12, 9]);
        ctx.lineCap = 'round';
        ctx.beginPath();
        pts.forEach(function (p, idx) {
          if (idx === 0) ctx.moveTo(p.x, p.y);
          else ctx.lineTo(p.x, p.y);
        });
        ctx.stroke();
        ctx.restore();
      }

      pts.forEach(function (p) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(p.x, p.y, 18, 0, Math.PI * 2);
        ctx.fillStyle = '#E8501A';
        ctx.fill();
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = '#FFFFFF';
        ctx.stroke();
        ctx.fillStyle = '#FFFFFF';
        ctx.font = '900 17px Poppins, system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(p.stopNumber), p.x, p.y + 1);
        ctx.restore();
      });

      // Attribution pill
      ctx.save();
      ctx.fillStyle = 'rgba(255,255,255,0.85)';
      rrPath(ctx, mx + mw - 186, my + mh - 28, 176, 20, 10);
      ctx.fill();
      ctx.fillStyle = '#4A443C';
      ctx.font = '600 11px Poppins, system-ui, sans-serif';
      ctx.textAlign = 'right';
      ctx.fillText('© OpenStreetMap · CARTO', mx + mw - 18, my + mh - 14);
      ctx.restore();
    }
    ctx.restore();

    ctx.save();
    rrPath(ctx, mx, my, mw, mh, 22);
    ctx.strokeStyle = '#E5CBB5';
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.restore();
  }

  async function exportShareCardPng(trip, schedule) {
    if (!schedule.length) return;
    showToast('Rendering Share Image with Route Map…');
    var geo = schedule.filter(function (s) { return typeof s.hotel.lat === 'number' && typeof s.hotel.lng === 'number'; });
    var W = 1080, H = geo.length ? 1350 : 1080;
    var canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#FFEFE4';
    ctx.fillRect(0, 0, W, H);

    // Header
    ctx.fillStyle = '#1B1A17';
    ctx.font = '900 38px Poppins, system-ui, sans-serif';
    ctx.fillText('StayOdds', 56, 86);
    var sw = ctx.measureText('StayOdds').width;
    ctx.fillStyle = '#E8501A';
    ctx.fillText('.', 56 + sw, 86);
    ctx.fillStyle = '#C2410C';
    ctx.font = '800 18px Poppins, system-ui, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText('TRIP ITINERARY', W - 56, 80);
    ctx.textAlign = 'left';

    var totalNights = schedule.reduce(function (a, b) { return a + b.nights; }, 0);
    var oddsVals = schedule.map(function (s) { return oddsFor(s.hotel); }).filter(function (v) { return v != null; });
    var avgOdds = oddsVals.length ? Math.round(oddsVals.reduce(function (a, b) { return a + b; }, 0) / oddsVals.length) : null;
    var estSum = 0, hasEst = false;
    schedule.forEach(function (s, idx) {
      if (s.cost != null) { estSum += s.cost; hasEst = true; }
      var nx = schedule[idx + 1];
      if (nx && trip.legsByPair) {
        var lg = trip.legsByPair[pairKey(s.hotel.id, nx.hotel.id)];
        if (lg && lg.cost > 0) { estSum += lg.cost; hasEst = true; }
      }
    });

    ctx.fillStyle = '#1B1A17';
    ctx.font = '900 48px Poppins, system-ui, sans-serif';
    ctx.fillText(String(trip.name || 'My Trip').slice(0, 26), 56, 158);

    if (avgOdds != null) {
      ctx.textAlign = 'right';
      ctx.fillStyle = '#E8501A';
      ctx.font = '900 76px Poppins, system-ui, sans-serif';
      ctx.fillText(avgOdds + '%', W - 56, 166);
      ctx.fillStyle = '#C2410C';
      ctx.font = '800 14px Poppins, system-ui, sans-serif';
      ctx.fillText('AVG STAYODDS', W - 56, 190);
      ctx.textAlign = 'left';
    }

    var dateSpan = schedule[0].rangeLabel.split('–')[0].trim() + ' – ' + schedule[schedule.length - 1].rangeLabel.split('–')[1].trim();
    ctx.fillStyle = '#4A443C';
    ctx.font = '700 22px Poppins, system-ui, sans-serif';
    ctx.fillText(schedule.length + ' Stops  ·  ' + totalNights + ' Nights  ·  ' + dateSpan + (hasEst ? '  ·  Est. ' + fmtMoney(estSum) : ''), 56, 204);

    var y = 236;
    if (geo.length) {
      var mapH = 310;
      await drawRouteMapCanvas(ctx, geo, 56, y, W - 112, mapH);
      y += mapH + 22;
    }

    var shown = schedule.slice(0, 4);
    var imgs = await Promise.all(shown.map(function (s) { return loadImg(thumbUrl(s.hotel)); }));
    var cardH = 160;
    for (var i = 0; i < shown.length; i++) {
      var s = shown[i];
      var o = oddsFor(s.hotel);
      ctx.save();
      rrPath(ctx, 56, y, W - 112, cardH, 24);
      ctx.fillStyle = '#FFFFFF';
      ctx.fill();
      ctx.strokeStyle = '#F2D7C3';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.restore();

      // Photo thumbnail
      var px = 72, py = y + 14, pw = 184, ph = cardH - 28;
      ctx.save();
      rrPath(ctx, px, py, pw, ph, 16);
      ctx.clip();
      ctx.fillStyle = '#F6C9AD';
      ctx.fillRect(px, py, pw, ph);
      if (imgs[i]) {
        var iw = imgs[i].naturalWidth || pw, ih = imgs[i].naturalHeight || ph;
        var sc = Math.max(pw / iw, ph / ih);
        ctx.drawImage(imgs[i], px + (pw - iw * sc) / 2, py + (ph - ih * sc) / 2, iw * sc, ih * sc);
      }
      ctx.restore();

      // Stop pill
      ctx.save();
      rrPath(ctx, px + 10, py + 10, 86, 28, 14);
      ctx.fillStyle = '#E8501A';
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.font = '900 13px Poppins, system-ui, sans-serif';
      ctx.fillText('STOP ' + s.stopNumber, px + 24, py + 29);
      ctx.restore();

      // Text
      var tx = px + pw + 24;
      ctx.fillStyle = '#1B1A17';
      ctx.font = '800 25px Poppins, system-ui, sans-serif';
      ctx.fillText(String(s.hotel.name).slice(0, 32), tx, y + 58);
      ctx.fillStyle = '#4A443C';
      ctx.font = '600 18px Poppins, system-ui, sans-serif';
      ctx.fillText((s.hotel.location + ', ' + s.hotel.country).slice(0, 42), tx, y + 92);
      ctx.fillStyle = '#C2410C';
      ctx.font = '800 17px Poppins, system-ui, sans-serif';
      ctx.fillText(s.rangeLabel + '  ·  ' + s.nights + ' nights', tx, y + 128);

      // Score
      if (o != null) {
        ctx.textAlign = 'right';
        ctx.fillStyle = '#E8501A';
        ctx.font = '900 44px Poppins, system-ui, sans-serif';
        ctx.fillText(o + '%', W - 82, y + 90);
        ctx.fillStyle = '#C2410C';
        ctx.font = '800 12px Poppins, system-ui, sans-serif';
        ctx.fillText('STAYODDS', W - 82, y + 110);
        ctx.textAlign = 'left';
      }
      y += cardH + 16;
    }

    // Footer
    ctx.fillStyle = '#6B6257';
    ctx.font = '700 19px Poppins, system-ui, sans-serif';
    ctx.fillText('stayodds.com/trips', 56, H - 36);
    ctx.textAlign = 'right';
    ctx.fillText('Real ratings only, nothing made up', W - 56, H - 36);
    ctx.textAlign = 'left';

    var slug = String(trip.name || 'trip').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'trip';
    canvas.toBlob(function (blob) {
      if (!blob) return;
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = 'stayodds-trip-' + slug + '.png';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
      showToast('Trip Share Card PNG downloaded');
    }, 'image/png');
  }

  var leafletFallbackLoaded = false;
  function renderMap(schedule, attempt) {
    var mapEl = document.getElementById('tbMap');
    if (!mapEl) return;
    if (typeof window.L === 'undefined') {
      if (!leafletFallbackLoaded) {
        leafletFallbackLoaded = true;
        var s = document.createElement('script');
        s.src = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js';
        s.onload = function () { renderMap(schedule, 1); };
        document.head.appendChild(s);
      } else if ((attempt || 0) < 10) {
        setTimeout(function () { renderMap(schedule, (attempt || 0) + 1); }, 250);
      }
      return;
    }
    var geo = schedule.filter(function (s) { return typeof s.hotel.lat === 'number' && typeof s.hotel.lng === 'number'; });
    if (!map) {
      map = window.L.map(mapEl, { zoomControl: true, scrollWheelZoom: false }).setView([15, 30], 2);
      var satImg = window.L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { attribution: 'Tiles &copy; Esri', maxZoom: 18 }
      );
      var satLbl = window.L.tileLayer(
        'https://basemaps.cartocdn.com/rastertiles/voyager_only_labels/{z}/{x}/{y}{r}.png?key=' + CARTO_KEY,
        { attribution: '&copy; CARTO', maxZoom: 18, pane: 'overlayPane' }
      );
      var satHybrid = window.L.layerGroup([satImg, satLbl]);
      var cleanMap = window.L.tileLayer(
        'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=' + CARTO_KEY,
        { attribution: '&copy; OpenStreetMap &copy; CARTO', maxZoom: 19 }
      );
      satHybrid.addTo(map);
      window.L.control.layers({ 'Satellite': satHybrid, 'Map': cleanMap }, null, { position: 'topright', collapsed: true }).addTo(map);
      mapLayerGroup = window.L.layerGroup().addTo(map);
    }
    mapLayerGroup.clearLayers();
    if (!geo.length) {
      map.setView([15, 30], 2);
      return;
    }
    var coords = [];
    geo.forEach(function (s) {
      var ll = [s.hotel.lat, s.hotel.lng];
      coords.push(ll);
      var icon = window.L.divIcon({
        className: 'tb-pin-wrap',
        html: '<div class="tb-pin">' + s.stopNumber + '</div>',
        iconSize: [32, 32],
        iconAnchor: [16, 16],
      });
      var o = oddsFor(s.hotel);
      window.L.marker(ll, { icon: icon })
        .bindPopup('<strong>Stop ' + s.stopNumber + ': ' + esc(s.hotel.name) + '</strong><br/>' + esc(s.rangeLabel) + ' · ' + s.nights + 'n' + (o != null ? ' · ' + o + '% StayOdds' : ''))
        .addTo(mapLayerGroup);
    });
    if (coords.length >= 2) {
      window.L.polyline(coords, { color: '#E8501A', weight: 3.5, dashArray: '8 8', opacity: 0.9 }).addTo(mapLayerGroup);
    }
    // airport to hotel: a solid orange line you can click for public transport, taxi or walking directions
    var boundsPts = coords.slice();
    tripTransfers(activeTrip(), schedule).forEach(function (tr) {
      var ll = [[tr.airport.lat, tr.airport.lng], [tr.hotel.lat, tr.hotel.lng]];
      var open = function () { chooseTransfer(tr); };
      window.L.polyline(ll, { color: '#E8501A', weight: 4, opacity: 1 }).bindTooltip(esc(tr.label), { sticky: true }).on('click', open).addTo(mapLayerGroup);
      // a wider invisible line on top so it is easy to hit with a finger
      window.L.polyline(ll, { color: '#E8501A', weight: 18, opacity: 0 }).bindTooltip(esc(tr.label), { sticky: true }).on('click', open).addTo(mapLayerGroup);
      window.L.circleMarker(ll[0], { radius: 6, color: '#FFFFFF', weight: 2, fillColor: '#0B3B5C', fillOpacity: 1 })
        .bindTooltip(esc(tr.airport.name + ' (' + tr.airport.code + ')'))
        .addTo(mapLayerGroup);
      boundsPts.push(ll[0]);
    });
    if (boundsPts.length === 1) {
      map.setView(boundsPts[0], 11);
    } else {
      map.fitBounds(window.L.latLngBounds(boundsPts).pad(0.28));
    }
    setTimeout(function () { if (map) map.invalidateSize(); }, 120);
    setTimeout(function () { if (map) map.invalidateSize(); }, 450);
  }

  function transferBtns(transfers, key, dir) {
    if (!key) return '';
    var html = '';
    transfers.forEach(function (tr, i) {
      if (tr.key !== key || tr.dir !== dir) return;
      html += '<button type="button" class="tb-transfer" data-transfer="' + i + '"><span aria-hidden="true">🚌</span> ' + esc(tr.label) + '</button>';
    });
    return html ? '<div class="tb-transfers">' + html + '</div>' : '';
  }

  function render(skipAutoFetch) {
    var root = document.getElementById('tbApp');
    if (!root) return;
    var trip = activeTrip();

    var tabsHtml = store.trips.map(function (t) {
      var on = trip && trip.id === t.id;
      return '<button type="button" class="tb-trip-pill' + (on ? ' on' : '') + '" data-select-trip="' + esc(t.id) + '">' + esc(t.name) + ' <span class="tb-cnt">' + (t.hotelIds ? t.hotelIds.length : 0) + '</span></button>';
    }).join('') + (trip ? '<button type="button" class="tb-trip-new" id="tbRenameTripBtn" title="Rename this trip">✎ Rename</button>' : '') + '<button type="button" class="tb-trip-new" id="tbNewTripBtn">+ New Trip</button>' + (store.trips.some(function (t) { return t.id === 'trip_showcase_asia_maldives'; }) ? '' : '<button type="button" class="tb-trip-new" onclick="window.soAddDemoTrip&&window.soAddDemoTrip()" title="See how the trip planner works">+ Demo trip</button>');

    if (!trip) {
      root.innerHTML =
        '<div class="tb-tabs">' + tabsHtml + '</div>' +
        '<div class="tb-empty">' +
          '<h2>Start your first luxury itinerary</h2>' +
          '<p>Pick hotels across all ' + allHotels.length.toLocaleString() + ' stays, get live multi-night room pricing, plot them on the route map, add flights or transfers, then save straight to Calendar (.ics).</p>' +
          '<button type="button" class="tb-btn-primary" id="tbEmptyCreateBtn">+ Create Custom Trip</button>' +
          '<div class="tb-starter-kicker">OR START WITH A CURATED ROUTE</div>' +
          '<div class="tb-starters">' +
            STARTERS.map(function (s, i) {
              return '<button type="button" class="tb-starter" data-starter="' + i + '"><strong>' + esc(s.name) + '</strong><span>' + esc(s.subtitle) + '</span><em>Create 3-stop trip →</em></button>';
            }).join('') +
          '</div>' +
        '</div>';
      bindEvents(null, []);
      return;
    }

    var schedule = computeSchedule(trip);
    var totalNights = schedule.reduce(function (a, b) { return a + b.nights; }, 0);
    var oddsList = schedule.map(function (s) { return oddsFor(s.hotel); }).filter(function (v) { return v != null; });
    var avgOdds = oddsList.length ? Math.round(oddsList.reduce(function (a, b) { return a + b; }, 0) / oddsList.length) : null;
    var hSumLocal = 0, tSumLocal = 0, hasCost = false, liveCount = 0;
    schedule.forEach(function (s, idx) {
      if (s.costLocal != null) { hSumLocal += s.costLocal; hasCost = true; }
      if (s.isLive) liveCount++;
      var nx = schedule[idx + 1];
      if (nx && trip.legsByPair) {
        var lg = trip.legsByPair[pairKey(s.hotel.id, nx.hotel.id)];
        if (lg && lg.cost > 0) { tSumLocal += fromUsd(lg.cost); hasCost = true; }
      }
    });
    var estTotalLocal = hasCost ? hSumLocal + tSumLocal : null;
    var startIso = trip.startDate || defaultStartDate(trip.month);
    var hasLiveCapable = schedule.some(function (s) { return Boolean(s.hotel && s.hotel.nuiteeHotelId); });

    var currencySelectHtml =
      '<label class="tb-select-pill" title="Display currency"><select id="tbCurrencySelect" aria-label="Currency">' +
      CURRENCIES.map(function (c) {
        return '<option value="' + c.code + '"' + (activeCurrency === c.code ? ' selected' : '') + '>' + esc(c.label) + '</option>';
      }).join('') +
      '</select></label>';

    var monthSelectHtml =
      '<label class="tb-select-pill" title="Target travel month"><select id="tbMonthSelect" aria-label="Travel month">' +
      '<option value="0"' + (!trip.month ? ' selected' : '') + '>Any month</option>' +
      MONTHS.map(function (m, i) {
        return '<option value="' + (i + 1) + '"' + (trip.month === i + 1 ? ' selected' : '') + '>' + m + '</option>';
      }).join('') +
      '</select></label>';

    var transfers = tripTransfers(trip, schedule);
    var timelineHtml = !schedule.length
      ? '<div class="tb-empty-stops"><strong>No hotels added yet</strong><p>Click "+ Add Hotels" above to add stays to your route.</p></div>'
      : schedule.map(function (s, idx) {
          var h = s.hotel;
          var o = oddsFor(h);
          var nx = schedule[idx + 1];
          var leg = nx && trip.legsByPair ? trip.legsByPair[pairKey(h.id, nx.hotel.id)] : null;
          var dist = nx ? distKm(h, nx.hotel) : null;
          var mo = leg ? (MODES.find(function (x) { return x.key === leg.mode; }) || MODES[0]) : null;
          var photo = thumbUrl(h);
          var legHtml = '';
          if (nx) {
            legHtml =
              '<div class="tb-conn"><div class="tb-conn-line"></div>' +
              transferBtns(transfers, leg ? pairKey(h.id, nx.hotel.id) : null, 'out') +
              '<button type="button" class="tb-leg' + (leg ? ' has-leg' : '') + '" data-edit-leg="' + esc(h.id) + '|' + esc(nx.hotel.id) + '">' +
                '<span class="tb-leg-body">' +
                  (leg && mo
                    ? (leg.mode === 'flight' ? airlineLogoHtml(leg.carrier) : '') + '<strong>' + esc(mo.label) + ' · ' + esc(h.location) + ' → ' + esc(nx.hotel.location) + '</strong>' +
                      '<small>' + esc([leg.fromCode && leg.toCode ? leg.fromCode + ' → ' + leg.toCode : '', dist != null ? dist.toLocaleString() + ' km' : '', leg.duration, leg.carrier, leg.cost ? fmtMoney(leg.cost) : ''].filter(Boolean).join(' · ') || 'Click to edit details') + '</small>'
                    : '<strong class="tb-leg-add">+ Add transport · ' + esc(h.location) + ' → ' + esc(nx.hotel.location) + '</strong>' +
                      '<small>' + (dist != null ? '~' + dist.toLocaleString() + ' km · ' : '') + 'Flight, seaplane, boat, train or private car</small>') +
                '</span>' +
                '<span class="tb-leg-arr">›</span>' +
              '</button>' +
              transferBtns(transfers, leg ? pairKey(h.id, nx.hotel.id) : null, 'in') +
              '<div class="tb-conn-line"></div></div>';
          }
          var priceBlock = s.isLive && s.liveRate
            ? '<div class="tb-rate-wrap">' +
                '<span class="tb-live-pill">Live · ' + esc(fmtLocal(s.liveRate.total)) + ' (' + s.nights + 'n · ' + esc(fmtLocal(s.liveRate.perNight)) + '/nt' + (s.liveRate.refundable ? ' · Refundable' : '') + ')</span>' +
                '<label class="tb-rate-lbl" title="Override nightly rate">' + esc(curSym()) + '<input type="number" min="0" step="25" class="tb-rate-inp" data-rate="' + esc(h.id) + '" value="' + s.liveRate.perNight + '" placeholder="rate"/>/nt</label>' +
              '</div>'
            : '<div class="tb-rate-wrap">' +
                (fetchingLive && h.nuiteeHotelId ? '<span class="tb-live-pill is-loading">Checking live rate…</span>' : '<span>Est. ' + (s.costLocal != null ? esc(fmtLocal(s.costLocal)) : '—') + '</span>') + ' · ' +
                '<label class="tb-rate-lbl">' + esc(curSym()) + '<input type="number" min="0" step="25" class="tb-rate-inp" data-rate="' + esc(h.id) + '" value="' + (s.rateLocal != null ? s.rateLocal : '') + '" placeholder="rate"/>/nt</label>' +
              '</div>';

          return (
            '<div class="tb-stop">' +
              '<div class="tb-stop-head">' +
                '<span class="tb-stop-badge">STOP ' + s.stopNumber + '</span>' +
                '<span class="tb-stop-dates">' + esc(s.rangeLabel) + ' · ' + s.nights + 'n</span>' +
              '</div>' +
              '<div class="tb-stop-main">' +
                (photo ? '<img class="tb-thumb" src="' + esc(photo) + '" alt="" loading="lazy"/>' : '<div class="tb-thumb"></div>') +
                '<div class="tb-stop-info">' +
                  '<a class="tb-stop-name" href="/stayodds/' + encodeURIComponent(baseId(h.id)) + '/">' + esc(h.name) + '</a>' +
                  '<div class="tb-stop-loc">' + esc(h.location) + ', ' + esc(h.country) + '</div>' +
                  priceBlock +
                '</div>' +
                '<div class="tb-stop-odds"><strong>' + (o != null ? o + '%' : '—') + '</strong><small>STAYODDS</small></div>' +
              '</div>' +
              '<div class="tb-stop-foot">' +
                '<div class="tb-stepper">' +
                  '<button type="button" data-nights="' + esc(h.id) + '|-1">−</button>' +
                  '<span>' + s.nights + ' ' + (s.nights === 1 ? 'night' : 'nights') + '</span>' +
                  '<button type="button" data-nights="' + esc(h.id) + '|1">+</button>' +
                '</div>' +
                '<div class="tb-move">' +
                  '<button type="button" data-move="' + esc(h.id) + '|-1"' + (idx === 0 ? ' disabled' : '') + ' title="Move up">↑</button>' +
                  '<button type="button" data-move="' + esc(h.id) + '|1"' + (idx === schedule.length - 1 ? ' disabled' : '') + ' title="Move down">↓</button>' +
                  '<button type="button" data-again="' + esc(h.id) + '" title="Stay here again later in the trip">↻</button>' +
                  '<button type="button" data-remove="' + esc(h.id) + '" title="Remove">✕</button>' +
                '</div>' +
              '</div>' +
            '</div>' + legHtml
          );
        }).join('');

    var summaryStrip = [
      schedule.length + ' ' + (schedule.length === 1 ? 'Stop' : 'Stops'),
      totalNights + ' ' + (totalNights === 1 ? 'Night' : 'Nights'),
      estTotalLocal != null ? (liveCount > 0 ? 'Live ' : 'Est. ') + fmtLocal(estTotalLocal) : null,
      avgOdds != null ? avgOdds + '% Avg StayOdds' : null,
    ].filter(Boolean).join(' · ');

    if (map) { try { map.remove(); } catch (_) {} map = null; mapLayerGroup = null; }

    root.innerHTML =
      '<div class="tb-tabs">' + tabsHtml + '</div>' +
      '<div class="tb-summary">' +
        '<div class="tb-sum-top">' +
          '<div><div class="tb-kicker">ACTIVE ITINERARY</div><h2>' + esc(trip.name) + '</h2></div>' +
          (avgOdds != null ? '<div class="tb-avg"><strong>' + avgOdds + '%</strong><small>AVG STAYODDS</small></div>' : '') +
        '</div>' +
        '<div class="tb-meta-row">' +
          '<label class="tb-date-pill"><input type="date" id="tbStartDate" value="' + esc(startIso) + '"/></label>' +
          monthSelectHtml +
          currencySelectHtml +
          '<span class="tb-stat-pill">' + schedule.length + ' stops · ' + totalNights + 'n</span>' +
          (estTotalLocal != null ? '<span class="tb-stat-pill">' + (liveCount > 0 ? 'Live ' : 'Est. ') + esc(fmtLocal(estTotalLocal)) + '</span>' : '') +
        '</div>' +
        '<div class="tb-actions">' +
          '<button type="button" class="tb-btn-primary" id="tbAddHotelsBtn">+ Add Hotels</button>' +
          (hasLiveCapable ? '<button type="button" class="tb-btn-live" id="tbLiveRatesBtn"' + (fetchingLive ? ' disabled' : '') + '>' + (fetchingLive ? 'Checking live prices…' : (liveCount > 0 ? 'Refresh Live Prices' : 'Get Live Prices')) + '</button>' : '') +
          '<button type="button" class="tb-btn-primary" id="tbAppBtn"' + (!schedule.length ? ' disabled' : '') + '>Open in the app</button>' +
          '<button type="button" class="tb-btn-deep" style="background:#1B1A17" id="tbShareImgBtn"' + (!schedule.length ? ' disabled' : '') + '>Share Card + Map</button>' +
          '<button type="button" class="tb-btn-outline" id="tbCalBtn"' + (!schedule.length ? ' disabled' : '') + '>Calendar (.ics)</button>' +
          '<button type="button" class="tb-btn-outline" id="tbExportBtn"' + (!schedule.length ? ' disabled' : '') + '>Text Export</button>' +
          '<button type="button" class="tb-btn-outline" id="tbCompareBtn"' + (schedule.length < 2 ? ' disabled' : '') + '>Compare</button>' +
          '<button type="button" class="tb-btn-outline" id="tbDeleteBtn" title="Delete trip">Delete</button>' +
        '</div>' +
        '<div id="tbToast" class="tb-toast" style="display:none"></div>' +
      '</div>' +
      '<div class="tb-grid">' +
        '<div class="tb-left">' +
          '<div class="tb-map-card">' +
            '<div id="tbMap" class="tb-map"></div>' +
            '<div class="tb-map-strip">' + esc(summaryStrip || 'Add hotels to plot your route') + '</div>' +
          '</div>' +
          (estTotalLocal != null
            ? '<div class="tb-budget">' +
                '<div class="tb-kicker">' + (liveCount > 0 ? 'LIVE + ESTIMATED TRIP BUDGET (' + esc(activeCurrency) + ')' : 'ESTIMATED TRIP BUDGET (' + esc(activeCurrency) + ')') + '</div>' +
                '<div class="tb-b-row"><span>Hotels (' + totalNights + ' nights' + (liveCount > 0 ? ' · ' + liveCount + '/' + schedule.length + ' live' : '') + ')</span><strong>' + esc(fmtLocal(hSumLocal)) + '</strong></div>' +
                '<div class="tb-b-row"><span>Flights &amp; Transfers</span><strong>' + esc(fmtLocal(tSumLocal)) + '</strong></div>' +
                '<div class="tb-b-row tb-b-tot"><span>' + (liveCount === schedule.length && schedule.length > 0 ? 'Live Trip Total' : 'Estimated Total') + '</span><strong>' + esc(fmtLocal(estTotalLocal)) + '</strong></div>' +
              '</div>'
            : '') +
        '</div>' +
        '<div class="tb-right">' + timelineHtml + '</div>' +
      '</div>';

    renderMap(schedule);
    bindEvents(trip, schedule);

    if (!skipAutoFetch && hasLiveCapable) {
      var sig = schedule.map(function (s) { return (s.hotel.nuiteeHotelId || '') + ':' + s.checkIn + ':' + s.checkOut; }).join('|') + '|' + activeCurrency;
      if (sig !== lastFetchedSig) {
        lastFetchedSig = sig;
        fetchLiveRatesForSchedule(schedule, false);
      }
    }
  }

  function renderPickerModal() {
    var modal = document.getElementById('tbPickerModal');
    if (!modal) return;
    if (!pickerOpen) { modal.style.display = 'none'; return; }
    modal.style.display = 'flex';
    var trip = activeTrip();
    var q = pickerQuery.trim().toLowerCase();
    // a country shows that country only (Oliver 10 Dec 2026)
    var cf = soCountryFilter(pickerQuery, allHotels);
    var rest = cf.rest.trim().toLowerCase();
    var matches = (q
      ? allHotels.filter(function (h) { return cf.keep(h) && (!rest || (h.name + ' ' + h.location + ' ' + h.country + ' ' + (h.brand || '')).toLowerCase().indexOf(rest) !== -1); })
      : allHotels.slice().sort(function (a, b) { return (oddsFor(b) || 0) - (oddsFor(a) || 0); })
    ).slice(0, 60);
    var list = document.getElementById('tbPickerList');
    if (!list) return;
    list.innerHTML = matches.map(function (h) {
      var inTrip = trip && trip.hotelIds.indexOf(h.id) !== -1;
      var o = oddsFor(h);
      var p = thumbUrl(h);
      return (
        '<button type="button" class="tb-pick-row' + (inTrip ? ' on' : '') + '" data-toggle-hotel="' + esc(h.id) + '">' +
          (p ? '<img src="' + esc(p) + '" alt="" loading="lazy"/>' : '<div class="tb-pick-ph"></div>') +
          '<span class="tb-pick-info"><strong>' + esc(h.name) + '</strong><small>' + esc(h.location) + ', ' + esc(h.country) + (o != null ? ' · ' + o + '% StayOdds' : '') + '</small></span>' +
          '<span class="tb-pick-btn">' + (inTrip ? '✓ Added' : '+ Add') + '</span>' +
        '</button>'
      );
    }).join('');
    list.querySelectorAll('[data-toggle-hotel]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-toggle-hotel');
        var t = activeTrip();
        if (!t) return;
        var idx = t.hotelIds.indexOf(id);
        if (idx === -1) { t.hotelIds.push(id); t.nightsByHotel[id] = t.nightsByHotel[id] || 3; }
        else { t.hotelIds = t.hotelIds.filter(function (x) { return baseId(x) !== id; }); }
        saveStore();
        renderPickerModal();
        render();
      });
    });
  }

  function renderLegModal() {
    var modal = document.getElementById('tbLegModal');
    if (!modal) return;
    if (!editingLeg) { modal.style.display = 'none'; return; }
    modal.style.display = 'flex';
    document.getElementById('tbLegRoute').textContent = editingLeg.from.location + ' → ' + editingLeg.to.location;
    document.getElementById('tbLegModes').innerHTML = MODES.map(function (m) {
      return '<button type="button" class="tb-m' + (editingLeg.mode === m.key ? ' on' : '') + '" data-leg-mode="' + m.key + '">' + m.label + '</button>';
    }).join('');
    document.getElementById('tbLegCarrier').value = editingLeg.carrier || '';
    document.getElementById('tbLegDuration').value = editingLeg.duration || '';
    var costInp = document.getElementById('tbLegCost');
    if (costInp) {
      costInp.value = editingLeg.cost || '';
      costInp.placeholder = 'Cost (' + activeCurrency + ')';
    }
    document.getElementById('tbLegNotes').value = editingLeg.notes || '';
    var apRow = document.getElementById('tbLegAirports');
    if (apRow) {
      apRow.style.display = editingLeg.mode === 'flight' ? 'flex' : 'none';
      document.getElementById('tbLegFromCode').value = editingLeg.fromCode || '';
      document.getElementById('tbLegToCode').value = editingLeg.toCode || '';
    }
    document.querySelectorAll('#tbLegModes [data-leg-mode]').forEach(function (b) {
      b.addEventListener('click', function () {
        editingLeg.mode = b.getAttribute('data-leg-mode');
        ['carrier', 'duration', 'cost', 'notes'].forEach(function (f) {
          var el = document.getElementById('tbLeg' + f.charAt(0).toUpperCase() + f.slice(1));
          if (el) editingLeg[f] = el.value;
        });
        var fc = document.getElementById('tbLegFromCode'), tc = document.getElementById('tbLegToCode');
        if (fc) editingLeg.fromCode = fc.value;
        if (tc) editingLeg.toCode = tc.value;
        renderLegModal();
      });
    });
  }

  function bindEvents(trip, schedule) {
    if (trip) {
      var trs = tripTransfers(trip, schedule);
      document.querySelectorAll('[data-transfer]').forEach(function (b) {
        b.addEventListener('click', function () {
          var tr = trs[Number(b.getAttribute('data-transfer'))];
          if (tr) chooseTransfer(tr);
        });
      });
    }
    document.querySelectorAll('[data-select-trip]').forEach(function (b) {
      b.addEventListener('click', function () {
        store.activeId = b.getAttribute('data-select-trip');
        saveStore();
        render();
      });
    });

    var renameBtn = document.getElementById('tbRenameTripBtn');
    if (renameBtn && trip) {
      renameBtn.addEventListener('click', function () {
        var name = window.prompt('Rename this trip:', trip.name);
        if (name && name.trim()) {
          trip.name = name.trim().slice(0, 60);
          saveStore();
          render();
        }
      });
    }

    function promptNewTrip() {
      var name = window.prompt('Name your trip (e.g. Thailand Island Hopping):');
      if (!name || !name.trim()) return;
      var t = { id: 'trip-' + Date.now(), name: name.trim(), month: 0, startDate: defaultStartDate(0), hotelIds: [], nightsByHotel: {}, rateByHotel: {}, legsByPair: {} };
      store.trips.unshift(t);
      store.activeId = t.id;
      saveStore();
      render();
      pickerOpen = true;
      renderPickerModal();
    }

    var newBtn = document.getElementById('tbNewTripBtn');
    if (newBtn) newBtn.addEventListener('click', promptNewTrip);
    var emptyCreate = document.getElementById('tbEmptyCreateBtn');
    if (emptyCreate) emptyCreate.addEventListener('click', promptNewTrip);

    document.querySelectorAll('[data-starter]').forEach(function (b) {
      b.addEventListener('click', function () {
        var tpl = STARTERS[Number(b.getAttribute('data-starter'))];
        var picks = allHotels.filter(function (h) {
          return (h.location + ' ' + h.country + ' ' + (h.region || '')).toLowerCase().indexOf(tpl.query) !== -1;
        }).sort(function (a, b2) { return (oddsFor(b2) || 0) - (oddsFor(a) || 0); }).slice(0, 3);
        var nights = {};
        picks.forEach(function (h) { nights[h.id] = 4; });
        var t = {
          id: 'trip-' + Date.now(),
          name: tpl.name,
          month: tpl.month,
          startDate: defaultStartDate(tpl.month),
          hotelIds: picks.map(function (h) { return h.id; }),
          nightsByHotel: nights,
          rateByHotel: {},
          legsByPair: {},
        };
        store.trips.unshift(t);
        store.activeId = t.id;
        saveStore();
        render();
      });
    });

    if (!trip) return;

    var startInp = document.getElementById('tbStartDate');
    if (startInp) {
      startInp.addEventListener('change', function () {
        if (startInp.value) { trip.startDate = startInp.value; saveStore(); render(); }
      });
    }

    var monthSel = document.getElementById('tbMonthSelect');
    if (monthSel) {
      monthSel.addEventListener('change', function () {
        var m = Number(monthSel.value);
        trip.month = m;
        if (m) trip.startDate = defaultStartDate(m);
        saveStore();
        render();
      });
    }

    var curSel = document.getElementById('tbCurrencySelect');
    if (curSel) {
      curSel.addEventListener('change', function () {
        setCurrency(curSel.value);
      });
    }

    var addBtn = document.getElementById('tbAddHotelsBtn');
    if (addBtn) addBtn.addEventListener('click', function () { pickerOpen = true; renderPickerModal(); });
    var liveBtn = document.getElementById('tbLiveRatesBtn');
    if (liveBtn) liveBtn.addEventListener('click', function () {
      lastFetchedSig = '';
      fetchLiveRatesForSchedule(schedule, true);
    });
    var appBtn = document.getElementById('tbAppBtn');
    if (appBtn) appBtn.addEventListener('click', function () { openInApp(trip); });
    var shareImgBtn = document.getElementById('tbShareImgBtn');
    if (shareImgBtn) shareImgBtn.addEventListener('click', function () { exportShareCardPng(trip, schedule); });
    var calBtn = document.getElementById('tbCalBtn');
    if (calBtn) calBtn.addEventListener('click', function () { exportIcs(trip, schedule); });
    var expBtn = document.getElementById('tbExportBtn');
    if (expBtn) expBtn.addEventListener('click', function () { exportText(trip, schedule); });
    var cmpBtn = document.getElementById('tbCompareBtn');
    if (cmpBtn) {
      cmpBtn.addEventListener('click', function () {
        if (schedule.length < 2) return;
        var qs = schedule.slice(0, 3).map(function (s, i) { return ['a', 'b', 'c'][i] + '=' + encodeURIComponent(s.hotel.id); }).join('&');
        location.href = '/?' + qs;
      });
    }
    var delBtn = document.getElementById('tbDeleteBtn');
    if (delBtn) {
      delBtn.addEventListener('click', function () {
        if (!window.confirm('Delete "' + trip.name + '"?')) return;
        store.trips = store.trips.filter(function (x) { return x.id !== trip.id; });
        store.activeId = store.trips[0] ? store.trips[0].id : null;
        saveStore();
        render();
      });
    }

    document.querySelectorAll('[data-nights]').forEach(function (b) {
      b.addEventListener('click', function () {
        var parts = b.getAttribute('data-nights').split('|');
        var id = parts[0], d = Number(parts[1]);
        trip.nightsByHotel = trip.nightsByHotel || {};
        trip.nightsByHotel[id] = Math.max(1, Math.min(21, (trip.nightsByHotel[id] || 3) + d));
        saveStore();
        render();
      });
    });

    document.querySelectorAll('[data-currency]').forEach(function (b) {
      b.addEventListener('click', function () {
        setCurrency(b.getAttribute('data-currency'));
      });
    });

    document.querySelectorAll('[data-rate]').forEach(function (inp) {
      inp.addEventListener('change', function () {
        var id = inp.getAttribute('data-rate');
        var v = Number(inp.value);
        trip.rateByHotel = trip.rateByHotel || {};
        if (isFinite(v) && v > 0) trip.rateByHotel[id] = toUsd(v);
        else delete trip.rateByHotel[id];
        saveStore();
        render();
      });
    });

    document.querySelectorAll('[data-move]').forEach(function (b) {
      b.addEventListener('click', function () {
        var parts = b.getAttribute('data-move').split('|');
        var id = parts[0], dir = Number(parts[1]);
        var i = trip.hotelIds.indexOf(id), target = i + dir;
        if (i < 0 || target < 0 || target >= trip.hotelIds.length) return;
        var item = trip.hotelIds.splice(i, 1)[0];
        trip.hotelIds.splice(target, 0, item);
        saveStore();
        render();
      });
    });

    document.querySelectorAll('[data-again]').forEach(function (b) {
      b.addEventListener('click', function () {
        var base = baseId(b.getAttribute('data-again'));
        var n = 2;
        while (trip.hotelIds.indexOf(base + REPEAT_SEP + n) !== -1) n += 1;
        var key = base + REPEAT_SEP + n;
        trip.hotelIds.push(key);
        trip.nightsByHotel = trip.nightsByHotel || {};
        trip.nightsByHotel[key] = trip.nightsByHotel[key] || 1;
        saveStore();
        render();
        var h0 = byId.get(base);
        showToast('Added ' + (h0 ? h0.name : 'hotel') + ' again as the last stop');
      });
    });

    document.querySelectorAll('[data-remove]').forEach(function (b) {
      b.addEventListener('click', function () {
        var id = b.getAttribute('data-remove');
        trip.hotelIds = trip.hotelIds.filter(function (x) { return x !== id; });
        saveStore();
        render();
      });
    });

    document.querySelectorAll('[data-edit-leg]').forEach(function (b) {
      b.addEventListener('click', function () {
        var parts = b.getAttribute('data-edit-leg').split('|');
        var from = stopHotel(parts[0]), to = stopHotel(parts[1]);
        if (!from || !to) return;
        var cur = (trip.legsByPair && trip.legsByPair[pairKey(from.id, to.id)]) || {};
        var d = distKm(from, to);
        editingLeg = {
          from: from,
          to: to,
          mode: cur.mode || (d != null && d < 80 ? 'transfer' : 'flight'),
          carrier: cur.carrier || '',
          duration: cur.duration || '',
          cost: cur.cost ? String(fromUsd(cur.cost)) : '',
          notes: cur.notes || '',
          fromCode: cur.fromCode || '',
          toCode: cur.toCode || '',
          prev: cur,
        };
        renderLegModal();
      });
    });
  }

  function wireStaticModals() {
    var pClose = document.getElementById('tbPickerClose');
    if (pClose) pClose.addEventListener('click', function () { pickerOpen = false; renderPickerModal(); });
    var pSearch = document.getElementById('tbPickerSearch');
    if (pSearch) pSearch.addEventListener('input', function () { pickerQuery = pSearch.value; renderPickerModal(); });

    var lClose = document.getElementById('tbLegClose');
    if (lClose) lClose.addEventListener('click', function () { editingLeg = null; renderLegModal(); });
    var lSave = document.getElementById('tbLegSave');
    if (lSave) {
      lSave.addEventListener('click', function () {
        var trip = activeTrip();
        if (!trip || !editingLeg) return;
        trip.legsByPair = trip.legsByPair || {};
        var cost = Number(String(document.getElementById('tbLegCost').value || '').replace(/[^0-9.]/g, ''));
        var code = function (id) {
          var el = document.getElementById(id), v = el ? el.value.trim().toUpperCase() : '';
          return /^[A-Z]{3}$/.test(v) ? v : '';
        };
        var saved = {};
        // keep what the app sent with the leg (dates, times) that this form doesn't show
        var prev = editingLeg.prev || {};
        ['date', 'departTime', 'arriveTime'].forEach(function (f) { if (prev[f]) saved[f] = prev[f]; });
        saved.mode = editingLeg.mode;
        saved.carrier = document.getElementById('tbLegCarrier').value.trim();
        saved.duration = document.getElementById('tbLegDuration').value.trim();
        saved.cost = isFinite(cost) && cost > 0 ? toUsd(cost) : 0;
        saved.notes = document.getElementById('tbLegNotes').value.trim();
        if (editingLeg.mode === 'flight') {
          var fcode = code('tbLegFromCode'), tcode = code('tbLegToCode');
          if (fcode) saved.fromCode = fcode;
          if (tcode) saved.toCode = tcode;
        }
        trip.legsByPair[pairKey(editingLeg.from.id, editingLeg.to.id)] = saved;
        editingLeg = null;
        saveStore();
        renderLegModal();
        render();
        showToast('Transport leg saved');
      });
    }
    var lClear = document.getElementById('tbLegClear');
    if (lClear) {
      lClear.addEventListener('click', function () {
        var trip = activeTrip();
        if (trip && editingLeg && trip.legsByPair) {
          delete trip.legsByPair[pairKey(editingLeg.from.id, editingLeg.to.id)];
          saveStore();
        }
        editingLeg = null;
        renderLegModal();
        render();
      });
    }
  }

  /* Demo trip (same as the apps): added once on a first visit; hide it with Delete, bring it back with "+ Demo trip". */
  var DEMO_ID = 'trip_showcase_asia_maldives';
  var DEMO_SEEDED = 'so_demo_trip_seeded_v1';
  function demoLegs(ids) {
    var L = {
      'capella-bangkok>st-regis-bali': { mode: 'flight', carrier: 'TG431', duration: '4h 20m' },
      'st-regis-bali>the-sira-lombok': { mode: 'boat', carrier: 'Fast boat', duration: '2h 30m' },
      'the-sira-lombok>taaktana-labuan-bajo': { mode: 'flight', carrier: 'IW 1830', duration: '1h 25m' },
      'taaktana-labuan-bajo>w-maldives': { mode: 'flight', carrier: 'SQ 949', duration: '11h 30m' }
    };
    var out = {};
    for (var i = 0; i + 1 < ids.length; i++) { var l = L[ids[i] + '>' + ids[i + 1]]; if (l) out[pairKey(ids[i], ids[i + 1])] = l; }
    return out;
  }
  function addDemoTrip() {
    if (store.trips.some(function (t) { return t.id === DEMO_ID; })) return;
    var ids = ['capella-bangkok', 'st-regis-bali', 'the-sira-lombok', 'taaktana-labuan-bajo', 'w-maldives'].filter(function (id) { return byId.has(id); });
    if (!ids.length) return;
    var nights = {}; ids.forEach(function (id, i) { nights[id] = i === ids.length - 1 ? 4 : 3; });
    store.trips.push({ id: DEMO_ID, name: 'Grand Asia & Maldives (Demo)', month: 7, startDate: defaultStartDate(7), hotelIds: ids, nightsByHotel: nights, rateByHotel: {}, legsByPair: demoLegs(ids), demo: true });
    if (!store.activeId) store.activeId = DEMO_ID;
    saveStore();
  }
  window.soAddDemoTrip = function () { addDemoTrip(); store.activeId = DEMO_ID; saveStore(); render(); };

  loadFxRates();
  loadAirports();
  fetch('/data/stayodds-index.json')
    .then(function (r) { return r.json(); })
    .then(function (d) {
      allHotels = Array.isArray(d) ? d : (d.hotels || []);
      allHotels.forEach(function (h) { byId.set(h.id, h); });
      try {
        var sp = new URLSearchParams(location.search).get('starter');
        if (sp && createStarterByQuery(sp)) {
          var clean = new URL(location.href);
          clean.searchParams.delete('starter');
          history.replaceState({}, '', clean.toString());
        }
      } catch (_) {}
      try { if (!localStorage.getItem(DEMO_SEEDED)) { addDemoTrip(); localStorage.setItem(DEMO_SEEDED, '1'); } } catch (_) {}
      // the demo trip seeded before it had flights gets them once (only when it still has no transport)
      try {
        var dt = store.trips.find(function (t) { return t.id === DEMO_ID; });
        if (dt && (!dt.legsByPair || !Object.keys(dt.legsByPair).length)) { dt.legsByPair = demoLegs(dt.hotelIds || []); saveStore(); }
      } catch (_) {}
      wireStaticModals();
      render();
    })
    .catch(function () {
      var root = document.getElementById('tbApp');
      if (root) root.innerHTML = '<div class="tb-empty"><h2>Could not load hotel directory</h2><p>Please refresh and try again.</p></div>';
    });
})();
