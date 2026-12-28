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
    var code = $(id).value;
    return airport(code).then(function (p) { if ($(id).value === code) { port[id] = p; preview(); } return port[id]; });
  }
  var SF = window.StayFlight; // number.js: what somebody typed, read as a flight number
  function flightNo() { return SF.read($('f').value); }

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
  /* One number, one or more flights (QF1: Sydney to Singapore, then on to London). "legs" are its parts in order, "at" the one
     chosen, "air" the plane if it is heard on one of them now: { i: part, day: the day it left there, n: how far it is } */
  var legs = [], either = false, at = 0, air = null, tapped = false, typedT = false, turn = 0;
  var pair = function (l) { return $('a').value === l[0] && $('b').value === l[1]; };
  function trips(f) { return get('/assets/flight/numbers/' + f.slice(0, 2) + '.json').then(function (d) { return SF.trips(d && d[f.slice(2)]); }); }
  function dayBefore(d) { return new Date(Date.parse(d + 'T12:00:00Z') - 864e5).toISOString().slice(0, 10); }
  /* the plane up there now, on whichever part it is flying. Our server only measures the part it knows, so for the others it is
     asked about that part by itself (free, the same answer the flight page uses) */
  function plane(f, j) {
    var n = j && j.now, i = -1;
    if (!n) return Promise.resolve(null);
    if (n.on) { legs.forEach(function (l, k) { if (l[0] === j.from.code && l[1] === j.to.code) i = k; }); return Promise.resolve(i < 0 ? null : up(i, n)); }
    var here = [n.lat, n.lng], mine = legs;
    if (!mine.length) return Promise.resolve(null);
    return Promise.all(mine.map(function (l) { return Promise.all([airport(l[0]), airport(l[1])]); })).then(function (p) {
      var fits = p.map(function (e, k) { return k; }).filter(function (k) { var a = p[k][0], b = p[k][1]; return a && b && !(j.from && mine[k][0] === j.from.code && mine[k][1] === j.to.code) && km(a, here) + km(here, b) <= km(a, b) * 1.25 + 250; });
      return fits.reduce(function (was, k) {
        return was.then(function (got) {
          if (got) return got;
          var a = p[k][0], b = p[k][1];
          return get(SB + 'plane-position?flight=' + f + '&ax=' + a[0] + '&ay=' + a[1] + '&bx=' + b[0] + '&by=' + b[1]).then(function (x) {
            if (!x || x.status !== 'live' || Math.abs(x.at - n.at) > 15 * MIN) return null;
            return up(k, { on: true, ground: x.ground, at: x.at, type: x.type || n.type, done: Math.round(km(a, [x.lat, x.lng])), left: Math.round(km([x.lat, x.lng], b)), gateAt: gate(x, km([x.lat, x.lng], b)) }, a[4]);
          });
        });
      }, Promise.resolve(null));
    });
    function up(k, now, zone) { return Promise.resolve(zone || airport(legs[k][0]).then(function (a) { return a && a[4]; })).then(function (z) { return z ? { i: k, n: now, day: ymd(now.at - (now.done / 850 + .25) * 36e5, z) } : null; }); }
  }
  /* when it should be at the gate: the same sum as gateAt in supabase/functions/_shared/air.ts */
  function gate(x, left) {
    if (x.ground || !(x.kmh >= 150) || left > 1500 || (x.climbM > 120 && left > 90)) return null;
    return x.at + ((left > 250 ? left * 60 / Math.max(300, x.kmh) + 9 : left * 60 / 560 + 4) + 8) * MIN;
  }
  /* is the plane heard now the flight of the day and part chosen? */
  function aloft() { return air && air.i === at && !air.n.ground && $('d').value === air.day ? air.n : null; }
  function card(f, j) {
    var a = port.a, b = port.b, c = $('card'); c.textContent = ''; c.hidden = !(a && b); $('when').hidden = false;
    if (c.hidden) return;
    $('city').hidden = true; // found: nothing else to search for
    var pl = el('div', 'plate'), img = new Image(), many = legs.length > 1; img.alt = (j && j.airline) || ''; img.src = '/assets/flight/airlines/' + f.slice(0, 2) + '.png'; img.onerror = function () { pl.className = 'plate word'; pl.textContent = SF.name(f.slice(0, 2)); if (!pl.textContent) pl.remove(); }; pl.appendChild(img); c.appendChild(pl);
    if (many) {
      c.appendChild(el('h2', '', iso(f.slice(0, 2) + ' ' + f.slice(2))));
      c.appendChild(el('p', '', T(either ? 'Which one is yours?' : 'Which part of the flight?')));
      Promise.all(legs.map(function (l) { return Promise.all([airport(l[0]), airport(l[1])]); })).then(function (p) {
        legs.forEach(function (l, i) {
          if (!p[i] || !p[i][0] || !p[i][1]) return;
          var k = el('button', 'part' + (i === at ? ' on' : '')); k.type = 'button'; k.setAttribute('aria-pressed', i === at);
          k.appendChild(el('b', '', p[i][0][5] + ' ' + T('to') + ' ' + p[i][1][5]));
          k.appendChild(el('small', '', iso(l[0]) + ' ' + T('to') + ' ' + iso(l[1]) + (air && air.i === i && !air.n.ground && !aloft() ? ', ' + T('In the air now') : '')));
          k.onclick = function () { tapped = true; if (!touched) $('d').value = air && air.i === i ? air.day : dayName(0); marks(); part(i).then(function () { card(f, j); look(); }); };
          rows.appendChild(k);
        });
      });
      var rows = el('div', 'parts'); c.appendChild(rows);
    } else {
      c.appendChild(el('h2', '', a[5] + ' ' + T('to') + ' ' + b[5]));
      c.appendChild(el('p', '', iso(f.slice(0, 2) + ' ' + f.slice(2)) + ', ' + iso($('a').value) + ' ' + T('to') + ' ' + iso($('b').value)));
    }
    var x = !typedT && times(), n = aloft(), unit = /^en-US/.test(navigator.language || '') || LANG === 'en-GB' ? 'mile' : 'kilometer';
    if (x) {
      var two = el('div', 'clocks');
      [['Leaves', $('t').value, x.dep, a[4]], ['Lands', $('u').value, x.arr, b[4]]].forEach(function (y) {
        var e = el('div'); e.appendChild(el('small', '', T(y[0]))); e.appendChild(el('b', '', y[1]));
        e.appendChild(el('small', '', new Intl.DateTimeFormat(LANG, { timeZone: y[3], weekday: 'short', day: 'numeric', month: 'short' }).format(y[2]))); two.appendChild(e);
      });
      c.appendChild(two); c.appendChild(el('p', '', T('Times are local to each airport.')));
    }
    if (n) {
      var far = function (k) { return new Intl.NumberFormat(LANG, { style: 'unit', unit: unit, maximumFractionDigits: 0 }).format(unit === 'mile' ? k / 1.609344 : k); };
      c.appendChild(el('div', 'up', T('In the air now')));
      var bar = el('div', 'bar'), i = el('i'); i.style.width = Math.round(100 * n.done / Math.max(1, n.done + n.left)) + '%'; bar.appendChild(i); c.appendChild(bar);
      c.appendChild(el('p', '', T('{n} flown').replace('{n}', far(n.done)) + ', ' + T('{n} to go').replace('{n}', far(n.left))));
      if (n.gateAt) c.appendChild(el('p', '', T('Should land about {t}, local time').replace('{t}', new Intl.DateTimeFormat('en-GB', { timeZone: b[4], hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(Math.round(n.gateAt / 3e5) * 3e5))));
    }
    if (n && n.type && TYPES[n.type]) c.appendChild(el('p', '', T('Plane') + ': ' + TYPES[n.type]));
    if (!air && !tapped && j && j.now && !j.now.on && !j.now.ground) c.appendChild(el('p', '', T('This number is in the air on another route just now.')));
    // our list can be a season behind: the way out is always there
    var fix = el('button', 'alt', T('Not your route? Change it')); fix.type = 'button'; fix.onclick = function () { ask(f); }; c.appendChild(fix);
  }
  function part(i) {
    at = i; $('a').value = legs[i][0]; $('b').value = legs[i][1]; $('t').value = $('u').value = ''; typedT = false; lacking(false);
    return Promise.all([check('a'), check('b')]);
  }
  /* the times of the part and day chosen, if we have them: shown in the card. If not, that is said, and Track works all the same */
  function lacking(on) { $('none').hidden = !on; $('add').hidden = false; if (port.a && port.b) more(false); }
  function look() {
    var f = asked, day = $('d').value, i = at, my = ++turn, old = function () { return my !== turn || f !== asked || day !== $('d').value || i !== at; };
    if (!f || !day || !legs[i] || !port.a || !port.b || typedT || times()) return Promise.resolve();
    // the airline's day is the day the first part leaves: a later part can be under the day before
    return Promise.all([timetable(f, day), i ? timetable(f, dayBefore(day)) : null]).then(function (r) {
      if (old()) return;
      var all = [];
      r.forEach(function (j, k) {
        if (!j || j.status !== 'schedule') return;
        if (j.departTime && j.arriveTime && !(j.legs || []).some(function (l) { return l.fromCode === j.fromCode && l.toCode === j.toCode; })) all.push({ fromCode: j.fromCode, toCode: j.toCode, departTime: j.departTime, arriveTime: j.arriveTime, date: k ? dayBefore(day) : day });
        all = all.concat(j.legs || []);
      });
      all = all.filter(function (l) { return l.fromCode && l.toCode && l.departTime && l.arriveTime; });
      var hit = all.filter(function (l) { return l.date === day && pair([l.fromCode, l.toCode]); })[0];
      // the airline's own answer for that day beats the free list, which can be out of date
      var other = all.filter(function (l) { return l.date === day && !legs.some(function (x) { return x[0] === l.fromCode && x[1] === l.toCode; }); });
      if (!hit && other.length && !tapped && !(chose && chose.f === f)) { legs = other.map(function (l) { return [l.fromCode, l.toCode]; }); either = false; air = null; return part(0).then(function () { card(f, info); return look(); }); }
      if (hit) {
        // the plane up there now can't be the one that leaves tonight: it left the day before
        if (!touched && air && air.i === i && !air.n.ground && air.day === day && moment(day, hit.departTime, port.a[4]) > Date.now() + 30 * MIN) { air.day = dayBefore(day); $('d').value = air.day; marks(); card(f, info); return look(); }
        $('t').value = hit.departTime; $('u').value = hit.arriveTime;
      }
      card(f, info); lacking(!hit);
    });
  }

  function free(path) { return fetch('https://api.adsbdb.com/v0/' + path, { referrerPolicy: 'no-referrer' }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  /* the airline's times on that date, when somebody in the app has already looked them up. The website never spends a paid
     lookup itself (Oliver, 26 Dec 2026); the server holds to that too */
  var days = {};
  function timetable(f, day) {
    var k = f + '|' + day;
    if (days[k]) return days[k];
    var key = 'sb_publishable_uOxstpHWaiYEhRUnmKY4hg_o_30iq0U';
    return days[k] = fetch(SB + 'flight-status?mode=schedule&free=1&flight=' + f + '&date=' + day, { headers: { apikey: key, Authorization: 'Bearer ' + key } })
      .then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }).then(function (j) { if (!j) delete days[k]; return j; });
  }
  function more(on) { $('more').hidden = !on; }
  /* A number nobody knows, or one that flies somewhere else now: the two things everybody knows are asked, from and to, as cities
     (Oliver, 28 Dec 2026: "it shouldn't require a degree"). The airline and today are filled in; no airport codes, no times */
  var asking = '';
  function ask(f) {
    asking = f; legs = []; air = null; port.a = port.b = null; $('a').value = $('b').value = $('t').value = $('u').value = ''; $('none').hidden = true; more(false); say('');
    ends.ca = ends.cb = null; ['ca', 'cb', 'cah', 'cbh', 'cas', 'cbs', 'nums'].forEach(function (i) { if (i.length === 2) $(i).value = ''; else $(i).textContent = ''; });
    var c = $('card'), pl = el('div', 'plate'), img = new Image(); c.textContent = '';
    img.alt = ''; img.src = '/assets/flight/airlines/' + f.slice(0, 2) + '.png'; img.onerror = function () { pl.className = 'plate word'; pl.textContent = SF.name(f.slice(0, 2)); if (!pl.textContent) pl.remove(); }; pl.appendChild(img); c.appendChild(pl);
    c.appendChild(el('h2', '', iso(f.slice(0, 2) + ' ' + f.slice(2)))); c.appendChild(el('p', '', T('Where does it fly? Type the two cities and we follow it from there.')));
    c.hidden = false; $('city').hidden = true; $('bycity').hidden = false; $('when').hidden = false;
  }
  /* the two cities chosen for that number. A city with several airports: the ones this airline flies between, else the busiest */
  function asked2() {
    var f = asking, a = ends.ca, b = ends.cb, out = $('nums'); out.textContent = '';
    if (!f || !a || !b) return Promise.resolve();
    if (a.some(function (x) { return b.indexOf(x) >= 0; })) { out.appendChild(el('p', 'note', T('Pick two different places.'))); return Promise.resolve(); }
    return Promise.all(a.map(function (x) { return a.length * b.length > 1 ? get('/assets/flight/routes/' + x.slice(0, 2) + '.json') : null; })).then(function (d) {
      if (asking !== f || ends.ca !== a || ends.cb !== b) return;
      var best = null, top = -1;
      a.forEach(function (x, i) { b.forEach(function (y) { var l = ((d[i] && d[i][x] && d[i][x][y]) || '').split(' ').filter(Boolean), own = l.filter(function (n) { return n.slice(0, 2) === f.slice(0, 2); }).length, n = own * 1000 + l.length; if (n > top) { top = n; best = [x, y]; } }); });
      asking = ''; $('city').hidden = false; $('bycity').hidden = true; legs = [best]; either = false; tapped = true;
      return plane(f, info).then(function (got) {
        if (asked !== f) return;
        air = got; if (!touched && air && !air.n.ground) { $('d').value = air.day; marks(); }
        return part(0).then(function () { card(f, info); return look(); });
      });
    });
  }

  // codes several airlines share: the one people mean (the same list as supabase/functions/plane-position)
  var MAIN = { "4C": "ARE", "4Y": "OCN", "5Y": "GTI", "7C": "JJA", "7G": "SFJ", "AD": "AZU", "AF": "AFR", "AZ": "ITY", "B8": "ERT", "BF": "FBU", "BX": "ABL", "CA": "CCA", "CV": "CLX", "D7": "XAX", "D8": "NSZ", "EC": "EJU", "FY": "FFM", "G3": "GLO", "GF": "GFA", "GL": "GRL", "GR": "AUR", "J9": "JZR", "JJ": "TAM", "JX": "SJX", "LH": "DLH", "LX": "SWR", "MH": "MAS", "MM": "APJ", "MS": "MSR", "MX": "MXY", "NZ": "ANZ", "OB": "BOV", "OD": "MXD", "OZ": "AAR", "PC": "PGT", "PK": "PIA", "PO": "PAC", "QF": "QFA", "QG": "CTV", "QS": "TVS", "SA": "SAA", "SN": "BEL", "SQ": "SIA", "SU": "AFL", "TB": "TUB", "TH": "RMY", "TN": "THT", "TO": "TVF", "TR": "TGW", "TW": "TWB", "VJ": "VJC", "W6": "WZZ", "WK": "EDW", "WY": "OMA", "X3": "TUI", "YP": "APZ", "Z2": "APG", "ZE": "ESR" };
  function lookup(f) {
    var way = function (j) { var r = j && j.response && j.response.flightroute; return r && r.origin && r.destination ? [r.origin.iata_code, r.destination.iata_code] : null; };
    return free('callsign/' + f).then(function (j) {
      if (way(j)) return j;
      // short numbers (QF1, EK4) are only known the airline's long way: QFA1, UAE4
      var main = MAIN[f.slice(0, 2)];
      if (main) return free('callsign/' + main + f.slice(2));
      return free('airline/' + f.slice(0, 2)).then(function (d) {
        var l = d && Array.isArray(d.response) ? d.response.filter(function (x) { return x.iata === f.slice(0, 2) && x.icao; }) : [];
        return l.length ? free('callsign/' + l[0].icao + f.slice(2)) : null;
      });
    }).then(way);
  }
  // chosen between two cities: that part of the flight is the one shown (BA15 also goes on to Sydney)
  var asked = '', routes = {}, chose = null, info = null, busy = Promise.resolve();
  function route() {
    var f = flightNo();
    if (!f) return Promise.resolve();
    if (f === asked) return busy; // still looking: Track waits for it
    asked = f; asking = ''; $('city').hidden = false; $('bycity').hidden = true; $('t').value = $('u').value = ''; typedT = tapped = false; legs = []; either = false; at = 0; air = info = null; port.a = port.b = null;
    $('card').hidden = $('none').hidden = $('more').hidden = true; say('Finding your flight…');
    // our own list first (every number we know, one small file for each airline), then the free lookup, then what is heard in the air
    return busy = Promise.all([number(f), trips(f)]).then(function (x) {
      if (x[1].length || (x[0] && x[0].from && x[0].to)) return x;
      return (routes[f] = routes[f] || lookup(f)).then(function (r) { if (!r) delete routes[f]; return [x[0], x[1], r]; });
    }).then(function (all) {
      if (asked !== f) return;
      info = all[0]; $('when').hidden = false;
      var o = info && info.from ? info.from.code : all[2] && all[2][0], d = info && info.to ? info.to.code : all[2] && all[2][1], sure = !!(info && info.now && info.now.on);
      if (chose && chose.f === f) { o = chose.a; d = chose.b; sure = true; }
      var way = SF.ways(all[1], o, d, sure); legs = way.legs; either = way.either;
      if (!legs.length) { ask(f); return; }
      return plane(f, info).then(function (got) {
        if (asked !== f) return;
        air = got;
        // the part somebody picked between two cities, else the one it is flying now, else the first
        legs.forEach(function (l, i) { if (chose && chose.f === f && l[0] === o) at = i; });
        if (air && !air.n.ground && !(chose && chose.f === f)) at = air.i;
        // the plane up there now may have left yesterday: the day it left is filled in, unless one was chosen
        if (!touched && air && air.i === at && !air.n.ground) { $('d').value = air.day; marks(); }
        return part(at).then(function () { if (asked !== f) return; say(''); if (!port.a || !port.b) { ask(f); return; } card(f, info); return look(); });
      });
    });
  }

  /* Search by city (Oliver, 26 Dec 2026): the flight numbers on a route from a free public list (scripts/build_flight_routes.py).
     No lookup is spent; tapping a number is the same as typing it */
  var cities = null, ends = { ca: null, cb: null };
  var plain = function (x) { return x.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  function places(q) {
    return (cities = cities || get('/assets/flight/cities.json').then(function (d) { if (!d) cities = null; return d || []; })).then(function (l) {
      var rank = function (c) { return c[0].toLowerCase() === q ? 0 : plain(c[1]).indexOf(q) === 0 ? 1 : (' ' + plain(c[1] + ' ' + c[2])).indexOf(' ' + q) >= 0 ? 2 : 9; };
      var hits = l.map(function (c, i) { return [rank(c), i, c, [c[0]]]; }).filter(function (x) { return x[0] < 9; }).sort(function (x, y) { return x[0] - y[0] || x[1] - y[1]; });
      // a city with several airports: all of them together first (London is Heathrow, Gatwick, Stansted, Luton and City)
      var top = hits[0], town = top && top[0] === 1 ? hits.filter(function (x) { return x[2][1] === top[2][1] && x[2][3] === top[2][3]; }) : [];
      if (town.length > 1) hits.unshift([0, 0, [town.map(function (x) { return x[2][0]; }).join(' '), top[2][1], T('Any airport')], town.map(function (x) { return x[2][0]; })]);
      return hits.slice(0, 6);
    });
  }
  function pick(id, x) {
    ends[id] = x[3]; $(id).value = x[2][1]; $(id + 'h').textContent = x[3].length > 1 ? x[2][2] : x[2][0]; $(id + 's').textContent = '';
    if (id === 'ca' && !ends.cb) $('cb').focus();
    return asking ? asked2() : onRoute();
  }
  function suggest(id) {
    var q = plain($(id).value.trim()), box = $(id + 's'); box.textContent = '';
    if (q.length < 2) return;
    places(q).then(function (hits) {
      if (plain($(id).value.trim()) !== q || ends[id]) return;
      box.textContent = '';
      hits.forEach(function (x) {
        var c = x[2], b = el('button', 'leg'); b.type = 'button'; b.appendChild(el('b', '', c[1])); b.appendChild(el('small', '', x[3].length > 1 ? c[2] : iso(c[0]) + ', ' + c[2]));
        b.onclick = function () { pick(id, x); };
        box.appendChild(b);
      });
      if (!hits.length && q.length > 2) box.appendChild(el('p', 'note', T('Not found. Try the English name of the city, or the airport\u2019s three letters.')));
    });
  }
  /* Track pressed with a city typed and none tapped: the first suggestion is the one meant */
  function settle() {
    return ['ca', 'cb'].reduce(function (was, id) {
      return was.then(function () { var q = plain($(id).value.trim()); if (!asking || ends[id] || q.length < 2) return; return places(q).then(function (h) { return h[0] && pick(id, h[0]); }); });
    }, Promise.resolve());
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
  function link(x) { return x.n ? '/flight/?n=' + x.f + '&a=' + x.a + '&b=' + x.b + '&d=' + x.d : '/flight/?f=' + x.f + '&a=' + x.a + '&b=' + x.b + '&t=' + Math.round(x.t / MIN).toString(36) + '&u=' + Math.round(x.u / MIN).toString(36) + '&w=' + (x.w === 1 ? 1 : 2) + (x.e ? '&e=1' : ''); }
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
      b.textContent = x.p + ' ' + T('to') + ' ' + x.q; sm.textContent = x.f.slice(0, 2) + ' ' + x.f.slice(2) + ', ' + new Intl.DateTimeFormat(LANG, { timeZone: x.z, weekday: 'short', day: 'numeric', month: 'short', hour: x.e || x.n ? undefined : '2-digit', minute: x.e || x.n ? undefined : '2-digit' }).format(x.t);
      s.appendChild(b); s.appendChild(sm); a.appendChild(pl); a.appendChild(s);
      del.type = 'button'; del.textContent = '×'; del.setAttribute('aria-label', T('Remove') + ' ' + x.f); del.onclick = function () { keep(saved().filter(function (y) { return !same(x, y); })); list(); };
      row.appendChild(a); row.appendChild(del); $('list').appendChild(row);
    });
  }

  $('form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = flightNo();
    if (!f) { unread(); $('f').focus(); return; }
    if (!asking) say('Finding your flight…');
    route().then(settle).then(function () { return Promise.all([check('a'), check('b')]); }).then(look).then(function () {
      say('');
      if (!port.a || !port.b) { if (!asking) ask(f); $(ends.ca ? 'cb' : 'ca').focus(); return; }
      if (!$('d').value) { say('Add the date and both times from your booking.', true); $('d').focus(); return; }
      // no times: the route is enough. The page shows it on the map, and the plane as soon as it is heard (Oliver, 28 Dec 2026)
      if (!$('t').value && !$('u').value) {
        var noon = moment($('d').value, '12:00', port.a[4]);
        var bare = { n: 1, f: f, a: $('a').value.trim().toUpperCase(), b: $('b').value.trim().toUpperCase(), d: $('d').value, t: noon, u: noon + 36 * 36e5, p: port.a[5], q: port.b[5], z: port.a[4] };
        keep([bare].concat(saved().filter(function (y) { return !(y.f === f && y.a === bare.a && (y.e || same(y, bare))); }))); location.href = link(bare); return;
      }
      var miss = ['t', 'u'].filter(function (i) { return !$(i).value; })[0];
      if (miss) { more(true); say('Add the date and both times from your booking.', true); $(miss).focus(); return; }
      var x = times();
      if (!x) { say("Those times don't fit this route. Check them with your booking.", true); return; }
      var one = { f: f, a: $('a').value.trim().toUpperCase(), b: $('b').value.trim().toUpperCase(), t: x.dep, u: x.arr, p: port.a[5], q: port.b[5], z: port.a[4] };
      var was = saved().filter(function (y) { return same(y, one); })[0];
      one.w = was ? was.w : live(one) ? 2 : 1;
      keep([one].concat(saved().filter(function (y) { return !same(y, one); })));
      location.href = link(one);
    });
  });
  /* not a flight number: only the digits, or a name we don't know. The search by city opens, so there is always a way on */
  function unread() {
    var digits = /^[\s#]*\d{1,4}\s*$/.test($('f').value);
    say(digits ? 'Add the airline too, like BA 117 or Qantas 2.' : "That flight number doesn't look right. Try one like BA 117.", true);
    if ($('f').value.trim()) { $('bycity').hidden = false; $('city').setAttribute('aria-expanded', true); }
  }
  $('add').onclick = function () { $('add').hidden = true; more(true); $('t').focus(); };
  $('city').onclick = function () { var on = $('bycity').hidden; $('bycity').hidden = !on; $('city').setAttribute('aria-expanded', on); if (on) $('ca').focus(); };
  ['ca', 'cb'].forEach(function (i) { $(i).addEventListener('input', function () { ends[i] = null; $('nums').textContent = ''; $(i + 'h').textContent = ''; suggest(i); }); $(i).addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); var b = $(i + 's').querySelector('button'); if (b) b.click(); else if (asking && ends.ca && ends.cb) $('form').requestSubmit(); } }); });
  $('f').addEventListener('change', route);
  // no need to press anything: half a second after the last letter the flight shows by itself
  var wait = 0;
  $('f').addEventListener('input', function () {
    clearTimeout(wait);
    if (flightNo() !== asked) { say(''); $('card').hidden = $('none').hidden = $('more').hidden = true; asked = asking = ''; $('city').hidden = false; $('a').value = $('b').value = ''; port.a = port.b = null; if (!touched) { $('d').value = dayName(0); marks(); } }
    if (flightNo()) wait = setTimeout(route, 500);
  });
  document.querySelectorAll('.day').forEach(function (b, i) { b.onclick = function () { $('d').value = dayName(i); $('d').dispatchEvent(new Event('change')); }; });
  ['t', 'u'].forEach(function (i) { $(i).addEventListener('input', function () { typedT = true; preview(); }); });
  // another day: its own times
  $('d').addEventListener('change', function () { touched = true; marks(); $('t').value = $('u').value = ''; typedT = false; if (asked && legs.length && port.a && port.b) { lacking(false); card(asked, info); look(); } });
  $('d').value = dayName(0); marks();
  (CODES.indexOf(LANG) < 0 ? Promise.resolve() : get('/assets/flight/words.json?v=15').then(function (d) {
    W = (d && d[LANG]) || {}; document.documentElement.lang = LANG; if (LANG === 'ar' || LANG === 'fa') document.documentElement.dir = 'rtl';
    document.title = T('Track a flight') + ' · StayOdds'; document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = T(e.textContent.trim()); });
  })).then(function () {
    list();
    var n = new URLSearchParams(location.search).get('n'); // from the box on the home page
    // Track was already pressed there, so don't ask for it twice (a link from anywhere else only fills the box in)
    var ours = false; try { ours = new URL(document.referrer).origin === location.origin; } catch (e) {}
    if (n && ours && !(performance.getEntriesByType && (performance.getEntriesByType('navigation')[0] || {}).type !== 'navigate')) history.replaceState(null, '', location.pathname);
    if (n) { $('f').value = n.slice(0, 40); if (flightNo()) { if (ours && !location.search) $('form').requestSubmit(); else route(); } else unread(); }
  });
  window.addEventListener('pageshow', function (e) { if (e.persisted) list(); });
})();
