/* stayodds.com/flight/?f=BA117&a=LHR&b=JFK&t=<leaves>&u=<lands>[&h=<hotel>]
   A flight someone shared from the StayOdds app. The timetable is inside the link (minutes since 1970, base 36), so the
   page works with nothing stored anywhere. On the day it asks the same live service as the app, at the same moments,
   so opening the page never uses more lookups than the app does. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var q = new URLSearchParams(location.search), MIN = 60000, HOUR = 3600000;
  var fl = (q.get('f') || '').toUpperCase(), A = (q.get('a') || '').toUpperCase(), B = (q.get('b') || '').toUpperCase();
  var hotel = /^[a-z0-9-]{3,90}$/.test(q.get('h') || '') ? q.get('h') : '';
  var t36 = function (v) { return /^[a-z0-9]{5,6}$/.test(v || '') ? parseInt(v, 36) * MIN : NaN; };
  var dep0 = t36(q.get('t')), arr0 = t36(q.get('u'));
  // typed in at /flight-tracker/: w=2 is live, with four looks instead of eight; w=1 (past that browser's two live
  // flights a month) keeps to the timetable and never asks the live service
  var typed = q.get('w') === '1', few = q.get('w') === '2';
  // e=1: found on the website while it was in the air. Nobody told us when it left, so that is never shown, and the landing
  // time comes from the plane itself
  var est = q.get('e') === '1';
  // ?n=QF1&a=SYD&b=SIN[&d=2026-12-29]: found on the website, and nobody could tell the times for free. The route is enough to
  // follow it: the map, the way it flies, and the plane itself as soon as it is heard (Oliver, 28 Dec 2026). The number is under
  // n and not f, as f opens the app, and the app needs the times. No day: today's
  var bare = !!q.get('n') && !q.get('f'), day = /^\d{4}-\d{2}-\d{2}$/.test(q.get('d') || '') ? q.get('d') : '', gate = false;
  if (bare) fl = q.get('n').toUpperCase();
  if (!q.get('f') && !bare) { location.replace('/flight-tracker/'); return; }
  var okFlight = /^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(fl);
  // the page's own words (assets/flight/words.json), in the language chosen on the website, else the phone's
  var CODES = ['es', 'pt-BR', 'fr', 'de', 'it', 'ar', 'ja', 'id', 'fa', 'zh-Hans', 'ko'], LANG = '', W = {};
  try { LANG = localStorage.getItem('stayodds-lang') || ''; } catch (e) {}
  if (!LANG) { var n0 = (navigator.language || 'en').toLowerCase().replace(/^in\b/, 'id'); LANG = CODES.filter(function (c) { return c.slice(0, 2).toLowerCase() === n0.slice(0, 2); })[0] || 'en-GB'; }
  if (LANG === 'en') LANG = 'en-GB';
  var T = function (k) { return W[k] || k; };
  function words() {
    if (CODES.indexOf(LANG) < 0) return Promise.resolve();
    return get('/assets/flight/words.json?v=16').then(function (d) {
      W = (d && d[LANG]) || {};
      document.documentElement.lang = LANG; if (LANG === 'ar' || LANG === 'fa') document.documentElement.dir = 'rtl';
      document.title = T(document.title);
      document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = T(e.textContent.trim()); });
    });
  }
  function get(u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function bad() {
    words().then(function () { $('bad').hidden = false; });
    // still a place worth flying to, with its credit under the words
    var img = new Image(), c = $('credit'), l = document.createElement('a'); img.onload = function () {
      $('photo').style.backgroundImage = 'url(' + img.src + ')'; $('photo').classList.add('on'); sky = img; tint();
      l.href = 'https://commons.wikimedia.org/wiki/File:Santorini_Oia.jpg'; l.target = '_blank'; l.rel = 'noopener'; l.textContent = 'Wikimedia Commons';
      c.textContent = 'Santorini, Danbu14, CC BY-SA 3.0 '; c.appendChild(l); c.style.marginTop = '18px'; $('bad').after(c); c.hidden = false;
    }; img.src = '/assets/flight/places/GR.webp';
  }
  if (!okFlight || !/^[A-Z]{3}$/.test(A) || !/^[A-Z]{3}$/.test(B) || (!bare && (!(arr0 > dep0) || arr0 - dep0 > 30 * HOUR))) return bad();
  var URL_BASE = 'https://yfupehkygkkccybefuam.supabase.co/functions/v1/flight-status', KEY = 'sb_publishable_uOxstpHWaiYEhRUnmKY4hg_o_30iq0U';
  var HERE = Intl.DateTimeFormat().resolvedOptions().timeZone;
  var fmt = function (ms, zone, o) { o.timeZone = zone; return new Intl.DateTimeFormat(LANG, o).format(ms); };
  var clock = function (ms, zone) { return new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(ms); };
  var iso = function (ms, zone) { return new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(ms); };
  var hhmm = function (s) { return s && s.length >= 16 ? s.slice(11, 16) : null; };
  var mins = function (c) { var m = /^(\d{1,2}):(\d{2})/.exec(c || ''); return m ? +m[1] * 60 + +m[2] : null; };
  var gap = function (to, from) { if (to == null || from == null) return 0; var d = to - from; return d > 720 ? d - 1440 : d < -720 ? d + 1440 : d; };
  // the live gap between two "2026-12-25T14:05" strings from the same airport
  var stamp = function (s) { return s && s.length >= 16 ? Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10), +s.slice(11, 13), +s.slice(14, 16)) / MIN : null; };

  var a, b, date, live = null, seen = null, KEYS;

  /* the landing time the traveller read off the plane's own screen. The app sends it when the phone has internet
     (flight-share, under this link's own code k); a link sent again from the plane carries it itself (l = lands, m = read at) */
  var note = null, noteAsked = 0, K = /^[a-z0-9]{12}$/.test(q.get('k') || '') ? q.get('k') : '';
  if (t36(q.get('l')) && t36(q.get('m'))) note = { land: t36(q.get('l')), at: t36(q.get('m')) };
  function askNote() {
    var n = Date.now();
    if (!K || document.hidden || n < dep0 - HOUR || n > arr0 + 12 * HOUR || n - noteAsked < 3 * MIN) return;
    noteAsked = n;
    get(URL_BASE.replace('flight-status', 'flight-share') + '?k=' + K).then(function (x) {
      if (x && x.status === 'set' && (!note || x.at > note.at)) { note = x; draw(); }
    });
  }
  function noteNow() { return note && note.land && Math.abs(note.land - arr0) < 24 * HOUR && note.land > dep0 && !(live && seen && seen.at > note.at) ? note : null; }

  /* the app's rule for new times (lib/flightStatus.ts applyLiveTimes) */
  function now() {
    var o = now0(), x = noteNow();
    if (x && !o.cancelled && !o.landed && Date.now() >= dep0) { o.arr = x.land; o.arrLate = Math.round((x.land - arr0) / MIN); o.off = true; o.told = x.at; }
    return o;
  }
  function now0() {
    var o = { dep: dep0, arr: arr0, late: 0, arrLate: 0, off: false, landed: false, cancelled: false, diverted: false };
    var l = live;
    if (!l) return o;
    o.cancelled = l.flightStatus === 'cancelled'; o.diverted = l.flightStatus === 'diverted'; o.landed = l.flightStatus === 'landed';
    if (o.cancelled) return o;
    o.off = !!l.depart.runway || l.flightStatus === 'active' || o.landed;
    var act = stamp(l.depart.actual), sch = stamp(l.depart.scheduled);
    var al = act != null && sch != null ? Math.round(act - sch) : null;
    var d = al != null ? (al >= 5 ? al : 0) : l.depart.delay >= 5 ? Math.round(l.depart.delay) : 0;
    var none = l.arrive.delay == null && (!l.arrive.estimated || l.arrive.estimated === l.arrive.scheduled);
    var ad = l.arrive.delay >= 5 ? Math.round(l.arrive.delay) : none && d >= 15 ? d : 0;
    var dSch = mins(hhmm(l.depart.scheduled)), aSch = mins(hhmm(l.arrive.scheduled)), aEst = mins(hhmm(l.arrive.estimated));
    var dTo = mins(hhmm(l.depart.actual));
    if (dTo == null) dTo = d ? (mins(hhmm(l.depart.estimated)) != null ? mins(hhmm(l.depart.estimated)) : dSch != null ? (dSch + d) % 1440 : null) : dSch;
    o.dep = dep0 + gap(dTo, mins(clock(dep0, a[4]))) * MIN; o.late = d;
    var aTo = aSch;
    if (ad || (aEst != null && aSch != null && aEst !== aSch)) aTo = aEst != null ? aEst : aSch != null ? (aSch + ad) % 1440 : null;
    if (!o.landed && aSch != null && d >= 15 && l.arrive.by !== 'plane') { // (a time from the plane itself needs no floor)
      var floor = Math.max(0, d - 20);
      if (floor > gap(aTo, aSch)) aTo = (aSch + floor) % 1440;
    }
    o.arr = arr0 + gap(aTo, mins(clock(arr0, b[4]))) * MIN;
    o.arrLate = gap(aTo, aSch);
    return o;
  }

  /* when to ask, the same looks as the app: from 8 h before, around the gate, take-off, half way, and landing */
  function look(o) {
    var n = Date.now(), toGo = o.dep - n, toLand = o.arr - n, part = (n - o.dep) / Math.max(1, o.arr - o.dep);
    if (toGo > 8 * HOUR || toLand <= -60 * MIN) return null;
    if (toLand <= 10 * MIN) return 'E';
    // in the air our server looks for the plane itself, free, so it is asked all the way (the paid looks are its own business)
    if (part >= .4 && part <= .6) return 'M';
    return toGo > 2 * HOUR ? 'A' : toGo > 90 * MIN ? 'B' : toGo > 45 * MIN ? 'C' : toGo > 0 ? 'G' : toGo > -15 * MIN ? 'H' : 'D';
  }
  var asking = false, held = [];
  function ask() {
    var o = now(), w = look(o);
    if (bare || typed || est || !w || asking || document.hidden) return;
    var toAir = Date.now() >= o.dep, order = 'ABCGHDME', old = seen && Date.now() - seen.at >= 10 * MIN;
    var again = old && ((w === 'G' && !(live && live.depart.gate)) || ((w === 'H' || w === 'D') && !o.off) || (w === 'E' && !o.landed) || (toAir && !o.landed) || !!(live && live.airports));
    if (seen && order.indexOf(seen.w) >= order.indexOf(w) && !again) return;
    asking = true;
    fetch(URL_BASE + '?flight=' + fl + '&date=' + date + '&departUtc=' + encodeURIComponent(new Date(dep0).toISOString()) + '&arriveUtc=' + encodeURIComponent(new Date(arr0).toISOString()) + '&from=' + A + '&to=' + B, { headers: { apikey: KEY, Authorization: 'Bearer ' + KEY } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j) return;
        held = j.holds || [];
        if (j.status === 'live' && j.depart && j.arrive) live = j;
        seen = { at: Date.now(), w: w, data: live };
        try { localStorage.setItem(KEYS, JSON.stringify(seen)); } catch (e) {}
        draw();
      })
      .catch(function () {})
      .then(function () { asking = false; });
  }

  /* where the plane really is, free, from adsb.lol through our own server (plane-position): every five minutes in the air */
  var real = null, realAsked = 0, asking2 = false, missed = 0;
  function findPlane() {
    if (bare) return seek();
    var o = now(), n = Date.now();
    // landed: one look, for the plane and the way it came. Not heard for a while: asked a little sooner
    if (document.hidden || o.cancelled || (o.landed && (real || realAsked)) || n < o.dep - 5 * MIN || n > o.arr + 90 * MIN || n - realAsked < (missed && missed < 4 ? 1.5 : real && n - real.at > 6 * MIN ? 2 : 5) * MIN) return;
    realAsked = n; asking2 = true;
    get(URL_BASE.replace('flight-status', 'plane-position') + '?flight=' + fl + '&ax=' + a[0] + '&ay=' + a[1] + '&bx=' + b[0] + '&by=' + b[1]).then(function (p) {
      asking2 = false;
      var ok = p && p.status === 'live';
      // a receiver often loses a low plane for a few minutes: ask again soon, a few times
      missed = ok ? 0 : missed + 1;
      if (ok && !(real && real.at > p.at)) { real = p; overCode(); try { localStorage.setItem(KEYS.replace('so-flight-', 'so-flight-plane-'), JSON.stringify({ at: Date.now(), data: p })); } catch (e) {} }
      draw();
    });
  }
  /* no times (bare): the plane is asked for by itself, then the day's times once more, as somebody in the app may have looked them
     up by now. The plane, once heard, says when it left and about when it lands (est), and the page goes on as with any other */
  function noon(d) { return moment(d, '12:00', a[4]); }
  function fits(p) {
    var left = p.at - (C0().distKm({ lat: a[0], lng: a[1] }, p) / 850 + .25) * HOUR;
    // the number flies every day: only the plane that left on the day asked for, give or take a late night
    return !q.get('d') || Math.abs(left - noon(day)) < 16 * HOUR ? left : null;
  }
  function dayLine() { put('day', fmt(day ? noon(day) : dep0, a[4], { weekday: 'long', day: 'numeric', month: 'long' })); }
  function C0() { return window.SOFlight; }
  function heard(p) {
    var left = fits(p); if (left == null) return;
    if (p.ground && C0().distKm({ lat: a[0], lng: a[1] }, p) < 12) { gate = true; return; }
    real = p; overCode(); est = true; bare = false; dep0 = left; if (!q.get('d')) { day = iso(left, a[4]); dayLine(); } arr0 = p.at + (p.ground ? 0 : C0().distKm(p, { lat: b[0], lng: b[1] }) / 850 + .3) * HOUR;
  }
  function seek() {
    var n = Date.now(), start = noon(day) - 12 * HOUR;
    if (document.hidden || asking2 || n - realAsked < (missed < 4 ? 1.5 : 5) * MIN) return;
    var first = !realAsked, air = n > start - 3 * HOUR && n < start + 48 * HOUR;
    if (!first && !air) return;
    realAsked = n; asking2 = true;
    (air ? get(URL_BASE.replace('flight-status', 'plane-position') + '?flight=' + fl + '&ax=' + a[0] + '&ay=' + a[1] + '&bx=' + b[0] + '&by=' + b[1]) : Promise.resolve(null)).then(function (p) {
      missed++;
      if (p && p.status === 'live' && n - p.at < 3 * HOUR) { gate = false; heard(p); }
      if (!bare || !first) return;
      return fetch(URL_BASE + '?mode=schedule&free=1&flight=' + fl + '&date=' + day, { headers: { apikey: KEY, Authorization: 'Bearer ' + KEY } }).then(function (r) { return r.ok ? r.json() : null; }).then(timed);
    }).catch(function () {}).then(function () { asking2 = false; draw(); if (!bare) { ask(); findPlane(); } });
  }
  function timed(j) {
    var l = j && j.status === 'schedule' ? (j.legs || []).concat(j.departTime ? [{ fromCode: j.fromCode, toCode: j.toCode, departTime: j.departTime, arriveTime: j.arriveTime, date: day }] : []).filter(function (x) { return x.fromCode === A && x.toCode === B && x.date === day && x.departTime && x.arriveTime; })[0] : null;
    if (!l) return;
    // the landing day: the first on which the flight is long enough for the distance (as in find.js)
    var d = moment(day, l.departTime, a[4]), far = C0().distKm({ lat: a[0], lng: a[1] }, { lat: b[0], lng: b[1] });
    for (var i = -1; i <= 2; i++) {
      var u = moment(new Date(Date.parse(day + 'T12:00:00Z') + i * 864e5).toISOString().slice(0, 10), l.arriveTime, b[4]), m = (u - d) / MIN;
      if (m >= Math.max(15, far / 1150 * 60)) { if (m <= far / 480 * 60 + 150) { dep0 = d; arr0 = u; bare = false; real = null; realAsked = 0; missed = 0; opens(); } return; }
    }
  }
  /* a clock time at an airport, as a moment (as in find.js) */
  function moment(day, time, zone) {
    var want = Date.parse(day + 'T' + time + ':00Z'), ms = want;
    for (var i = 0; i < 3; i++) ms += want - Date.parse(iso(ms, zone) + 'T' + clock(ms, zone) + ':00Z');
    return ms;
  }
  /* country outlines, to say what the plane is over: fetched once, only when a plane is really heard */
  var overAsked = false;
  function overCode() {
    if (overAsked) return; overAsked = true;
    var s = document.createElement('script'); s.src = '/assets/flight/over.js?v=1'; s.onload = function () { draw(); }; document.head.appendChild(s);
  }
  var lands = null; try { lands = new Intl.DisplayNames([LANG], { type: 'region' }); } catch (e) {}
  function land(c) { try { return lands ? lands.of(c) : c; } catch (e) { return c; } }
  function flag(c) { return String.fromCodePoint(c.charCodeAt(0) + 127397, c.charCodeAt(1) + 127397); }
  /* { flag, name } of the country or sea under a place, or null until the outlines are here */
  function under(p) {
    var O = window.SOOver; if (!O || !p) return null;
    var o = O.planeOver(p.lat, p.lng);
    return { flag: o.iso ? flag(o.iso) : '🌊', name: LANG.slice(0, 2) === 'en' ? O.placeName(p, T, land) : o.iso ? land(o.iso) : T(o.sea) };
  }
  /* everything the plane sends (Oliver, 27 Dec 2026: "data rich but beautiful"). What it does not send has no box */
  var factsKey = '';
  function facts(s) {
    var O = window.SOOver, box = $('facts'), r = real, age = r ? s.n - r.at : 0, u = s.pos && under(s.pos);
    // nobody has heard it for a while (low and circling, or out at sea): what it last sent stays, with how old it is. It all
    // vanished from the page while QF2 waited to land (Oliver, 27 Dec 2026). Once landed: the plane and the way it came
    var p = s.pos || (r && !s.o.cancelled && (s.up || s.down) && age < 3 * HOUR ? r : null), old = !!p && !s.pos && !s.down, flying = !!p && !s.down && !r.ground;
    $('overnow').hidden = !u; if (u) put('overnow', u.flag + ' ' + T('Over {place} now').replace('{place}', u.name));
    box.hidden = $('figs').hidden = !p || !O; if (box.hidden) return;
    var key = r.at + '|' + (r.profile || []).length + '|' + flying + '|' + (old ? Math.round(age / MIN) : 0); if (key === factsKey) return; factsKey = key;
    var N = function (v, st) { return new Intl.NumberFormat(LANG).format(Math.round(v / st) * st); }, F = /-US$/i.test(navigator.language || '');
    var L = function (x) { return '\u2066' + x + '\u2069'; }; // a figure and its unit stay together, minus first, in Arabic and Farsi
    var high = function (m) { return L(MILES ? N(m * 3.28084, 100) + ' ft' : N(m, 100) + ' m'); }, fast = function (k) { return L(MILES ? N(k / 1.609344, 1) + ' mph' : N(k, 1) + ' km/h'); };
    var up = r.climbM || 0, moving = Math.abs(up) >= 90, list = [];
    if (flying && r.altM) list.push(['Height', high(r.altM), moving ? T(up > 0 ? 'Climbing {n} a minute' : 'Coming down {n} a minute').replace('{n}', MILES ? N(Math.abs(up) * 3.28084, 100) + ' ft' : N(Math.abs(up), 10) + ' m') + (r.aimM && Math.abs(r.aimM - r.altM) > 250 && (up > 0) === (r.aimM > r.altM) ? ', ' + T('to {h}').replace('{h}', high(r.aimM)) : '') : r.climbM == null ? '' : T('Flying level')]);
    if (flying && r.kmh) list.push(['Speed', fast(r.kmh), r.airKmh ? T('{s} through the air').replace('{s}', fast(r.airKmh)) : '']);
    if (flying && r.windKmh != null && r.windFrom != null && r.track != null) { var w = O.windOnNose(r.windFrom, r.windKmh, r.track); list.push(['Wind', fast(r.windKmh), Math.abs(w) < 15 ? T('From the side') : T(w > 0 ? 'Slowing it down by {s}' : 'Pushing it along by {s}').replace('{s}', fast(Math.abs(w)))]); }
    if (flying && r.outC != null) { var f = L(Math.round(r.outC * 9 / 5 + 32) + '°F'), c = L(r.outC + '°C'); list.push(['Air outside', F ? f : c, F ? c : f]); }
    if (flying && r.track != null) list.push(['Flying towards', T(O.compassWords(r.track)), r.turn ? T(r.turn === 'left' ? 'Turning left' : 'Turning right') : r.track + '°']);
    if (r.reg) list.push(['This plane', r.reg, [O.aircraftName(r.type), r.built ? T('built {y}').replace('{y}', r.built) : ''].filter(Boolean).join(', ')]);
    var el = function (cls, text, to) { var e = document.createElement('div'); e.className = cls; if (text) e.textContent = text; to.appendChild(e); return e; };
    var row = function (a, b, to) { var k = el('k', '', to), s = document.createElement('span'), t = document.createElement('b'); s.textContent = a; t.textContent = b; k.appendChild(s); k.appendChild(t); };
    var figs = $('figs'), first = list.filter(function (x) { return x[0] === 'Height' || x[0] === 'Speed'; });
    list = list.filter(function (x) { return first.indexOf(x) < 0; });
    box.textContent = figs.textContent = '';
    if (old) el('old', T('Last heard {n} minutes ago').replace('{n}', Math.round(age / MIN)), figs);
    first.forEach(function (x) { var e = el('fact', '', figs); el('k', T(x[0]), e); el('v', x[1], e); if (x[2]) el('s', x[2], e); });
    figs.hidden = !figs.firstChild;
    // the smaller things the plane sends wait under "More details"
    var cells = el('cells', '', box);
    list.forEach(function (x, i) { var e = el('fact' + (i === list.length - 1 && list.length % 2 ? ' odd' : ''), '', cells); el('k', T(x[0]), e); el('v', x[1], e); if (x[2]) el('s', x[2], e); });
    var h = r.profile || [];
    if (h.length >= 8) {
      var top = Math.max(r.altM || 0, Math.max.apply(null, h.map(function (x) { return x[1]; }))), e = el('fact', '', box), m = h[h.length - 1][0] - h[0][0];
      row(T(flying ? 'Height so far' : 'Height on the way'), T('Highest {h}').replace('{h}', high(top)), e);
      var c2 = el('climb', '', e); h.forEach(function (x) { var b = document.createElement('i'); b.style.height = Math.max(4, x[1] / top * 100) + '%'; c2.appendChild(b); });
      row(T('{t} ago').replace('{t}', L((m >= 60 ? Math.floor(m / 60) + 'h ' : '') + m % 60 + 'm')), flying && !old ? T('Now') : '', e);
    }
    var on = O.countriesUnder(r.trail || []);
    var foot = [r.callsign ? T('Call sign') + ' ' + r.callsign : '', r.callsign && r.squawk ? T('Radar code {n}').replace('{n}', r.squawk) : '', r.mach ? 'Mach ' + r.mach.toFixed(2) : ''].filter(Boolean).join(' · ');
    if (on.length > 1 || foot) {
      var g = el('fact', '', box);
      if (on.length > 1) { el('k', T(flying ? 'Flown over so far' : 'Flown over'), g); var l = el('lands', '', g); on.forEach(function (c) { el('', flag(c) + ' ' + land(c), l); }); }
      if (foot) el('s', foot, g);
    }
  }
  /* delays at a whole American airport (from the FAA), and whose boards the gate and belt come from */
  var newsKey = '';
  function news(done) {
    var hold = done ? [] : (live && live.holds) || held, from = (live && live.airports) || [], key = JSON.stringify([hold, from]);
    if (key === newsKey) return; newsKey = key;
    var box = $('news'), add = function (tag, text, to, cls) { var e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; to.appendChild(e); return e; };
    box.textContent = '';
    hold.forEach(function (h) {
      var n = h.min && h.max && h.kind !== 'wait' ? h.min + '-' + h.max : h.min || h.max || '';
      var k = { closed: '{airport} is closed for now', stop: 'Flights to {airport} are being held on the ground', wait: 'Flights to {airport} are leaving about {n} min late', leave: 'Flights leaving {airport} are waiting {n} min', land: 'Flights landing at {airport} are waiting {n} min' }[h.kind];
      if (!k || (/\{n\}/.test(k) && !n)) return;
      add('b', T(k).replace('{airport}', h.code).replace('{n}', n), box); if (h.why) add('div', T('Reason: {why}').replace('{why}', T(h.why)), box);
    });
    if (box.firstChild) add('div', T('From the FAA, about the whole airport and not only this flight.'), box);
    box.hidden = !box.firstChild;
    $('from').textContent = ''; $('from').hidden = !from.length;
    from.forEach(function (x) { var a = add('a', T('Gate, desks, belt and airport times from {source}.').replace('{source}', x.by), $('from')); a.href = x.url; a.target = '_blank'; a.rel = 'noopener'; });
  }
  /* one meaning for flight colours, as in the app: green on time, amber 15 minutes late, red from 45 */
  function tone(s) { var l = s.off ? s.o.arrLate : s.o.late; return s.o.cancelled || l >= 45 ? '#FF5147' : l >= 15 ? '#FFA31A' : '#34C76F'; }

  /* the last position moved on by its own speed; null once it is over 12 minutes old (no receivers out at sea) */
  function plane() {
    var age = real ? Date.now() - real.at : 1e9, C = window.SOFlight;
    if (age > 12 * MIN || !C) return null;
    var go = real.ground || !real.kmh || real.track == null ? 0 : real.kmh * age / HOUR, t = (real.track || 0) * Math.PI / 180;
    var p = { lat: real.lat + go * Math.cos(t) / 111.2, lng: real.lng + go * Math.sin(t) / (111.2 * Math.max(.1, Math.cos(real.lat * Math.PI / 180))), track: real.track, ground: real.ground, trail: real.trail };
    p.done = C.distKm({ lat: a[0], lng: a[1] }, p); p.left = C.distKm(p, { lat: b[0], lng: b[1] });
    return p;
  }

  function tiles(ms) {
    var m = Math.max(0, Math.ceil(ms / MIN)), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60), r = m % 60;
    var parts = d > 1 ? [[d, 'd'], [h, 'h']] : [[Math.floor(m / 60), 'h'], [r, 'm']];
    if (!parts[0][0]) parts.shift();
    var text = parts.map(function (x) { return x[0] + x[1]; }).join(' ');
    if ($('tiles').getAttribute('aria-label') === text) return;
    $('tiles').setAttribute('aria-label', text);
    $('tiles').textContent = '';
    parts.forEach(function (x) {
      var u = document.createElement('small'); u.textContent = x[1]; u.setAttribute('translate', 'no');
      $('tiles').appendChild(document.createTextNode(String(x[0]).padStart(x[1] === 'm' && parts.length > 1 ? 2 : 1, '0'))); $('tiles').appendChild(u);
    });
  }
  function put(id, text) { var e = $(id); if (e.textContent !== text) e.textContent = text; }
  function lines(id, list) {
    var e = $(id), key = list.join('|');
    if (e.dataset.k === key) return;
    e.dataset.k = key; e.textContent = '';
    list.forEach(function (x) { var d = document.createElement('div'); d.textContent = x; e.appendChild(d); });
  }

  /* where the flight is now: 0 at the gate, 1 landed */
  function where() {
    if (bare) return { o: { late: 0, arrLate: 0 }, n: Date.now(), up: false, off: false, down: false, part: 0 };
    var o = now(), n = Date.now(), up = n >= o.dep && (o.off || !live || n >= o.dep + 90 * MIN), down = o.landed || n >= o.arr + (live || o.told ? 20 * MIN : 0);
    if (o.cancelled) up = down = false;
    var p = o.cancelled || o.landed ? null : plane();
    if (p) {
      if (p.ground) { up = down = p.left < 12; }
      else {
        up = true; down = false;
        // close enough for a fair landing time (the last part is slower than the cruise), when nothing better is known
        if (!live && !o.told && (est || p.left < 1500) && real.kmh > 300) { o.arr = n + (p.left / real.kmh * 60 + 12) * MIN; o.arrLate = Math.round((o.arr - arr0) / MIN); }
      }
      if (up && !down) return { o: o, n: n, up: true, off: true, down: false, pos: p, part: Math.min(.985, Math.max(.002, p.done / Math.max(1, p.done + p.left))) };
    }
    return { o: o, n: n, up: up && !down, off: up, down: down, part: down ? 1 : up ? Math.min(.985, Math.max(.002, (n - o.dep) / (o.arr - o.dep))) : 0 };
  }
  // miles in Britain, America and Liberia, kilometres elsewhere
  var MILES = /-(GB|US|LR|MM)$/i.test(navigator.language || '') || /^en$/i.test(navigator.language || '');
  function far(s) {
    if (!km) return;
    var d = function (k) { return new Intl.NumberFormat(LANG, { maximumFractionDigits: 0 }).format(MILES ? k / 1.609344 : k) + (MILES ? ' mi' : ' km'); }, say = function (k, n) { return T(k).replace('{n}', d(n)); };
    put('far0', s.up || s.down ? say('{n} flown', km * s.part) : say('{n} to fly', km));
    put('far1', s.up ? say('{n} to go', km * (1 - s.part)) : '');
    $('bar').firstElementChild.style.width = s.part * 100 + '%'; $('bar').lastElementChild.style.insetInlineStart = 'clamp(16px, ' + s.part * 100 + '%, calc(100% - 16px))';
    $('far').hidden = s.o.cancelled || s.o.diverted; $('how').hidden = s.o.cancelled;
    // in the air, asked, and nobody near enough to hear it (QF2 over central Asia): say so, as nothing else can be shown
    var H = bare || (est && !s.pos && !s.down) ? 'The plane shows here by itself as soon as it is heard.' : s.up && realAsked && !asking2 ? 'No receiver can hear the plane just now, so the map shows where its times put it.' : 'The plane\'s place is worked out from its times.';
    if (s.pos) {
      var ago = Math.max(0, Math.round((Date.now() - real.at) / MIN));
      put('how', (ago < 1 ? T('Sent by the plane just now, heard by {source}.') : T(ago === 1 ? 'Sent by the plane 1 minute ago, heard by {source}.' : 'Sent by the plane {n} minutes ago, heard by {source}.').replace('{n}', ago)).replace('{source}', real.source || 'adsb.lol') + ' ' + T('On the map, the solid colour is the way it really flew, the paler part is where nobody could hear it, and white is the likely way ahead.') + (live && live.arrive.by === 'plane' ? ' ' + T('Landing time worked out from where the plane is.') : ''));
    } else put('how', T(H));
  }
  /* the photo: this very kind of plane in this airline's colours, else where it is going. Never another airline's or another kind */
  var show = null, craft = '', planes = null, sky = null;
  function photo() {
    var O = window.SOOver, type = (real && real.type) || (live && live.aircraft); if (!type || !show) return;
    if (!O) return overCode();
    var key = fl.slice(0, 2) + '-' + String(O.aircraftName(type) || '').toLowerCase().replace(/[^a-z0-9]+/g, '-'); if (key === craft || planes === 0) return;
    if (!planes) { planes = 0; get('/assets/flight/planes.json').then(function (d) { planes = d || {}; photo(); }); return; }
    // a big screen gets the sharp one
    if (planes[key]) { craft = key; show('/assets/planes/' + key + '.webp', planes[key], O.aircraftName(type), innerWidth * (window.devicePixelRatio || 1) > 1300 ? '/assets/planes/wide/' + key + '.webp' : ''); }
  }
  /* the strip behind the name takes the colour of the sky along the photo's top edge */
  function tint() {
    if (!sky || !sky.naturalWidth) return;
    var e = $('photo'), W = e.clientWidth, H = e.clientHeight, k = Math.max(W / sky.naturalWidth, H / sky.naturalHeight), y = parseFloat(getComputedStyle(e).backgroundPositionY) / 100;
    var top = Math.max(0, (sky.naturalHeight * k - H) * y / k), c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true }); c.width = 24; c.height = 1;
    try { g.drawImage(sky, 0, top, sky.naturalWidth, 3, 0, 0, 24, 1); } catch (x) { return; }
    var d = g.getImageData(0, 0, 24, 1).data, s = [0, 0, 0]; for (var i = 0; i < d.length; i += 4) for (var n = 0; n < 3; n++) s[n] += d[i + n] / 24;
    var rgb = 'rgb(' + s.map(Math.round).join(',') + ')'; $('sky').style.backgroundColor = rgb; $('sky').classList.toggle('pale', s[0] * .299 + s[1] * .587 + s[2] * .114 > 140);
    var m = document.querySelector('meta[name=theme-color]'); if (m) m.content = rgb;
  }
  var km = 0, globe = false;
  /* the satellite globe, loaded after the page is up; the dotted map stays when it can't be drawn */
  function bigMap() {
    var C = window.SOFlight, p = [{ lat: a[0], lng: a[1] }, { lat: b[0], lng: b[1] }];
    km = C.distKm(p[0], p[1]); // airport to airport, the same figure as the app
    far(where());
    var s = document.createElement('script'); s.src = '/assets/flight/globe.js?v=8';
    s.onload = function () {
      window.SOGlobe($('globe'), { a: p[0], b: p[1], codes: [a[5], b[5]], t: T, state: function () { var s = where(), u = s.pos && under(s.pos); s.color = tone(s); s.over = u ? T('Over {place}').replace('{place}', u.name) : ''; return s; } }).then(function () {
        globe = true; $('globe').classList.add('on'); $('map').classList.add('off');
        setInterval(function () { if (!document.hidden) far(where()); }, 1000);
      }).catch(again);
    };
    // a bad connection: try again, twice, before the plain dotted map
    var tries = 0, again = function () {
      if (++tries < 3) return setTimeout(function () { if (window.SOGlobe) s.onload(); else { var n = document.createElement('script'); n.src = s.src; n.onload = s.onload; n.onerror = again; document.head.appendChild(n); } }, 3000 * tries);
      $('globe').remove(); $('map').classList.remove('off');
    };
    s.onerror = again; document.head.appendChild(s);
  }

  var path = null, lastW = 0;
  function map(part) {
    var box = $('map'), W = box.clientWidth, H = box.clientHeight, C = window.SOFlight;
    if (!W || !C || globe) return;
    if (!path || lastW !== W) {
      lastW = W; box.textContent = '';
      var w = C.routeWindow(C.flightRoute({ lat: a[0], lng: a[1] }, { lat: b[0], lng: b[1] }), W, H, 34), world = 360 * w.k, add = function (cls, css) { var e = document.createElement('div'); e.className = cls; for (var k in css) e.style[k] = css[k]; box.appendChild(e); return e; };
      [-1, 0, 1].forEach(function (n) { var left = (-180 - w.left) * w.k + n * world; if (left < W && left + world > 0) add('world', { left: left + 'px', top: (w.top - 90) * w.k + 'px', width: world + 'px', height: world / 2 + 'px', backgroundImage: 'url(/assets/flight/dot-map.png)', backgroundSize: '100% 100%' }); });
      var p = w.points, run = [0], i, N = Math.max(24, Math.min(64, Math.round(W / 9)));
      for (i = 1; i < p.length; i++) run.push(run[i - 1] + Math.hypot(p[i].x - p[i - 1].x, p[i].y - p[i - 1].y));
      var tot = run[run.length - 1] || 1;
      var at = function (f) { var d = tot * f, j = 1; while (j < p.length - 1 && run[j] < d) j++; var g = Math.min(1, Math.max(0, (d - run[j - 1]) / (run[j] - run[j - 1] || 1))); return { x: p[j - 1].x + (p[j].x - p[j - 1].x) * g, y: p[j - 1].y + (p[j].y - p[j - 1].y) * g }; };
      path = { at: at, dots: [] };
      for (i = 0; i <= N; i++) { var c = at(i / N); path.dots.push([i / N, add('', { left: c.x - 2 + 'px', top: c.y - 2 + 'px', width: '4px', height: '4px', borderRadius: '50%' })]); }
      [[at(0), at(1), A], [at(1), at(0), B]].forEach(function (x) {
        add('ring', { left: x[0].x - 6 + 'px', top: x[0].y - 6 + 'px' });
        var up = x[0].y <= x[1].y && x[0].y > 28, e = add('code', { left: Math.max(4, Math.min(W - 48, x[0].x - 22)) + 'px', top: (up ? x[0].y - 29 : Math.min(H - 22, x[0].y + 11)) + 'px' });
        e.textContent = x[2]; e.setAttribute('translate', 'no');
      });
      path.plane = add('plane', {});
      path.plane.innerHTML = '<svg viewBox="0 0 24 24"><path d="M22 12c0-.8-.7-1.5-1.5-1.5H14L8.5 2h-2l2.8 8.5H4.6L2.8 8H1.4l1 4-1 4h1.4l1.8-2.5h4.7L6.5 22h2l5.5-8.5h6.5c.8 0 1.5-.7 1.5-1.5z"/></svg>';
    }
    path.dots.forEach(function (d) { d[1].style.background = d[0] <= part ? tone(where()) : 'rgba(255,255,255,.55)'; });
    var m = path.at(part), u = path.at(Math.min(1, part + .02)), v = path.at(Math.max(0, part - .02));
    path.plane.style.left = m.x - 16 + 'px'; path.plane.style.top = m.y - 16 + 'px';
    path.plane.style.transform = 'rotate(' + Math.atan2(u.y - v.y, u.x - v.x) * 180 / Math.PI + 'deg)';
  }

  /* the app opens a flight by its times, so without them there is only the way to get the app */
  function opens() {
    var no = !(dep0 > 0) || est || bare, t = function (ms) { return Math.round(ms / MIN).toString(36); };
    $('open').hidden = no; $('why').hidden = no; $('free').hidden = !no;
    if (!no) $('open').href = 'stayodds://flights?f=' + fl + '&a=' + A + '&b=' + B + '&t=' + t(dep0) + '&u=' + t(arr0);
  }
  /* nobody has told us the times and the plane is not heard: the route, and what time it is at both ends */
  function drawBare() {
    var n = Date.now(), later = n < noon(day) - 15 * HOUR;
    put('label', T(gate ? 'Waiting to take off' : later ? 'Not in the air yet' : !realAsked || (asking2 && !missed) ? 'Looking for the plane…' : "We can't hear the plane just now"));
    $('label').className = 'big'; $('tiles').hidden = $('chip').hidden = true;
    [a, b].forEach(function (ap, i) { put('p' + i, ap[2]); put('t' + i, clock(n, ap[4])); lines('s' + i, [T('Local time now')]); });
    var s = where(); map(0); far(s); put('about', '');
  }
  /* one number, two flights (QF1 goes on from Singapore to London): the other parts, each with a page of its own */
  function parts() {
    get('/assets/flight/numbers/' + fl.slice(0, 2) + '.json').then(function (d) {
      var way = ((d && d[fl.slice(2)]) || '').split('|').map(function (x) { return x.split(' '); }).filter(function (t) { return t.some(function (x, i) { return x === A && t[i + 1] === B; }); })[0];
      if (!way || way.length < 3) return;
      Promise.all(way.map(function (c) { return get('/assets/flight/airports/' + c[0] + '.json').then(function (x) { return x && x[c]; }); })).then(function (p) {
        var here = way.map(function (x, i) { return x === A && way[i + 1] === B; }).indexOf(true);
        way.slice(1).forEach(function (c, i) {
          if (i === here || !p[i] || !p[i + 1]) return;
          var e = document.createElement('a'); e.href = '/flight/?n=' + fl + '&a=' + way[i] + '&b=' + c;
          e.textContent = T(i > here ? 'Next: {route}' : 'Before: {route}').replace('{route}', p[i][5] + ' ' + T('to') + ' ' + p[i + 1][5]); $('parts').appendChild(e);
        });
        $('parts').hidden = !$('parts').firstChild;
      });
    });
  }

  function draw() {
    document.querySelector('main').classList.toggle('bare', bare);
    if (bare) return drawBare();
    $('chip').hidden = false;
    var s0 = where(), o = s0.o, n = s0.n, up = s0.off, down = s0.down;
    // still at the gate or taxiing after its time
    var wait = !down && !up && n >= o.dep;
    var chip = $('chip');
    $('tiles').hidden = false;
    if (o.cancelled) { put('label', T('This flight is cancelled')); $('tiles').hidden = true; }
    else if (down) { put('label', T(o.landed || !live ? 'Landed' : 'Should have landed')); $('tiles').hidden = true; }
    else if (wait) { put('label', T('Waiting to take off')); $('tiles').hidden = true; }
    else { put('label', T(up ? 'Lands in' : 'Leaves in')); tiles((up ? o.arr : o.dep) - n); }
    $('label').className = $('tiles').hidden ? 'big' : 'label';
    var late = up || down ? o.arrLate : o.late, text, cls = 'ok';
    if (o.cancelled) { text = 'Cancelled'; cls = 'bad'; }
    else if (o.diverted) { text = 'Diverted'; cls = 'bad'; }
    else if (!live && !(o.told && up)) { text = s0.pos ? 'In the air' : 'Timetable'; cls = s0.pos ? 'ok' : ''; if (est && !s0.pos && up && real) text = T('Last heard {n} minutes ago').replace('{n}', Math.round((n - real.at) / MIN)); }
    else if (late >= 5) { text = (late >= 60 ? Math.floor(late / 60) + 'h ' + (late % 60) + 'm' : late + 'm') + ' late'; cls = 'late'; }
    else if (late <= -5) text = -late + 'm early';
    else text = 'On time';
    put('chip', cls === 'late' || /early$/.test(text) ? text.replace(/(late|early)$/, function (x) { return T(x); }) : T(text)); chip.className = 'chip ' + cls;

    var side = function (i, ms, was, ap, info) {
      put('p' + i, ap[2]); put('t' + i, est && !i ? '' : (est ? '≈' : '') + clock(est ? Math.round(ms / 3e5) * 3e5 : ms, ap[4]));
      var w = $('w' + i), show = !est && clock(ms, ap[4]) !== clock(was, ap[4]);
      w.hidden = !show; if (show) { w.textContent = T('was') + ' '; var s = document.createElement('s'); s.textContent = clock(was, ap[4]); w.appendChild(s); }
      var list = [fmt(est && !i && day ? noon(day) : ms, ap[4], { weekday: 'short', day: 'numeric', month: 'short' })];
      if (!(est && !i) && clock(ms, HERE) !== clock(ms, ap[4])) list.push(clock(est ? Math.round(ms / 3e5) * 3e5 : ms, HERE) + ' ' + T('your time'));
      lines('s' + i, list.concat(info.filter(Boolean)));
    };
    var L = live || { depart: {}, arrive: {} };
    side(0, o.dep, dep0, a, down ? [] : [L.depart.terminal && T('Terminal') + ' ' + L.depart.terminal, L.depart.gate && T('Gate') + ' ' + L.depart.gate, L.depart.desks && !up && T('Check-in desks {n}').replace('{n}', L.depart.desks)]);
    side(1, o.arr, arr0, b, [est && !down && !o.told && T('Worked out from where the plane is'), L.arrive.terminal && T('Terminal') + ' ' + L.arrive.terminal, L.arrive.gate && T('Gate') + ' ' + L.arrive.gate, L.arrive.baggage && T('Bags at belt') + ' ' + L.arrive.baggage, o.told && !down && T('From the plane\'s own screen at {t}').replace('{t}', clock(o.told, HERE))]);
    map(s0.part); far(s0); facts(s0); photo(); news(down || o.cancelled);
    put('about', T(est || (few && !live && !down && !o.cancelled) ? 'Times are local to each airport. Delays, the gate and the bag belt are in the free app.' : typed ? 'Times are local to each airport. This is the timetable you typed in. Delays, the gate and the bag belt are in the free app.' : down || o.cancelled ? 'Times are local to each airport.' : live ? 'Times are local to each airport and update by themselves.' : 'Times are local to each airport. Delays, the gate and the bag belt show here from 8 hours before it leaves.'));
  }

  Promise.all([get('/assets/flight/airports/' + A[0] + '.json'), get('/assets/flight/airports/' + B[0] + '.json'), words()]).then(function (r) {
    a = r[0] && r[0][A]; b = r[1] && r[1][B];
    if (!a || !b) return bad();
    if (bare && !day) day = iso(Date.now(), a[4]);
    date = bare ? day : iso(dep0, a[4]); KEYS = 'so-flight-' + fl + '|' + date + (bare ? A : '');
    try { for (var i = localStorage.length - 1; i >= 0; i--) { var k = localStorage.key(i); if (k && k.indexOf('so-flight-') === 0) { var v = JSON.parse(localStorage.getItem(k)); if (k === KEYS) { seen = v; live = v.data || null; } else if (Date.now() - v.at > 48 * HOUR) localStorage.removeItem(k); } } } catch (e) {}
    // what the plane last sent, kept from the last look, so opening the page again never starts empty
    if (!bare) try { var had = JSON.parse(localStorage.getItem(KEYS.replace('so-flight-', 'so-flight-plane-')) || 'null'); if (had && had.data && Date.now() - had.data.at < 3 * HOUR) { real = had.data; overCode(); } } catch (e) {}
    var air = fl.slice(0, 2), num = air + ' ' + fl.slice(2).replace(/^0+(?=\d)/, '');
    put('num', num); $('num').setAttribute('translate', 'no');
    dayLine();
    var h1 = $('title'); h1.textContent = ''; [a[5], ' ' + T('to') + ' ', b[5]].forEach(function (x, i) { var s = document.createElement('span'); s.textContent = x; if (i !== 1) s.setAttribute('translate', 'no'); h1.appendChild(s); });
    document.title = num + ' ' + a[5] + ' ' + T('to') + ' ' + b[5] + ' · StayOdds';
    $('logo').onload = function () { $('plate').hidden = false; };
    $('logo').src = '/assets/flight/airlines/' + air + '.png';
    show = function (src, c, place, big) {
      var img = new Image(); if (big) img.onerror = function () { show(src, c, place); };
      img.onload = function () {
        $('photo').style.backgroundImage = 'url(' + (big || src) + ')'; $('photo').classList.add('on'); sky = img; tint();
        if (place) $('photo').setAttribute('aria-label', place);
        $('credit').textContent = ''; $('credit').hidden = !(c && c.author); if ($('credit').hidden) return;
        $('credit').textContent = [place, c.author.replace(/&amp;/g, '&'), c.licence].filter(Boolean).join(', ') + ' ';
        if (/^https:\/\/commons\.wikimedia\.org\//.test(c.page || '')) { var l = document.createElement('a'); l.href = c.page; l.target = '_blank'; l.rel = 'noopener'; l.textContent = 'Wikimedia Commons'; $('credit').appendChild(l); }
      }; img.src = big || src;
    };
    window.addEventListener('resize', tint);
    var there = function () {
      if (craft) return; // the plane itself is up already
      get('/assets/flight/places.json').then(function (d) {
        if (craft) return;
        if (d && d[b[3]]) return show('/assets/flight/places/' + b[3] + '.webp', d[b[3]]);
        return get('/data/country-photos.json').then(function (w) { if (w && w[b[3]] && !craft) show('/assets/country-photos/' + b[3] + '.jpg', w[b[3]], w[b[3]].place); });
      });
    };
    // in the air the plane is known in a moment: wait for it, so the photo does not change under your eyes
    setTimeout(there, !bare && where().up ? 2500 : 0);
    opens(); parts();
    ['state', 'when', 'where', 'acts', 'deep'].forEach(function (x) { $(x).hidden = false; });
    $('share').onclick = function () {
      var u = location.origin + location.pathname + location.search, t = document.title;
      if (navigator.share) return void navigator.share({ title: t, url: u }).catch(function () {});
      navigator.clipboard && navigator.clipboard.writeText(u).then(function () { var e = $('share'); e.textContent = T('Link copied'); setTimeout(function () { e.textContent = T('Share this flight'); }, 2500); });
    };
    $('share').hidden = typed;
    // the same flight on the two big trackers, in a new tab: their pages, opened by the person, never read by us
    $('fr24').href = 'https://www.flightradar24.com/data/flights/' + fl.toLowerCase();
    $('fa').href = 'https://www.flightaware.com/live/flight/' + fl;
    $('others').hidden = false;
    draw(); ask(); bigMap(); findPlane(); askNote();
    setInterval(function () { draw(); ask(); findPlane(); askNote(); }, 20000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) { draw(); ask(); findPlane(); askNote(); } });
    window.addEventListener('resize', draw);
    if (hotel) get('/data/share-facts.json').then(function (f) {
      f = f && (f.hotels || f); var h = f && f[hotel]; if (!h) return;
      $('hn').textContent = h.n; if (h.p) $('hp').src = '/' + h.p; $('stay').href = '/stayodds/' + hotel + '/'; $('stay').hidden = false;
    });
  });
})();
