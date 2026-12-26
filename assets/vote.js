/* stayodds.com/vote/#four-seasons-whistler,fairmont-chateau-whistler : a hotel vote for any chat (Oliver, 26 Dec 2026: "can we
   use that on WhatsApp?"). The hotels are after the #, which browsers never send to a server, and the vote is a message the
   person sends themselves, so nothing is stored anywhere. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var CODES = ['es', 'pt-BR', 'fr', 'de', 'it', 'ar', 'ja', 'id', 'fa', 'zh-Hans', 'ko'], LANG = '', W = {};
  try { LANG = localStorage.getItem('stayodds-lang') || ''; } catch (e) {}
  if (!LANG) { var n0 = (navigator.language || 'en').toLowerCase().replace(/^in\b/, 'id'); LANG = CODES.filter(function (c) { return c.slice(0, 2).toLowerCase() === n0.slice(0, 2); })[0] || 'en-GB'; }
  if (LANG === 'en') LANG = 'en-GB';
  var T = function (k) { return W[k] || k; };
  function get(u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) { e.textContent = text; e.setAttribute('translate', 'no'); } return e; }
  function draw(ids, hotels, logos, failed) {
    var list = ids.map(function (i) { return hotels[i] && [i, hotels[i]]; }).filter(Boolean);
    $('cards').textContent = ''; $('bar').hidden = true;
    $('lead').textContent = T(list.length ? 'Tap your favourite, then send your vote back in the chat.' : failed && ids.length ? 'The hotels did not load. Check your connection, then open the link again.' : 'This link has no hotels in it. Ask for it to be sent again.');
    $('note').hidden = !list.length;
    list.forEach(function (x, n) {
      var h = x[1], card = el('div', 'card'), b = el('button', 'pick'), txt = el('div', 'txt'), l = el('div');
      b.type = 'button'; b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', 'false');
      if (h.p) { var im = new Image(); im.className = 'ph'; im.alt = ''; im.src = /^https:\/\//.test(h.p) ? h.p : '/' + h.p; im.onerror = function () { im.remove(); }; b.appendChild(im); }
      if (logos[x[0]]) { var pl = el('span', 'plate'), li = new Image(); li.alt = h.b || ''; li.src = logos[x[0]]; li.onerror = function () { pl.remove(); }; pl.appendChild(li); b.appendChild(pl); }
      var tick = el('span', 'tick'); tick.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'; b.appendChild(tick);
      l.appendChild(el('b', '', h.n)); l.appendChild(el('span', '', h.w));
      if (h.gbp) l.appendChild(el('span', '', T('usually {price} a night').replace('{price}', '£' + new Intl.NumberFormat('en-GB').format(h.gbp))));
      txt.appendChild(l); if (h.s) txt.appendChild(el('strong', '', h.s + '%')); b.appendChild(txt);
      b.onclick = function () { choose(b, h, ids); };
      b.onkeydown = function (e) { var d = /^Arrow(Down|Right)$/.test(e.key) ? 1 : /^Arrow(Up|Left)$/.test(e.key) ? -1 : 0; if (d) { e.preventDefault(); var all = document.querySelectorAll('.pick'); all[(n + d + all.length) % all.length].focus(); } };
      card.appendChild(b);
      var see = el('a', 'see'); see.href = '/stayodds/' + x[0] + '/'; see.textContent = T('See the hotel'); see.setAttribute('aria-label', T('See the hotel') + ': ' + h.n); card.appendChild(see);
      $('cards').appendChild(card);
    });
  }
  function choose(b, h, ids) {
    document.querySelectorAll('.pick').forEach(function (e) { e.setAttribute('aria-checked', String(e === b)); });
    var say = T('My vote') + ': ' + h.n, url = location.origin + '/vote/#' + ids.join(','), full = say + (h.s ? ' (' + h.s + '%)' : '');
    $('mine').textContent = say; $('bar').hidden = false;
    $('go').hidden = !navigator.share;
    $('go').onclick = function () { navigator.share({ text: full + '\n' + url }).catch(function () {}); };
    $('wa').href = 'https://wa.me/?text=' + encodeURIComponent(full + '\n' + url);
    $('sms').href = 'sms:' + (/iPhone|iPad|Mac/.test(navigator.userAgent) ? '&' : '?') + 'body=' + encodeURIComponent(full + '\n' + url);
    $('copy').textContent = T('Copy');
    $('copy').onclick = function () { navigator.clipboard && navigator.clipboard.writeText(full + '\n' + url).then(function () { $('copy').textContent = T('Copied'); }); };
  }
  var FACTS = '/data/share-facts.json', facts = get(FACTS).then(function (d) { return d || new Promise(function (ok) { setTimeout(ok, 1500); }).then(function () { return get(FACTS); }); }), logos = get('/data/compare-logos.json');
  function run() {
    var ids = [];
    try { decodeURIComponent(location.hash.slice(1)).split(',').forEach(function (i) { i = i.trim(); if (/^[a-z0-9-]{3,90}$/.test(i) && ids.indexOf(i) < 0 && ids.length < 4) ids.push(i); }); } catch (e) {}
    Promise.all([facts, logos]).then(function (r) { draw(ids, (r[0] && (r[0].hotels || r[0])) || {}, pick(ids, r[1]), !r[0]); });
  }
  function pick(ids, d) { var o = {}; ids.forEach(function (i) { var u = d && d.h && d.h[i] != null && d.l[d.h[i]]; if (u) o[i] = u; }); return o; }
  (CODES.indexOf(LANG) < 0 ? Promise.resolve() : get('/assets/vote-words.json?v=1').then(function (d) {
    W = (d && d[LANG]) || {}; document.documentElement.lang = LANG; if (LANG === 'ar' || LANG === 'fa') document.documentElement.dir = 'rtl';
    document.title = T('Which hotel would you pick?') + ' · StayOdds'; document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = T(e.textContent.trim()); });
  })).then(run);
  window.addEventListener('hashchange', run);
})();
