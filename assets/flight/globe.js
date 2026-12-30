/* The moving map on stayodds.com/flight/: a real satellite globe with the route, day and night, and the plane.
   The plane stands where adsb.lol last heard it (state().pos), else its place is worked out from its times, and the page
   says so. window.SOGlobe(box, {a, b, codes, t, state, done}) is loaded by page.js; only a browser that can't
   draw a globe at all gets the dotted map. */
(function () {
  var LIB = 'https://cdn.jsdelivr.net/npm/maplibre-gl@5.24.2/dist/maplibre-gl', R = Math.PI / 180;
  var KEY = 'cb1_5db3_1_c3957b21042bb79553569521';
  function load() {
    if (window.maplibregl) return Promise.resolve();
    return new Promise(function (ok, no) {
      var c = document.createElement('link'); c.rel = 'stylesheet'; c.href = LIB + '.css'; c.crossOrigin = 'anonymous'; c.integrity = 'sha384-uTttxo/aOKbdE5RlD/SPzSDoDmNvGlUYPjONi2MN/b7c9HPSvW07OIuyP7uL6jxK';
      var s = document.createElement('script'); s.src = LIB + '.js'; s.crossOrigin = 'anonymous'; s.integrity = 'sha384-X6kbdejl82fAIaiA17OIV7LfhWyT6rQvwuUjE6h1+vcrMM+DMjVkzy6lgHDrNksF';
      var left = 2, one = function () { if (!--left) ok(); };
      c.onload = s.onload = one; c.onerror = s.onerror = no;
      document.head.appendChild(c); document.head.appendChild(s);
    });
  }
  var DARK = 80 / 255, dim = function (alt) { var k = Math.min(1, Math.max(0, (2 - alt) / 14)); return DARK * k * k * (3 - 2 * k); };
  // night, as one soft tile over the whole world (a tile also covers the poles, an image stops at 85 degrees): dark where the sun is 12 degrees down, clear where it is up
  function night(ms) {
    var n = 256, c = document.createElement('canvas'); c.width = c.height = n;
    var g = c.getContext('2d'), im = g.createImageData(n, n), d = ms / 86400000 - 10957.5;
    var M = (357.529 + .98560028 * d) * R, L = (280.459 + .98564736 * d + 1.915 * Math.sin(M) + .02 * Math.sin(2 * M)) * R, e = 23.439 * R;
    var dec = Math.asin(Math.sin(e) * Math.sin(L)), ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
    var gmst = (18.697374558 + 24.06570982441908 * d) * 15 * R;
    for (var y = 0; y < n; y++) {
      var lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (y + .5) / n)));
      for (var x = 0; x < n; x++) {
        var h = gmst + ((x + .5) / n * 360 - 180) * R - ra;
        var alt = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(h)) / R;
        var i = (y * n + x) * 4;
        im.data[i] = 4; im.data[i + 1] = 9; im.data[i + 2] = 30; im.data[i + 3] = 255 * dim(alt);
      }
    }
    g.putImageData(im, 0, 0);
    return c.toDataURL();
  }
  window.SOGlobe = function (box, o) {
    return load().then(function () {
      var ml = window.maplibregl, F = window.SOFlight, still = matchMedia('(prefers-reduced-motion: reduce)').matches;
      var pts = F.smoothFlightPath(o.a, o.b), run = [0], xy = [], i;
      for (i = 0; i < pts.length; i++) {
        var x = pts[i].lng;
        // over the date line the line carries on past 180 instead of going back round the world
        while (i && x - xy[i - 1][0] > 180) x -= 360;
        while (i && x - xy[i - 1][0] < -180) x += 360;
        xy.push([x, pts[i].lat]);
        if (i) run.push(run[i - 1] + F.distKm(pts[i - 1], pts[i]));
      }
      var km = run[run.length - 1] || 1;
      var seg = function (f) { var want = km * f, j = 1; while (j < run.length - 1 && run[j] < want) j++; return [j, Math.min(1, Math.max(0, (want - run[j - 1]) / (run[j] - run[j - 1] || 1)))]; };
      var at = function (f) { var s = seg(f), p = xy[s[0] - 1], q = xy[s[0]]; return [p[0] + (q[0] - p[0]) * s[1], p[1] + (q[1] - p[1]) * s[1]]; };
      var turn = function (f) { var p = at(Math.max(0, f - .004)), q = at(Math.min(1, f + .004)), dl = (q[0] - p[0]) * R, u = p[1] * R, v = q[1] * R; return Math.atan2(Math.sin(dl) * Math.cos(v), Math.cos(u) * Math.sin(v) - Math.sin(u) * Math.cos(v) * Math.cos(dl)) / R; };
      var line = function (from, to) {
        var c = [at(from)], a = seg(from)[0], b = seg(to)[0];
        for (var j = a; j < b; j++) c.push(xy[j]);
        c.push(at(to));
        return { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: c } };
      };
      // the whole route in view, on a round world
      var whole = function () {
        var W = box.clientWidth, H = box.clientHeight, c = at(.5), la = c[1] * R, mx = .001, my = .001;
        xy.forEach(function (p) {
          var dl = (p[0] - c[0]) * R, u = p[1] * R;
          mx = Math.max(mx, Math.abs(Math.cos(u) * Math.sin(dl)));
          my = Math.max(my, Math.abs(Math.cos(la) * Math.sin(u) - Math.sin(la) * Math.cos(u) * Math.cos(dl)));
        });
        var r = Math.min((W / 2 - (W > 520 ? 84 : 62)) / mx, (W < 520 ? H / 2 - 81 : H / 2 - 62) / my);
        // (a narrow map: the route sits a little higher, so the lower city's name clears the button)
        return { center: c, offset: [0, W < 520 ? -19 : 0], zoom: Math.max(.2, Math.min(6.5, Math.log2(r * 2 * Math.PI * Math.cos(la) / 512))) };
      };
      var first = whole(), T = o.t;
      box.textContent = '';
      var map = new ml.Map({
        container: box, center: still ? first.center : [first.center[0] - 50, first.center[1] * .6], zoom: still ? first.zoom : Math.max(.2, first.zoom - 1.2),
        attributionControl: false, cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, maxZoom: 9, minZoom: .2,
        locale: { 'CooperativeGesturesHandler.WindowsHelpText': T('Hold Ctrl and scroll to zoom'), 'CooperativeGesturesHandler.MacHelpText': T('Hold ⌘ and scroll to zoom'), 'CooperativeGesturesHandler.MobileHelpText': T('Use two fingers to move the map') },
        style: {
          version: 8, projection: { type: 'globe' },
          sky: { 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 1, 7, 0] },
          sources: {
            sat: { type: 'raster', tileSize: 256, maxzoom: 17, tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], attribution: 'Esri, Maxar' },
            names: { type: 'raster', tileSize: 256, maxzoom: 18, tiles: ['a', 'b', 'c'].map(function (s) { return 'https://' + s + '.basemaps.cartocdn.com/dark_only_labels/{z}/{x}/{y}@2x.png?key=' + KEY; }), attribution: 'CARTO, OpenStreetMap' },
            night: { type: 'raster', tileSize: 256, maxzoom: 0, tiles: [night(Date.now())] },
            rest: { type: 'geojson', data: line(0, 1) }, done: { type: 'geojson', data: line(0, .0001) }
          },
          layers: [
            { id: 'space', type: 'background', paint: { 'background-color': '#2F7F95' } },
            { id: 'sat', type: 'raster', source: 'sat', paint: { 'raster-fade-duration': 200, 'raster-brightness-min': .2, 'raster-saturation': .18 } },
            { id: 'night', type: 'raster', source: 'night', paint: { 'raster-fade-duration': 0 } },
            { id: 'names', type: 'raster', source: 'names', paint: { 'raster-opacity': .85 } },
            { id: 'edge', type: 'line', source: 'rest', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#04102A', 'line-width': 7, 'line-opacity': .22, 'line-blur': 4 } },
            { id: 'rest', type: 'line', source: 'rest', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#FFFFFF', 'line-width': 4, 'line-dasharray': [.1, 2.1] } },
            { id: 'rim', type: 'line', source: 'done', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#FFFFFF', 'line-width': 9 } },
            { id: 'done', type: 'line', source: 'done', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['coalesce', ['get', 'c'], '#34C76F'], 'line-width': 5 } }
          ]
        }
      });
      map.touchZoomRotate.disableRotation(); map.keyboard.disableRotation();
      map.addControl(new ml.AttributionControl({ compact: true }), 'bottom-right');
      map.addControl(new ml.FullscreenControl({ pseudo: true }), 'top-right');
      if (matchMedia('(pointer: fine)').matches) map.addControl(new ml.NavigationControl({ showCompass: false }), 'top-left');
      // the name of the lower airport goes under it, clear of the line
      var ports = [], p0 = xy[0], p1 = xy[xy.length - 1];
      [[p0, o.codes[0], p0[1] < p1[1]], [p1, o.codes[1], p1[1] <= p0[1]]].forEach(function (e, n) {
        var d = document.createElement('div'); d.className = 'gport' + (e[2] ? ' under' : ''); d.setAttribute('translate', 'no');
        d.setAttribute('aria-label', e[1]); d.innerHTML = '<b></b><i></i>'; d.firstChild.textContent = e[1]; ports[n] = d;
        new ml.Marker({ element: d, anchor: e[2] ? 'top' : 'bottom', offset: [0, e[2] ? -7 : 7], opacityWhenCovered: '0' }).setLngLat(e[0]).addTo(map);
      });
      var el = document.createElement('div'); el.className = 'gplane'; el.setAttribute('aria-label', T('The plane\'s place is worked out from its times.'));
      el.innerHTML = '<span></span><svg viewBox="0 0 24 24"><path d="M22 12c0-.8-.7-1.5-1.5-1.5H14L8.5 2h-2l2.8 8.5H4.6L2.8 8H1.4l1 4-1 4h1.4l1.8-2.5h4.7L6.5 22h2l5.5-8.5h6.5c.8 0 1.5-.7 1.5-1.5z"/></svg>';
      var plane = new ml.Marker({ element: el, rotationAlignment: 'map', pitchAlignment: 'map', opacityWhenCovered: '0' }).setLngLat(xy[0]).addTo(map);
      var over = document.createElement('div'); over.className = 'gover';
      var overAt = new ml.Marker({ element: over, anchor: 'top', offset: [0, 18], opacityWhenCovered: '0' }).setLngLat(xy[0]).addTo(map);
      var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'gbtn'; btn.hidden = true; box.appendChild(btn);
      var near = false, shade = Date.now(), last = -1, ready = false;
      var view = function (ms) { var v = near ? { center: (function (s) { return s.pos ? [s.pos.lng, s.pos.lat] : at(s.part); })(o.state()), zoom: Math.max(4.6, first.zoom + 1) } : (first = whole()); map.easeTo({ center: v.center, zoom: v.zoom, offset: v.offset || [0, 0], duration: still ? 0 : ms, essential: false }); };
      btn.onclick = function () { near = !near; view(1400); tick(); };
      // moved by hand: stop following, so the map does not jump back
      map.on('dragstart', function (e) { if (e.originalEvent && near) { near = false; tick(); } });
      // the line runs through where the plane really is: it is often 100 km or more to one side of the usual route
      var paler = function (h) { return '#' + [1, 3, 5].map(function (i) { return Math.round((parseInt(h.slice(i, i + 2), 16) + 255) / 2).toString(16).padStart(2, '0'); }).join(''); };
      var feature = function (c, k) { return { type: 'Feature', properties: k ? { c: k } : {}, geometry: { type: 'LineString', coordinates: c } }; }, bent = false;
      var draw = function (s, p) {
        if (s.pos) {
          var t = F.flightLine(xy.map(function (q) { return { lng: q[0], lat: q[1] }; }), s.pos, s.pos.trail), c = t.path.map(function (q) { return [q.lng, q.lat]; });
          // on time, late or very late in the colour; paler where no receiver heard the plane, so only the way it really went is drawn as fact
          map.getSource('rest').setData(feature(c)); map.getSource('done').setData({ type: 'FeatureCollection', features: F.flownParts(t.cut, t.gaps).map(function (x) { return feature(c.slice(x.from, x.to + 1), x.heard ? s.color : paler(s.color)); }) }); bent = true;
          return;
        }
        if (bent) { map.getSource('rest').setData(line(0, 1)); bent = false; }
        // (nobody heard it: its place, and so the whole line, is worked out from the times)
        map.getSource('done').setData(feature(line(0, Math.max(.0001, p)).geometry.coordinates, p < 1 ? paler(s.color) : s.color));
      };
      // near the map's side the words move in, so they are never cut
      var nudge = function () {
        if (!over.textContent) return;
        var x = map.project(overAt.getLngLat()).x, half = over.offsetWidth / 2 + 10, w = box.clientWidth;
        overAt.setOffset([Math.max(half, Math.min(w - half, x)) - x, 18]);
      };
      map.on('move', nudge);
      var tick = function () {
        if (document.hidden) return;
        var s = o.state(), p = s.part;
        if (p !== last) {
          last = p;
          if (s.pos) plane.setLngLat([s.pos.lng, s.pos.lat]).setRotation((s.pos.track == null ? turn(p) : s.pos.track) - 90);
          else plane.setLngLat(at(p)).setRotation(turn(p) - 90);
          if (ready) { draw(s, p); if (near && s.up && !map.isMoving()) map.easeTo({ center: s.pos ? [s.pos.lng, s.pos.lat] : at(p), duration: still ? 0 : 900, easing: function (t) { return t; } }); }
        }
        if (s.pos) overAt.setLngLat([s.pos.lng, s.pos.lat]);
        if (over.textContent !== (s.over || '')) over.textContent = s.over || '';
        nudge();
        // at the gate the airport's code moves off the plane
        ports[0].classList.toggle('here', p < .01); ports[1].classList.toggle('here', p > .985);
        el.classList.toggle('on', s.up && !still);
        if (!s.up) near = false;
        btn.hidden = !s.up; btn.textContent = T(near ? 'Whole route' : 'Follow the plane');
        if (ready && Date.now() - shade > 300000) { shade = Date.now(); map.getSource('night').setTiles([night(shade)]); }
      };
      return new Promise(function (ok, no) {
        var slow = setTimeout(function () { if (!ready) { map.remove(); no(); } }, 20000);
        // as soon as it can be drawn: 'load' waits for every picture, and a slow phone gave up on the globe before that (Oliver, 30 Dec 2026)
        map.once('style.load', function () {
          ready = true; clearTimeout(slow); last = -1; tick(); view(2600);
          setInterval(tick, 1000);
          // the credits fold into their button after a while
          setTimeout(function () { var c = box.querySelector('.maplibregl-compact-show'); if (c) { c.classList.remove('maplibregl-compact-show'); c.removeAttribute('open'); } }, box.clientWidth < 520 ? 1500 : 6000);
          var w = box.clientWidth, h = box.clientHeight;
          map.on('resize', function () { if (box.clientWidth !== w || box.clientHeight !== h) { w = box.clientWidth; h = box.clientHeight; view(300); } });
          ok({ km: km, map: map });
        });
      });
    });
  };
})();
