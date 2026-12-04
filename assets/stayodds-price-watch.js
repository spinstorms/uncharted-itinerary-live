/* StayOdds price-drop alerts (website). Same rules as the apps:
 * - an alert is only for a hotel + dates the visitor switched on, under that hotel's live price
 * - each is re-checked at most once every 12 hours, only when they visit stayodds.com
 * - a drop of 5% (and at least £10) below the lowest price we've shown them shows a banner
 * Stored in this browser only (localStorage). */
(function () {
  var KEY = "so_price_watch_v1";
  var EVERY = 12 * 3600 * 1000;
  var API = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/live-hotel-rates";
  function load() {
    try {
      var l = JSON.parse(localStorage.getItem(KEY) || "[]");
      var today = new Date().toISOString().slice(0, 10);
      return l.filter(function (w) { return w && w.ci >= today; });
    } catch (_) { return []; }
  }
  function save(l) { try { localStorage.setItem(KEY, JSON.stringify(l.slice(0, 20))); } catch (_) {} }
  function key(w) { return w.id + "|" + w.ci + "|" + w.co; }
  function gbp(n) { return "£" + Math.round(n).toLocaleString("en-GB"); }
  function sd(s) { var d = new Date(s + "T12:00:00Z"); return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }); }

  var api = {
    has: function (id, ci, co) { return load().some(function (w) { return key(w) === id + "|" + ci + "|" + co; }); },
    add: function (w) {
      var l = load().filter(function (x) { return key(x) !== key(w); });
      w.low = w.start; w.last = w.start; w.checked = Date.now();
      l.unshift(w); save(l);
    },
    remove: function (id, ci, co) { save(load().filter(function (x) { return key(x) !== id + "|" + ci + "|" + co; })); },
  };
  window.soPriceWatch = api;

  /* button under a live price: soPriceWatch.button(el, {id,name,nid,ci,co,ad,start}) */
  api.button = function (host, w) {
    if (!host || !w || !w.nid) return;
    var b = document.createElement("button");
    b.type = "button";
    b.className = "so-pw-btn";
    function paint() {
      var on = api.has(w.id, w.ci, w.co);
      b.setAttribute("aria-pressed", String(on));
      b.textContent = on ? "🔔 Price alert on: we'll tell you here if it drops" : "🔔 Alert me if this price drops";
    }
    b.addEventListener("click", function () {
      if (api.has(w.id, w.ci, w.co)) api.remove(w.id, w.ci, w.co); else api.add(w);
      paint();
    });
    paint();
    host.appendChild(b);
  };

  var css = document.createElement("style");
  css.textContent =
    ".so-pw-btn{display:inline-flex;align-items:center;gap:6px;margin-top:10px;font:inherit;font-size:14px;font-weight:800;padding:9px 14px;border-radius:999px;border:1px solid #16A34A;background:#fff;color:#166534;cursor:pointer}" +
    ".so-pw-btn[aria-pressed=true]{background:#16A34A;color:#fff}" +
    ".so-pw-bar{position:relative;z-index:50;max-width:1040px;margin:12px auto;padding:0 16px}" +
    ".so-pw-card{display:flex;gap:14px;align-items:center;background:#ECFDF3;border:1px solid #BBF7D0;border-radius:18px;overflow:hidden;text-decoration:none;color:#14271B;box-shadow:0 4px 16px rgba(22,101,52,.12)}" +
    ".so-pw-card img{width:120px;height:96px;object-fit:cover;flex:none;background:#D1FAE5}" +
    ".so-pw-k{font-size:11.5px;font-weight:900;letter-spacing:.08em;color:#15803D}" +
    ".so-pw-n{font-size:17px;font-weight:900;margin:2px 0}" +
    ".so-pw-p{font-size:19px;font-weight:900;color:#15803D}.so-pw-p s{font-size:14px;color:#6B7F70;font-weight:700;margin-right:6px}" +
    ".so-pw-d{font-size:13px;color:#3F5D49}" +
    ".so-pw-x{margin-left:auto;margin-right:12px;border:0;background:none;font-size:20px;color:#3F5D49;cursor:pointer}";
  document.head.appendChild(css);

  function banner(drops) {
    if (!drops.length) return;
    var wrap = document.createElement("div");
    wrap.className = "so-pw-bar";
    drops.forEach(function (w) {
      var a = document.createElement("a");
      a.className = "so-pw-card";
      a.href = "/stayodds/" + encodeURIComponent(w.id) + "/";
      a.innerHTML =
        (w.photo ? '<img alt="" src="' + w.photo.replace(/"/g, "") + '">' : "") +
        '<div><div class="so-pw-k">PRICE DROP · SAVE ' + gbp(w.from - w.last) + '</div><div class="so-pw-n"></div>' +
        '<div class="so-pw-p"><s>' + gbp(w.from) + "</s>" + gbp(w.last) + '</div><div class="so-pw-d">' + sd(w.ci) + " – " + sd(w.co) + " · all-in total</div></div>" +
        '<button class="so-pw-x" type="button" aria-label="Dismiss">×</button>';
      a.querySelector(".so-pw-n").textContent = w.name;
      a.addEventListener("click", function (e) {
        var l = load().map(function (x) { if (key(x) === key(w)) { delete x.from; } return x; });
        save(l);
        if (e.target.classList.contains("so-pw-x")) { e.preventDefault(); a.remove(); }
      });
      wrap.appendChild(a);
    });
    var main = document.querySelector("main") || document.body;
    main.parentNode.insertBefore(wrap, main);
  }

  async function check() {
    var l = load();
    var due = l.filter(function (w) { return Date.now() - (w.checked || 0) > EVERY; });
    for (var i = 0; i < due.length; i++) {
      var w = due[i];
      try {
        var u = API + "?hotel_ids=" + encodeURIComponent(w.nid) + "&checkin=" + w.ci + "&checkout=" + w.co + "&adults=" + (w.ad || 2) + "&currency=GBP";
        var d = await (await fetch(u, { headers: { Accept: "application/json" } })).json();
        var r = d && d.rates && d.rates[w.nid];
        w.checked = Date.now();
        if (r && r.total) {
          w.last = Math.round(r.total);
          if (w.last <= w.low * 0.95 && w.low - w.last >= 10) { w.from = w.low; w.low = w.last; }
        }
      } catch (_) {}
    }
    if (due.length) save(l);
    banner(l.filter(function (w) { return w.from && w.from > w.last; }));
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", check); else check();
})();
