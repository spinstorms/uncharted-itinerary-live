/* The full list behind every "3rd of 28": click it to see every hotel in that list, ranked by guests, with
   this hotel highlighted. Lists come from /insights/ranks/<list>.json (rebuilt with the site).
   Used on hotel pages (How Guests Rank It) and on /insights/ (award winners, brand tabs). */
(function () {
  var BASE = "/insights/ranks/";
  var map = null, mapP = null;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ord(n) { var s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function slug() {
    var t = [].slice.call(arguments).filter(Boolean).join("-");
    t = t.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/&/g, "and").replace(/£/g, "");
    return t.replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  }
  function getMap() {
    if (map) return Promise.resolve(map);
    if (!mapP) mapP = fetch(BASE + "hotels.json").then(function (r) { return r.json(); }).then(function (m) { map = m; return m; });
    return mapP;
  }
  var css = document.createElement("style");
  css.textContent =
    ".so-rl-btn{display:inline;border:0;background:none;padding:0;margin:0;font:inherit;color:inherit;cursor:pointer;text-align:left;text-decoration:underline;text-decoration-color:rgba(232,80,26,.45);text-underline-offset:3px}" +
    ".so-rl-btn:hover{text-decoration-color:#E8501A}" +
    ".so-rl-more{display:inline-flex;align-items:center;gap:4px;margin-left:8px;border:1.5px solid #E8501A;background:#fff;color:#C2410C;border-radius:999px;padding:3px 10px;font:700 12px/1.3 inherit;cursor:pointer;vertical-align:middle;text-decoration:none}" +
    ".so-rl-back{position:fixed;inset:0;z-index:2000;background:rgba(20,18,15,.45);display:flex;align-items:center;justify-content:center;padding:20px}" +
    ".so-rl{background:#fff;color:#1B1A17;width:min(720px,100%);max-height:min(86vh,900px);border-radius:18px;display:flex;flex-direction:column;box-shadow:0 24px 60px rgba(0,0,0,.25);overflow:hidden}" +
    ".so-rl-head{display:flex;align-items:flex-start;gap:12px;padding:18px 20px 12px;border-bottom:1px solid #F1EBE2}" +
    ".so-rl-head h3{margin:0;font-size:19px;line-height:1.25}.so-rl-head p{margin:4px 0 0;font-size:13px;color:#6B6257}" +
    ".so-rl-x{margin-left:auto;border:0;background:#F6EFE6;border-radius:999px;width:36px;height:36px;font-size:18px;cursor:pointer;flex:none}" +
    ".so-rl-body{overflow-y:auto;padding:6px 12px 16px}" +
    ".so-rl-row{display:grid;grid-template-columns:34px minmax(0,1fr) 110px 40px;gap:10px;align-items:center;padding:9px 8px;border-radius:10px}" +
    ".so-rl-row.me{background:#FFF1E8;outline:1.5px solid #F2763F}" +
    ".so-rl-row .r{font-weight:800;color:#8A8178;text-align:right}.so-rl-row a{color:#1B1A17;font-weight:600;text-decoration:none}.so-rl-row a:hover{color:#C2410C}" +
    ".so-rl-row small{display:block;font-size:12px;color:#6B6257;font-weight:400}" +
    ".so-rl-bar{height:8px;border-radius:5px;background:#EEE7DC;position:relative}.so-rl-bar i{position:absolute;left:0;top:0;bottom:0;border-radius:5px;background:#E8501A}" +
    ".so-rl-row .s{font-weight:800;text-align:right}" +
    "@media (max-width:560px){.so-rl-back{padding:0;align-items:flex-end}.so-rl{max-height:92vh;border-radius:18px 18px 0 0}.so-rl-row{grid-template-columns:28px minmax(0,1fr) 36px}.so-rl-bar{display:none}}";
  document.head.appendChild(css);

  function open(key, me, label) {
    var back = document.createElement("div"); back.className = "so-rl-back";
    back.innerHTML = '<div class="so-rl" role="dialog" aria-modal="true"><div class="so-rl-head"><div><h3>Loading…</h3></div>' +
      '<button type="button" class="so-rl-x" aria-label="Close">✕</button></div><div class="so-rl-body"></div></div>';
    document.body.appendChild(back);
    var prevOverflow = document.body.style.overflow; document.body.style.overflow = "hidden";
    function close() { back.remove(); document.body.style.overflow = prevOverflow; document.removeEventListener("keydown", onKey); }
    function onKey(e) { if (e.key === "Escape") close(); }
    document.addEventListener("keydown", onKey);
    back.addEventListener("click", function (e) { if (e.target === back) close(); });
    back.querySelector(".so-rl-x").addEventListener("click", close);
    fetch(BASE + key + ".json").then(function (r) { return r.json(); }).then(function (d) {
      var rows = d.rows || [], lo = Math.min.apply(null, rows.map(function (x) { return x.g; })) - 2;
      var meIdx = -1;
      back.querySelector(".so-rl-head div").innerHTML = "<h3>" + esc(label || d.title) + "</h3><p>" + rows.length +
        " hotels ranked by guest score (20+ reviews)" + (/price/.test(key) ? ". Price level from our latest nightly price check." : ".") + "</p>";
      back.querySelector(".so-rl-body").innerHTML = rows.map(function (x, i) {
        if (x.id === me) meIdx = i;
        var w = Math.max(3, Math.round((x.g - lo) / Math.max(1, 100 - lo) * 100));
        return '<div class="so-rl-row' + (x.id === me ? " me" : "") + '"><span class="r">' + (i + 1) + '</span><span><a href="/stayodds/' + esc(x.id) + '/">' + esc(x.name) + "</a><small>" +
          esc(x.where) + " · " + Number(x.rc).toLocaleString("en-GB") + " reviews" + (x.gbp ? " · from £" + Number(x.gbp).toLocaleString("en-GB") : "") + (x.id === me ? " · this hotel" : "") +
          '</small></span><span class="so-rl-bar"><i style="width:' + w + '%"></i></span><span class="s">' + x.g + "</span></div>";
      }).join("");
      if (meIdx > 4) { var el = back.querySelectorAll(".so-rl-row")[meIdx]; el.scrollIntoView({ block: "center" }); }
    }).catch(function () { back.querySelector(".so-rl-head div").innerHTML = "<h3>Couldn’t load this list</h3><p>Please try again.</p>"; });
  }
  window.soRankList = open;
  window.soRankSlug = slug;
  // Insights and brand tabs: anything marked data-rank-list / data-rank-country / data-rank-hotel opens its list
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-rank-list],[data-rank-country],[data-rank-hotel]");
    if (!t) return;
    e.preventDefault();
    var me = t.getAttribute("data-rank-me") || t.getAttribute("data-rank-hotel") || "";
    if (t.hasAttribute("data-rank-list")) return open(t.getAttribute("data-rank-list"), me);
    if (t.hasAttribute("data-rank-country")) return open(slug("area", "country", t.getAttribute("data-rank-country")), me);
    getMap().then(function (m) { var k = (m[me] || {})[t.getAttribute("data-rank-kind") || "area"]; if (k) open(k, me); });
  });

  // Hotel pages: the two "Nth of N" lines in How Guests Rank It
  var box = document.getElementById("guest-rank");
  var hm = location.pathname.match(/\/stayodds\/([^/]+)\//);
  if (!box || !hm) return;
  var id = decodeURIComponent(hm[1]);
  getMap().then(function (m) {
    var keys = m[id]; if (!keys) return;
    var titles = [].slice.call(box.querySelectorAll(".key-facts-panel > div")).filter(function (d) {
      return /Guests rank it|Against hotels at a similar price/.test(d.textContent) && d.children.length;
    });
    titles.forEach(function (d) {
      var kind = /similar price/.test(d.textContent) ? "price" : "area";
      if (!keys[kind]) return;
      var n = (d.textContent.match(/of (\d+)/) || [])[1];
      var more = document.createElement("button"); more.type = "button"; more.className = "so-rl-more";
      more.textContent = "See all " + (n || "") + " →";
      more.addEventListener("click", function () { open(keys[kind], id); });
      d.appendChild(more);
      d.style.cursor = "pointer";
      d.addEventListener("click", function (e) { if (e.target !== more) open(keys[kind], id); });
    });
  });
})();
