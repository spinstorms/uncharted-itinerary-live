/* Tiles and cards come up gently the first time they are scrolled to (28 Dec 2026). Nothing on the first screen waits, nothing
   moves for somebody who asked for less movement, and a page without this script shows everything as usual. */
(function () {
  // the weather tile on a hotel's page shows this month, whenever the page was built
  var wx = document.querySelector(".pt[data-high]"), high = wx ? wx.dataset.high.split(",") : [], now = new Date().getMonth();
  if (high.length === 12) {
    wx.querySelector(".pt-big").textContent = high[now] + "°";
    wx.querySelector(".pt-s span").textContent = "January February March April May June July August September October November December".split(" ")[now];
  }
  // a section that turned out to be empty: the tile goes to the dates instead of nowhere
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest(".sh-tiles a");
    if (a && !document.querySelector(a.getAttribute("href"))) a.setAttribute("href", a.classList.contains("is-price") ? "#so2-dates" : "#before-book");
  });
  if (!window.IntersectionObserver || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var WHAT = ".pt,.so-t,.co-card,.tf-card,.consensus-card,.al-row,.tl-card,.tf,.gi-hero,.panel,.so3-group,#soYear,#soWx", seen = new WeakSet();
  var io = new IntersectionObserver(function (es) {
    var k = 0;
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      var el = e.target;
      io.unobserve(el);
      el.style.setProperty("--rd", Math.min(k++, 5) * 0.06 + "s");
      el.classList.remove("so-wait");
      el.classList.add("so-rise");
      el.addEventListener("animationend", function done(ev) { if (ev.target !== el) return; el.classList.remove("so-rise"); el.removeEventListener("animationend", done); });
    });
  }, { rootMargin: "0px 0px 60px" });
  function take(root) {
    [].forEach.call(root.querySelectorAll ? root.querySelectorAll(WHAT) : [], function (el) {
      if (seen.has(el)) return;
      seen.add(el);
      if (el.parentElement && el.parentElement.closest(WHAT)) return; // the box around it already moves
      if (el.getBoundingClientRect().top < innerHeight + 60) return; // already on the screen
      el.classList.add("so-wait");
      io.observe(el);
    });
  }
  take(document);
  new MutationObserver(function (ms) { ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1 && n.parentNode) take(n.parentNode); }); }); })
    .observe(document.querySelector("main") || document.body, { childList: true, subtree: true });
})();
