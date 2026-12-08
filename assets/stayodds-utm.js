/* StayOdds campaign tracking (Dec 2026).
 * - Remembers utm_source / utm_medium / utm_campaign / utm_content for the visit (and the first visit, 30 days).
 * - Tags Microsoft Clarity sessions with them and sends GoatCounter events for: hotel scorecard views,
 *   comparison runs, App Store and Google Play clicks, each carrying the campaign.
 * - Adds the campaign to App Store (ct) and Google Play (referrer) links so installs can be attributed.
 * - Removes the utm_ parameters from the address bar once saved, so shared links stay clean.
 */
(function () {
  "use strict";
  var KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content"];
  var SESSION_KEY = "so-utm";
  var FIRST_KEY = "so-utm-first";

  function store(kind) {
    try { return window[kind]; } catch (e) { return null; }
  }
  function read(kind, key) {
    var s = store(kind);
    if (!s) return null;
    try { return JSON.parse(s.getItem(key) || "null"); } catch (e) { return null; }
  }
  function write(kind, key, val) {
    var s = store(kind);
    if (!s) return;
    try { s.setItem(key, JSON.stringify(val)); } catch (e) { /* storage full or blocked */ }
  }

  // 1. capture
  var params;
  try { params = new URLSearchParams(window.location.search); } catch (e) { params = null; }
  var found = {};
  var any = false;
  if (params) {
    KEYS.forEach(function (k) {
      var v = params.get(k);
      if (v) { found[k] = v.slice(0, 120); any = true; }
    });
  }
  if (any) {
    write("sessionStorage", SESSION_KEY, found);
    var first = read("localStorage", FIRST_KEY);
    if (!first || !first.t || Date.now() - first.t > 30 * 864e5) {
      write("localStorage", FIRST_KEY, { t: Date.now(), utm: found });
    }
    // clean address bar (canonical links never carry utm_ anyway)
    try {
      KEYS.forEach(function (k) { params.delete(k); });
      var q = params.toString();
      window.history.replaceState(window.history.state, "", window.location.pathname + (q ? "?" + q : "") + window.location.hash);
    } catch (e) { /* old browser */ }
  }

  function campaign() {
    var s = read("sessionStorage", SESSION_KEY);
    if (s) return s;
    var f = read("localStorage", FIRST_KEY);
    return f && f.utm && Date.now() - f.t <= 30 * 864e5 ? f.utm : {};
  }
  window.soCampaign = campaign;

  // 2. Clarity tags
  function tagClarity() {
    var c = campaign();
    if (typeof window.clarity !== "function") return false;
    KEYS.forEach(function (k) { if (c[k]) { try { window.clarity("set", k, c[k]); } catch (e) {} } });
    return true;
  }
  if (!tagClarity()) setTimeout(tagClarity, 2500);

  // 3. events
  function label() {
    var c = campaign();
    var parts = KEYS.map(function (k) { return c[k] || "-"; });
    return parts.join(" / ") === "- / - / - / -" ? "direct" : parts.join(" / ");
  }
  var queue = [];
  function flush() {
    if (!window.goatcounter || typeof window.goatcounter.count !== "function") return false;
    while (queue.length) {
      var ev = queue.shift();
      try { window.goatcounter.count({ path: ev.name, title: ev.detail + " · " + label(), event: true }); } catch (e) {}
    }
    return true;
  }
  function track(name, detail) {
    queue.push({ name: name, detail: detail || window.location.pathname });
    if (typeof window.clarity === "function") { try { window.clarity("event", name); } catch (e) {} }
    if (typeof window.gtag === "function") {
      var c = campaign(), ev = { item: detail || window.location.pathname };
      var GA = { utm_source: "campaign_source", utm_medium: "campaign_medium", utm_campaign: "campaign_name", utm_content: "campaign_content" };
      KEYS.forEach(function (k) { if (c[k]) ev[GA[k]] = c[k]; });
      try { window.gtag("event", name.replace(/-/g, "_"), ev); } catch (e) {}
    }
    if (!flush()) {
      var tries = 0;
      var t = setInterval(function () { if (flush() || ++tries > 20) clearInterval(t); }, 500);
    }
  }
  window.soTrack = track;

  // scorecard view
  var m = window.location.pathname.match(/^\/stayodds\/([^/]+)\/?$/);
  if (m) track("scorecard-view", m[1]);

  // comparison run: matchup pages, and the comparator when a pair (?a=&b=) is shown
  var mm = window.location.pathname.match(/^\/compare\/([^/]+-vs-[^/]+)\/?$/);
  if (mm) track("comparison-run", mm[1]);
  var lastPair = "";
  function checkPair() {
    try {
      var p = new URLSearchParams(window.location.search);
      var a = p.get("a"), b = p.get("b");
      if (a && b) {
        var key = [a, b].sort().join("-vs-");
        if (key !== lastPair) { lastPair = key; track("comparison-run", key); }
      }
    } catch (e) {}
  }
  ["pushState", "replaceState"].forEach(function (fn) {
    var orig = window.history[fn];
    if (typeof orig !== "function") return;
    window.history[fn] = function () {
      var r = orig.apply(this, arguments);
      setTimeout(checkPair, 0);
      return r;
    };
  });
  window.addEventListener("popstate", checkPair);
  checkPair();

  // store clicks (+ attribution parameters on the store links)
  function storeKind(href) {
    if (/apps\.apple\.com\//.test(href)) return "app-store-click";
    if (/play\.google\.com\/store\/apps/.test(href)) return "google-play-click";
    return "";
  }
  function decorate(a) {
    var href = a.getAttribute("href") || "";
    var kind = storeKind(href);
    if (!kind || a.dataset.soUtm) return kind;
    var c = campaign();
    try {
      var u = new URL(href, window.location.href);
      if (kind === "app-store-click") {
        // App Store Connect campaign analytics: provider token (pt, Oliver's provider 117846794) + campaign (ct).
        u.searchParams.set("pt", "117846794");
        u.searchParams.set("mt", "8");
        u.searchParams.set("ct", (c.utm_campaign || c.utm_source || "stayodds-web").slice(0, 40));
      } else {
        var ref = "utm_source=" + encodeURIComponent(c.utm_source || "stayodds.com") +
          "&utm_medium=" + encodeURIComponent(c.utm_medium || "web") +
          (c.utm_campaign ? "&utm_campaign=" + encodeURIComponent(c.utm_campaign) : "") +
          (c.utm_content ? "&utm_content=" + encodeURIComponent(c.utm_content) : "");
        u.searchParams.set("referrer", ref);
      }
      a.setAttribute("href", u.toString());
      a.dataset.soUtm = "1";
    } catch (e) {}
    return kind;
  }
  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var kind = decorate(a);
    if (kind) track(kind, window.location.pathname);
  }, true);
  document.addEventListener("pointerdown", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (a) decorate(a);
  }, true);
})();
