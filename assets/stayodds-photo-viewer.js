/* StayOdds photo viewer: tap any hotel photo to see every photo full size (swipe, arrows, keys). v1 */
(function () {
  if (window.__soPhotoViewer) return;
  window.__soPhotoViewer = 1;
  var t = function (s) { return (window.soT && window.soT(s)) || s; };
  var css = document.createElement("style");
  css.textContent =
    ".so2-ph{all:unset;position:relative;cursor:zoom-in;display:block;border-radius:12px;overflow:hidden}" +
    ".so2-ph img{transition:transform .25s}.so2-ph:hover img{transform:scale(1.04)}" +
    ".so2-ph:focus-visible{outline:3px solid #E8501A;outline-offset:2px}" +
    ".so2-ph>.so2-phmore{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(20,16,12,.55);color:#fff;font:800 22px Poppins,system-ui,sans-serif}" +
    ".detail-hero .yt-stage>img{cursor:zoom-in}" +
    ".so-pv{position:fixed;inset:0;z-index:2147483000;background:#0C0A08;display:flex;flex-direction:column;color:#fff;font-family:Poppins,system-ui,sans-serif}" +
    ".so-pv-top{display:flex;justify-content:space-between;align-items:center;padding:14px 20px;font-size:15px;font-weight:600;gap:12px;flex:0 0 auto}" +
    ".so-pv-top button{all:unset;cursor:pointer;background:rgba(255,255,255,.14);border-radius:999px;padding:8px 16px;font-weight:700}" +
    ".so-pv-stage{flex:1 1 auto;min-height:0;position:relative;display:flex;align-items:center;justify-content:center;padding:8px 68px;touch-action:pan-y}" +
    ".so-pv-stage img{width:auto;height:auto;max-width:100%;max-height:100%;object-fit:contain;border-radius:14px;user-select:none;box-shadow:0 20px 60px rgba(0,0,0,.55)}" +
    ".so-pv-nav{all:unset;cursor:pointer;position:absolute;top:50%;transform:translateY(-50%);width:52px;height:52px;border-radius:50%;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;font-size:28px;z-index:2}" +
    ".so-pv-nav:hover{background:#E8501A}.so-pv-prev{left:14px}.so-pv-next{right:14px}" +
    ".so-pv-strip{display:flex;gap:8px;overflow-x:auto;padding:12px 18px 18px;justify-content:safe center;flex:0 0 auto}" +
    ".so-pv-strip button{all:unset;cursor:pointer;flex:0 0 auto;width:86px;height:58px;border-radius:8px;overflow:hidden;opacity:.55;outline:2px solid transparent}" +
    ".so-pv-strip button[aria-current=true]{opacity:1;outline-color:#E8501A}" +
    ".so-pv-strip img{width:100%;height:100%;object-fit:cover}" +
    "@media(max-width:760px){.so-pv-stage{padding:6px 10px}.so-pv-nav{display:none}.so-pv-strip button{width:64px;height:44px}}";
  document.head.appendChild(css);

  function open(list, start, name) {
    var i = start || 0, last = document.activeElement;
    var el = document.createElement("div");
    el.className = "so-pv";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-label", name || t("Photos"));
    el.innerHTML =
      '<div class="so-pv-top"><span class="so-pv-cap"></span><button type="button" class="so-pv-x">' + t("Close ✕") + "</button></div>" +
      '<div class="so-pv-stage"><button type="button" class="so-pv-nav so-pv-prev" aria-label="' + t("Previous photo") + '">‹</button>' +
      '<img alt="" referrerpolicy="no-referrer" /><button type="button" class="so-pv-nav so-pv-next" aria-label="' + t("Next photo") + '">›</button></div>' +
      '<div class="so-pv-strip"></div>';
    var img = el.querySelector(".so-pv-stage img"), cap = el.querySelector(".so-pv-cap"), strip = el.querySelector(".so-pv-strip");
    list.forEach(function (u, k) {
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", t("Photo") + " " + (k + 1));
      b.innerHTML = '<img loading="lazy" referrerpolicy="no-referrer" alt="" src="' + u.replace(/"/g, "&quot;") + '">';
      b.onclick = function () { show(k); };
      strip.appendChild(b);
    });
    function show(k) {
      i = (k + list.length) % list.length;
      img.src = list[i];
      img.alt = (name || "") + ", " + t("photo") + " " + (i + 1);
      cap.textContent = (name ? name + " · " : "") + (i + 1) + " / " + list.length;
      [].forEach.call(strip.children, function (b, k2) { b.setAttribute("aria-current", k2 === i ? "true" : "false"); });
      var cur = strip.children[i];
      if (cur && cur.scrollIntoView) cur.scrollIntoView({ block: "nearest", inline: "center" });
    }
    function close() {
      document.removeEventListener("keydown", key);
      el.remove();
      document.documentElement.style.overflow = "";
      if (last && last.focus) last.focus();
    }
    function key(e) {
      if (e.key === "Escape") close();
      else if (e.key === "ArrowRight") show(i + 1);
      else if (e.key === "ArrowLeft") show(i - 1);
    }
    el.querySelector(".so-pv-x").onclick = close;
    el.querySelector(".so-pv-prev").onclick = function () { show(i - 1); };
    el.querySelector(".so-pv-next").onclick = function () { show(i + 1); };
    el.querySelector(".so-pv-stage").addEventListener("click", function (e) { if (e.target === this) close(); });
    var x0 = null;
    img.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    img.addEventListener("touchend", function (e) {
      if (x0 == null) return;
      var dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1));
      x0 = null;
    });
    document.addEventListener("keydown", key);
    document.body.appendChild(el);
    document.documentElement.style.overflow = "hidden";
    show(i);
    el.querySelector(".so-pv-x").focus();
  }
  window.soOpenPhotos = open;

  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".so2-ph");
    var heroImg = !b && e.target.matches && e.target.matches(".detail-hero .yt-stage>img") ? e.target : null;
    if (!b && !heroImg) return;
    var wrap = document.querySelector(".so2-photos[data-photos]");
    if (!wrap) return;
    var list;
    try { list = JSON.parse(wrap.getAttribute("data-photos")); } catch (err) { return; }
    if (!list || !list.length) return;
    e.preventDefault();
    open(list, b ? +b.getAttribute("data-ph") || 0 : 0, wrap.getAttribute("data-name"));
  });
})();
