/* StayOdds Web Trip Builder v2 — Interactive Route Map, Transport Legs, Dates/Budget, Calendar (.ics) & Export */
(function () {
  var STORAGE_KEY = 'stayodds_web_trips_v1';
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

  function computeSchedule(trip) {
    var start = trip.startDate || defaultStartDate(trip.month);
    var cursor = start;
    var out = [];
    (trip.hotelIds || []).forEach(function (id, idx) {
      var h = byId.get(id);
      if (!h) return;
      var nights = Math.max(1, (trip.nightsByHotel && trip.nightsByHotel[id]) || 3);
      var checkIn = cursor;
      var checkOut = addDays(cursor, nights);
      cursor = checkOut;
      var custom = trip.rateByHotel && trip.rateByHotel[id];
      var rate = custom > 0 ? custom : parseRate(h);
      out.push({
        hotel: h,
        stopNumber: idx + 1,
        nights: nights,
        checkIn: checkIn,
        checkOut: checkOut,
        rangeLabel: shortDate(checkIn) + ' – ' + shortDate(checkOut),
        rate: rate,
        cost: rate != null ? rate * nights : null,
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
        s.cost != null ? 'Estimated Rate: $' + s.rate.toLocaleString() + '/night (Total ~$' + s.cost.toLocaleString() + ')' : '',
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
            leg.cost ? 'Cost: $' + leg.cost.toLocaleString() : '',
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
    var out = ['✈️ ' + trip.name.toUpperCase() + ' — StayOdds Itinerary', schedule.length + ' stops · ' + totalNights + ' nights', ''];
    schedule.forEach(function (s, idx) {
      var h = s.hotel;
      var o = oddsFor(h);
      if (s.cost != null) hSum += s.cost;
      out.push('STOP ' + s.stopNumber + ': ' + h.name + ' (' + h.location + ', ' + h.country + ')');
      out.push('  Dates: ' + s.rangeLabel + ' (' + s.nights + ' nights)');
      out.push('  StayOdds: ' + (o != null ? o + '%' : '—') + (s.cost != null ? ' · Est. $' + s.cost.toLocaleString() + ' ($' + s.rate + '/nt)' : ''));
      out.push('  Link: https://stayodds.com/stayodds/' + encodeURIComponent(h.id) + '/');
      var next = schedule[idx + 1];
      if (next) {
        var leg = trip.legsByPair && trip.legsByPair[pairKey(h.id, next.hotel.id)];
        var d = distKm(h, next.hotel);
        if (leg) {
          if (leg.cost) tSum += leg.cost;
          var mo = MODES.find(function (x) { return x.key === leg.mode; }) || MODES[0];
          out.push('  ↳ ' + mo.emoji + ' ' + mo.label + ': ' + [leg.carrier, leg.duration, d != null ? '~' + d + ' km' : '', leg.cost ? '$' + leg.cost : ''].filter(Boolean).join(' · '));
        } else if (d != null) {
          out.push('  ↳ Transfer: ~' + d.toLocaleString() + ' km to ' + next.hotel.location);
        }
      }
      out.push('');
    });
    if (hSum > 0 || tSum > 0) {
      out.push('Estimated Total: $' + (hSum + tSum).toLocaleString() + (tSum > 0 ? ' (Hotels $' + hSum.toLocaleString() + ' + Transport $' + tSum.toLocaleString() + ')' : ''));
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

  function renderMap(schedule) {
    var mapEl = document.getElementById('tbMap');
    if (!mapEl || typeof window.L === 'undefined') return;
    var geo = schedule.filter(function (s) { return typeof s.hotel.lat === 'number' && typeof s.hotel.lng === 'number'; });
    if (!map) {
      map = window.L.map(mapEl, { zoomControl: true, scrollWheelZoom: false }).setView([15, 30], 2);
      window.L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; OpenStreetMap &copy; CARTO',
        maxZoom: 18,
      }).addTo(map);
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
    if (coords.length === 1) {
      map.setView(coords[0], 11);
    } else {
      map.fitBounds(window.L.latLngBounds(coords).pad(0.28));
    }
    setTimeout(function () { if (map) map.invalidateSize(); }, 100);
  }

  function render() {
    var root = document.getElementById('tbApp');
    if (!root) return;
    var trip = activeTrip();

    var tabsHtml = store.trips.map(function (t) {
      var on = trip && trip.id === t.id;
      return '<button type="button" class="tb-trip-pill' + (on ? ' on' : '') + '" data-select-trip="' + esc(t.id) + '">🧳 ' + esc(t.name) + ' <span class="tb-cnt">' + (t.hotelIds ? t.hotelIds.length : 0) + '</span></button>';
    }).join('') + '<button type="button" class="tb-trip-new" id="tbNewTripBtn">+ New Trip</button>';

    if (!trip) {
      root.innerHTML =
        '<div class="tb-tabs">' + tabsHtml + '</div>' +
        '<div class="tb-empty">' +
          '<div class="tb-empty-ico">✈️</div>' +
          '<h2>Start your first luxury itinerary</h2>' +
          '<p>Pick hotels across all ' + allHotels.length.toLocaleString() + ' stays, plot them on the route map, add flights or transfers between stops, then save straight to Calendar (.ics).</p>' +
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
    var hSum = 0, tSum = 0, hasCost = false;
    schedule.forEach(function (s, idx) {
      if (s.cost != null) { hSum += s.cost; hasCost = true; }
      var nx = schedule[idx + 1];
      if (nx && trip.legsByPair) {
        var lg = trip.legsByPair[pairKey(s.hotel.id, nx.hotel.id)];
        if (lg && lg.cost > 0) { tSum += lg.cost; hasCost = true; }
      }
    });
    var estTotal = hasCost ? hSum + tSum : null;
    var startIso = trip.startDate || defaultStartDate(trip.month);

    var monthPills = '<button type="button" class="tb-m' + (!trip.month ? ' on' : '') + '" data-month="0">Any</button>' +
      MONTHS.map(function (m, i) {
        return '<button type="button" class="tb-m' + (trip.month === i + 1 ? ' on' : '') + '" data-month="' + (i + 1) + '">' + m + '</button>';
      }).join('');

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
              '<button type="button" class="tb-leg' + (leg ? ' has-leg' : '') + '" data-edit-leg="' + esc(h.id) + '|' + esc(nx.hotel.id) + '">' +
                '<span class="tb-leg-ico">' + (mo ? mo.emoji : '✈') + '</span>' +
                '<span class="tb-leg-body">' +
                  (leg && mo
                    ? '<strong>' + esc(mo.label) + ' · ' + esc(h.location) + ' → ' + esc(nx.hotel.location) + '</strong>' +
                      '<small>' + esc([dist != null ? dist.toLocaleString() + ' km' : '', leg.duration, leg.carrier, leg.cost ? '$' + leg.cost.toLocaleString() : ''].filter(Boolean).join(' · ') || 'Click to edit details') + '</small>'
                    : '<strong class="tb-leg-add">+ Add transport · ' + esc(h.location) + ' → ' + esc(nx.hotel.location) + '</strong>' +
                      '<small>' + (dist != null ? '~' + dist.toLocaleString() + ' km · ' : '') + 'Flight, seaplane, boat, train or private car</small>') +
                '</span>' +
                '<span class="tb-leg-arr">›</span>' +
              '</button>' +
              '<div class="tb-conn-line"></div></div>';
          }
          return (
            '<div class="tb-stop">' +
              '<div class="tb-stop-head">' +
                '<span class="tb-stop-badge">STOP ' + s.stopNumber + '</span>' +
                '<span class="tb-stop-dates">' + esc(s.rangeLabel) + ' · ' + s.nights + 'n</span>' +
              '</div>' +
              '<div class="tb-stop-main">' +
                (photo ? '<img class="tb-thumb" src="' + esc(photo) + '" alt="" loading="lazy"/>' : '<div class="tb-thumb"></div>') +
                '<div class="tb-stop-info">' +
                  '<a class="tb-stop-name" href="/stayodds/' + encodeURIComponent(h.id) + '/">' + esc(h.name) + '</a>' +
                  '<div class="tb-stop-loc">' + esc(h.location) + ', ' + esc(h.country) + '</div>' +
                  '<div class="tb-rate-wrap">' +
                    '<span>Est. ' + (s.cost != null ? '$' + s.cost.toLocaleString() : '—') + '</span> · ' +
                    '<label class="tb-rate-lbl">$<input type="number" min="0" step="25" class="tb-rate-inp" data-rate="' + esc(h.id) + '" value="' + (s.rate != null ? s.rate : '') + '" placeholder="rate"/>/nt</label>' +
                  '</div>' +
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
                  '<button type="button" data-remove="' + esc(h.id) + '" title="Remove">✕</button>' +
                '</div>' +
              '</div>' +
            '</div>' + legHtml
          );
        }).join('');

    var summaryStrip = [
      schedule.length + ' ' + (schedule.length === 1 ? 'Stop' : 'Stops'),
      totalNights + ' ' + (totalNights === 1 ? 'Night' : 'Nights'),
      estTotal != null ? 'Est. $' + estTotal.toLocaleString() : null,
      avgOdds != null ? avgOdds + '% Avg StayOdds' : null,
    ].filter(Boolean).join(' · ');

    root.innerHTML =
      '<div class="tb-tabs">' + tabsHtml + '</div>' +
      '<div class="tb-summary">' +
        '<div class="tb-sum-top">' +
          '<div><div class="tb-kicker">ACTIVE ITINERARY</div><h2>' + esc(trip.name) + '</h2></div>' +
          (avgOdds != null ? '<div class="tb-avg"><strong>' + avgOdds + '%</strong><small>AVG STAYODDS</small></div>' : '') +
        '</div>' +
        '<div class="tb-meta-row">' +
          '<label class="tb-date-pill">📅 Start: <input type="date" id="tbStartDate" value="' + esc(startIso) + '"/></label>' +
          '<span class="tb-stat-pill">🌙 ' + schedule.length + ' stops · ' + totalNights + ' nights</span>' +
          (estTotal != null ? '<span class="tb-stat-pill">💵 Est. $' + estTotal.toLocaleString() + (tSum > 0 ? ' (incl. $' + tSum.toLocaleString() + ' transit)' : '') + '</span>' : '') +
        '</div>' +
        '<div class="tb-months">' + monthPills + '</div>' +
        '<div class="tb-actions">' +
          '<button type="button" class="tb-btn-primary" id="tbAddHotelsBtn">+ Add Hotels</button>' +
          '<button type="button" class="tb-btn-deep" id="tbCalBtn"' + (!schedule.length ? ' disabled' : '') + '>📅 Save to Calendar (.ics)</button>' +
          '<button type="button" class="tb-btn-outline" id="tbExportBtn"' + (!schedule.length ? ' disabled' : '') + '>↗ Export Trip</button>' +
          '<button type="button" class="tb-btn-outline" id="tbCompareBtn"' + (schedule.length < 2 ? ' disabled' : '') + '>⇄ Compare</button>' +
          '<button type="button" class="tb-btn-icon" id="tbDeleteBtn" title="Delete trip">🗑</button>' +
        '</div>' +
        '<div id="tbToast" class="tb-toast" style="display:none"></div>' +
      '</div>' +
      '<div class="tb-grid">' +
        '<div class="tb-left">' +
          '<div class="tb-map-card">' +
            '<div id="tbMap" class="tb-map"></div>' +
            '<div class="tb-map-strip">' + esc(summaryStrip || 'Add hotels to plot your route') + '</div>' +
          '</div>' +
          (estTotal != null
            ? '<div class="tb-budget">' +
                '<div class="tb-kicker">ESTIMATED TRIP BUDGET</div>' +
                '<div class="tb-b-row"><span>Hotels (' + totalNights + ' nights)</span><strong>$' + hSum.toLocaleString() + '</strong></div>' +
                '<div class="tb-b-row"><span>Flights &amp; Transfers</span><strong>$' + tSum.toLocaleString() + '</strong></div>' +
                '<div class="tb-b-row tb-b-tot"><span>Estimated Total</span><strong>$' + estTotal.toLocaleString() + '</strong></div>' +
              '</div>'
            : '') +
        '</div>' +
        '<div class="tb-right">' + timelineHtml + '</div>' +
      '</div>';

    // Re-init leaflet container cleanly after DOM replacement
    map = null;
    mapLayerGroup = null;
    renderMap(schedule);
    bindEvents(trip, schedule);
  }

  function renderPickerModal() {
    var modal = document.getElementById('tbPickerModal');
    if (!modal) return;
    if (!pickerOpen) { modal.style.display = 'none'; return; }
    modal.style.display = 'flex';
    var trip = activeTrip();
    var q = pickerQuery.trim().toLowerCase();
    var matches = (q
      ? allHotels.filter(function (h) { return (h.name + ' ' + h.location + ' ' + h.country + ' ' + (h.brand || '')).toLowerCase().indexOf(q) !== -1; })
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
        else { t.hotelIds.splice(idx, 1); }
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
      return '<button type="button" class="tb-m' + (editingLeg.mode === m.key ? ' on' : '') + '" data-leg-mode="' + m.key + '">' + m.emoji + ' ' + m.label + '</button>';
    }).join('');
    document.getElementById('tbLegCarrier').value = editingLeg.carrier || '';
    document.getElementById('tbLegDuration').value = editingLeg.duration || '';
    document.getElementById('tbLegCost').value = editingLeg.cost || '';
    document.getElementById('tbLegNotes').value = editingLeg.notes || '';
    document.querySelectorAll('#tbLegModes [data-leg-mode]').forEach(function (b) {
      b.addEventListener('click', function () {
        editingLeg.mode = b.getAttribute('data-leg-mode');
        renderLegModal();
      });
    });
  }

  function bindEvents(trip, schedule) {
    document.querySelectorAll('[data-select-trip]').forEach(function (b) {
      b.addEventListener('click', function () {
        store.activeId = b.getAttribute('data-select-trip');
        saveStore();
        render();
      });
    });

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

    document.querySelectorAll('[data-month]').forEach(function (b) {
      b.addEventListener('click', function () {
        var m = Number(b.getAttribute('data-month'));
        trip.month = m;
        if (m) trip.startDate = defaultStartDate(m);
        saveStore();
        render();
      });
    });

    var addBtn = document.getElementById('tbAddHotelsBtn');
    if (addBtn) addBtn.addEventListener('click', function () { pickerOpen = true; renderPickerModal(); });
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

    document.querySelectorAll('[data-rate]').forEach(function (inp) {
      inp.addEventListener('change', function () {
        var id = inp.getAttribute('data-rate');
        var v = Number(inp.value);
        trip.rateByHotel = trip.rateByHotel || {};
        if (isFinite(v) && v > 0) trip.rateByHotel[id] = Math.round(v);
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
        var from = byId.get(parts[0]), to = byId.get(parts[1]);
        if (!from || !to) return;
        var cur = (trip.legsByPair && trip.legsByPair[pairKey(from.id, to.id)]) || {};
        var d = distKm(from, to);
        editingLeg = {
          from: from,
          to: to,
          mode: cur.mode || (d != null && d < 80 ? 'transfer' : 'flight'),
          carrier: cur.carrier || '',
          duration: cur.duration || '',
          cost: cur.cost ? String(cur.cost) : '',
          notes: cur.notes || '',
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
        trip.legsByPair[pairKey(editingLeg.from.id, editingLeg.to.id)] = {
          mode: editingLeg.mode,
          carrier: document.getElementById('tbLegCarrier').value.trim(),
          duration: document.getElementById('tbLegDuration').value.trim(),
          cost: isFinite(cost) && cost > 0 ? Math.round(cost) : 0,
          notes: document.getElementById('tbLegNotes').value.trim(),
        };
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

  fetch('/data/stayodds-index.json')
    .then(function (r) { return r.json(); })
    .then(function (d) {
      allHotels = Array.isArray(d) ? d : (d.hotels || []);
      allHotels.forEach(function (h) { byId.set(h.id, h); });
      wireStaticModals();
      render();
    })
    .catch(function () {
      var root = document.getElementById('tbApp');
      if (root) root.innerHTML = '<div class="tb-empty"><h2>Could not load hotel directory</h2><p>Please refresh and try again.</p></div>';
    });
})();
