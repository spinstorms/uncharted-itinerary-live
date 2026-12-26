/* stayodds.com/flight-tracker/ : a flight typed in by hand. The airports come from the flight number (adsbdb.com, free, the
   same lookup as the app), the times from our own timetable lookup when Track is pressed (Oliver, 26 Dec 2026: "QF1 should be
   enough information"). Only when one can't be found do the boxes for it appear. It opens the same live page as a flight shared from the app.
   Two new flights a month are live in each browser (Oliver, 26 Dec 2026: creating more than two a month is the part to be
   paid for); after that a flight follows its timetable. Opening a flight somebody shared is always free and live.
   Flights are remembered in this browser only. */
(function () {
  var $ = function (id) { return document.getElementById(id); }, MIN = 60000, SAVED = 'stayodds-my-flights';
  var CODES = ['es', 'pt-BR', 'fr', 'de', 'it', 'ar', 'ja', 'id', 'fa', 'zh-Hans', 'ko'], LANG = '', W = {};
  try { LANG = localStorage.getItem('stayodds-lang') || ''; } catch (e) {}
  if (!LANG) { var n0 = (navigator.language || 'en').toLowerCase().replace(/^in\b/, 'id'); LANG = CODES.filter(function (c) { return c.slice(0, 2).toLowerCase() === n0.slice(0, 2); })[0] || 'en-GB'; }
  if (LANG === 'en') LANG = 'en-GB';
  var T = function (k) { return W[k] || k; };
  function get(u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function say(text, bad) { $('say').hidden = !text; $('say').textContent = text ? T(text) : ''; $('say').className = 'say' + (bad ? ' bad' : ''); }

  var files = {}, port = { a: null, b: null };
  function airport(code) {
    if (!/^[A-Z]{3}$/.test(code)) return Promise.resolve(null);
    var k = code[0]; files[k] = files[k] || get('/assets/flight/airports/' + k + '.json').then(function (d) { if (!d) delete files[k]; return d; });
    return files[k].then(function (d) { return (d && d[code]) || null; });
  }
  function check(id) {
    var code = $(id).value.trim().toUpperCase();
    return airport(code).then(function (p) {
      if ($(id).value.trim().toUpperCase() !== code) return port[id];
      port[id] = p; $(id + 'h').textContent = p ? p[2] : code.length === 3 ? T("We don't know that airport code.") : '';
      preview(); return p;
    });
  }
  function flightNo() { var m = $('f').value.trim().toUpperCase().match(/^([A-Z0-9]{2})[\s-]*0*(\d{1,4})[A-Z]?$/); return m && !/^\d{2}$/.test(m[1]) ? m[1] + m[2] : null; }

  /* everything free about a number (our own server: route from adsbdb.com, the plane itself from adsb.lol). Shown as soon as
     the number is typed, before any date (Oliver, 26 Dec 2026: "it brings the details first, the date can even come after") */
  var SB = 'https://yfupehkygkkccybefuam.supabase.co/functions/v1/', nums = {};
  function number(f) {
    if (!nums[f] || Date.now() - nums[f].at > 4 * MIN) nums[f] = { at: Date.now(), p: get(SB + 'plane-position?mode=number&flight=' + f).then(function (j) { if (j && j.status === 'found') return j; delete nums[f]; return null; }) };
    return nums[f].p;
  }
  var TYPES = { A388: 'Airbus A380', A359: 'Airbus A350-900', A35K: 'Airbus A350-1000', A333: 'Airbus A330-300', A332: 'Airbus A330-200', A339: 'Airbus A330-900neo', A338: 'Airbus A330-800neo', A343: 'Airbus A340-300', A346: 'Airbus A340-600', A318: 'Airbus A318', A319: 'Airbus A319', A320: 'Airbus A320', A321: 'Airbus A321', A19N: 'Airbus A319neo', A20N: 'Airbus A320neo', A21N: 'Airbus A321neo', BCS1: 'Airbus A220-100', BCS3: 'Airbus A220-300',
    B788: 'Boeing 787-8', B789: 'Boeing 787-9', B78X: 'Boeing 787-10', B77W: 'Boeing 777-300ER', B77L: 'Boeing 777-200LR', B772: 'Boeing 777-200', B773: 'Boeing 777-300', B744: 'Boeing 747-400', B748: 'Boeing 747-8', B752: 'Boeing 757-200', B753: 'Boeing 757-300', B763: 'Boeing 767-300', B764: 'Boeing 767-400', B737: 'Boeing 737-700', B738: 'Boeing 737-800', B739: 'Boeing 737-900', B38M: 'Boeing 737 MAX 8', B39M: 'Boeing 737 MAX 9', E170: 'Embraer E170', E75L: 'Embraer E175', E75S: 'Embraer E175', E190: 'Embraer E190', E195: 'Embraer E195', E290: 'Embraer E190-E2', E295: 'Embraer E195-E2', AT72: 'ATR 72', AT75: 'ATR 72', AT76: 'ATR 72', DH8D: 'Dash 8-400', CRJ9: 'CRJ900', CRJ7: 'CRJ700' };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  var touched = false, ymd = function (ms, zone) { return new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(ms); };
  function dayName(n) { var d = new Date(); d.setDate(d.getDate() + n); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function marks() { document.querySelectorAll('.day').forEach(function (b, i) { var on = $('d').value === dayName(i); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); }); }
  // codes keep their place in Arabic and Farsi sentences
  var iso = function (x) { return '\u2068' + x + '\u2069'; };
  function card(f, j) {
    var a = port.a, b = port.b, c = $('card'); c.textContent = ''; c.hidden = !(a && b); $('when').hidden = false;
    if (c.hidden) return;
    var pl = el('div', 'plate'), img = new Image(); img.alt = (j && j.airline) || ''; img.src = '/assets/flight/airlines/' + f.slice(0, 2) + '.png'; img.onerror = function () { pl.remove(); }; pl.appendChild(img); c.appendChild(pl);
    c.appendChild(el('h2', '', a[5] + ' ' + T('to') + ' ' + b[5]));
    c.appendChild(el('p', '', iso(f.slice(0, 2) + ' ' + f.slice(2)) + ', ' + iso($('a').value) + ' ' + T('to') + ' ' + iso($('b').value)));
    var n = j && j.now && j.from && j.from.code === $('a').value && j.to.code === $('b').value ? j.now : null, unit = /^en-US/.test(navigator.language || '') || LANG === 'en-GB' ? 'mile' : 'kilometer';
    if (!n || !n.on) return;
    var far = function (k) { return new Intl.NumberFormat(LANG, { style: 'unit', unit: unit, maximumFractionDigits: 0 }).format(unit === 'mile' ? k / 1.609344 : k); };
    if (!n.ground) {
      c.appendChild(el('div', 'up', T('In the air now')));
      var bar = el('div', 'bar'), i = el('i'); i.style.width = Math.round(100 * n.done / Math.max(1, n.done + n.left)) + '%'; bar.appendChild(i); c.appendChild(bar);
      c.appendChild(el('p', '', T('{n} flown').replace('{n}', far(n.done)) + ', ' + T('{n} to go').replace('{n}', far(n.left))));
      if (n.gateAt) c.appendChild(el('p', '', T('Should land about {t}, local time').replace('{t}', new Intl.DateTimeFormat('en-GB', { timeZone: b[4], hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(Math.round(n.gateAt / 3e5) * 3e5))));
      // the plane up there now may have left yesterday: the day it left is filled in, unless one was chosen
      if (!touched) { $('d').value = ymd(n.at - (n.done / 850 + .25) * 36e5, a[4]); marks(); }
    }
    if (n.type && TYPES[n.type]) c.appendChild(el('p', '', T('Plane') + ': ' + TYPES[n.type]));
  }

  function free(path) { return fetch('https://api.adsbdb.com/v0/' + path, { referrerPolicy: 'no-referrer' }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  /* the airline's times on that date, when somebody in the app has already looked them up. The website never spends a paid
     lookup itself (Oliver, 26 Dec 2026); the server holds to that too */
  var days = {};
  function timetable(f, day) {
    var k = f + '|' + day;
    if (days[k]) return days[k];
    var key = 'sb_publishable_uOxstpHWaiYEhRUnmKY4hg_o_30iq0U';
    return days[k] = fetch('https://yfupehkygkkccybefuam.supabase.co/functions/v1/flight-status?mode=schedule&free=1&flight=' + f + '&date=' + day, { headers: { apikey: key, Authorization: 'Bearer ' + key } })
      .then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
  }
  /* no times known, but the plane is up there now: followed by its real position alone. When it left is not shown (e=1) */
  function flying(f, day) {
    return number(f).then(function (j) {
      if (j && j.now) return j;
      // the free service sometimes has nothing for a moment: once more, past any kept answer
      return new Promise(function (go) { setTimeout(go, 1500); }).then(function () { return get(SB + 'plane-position?mode=number&flight=' + f + '&r=' + Date.now()); }).then(function (x) { return x && x.now ? x : j; });
    }).then(function (j) {
      var n = j && j.now, a = $('a').value.trim().toUpperCase(), b = $('b').value.trim().toUpperCase();
      if (!n || !n.on || n.ground || !port.a || !port.b || !j.from || j.from.code !== a || j.to.code !== b) return null;
      var left = n.at - (n.done / 850 + .25) * 36e5;
      if (day !== ymd(left, port.a[4])) return null;
      return { f: f, a: a, b: b, t: Math.round(left / MIN) * MIN, u: Math.round((n.gateAt || n.at + (n.left / 850 + .3) * 36e5) / MIN) * MIN, p: port.a[5], q: port.b[5], z: port.a[4], w: 1, e: 1 };
    });
  }
  function more(on) { $('more').hidden = !on; }
  /* one number, two flights (QF1: Sydney to Singapore, then on to London): which one? */
  function pick(legs) {
    return Promise.all(legs.map(function (l) { return Promise.all([airport(l.fromCode), airport(l.toCode)]); })).then(function (p) {
      return new Promise(function (done) {
        $('legs').textContent = ''; say('Which part of the flight?'); $('card').hidden = true;
        legs.forEach(function (l, i) {
          if (!p[i][0] || !p[i][1]) return;
          var b = document.createElement('button'), n = document.createElement('b'), s = document.createElement('small');
          b.type = 'button'; b.className = 'leg'; n.textContent = p[i][0][5] + ' ' + T('to') + ' ' + p[i][1][5];
          s.textContent = new Intl.DateTimeFormat(LANG, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' }).format(Date.parse(l.date + 'T12:00:00Z')) + ', ' + l.departTime + ' - ' + l.arriveTime;
          b.appendChild(n); b.appendChild(s); b.onclick = function () { $('legs').textContent = ''; say(''); done(l); }; $('legs').appendChild(b);
        });
      });
    });
  }
  function fill(l) { $('a').value = l.fromCode; $('b').value = l.toCode; if (l.date) $('d').value = l.date; if (l.departTime && l.arriveTime) { $('t').value = l.departTime; $('u').value = l.arriveTime; } return Promise.all([check('a'), check('b')]); }

  // codes several airlines share: the one people mean (the same list as supabase/functions/plane-position)
  var MAIN = { "4C": "ARE", "4Y": "OCN", "5Y": "GTI", "7C": "JJA", "7G": "SFJ", "AD": "AZU", "AF": "AFR", "AZ": "ITY", "B8": "ERT", "BF": "FBU", "BX": "ABL", "CA": "CCA", "CV": "CLX", "D7": "XAX", "D8": "NSZ", "EC": "EJU", "FY": "FFM", "G3": "GLO", "GF": "GFA", "GL": "GRL", "GR": "AUR", "J9": "JZR", "JJ": "TAM", "JX": "SJX", "LH": "DLH", "LX": "SWR", "MH": "MAS", "MM": "APJ", "MS": "MSR", "MX": "MXY", "NZ": "ANZ", "OB": "BOV", "OD": "MXD", "OZ": "AAR", "PC": "PGT", "PK": "PIA", "PO": "PAC", "QF": "QFA", "QG": "CTV", "QS": "TVS", "SA": "SAA", "SN": "BEL", "SQ": "SIA", "SU": "AFL", "TB": "TUB", "TH": "RMY", "TN": "THT", "TO": "TVF", "TR": "TGW", "TW": "TWB", "VJ": "VJC", "W6": "WZZ", "WK": "EDW", "WY": "OMA", "X3": "TUI", "YP": "APZ", "Z2": "APG", "ZE": "ESR" };
  // chosen between two cities: that part of the flight is the one shown (BA15 also goes on to Sydney)
  var asked = '', routes = {}, chose = null, busy = Promise.resolve();
  function route() {
    var f = flightNo();
    if (!f) return Promise.resolve();
    if (f === asked) return busy; // still looking: Track waits for it
    asked = f; $('legs').textContent = ''; $('t').value = $('u').value = '';
    $('card').hidden = true;
    var all = null;
    routes[f] = routes[f] || number(f).then(function (x) {
      if (x && x.from && x.to) return { response: { flightroute: { origin: { iata_code: x.from.code }, destination: { iata_code: x.to.code } } } };
      return free('callsign/' + f);
    }).then(function (j) {
      if (j && j.response && j.response.flightroute) return j;
      // short numbers (QF1, EK4) are only known the airline's long way: QFA1, UAE4
      var main = MAIN[f.slice(0, 2)];
      if (main) return free('callsign/' + main + f.slice(2));
      return free('airline/' + f.slice(0, 2)).then(function (d) {
        var l = d && Array.isArray(d.response) ? d.response.filter(function (x) { return x.iata === f.slice(0, 2) && x.icao; }) : [];
        return l.length ? free('callsign/' + l[0].icao + f.slice(2)) : null;
      });
    });
    return busy = Promise.all([routes[f], number(f)]).then(function (both) {
      if (asked !== f) return;
      var j = both[0]; all = both[1]; $('when').hidden = false;
      var r = j && j.response && j.response.flightroute, o = r && r.origin && r.origin.iata_code, d = r && r.destination && r.destination.iata_code;
      if (chose && chose.f === f) { o = chose.a; d = chose.b; }
      if (!o || !d) { delete routes[f]; $('a').value = $('b').value = ''; port.a = port.b = null; $('ah').textContent = $('bh').textContent = ''; return; }
      $('a').value = o; $('b').value = d;
      return Promise.all([check('a'), check('b')]).then(function () { if (asked === f) card(f, all); });
    });
  }

  /* Search by city (Oliver, 26 Dec 2026): the flight numbers on a route from a free public list (scripts/build_flight_routes.py).
     No lookup is spent; tapping a number is the same as typing it */
  var cities = null, ends = { ca: null, cb: null };
  var plain = function (x) { return x.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  function suggest(id) {
    var q = plain($(id).value.trim()), box = $(id + 's'); box.textContent = '';
    if (q.length < 2) return;
    (cities = cities || get('/assets/flight/cities.json').then(function (d) { if (!d) cities = null; return d || []; })).then(function (l) {
      if (plain($(id).value.trim()) !== q) return;
      var rank = function (c) { return c[0].toLowerCase() === q ? 0 : plain(c[1]).indexOf(q) === 0 ? 1 : (' ' + plain(c[1] + ' ' + c[2])).indexOf(' ' + q) >= 0 ? 2 : 9; };
      box.textContent = '';
      var hits = l.map(function (c, i) { return [rank(c), i, c, [c[0]]]; }).filter(function (x) { return x[0] < 9; }).sort(function (x, y) { return x[0] - y[0] || x[1] - y[1]; });
      // a city with several airports: all of them together first (London is Heathrow, Gatwick, Stansted, Luton and City)
      var top = hits[0], town = top && top[0] === 1 ? hits.filter(function (x) { return x[2][1] === top[2][1] && x[2][3] === top[2][3]; }) : [];
      if (town.length > 1) hits.unshift([0, 0, [town.map(function (x) { return x[2][0]; }).join(' '), top[2][1], T('Any airport')], town.map(function (x) { return x[2][0]; })]);
      hits.slice(0, 6).forEach(function (x) {
        var c = x[2], b = el('button', 'leg'); b.type = 'button'; b.appendChild(el('b', '', c[1])); b.appendChild(el('small', '', x[3].length > 1 ? c[2] : iso(c[0]) + ', ' + c[2]));
        b.onclick = function () { ends[id] = x[3]; $(id).value = c[1]; $(id + 'h').textContent = x[3].length > 1 ? c[2] : c[0]; box.textContent = ''; if (id === 'ca' && !ends.cb) $('cb').focus(); onRoute(); };
        box.appendChild(b);
      });
    });
  }
  function onRoute() {
    var a = ends.ca, b = ends.cb, out = $('nums'); out.textContent = '';
    if (!a || !b) return;
    if (a.some(function (x) { return b.indexOf(x) >= 0; })) { out.appendChild(el('p', 'note', T('Pick two different places.'))); return; }
    Promise.all(a.map(function (x) { return get('/assets/flight/routes/' + x.slice(0, 2) + '.json'); })).then(function (d) {
      if (ends.ca !== a || ends.cb !== b) return;
      out.textContent = '';
      var seen = {}, ends2 = {}, all = [], by = {}, order = [];
      a.forEach(function (x, i) { b.forEach(function (y) { ((d[i] && d[i][x] && d[i][x][y]) || '').split(' ').forEach(function (n) { var k = n.split('/')[0]; if (n && !seen[k]) { seen[k] = 1; ends2[k] = [x, n.split('/')[1] || y]; all.push(n); } }); }); });
      // the airline with the most flights first
      var many = {}; all.forEach(function (x) { var c = x.slice(0, 2); many[c] = (many[c] || 0) + 1; });
      all.sort(function (x, y) { var c = x.slice(0, 2), e = y.slice(0, 2); return many[e] - many[c] || (c < e ? -1 : c > e ? 1 : parseInt(x.slice(2), 10) - parseInt(y.slice(2), 10)); });
      if (!all.length) { out.appendChild(el('p', 'note', T("We don't know a flight between those two. Type the number from your booking."))); return; }
      all.forEach(function (x) { var c = x.slice(0, 2); if (!by[c]) { by[c] = []; order.push(c); } by[c].push(x); });
      out.appendChild(el('span', 'lab', T('Tap your flight')));
      order.forEach(function (c) {
        var row = el('div', 'line'), pl = el('div', 'plate'), img = new Image(), set = el('div', 'nos'); img.alt = c; img.src = '/assets/flight/airlines/' + c + '.png'; pl.appendChild(img); row.appendChild(pl); row.appendChild(set);
        var draw = function (n) {
          set.textContent = '';
          by[c].slice(0, n).forEach(function (x) {
            var p = x.split('/'), k = el('button', 'no', p[0].slice(0, 2) + ' ' + p[0].slice(2)); k.type = 'button'; k.dir = 'ltr';
            if (p[1]) k.appendChild(el('small', '', T('via') + ' ' + p.slice(1).join(', ')));
            k.onclick = function () { $('bycity').hidden = true; chose = { f: p[0], a: ends2[p[0]][0], b: ends2[p[0]][1] }; $('f').value = p[0]; asked = ''; $('f').dispatchEvent(new Event('input')); clearTimeout(wait); route(); $('f').scrollIntoView({ block: 'center', behavior: 'smooth' }); };
            set.appendChild(k);
          });
          if (by[c].length > n) { var m = el('button', 'no all', '+' + (by[c].length - n)); m.type = 'button'; m.setAttribute('aria-label', T('Show all')); m.onclick = function () { draw(999); }; set.appendChild(m); }
        };
        draw(8); out.appendChild(row);
      });
      out.appendChild(el('p', 'note', T('From a free public list, so a flight may be missing or have changed. If yours is not here, type the number from your booking.')));
    });
  }

  /* a clock time at an airport, as a moment */
  function moment(day, time, zone) {
    var want = Date.parse(day + 'T' + time + ':00Z'), ms = want;
    for (var i = 0; i < 3; i++) {
      var p = {}; new Intl.DateTimeFormat('en-GB', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(ms).forEach(function (x) { p[x.type] = x.value; });
      ms += want - Date.UTC(+p.year, p.month - 1, +p.day, +p.hour, +p.minute);
    }
    return ms;
  }
  function km(a, b) { var r = Math.PI / 180, x = Math.sin((b[0] - a[0]) * r / 2), y = Math.sin((b[1] - a[1]) * r / 2); return 12742 * Math.asin(Math.min(1, Math.sqrt(x * x + Math.cos(a[0] * r) * Math.cos(b[0] * r) * y * y))); }
  /* the landing day is worked out: the first day on which the flight is long enough for the distance */
  function times() {
    var a = port.a, b = port.b, d = $('d').value, t = $('t').value, u = $('u').value;
    if (!a || !b || !d || !t || !u) return null;
    var dep = moment(d, t, a[4]), far = km(a, b), least = far / 1150 * 60, most = far / 480 * 60 + 150;
    for (var i = -1; i <= 2; i++) {
      var arr = moment(new Date(Date.parse(d + 'T12:00:00Z') + i * 864e5).toISOString().slice(0, 10), u, b[4]), m = (arr - dep) / MIN;
      if (m >= Math.max(15, least)) return m <= most ? { dep: dep, arr: arr, mins: m } : null;
    }
    return null;
  }
  function preview() {
    var x = times();
    if (!x) { $('uh').textContent = T('Local time'); return; }
    $('uh').textContent = new Intl.DateTimeFormat(LANG, { timeZone: port.b[4], weekday: 'short', day: 'numeric', month: 'short' }).format(x.arr) + ', ' + Math.floor(x.mins / 60) + 'h ' + Math.round(x.mins % 60) + 'm';
    if ($('say').classList.contains('bad')) say('');
  }

  function saved() { try { var l = JSON.parse(localStorage.getItem(SAVED) || '[]'); return Array.isArray(l) ? l.filter(function (x) { return x && x.f && x.u > Date.now() - 2 * 864e5; }) : []; } catch (e) { return []; } }
  function keep(l) { try { localStorage.setItem(SAVED, JSON.stringify(l.slice(0, 12))); } catch (e) {} }
  function link(x) { return '/flight/?f=' + x.f + '&a=' + x.a + '&b=' + x.b + '&t=' + Math.round(x.t / MIN).toString(36) + '&u=' + Math.round(x.u / MIN).toString(36) + '&w=' + (x.w === 1 ? 1 : 2) + (x.e ? '&e=1' : ''); }
  var FREE = 2, COUNT = 'stayodds-live-flights';
  /* is this one of the month's live flights? */
  function live(x) {
    var d = new Date(), m = d.getFullYear() + '-' + (d.getMonth() + 1), key = x.f + '|' + x.t, c;
    try { c = JSON.parse(localStorage.getItem(COUNT) || 'null'); } catch (e) {}
    if (!c || c.m !== m || !Array.isArray(c.l)) c = { m: m, l: [] };
    if (c.l.indexOf(key) >= 0) return true;
    if (c.l.length >= FREE) return false;
    c.l.push(key); try { localStorage.setItem(COUNT, JSON.stringify(c)); } catch (e) {}
    return true;
  }
  var same = function (x, y) { return x.f === y.f && x.t === y.t; };
  function list() {
    var l = saved().sort(function (x, y) { return x.t - y.t; }); $('mine').hidden = !l.length; $('list').textContent = '';
    l.forEach(function (x) {
      var row = document.createElement('div'), a = document.createElement('a'), pl = document.createElement('span'), img = new Image(), s = document.createElement('span'), b = document.createElement('b'), sm = document.createElement('small'), del = document.createElement('button');
      row.className = 'mine'; a.href = link(x); pl.className = 'plate'; img.alt = ''; img.src = '/assets/flight/airlines/' + x.f.slice(0, 2) + '.png'; img.onerror = function () { pl.remove(); }; pl.appendChild(img);
      b.textContent = x.p + ' ' + T('to') + ' ' + x.q; sm.textContent = x.f.slice(0, 2) + ' ' + x.f.slice(2) + ', ' + new Intl.DateTimeFormat(LANG, { timeZone: x.z, weekday: 'short', day: 'numeric', month: 'short', hour: x.e ? undefined : '2-digit', minute: x.e ? undefined : '2-digit' }).format(x.t);
      s.appendChild(b); s.appendChild(sm); a.appendChild(pl); a.appendChild(s);
      del.type = 'button'; del.textContent = '×'; del.setAttribute('aria-label', T('Remove') + ' ' + x.f); del.onclick = function () { keep(saved().filter(function (y) { return !same(x, y); })); list(); };
      row.appendChild(a); row.appendChild(del); $('list').appendChild(row);
    });
  }

  $('form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = flightNo();
    if (!f) { say("That flight number doesn't look right. Try one like BA 117.", true); $('f').focus(); return; }
    say('Finding your flight…');
    route().then(function () { return Promise.all([check('a'), check('b')]); }).then(function () {
      if (times() || !$('d').value) return;
      return timetable(f, $('d').value).then(function (j) {
        if (!j || j.status !== 'schedule' || !j.fromCode || !j.toCode) return;
        return j.legs && j.legs.length > 1 ? pick(j.legs).then(fill) : fill(j);
      });
    }).then(function () { return times() ? null : flying(f, $('d').value); }).then(function (up) {
      if (up) { keep([up].concat(saved().filter(function (y) { return !(y.f === f && (y.e || same(y, up))); }))); location.href = link(up); return; }
      if (!port.a || !port.b || !times()) more(true);
      if (!port.a || !port.b) { say("We couldn't find that flight. Type the airport codes from your booking.", true); $(port.a ? 'b' : 'a').focus(); return; }
      var miss = ['d', 't', 'u'].filter(function (i) { return !$(i).value; })[0];
      if (miss) { say(miss === 'd' ? 'Add the date and both times from your booking.' : "We don't have the times for that day. Add them from your booking, or come back once it has taken off.", true); $(miss).focus(); return; }
      var x = times();
      if (!x) { say("Those times don't fit this route. Check them with your booking.", true); return; }
      var one = { f: f, a: $('a').value.trim().toUpperCase(), b: $('b').value.trim().toUpperCase(), t: x.dep, u: x.arr, p: port.a[5], q: port.b[5], z: port.a[4] };
      var was = saved().filter(function (y) { return same(y, one); })[0];
      one.w = was ? was.w : live(one) ? 2 : 1;
      keep([one].concat(saved().filter(function (y) { return !same(y, one); })));
      location.href = link(one);
    });
  });
  $('city').onclick = function () { var on = $('bycity').hidden; $('bycity').hidden = !on; $('city').setAttribute('aria-expanded', on); if (on) $('ca').focus(); };
  ['ca', 'cb'].forEach(function (i) { $(i).addEventListener('input', function () { ends[i] = null; $('nums').textContent = ''; $(i + 'h').textContent = ''; suggest(i); }); $(i).addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); var b = $(i + 's').querySelector('button'); if (b) b.click(); } }); });
  $('f').addEventListener('change', route);
  // no need to press anything: half a second after the last letter the flight shows by itself
  var wait = 0;
  $('f').addEventListener('input', function () {
    clearTimeout(wait); say('');
    if (flightNo() !== asked) { $('card').hidden = true; asked = ''; $('a').value = $('b').value = ''; port.a = port.b = null; if (!touched) { $('d').value = dayName(0); marks(); } }
    if (flightNo()) wait = setTimeout(route, 500);
  });
  document.querySelectorAll('.day').forEach(function (b, i) { b.onclick = function () { $('d').value = dayName(i); $('d').dispatchEvent(new Event('change')); }; });
  ['a', 'b'].forEach(function (i) { $(i).addEventListener('input', function () { check(i); }); });
  ['d', 't', 'u'].forEach(function (i) { $(i).addEventListener('input', preview); });
  // another day: its own times
  $('d').addEventListener('change', function () { touched = true; marks(); $('legs').textContent = ''; $('t').value = $('u').value = ''; });
  $('d').value = dayName(0); marks();
  (CODES.indexOf(LANG) < 0 ? Promise.resolve() : get('/assets/flight/words.json?v=8').then(function (d) {
    W = (d && d[LANG]) || {}; document.documentElement.lang = LANG; if (LANG === 'ar' || LANG === 'fa') document.documentElement.dir = 'rtl';
    document.title = T('Track a flight') + ' · StayOdds'; document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = T(e.textContent.trim()); });
  })).then(function () {
    list();
    var n = new URLSearchParams(location.search).get('n'); // from the box on the home page
    // Track was already pressed there, so don't ask for it twice (a link from anywhere else only fills the box in)
    var ours = false; try { ours = new URL(document.referrer).origin === location.origin; } catch (e) {}
    if (n && ours && !(performance.getEntriesByType && (performance.getEntriesByType('navigation')[0] || {}).type !== 'navigate')) history.replaceState(null, '', location.pathname);
    if (n) { $('f').value = n.slice(0, 9); if (flightNo()) { if (ours && !location.search) $('form').requestSubmit(); else route(); } else say("That flight number doesn't look right. Try one like BA 117.", true); }
  });
  window.addEventListener('pageshow', function (e) { if (e.persisted) list(); });
})();
