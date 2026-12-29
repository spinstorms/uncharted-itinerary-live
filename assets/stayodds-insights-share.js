/* Insights page: a Share button on every insight. It makes a branded share card (PNG) of that insight
   to post or save, or copies a link straight to it. The image library loads only when someone shares. */
(function () {
  var sections = [].slice.call(document.querySelectorAll("section.panel")).filter(function (s) {
    return s.querySelector("h2") && !/for hotels/i.test(s.getAttribute("aria-label") || "");
  });
  if (!document.querySelector(".gi")) return;
  var LIB = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
  var css = document.createElement("style");
  css.textContent = "section.panel{position:relative}" +
    ".so-share{position:absolute;top:16px;right:16px;display:flex;gap:6px;z-index:5}" +
    ".so-share button{display:inline-flex;align-items:center;gap:6px;border:1.5px solid #EDE4D8;background:#fff;color:#1B1A17;border-radius:999px;padding:7px 12px;font:600 13px/1 inherit;cursor:pointer}" +
    ".so-share button:hover{border-color:#E8501A;color:#C2410C}" +
    ".so-share .so-share-main{background:#E8501A;border-color:#E8501A;color:#fff}.so-share .so-share-main:hover{background:#C2410C;color:#fff}" +
    ".so-share svg{width:15px;height:15px}" +
    "section.panel>h2,section.panel>.eyebrow{padding-right:210px}" +
    "@media (max-width:640px){.so-share{position:static;margin:0 0 10px;justify-content:flex-end}section.panel>h2,section.panel>.eyebrow{padding-right:0}}" +
    ".so-share-toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#1B1A17;color:#fff;padding:10px 16px;border-radius:999px;font:600 14px/1.2 inherit;z-index:9999}";
  document.head.appendChild(css);

  var ICON_SHARE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M16 6l-4-4-4 4"/><path d="M12 2v13"/></svg>';
  var ICON_LINK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>';

  function toast(msg) {
    var t = document.createElement("div"); t.className = "so-share-toast"; t.textContent = msg;
    document.body.appendChild(t); setTimeout(function () { t.remove(); }, 2200);
  }
  function loadLib() {
    if (window.html2canvas) return Promise.resolve(window.html2canvas);
    return new Promise(function (ok, bad) {
      var s = document.createElement("script"); s.src = LIB; s.async = true;
      s.onload = function () { ok(window.html2canvas); }; s.onerror = bad; document.head.appendChild(s);
    });
  }
  function anchorOf(sec, i) {
    var el = sec.querySelector(".eyebrow[id]") || sec.querySelector("h2[id]");
    if (!el) { sec.id = sec.id || "insight-" + (i + 1); return sec.id; }
    return el.id;
  }
  function slug(t) { return (t || "insight").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50); }

  // Everything a picture needs is waited for: letters, photos and logos (a chart drawn too early came out empty)
  function dataUrl(src) {
    return fetch(src).then(function (r) { if (!r.ok) throw 0; return r.blob(); }).then(function (b) {
      return new Promise(function (ok, bad) { var f = new FileReader(); f.onload = function () { ok(f.result); }; f.onerror = bad; f.readAsDataURL(b); });
    });
  }
  var FONT = null; // our letters, put inside each chart: a chart turned into a picture cannot see the page's fonts
  function chartFont() {
    if (!FONT) FONT = fetch("https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;700;800&display=swap").then(function (r) { return r.text(); }).then(function (t) {
      var faces = t.split("@font-face").slice(1).filter(function (f) { return /U\+0000-00FF|U\+0100/.test(f); });
      return Promise.all(faces.map(function (f) {
        var u = (f.match(/url\(([^)]+)\)/) || [])[1];
        return dataUrl(u).then(function (d) { return "@font-face" + f.replace(u, d).replace(/\}[^}]*$/, "}"); });
      })).then(function (l) { return l.join("\n"); });
    }).catch(function () { return ""; });
    return FONT;
  }
  function ready(body) {
    var jobs = [].map.call(body.querySelectorAll("img"), function (im) {
      im.loading = "eager";
      return new Promise(function (ok) {
        if (im.complete && im.naturalWidth) return ok();
        im.onload = ok; im.onerror = function () { im.remove(); ok(); };
        setTimeout(ok, 6000);
      });
    });
    [].forEach.call(body.querySelectorAll("svg image"), function (im) {
      jobs.push(dataUrl(im.getAttribute("href")).then(function (d) {
        im.setAttribute("href", d); im.setAttributeNS("http://www.w3.org/1999/xlink", "href", d);
      }).catch(function () { im.remove(); }));
    });
    if (body.querySelector("svg[viewBox] text")) jobs.push(chartFont().then(function (css) {
      [].forEach.call(body.querySelectorAll("svg"), function (svg) {
        if (!svg.querySelector("text")) return;
        var st = document.createElementNS("http://www.w3.org/2000/svg", "style");
        st.textContent = css + " text{font-family:Poppins,Arial,sans-serif}";
        svg.insertBefore(st, svg.firstChild);
        var vb = svg.getAttribute("viewBox").split(" "), w = svg.getBoundingClientRect().width;
        svg.setAttribute("width", w); svg.setAttribute("height", w * vb[3] / vb[2]);
      });
    }));
    if (document.fonts && document.fonts.ready) jobs.push(document.fonts.ready);
    return Promise.all(jobs).then(function () { return new Promise(function (ok) { requestAnimationFrame(function () { requestAnimationFrame(ok); }); }); });
  }

  // The picture library squashes a photo that should fill its box: the same photo as a background keeps its shape
  function covers(body) {
    [].forEach.call(body.querySelectorAll("img"), function (im) {
      var cs = getComputedStyle(im), w = im.offsetWidth, h = im.offsetHeight;
      if (cs.objectFit !== "cover" || !w || !h) return;
      var d = document.createElement("div"), css = "width:" + w + "px;height:" + h + "px;border-radius:" + cs.borderRadius + ";background:url('" + im.src + "') center/cover no-repeat;flex:none;position:" + cs.position;
      if (cs.position === "absolute") css += ";left:" + im.offsetLeft + "px;top:" + im.offsetTop + "px;z-index:" + cs.zIndex;
      d.className = im.className;
      d.style.cssText = css.split(";").map(function (r) { return r + "!important"; }).join(";");
      im.replaceWith(d);
    });
  }

  // The picture library does not know the newer way of writing mixed colours, and gives up on the whole picture
  function plainColours(card) {
    var props = ["color", "backgroundColor", "backgroundImage", "boxShadow", "borderTopColor", "borderRightColor", "borderBottomColor", "borderLeftColor"];
    [card].concat([].slice.call(card.querySelectorAll("*"))).forEach(function (el) {
      var cs = getComputedStyle(el);
      props.forEach(function (p) {
        if (!/color\(srgb/.test(cs[p] || "")) return;
        var name = p.replace(/[A-Z]/g, function (c) { return "-" + c.toLowerCase(); });
        el.style.setProperty(name, cs[p].replace(/color\(srgb ([\d.e-]+) ([\d.e-]+) ([\d.e-]+)(?: \/ ([\d.]+))?\)/g, function (m, r, g, b, a) {
          return "rgba(" + [r, g, b].map(function (v) { return Math.round(v * 255); }).join(",") + "," + (a == null ? 1 : a) + ")";
        }), "important");
      });
    });
  }

  // The card: the insight itself on a white panel, with the StayOdds name above and the link below.
  // Laid out as wide as a phone and drawn at twice the size, so the words can be read in a feed.
  var WIDE = 540, SCALE = 2, MAX_ROWS = 8;
  function buildCard(sec) {
    var card = document.createElement("div");
    card.className = "gi so-share-shot";
    card.style.cssText = "position:fixed;left:-10000px;top:0;width:" + WIDE + "px;padding:26px 24px 24px;box-sizing:border-box;background:#FFE6D6;color:#1B1A17";
    var fam = getComputedStyle(sec).fontFamily;
    card.style.fontFamily = fam;
    var still = document.createElement("style");
    still.textContent = ".so-share-shot *,.so-share-shot *::before,.so-share-shot *::after{animation:none!important;transition:none!important}" +
      ".so-share-shot .so-wait,.so-share-shot .so-rise{opacity:1!important;transform:none!important}" +
      // the picture library measures letters with a tiny image; the site's own rule for images pushed every word down
      "img[src^='data:image/gif;base64,R0lGOD']{display:inline!important}" +
      ".so-share-shot #disappoint{grid-template-columns:1fr!important}.so-share-shot .pt{min-height:270px!important;z-index:0}.so-share-shot .so-shot-rank{display:block;padding:9px 14px;line-height:1.1;font-weight:800;font-size:19px;color:#E8501A}.so-share-shot .mod{max-width:none!important}" +
      ".so-share-shot .panel::before{background:var(--tone)!important}" +
      ".so-share-shot .panel>h2,.so-share-shot .panel>.eyebrow{padding-right:0!important}" +
      ".so-share-shot .panel>h2{font-size:27px!important;line-height:1.18!important}.so-share-shot .panel>.sub{font-size:15px!important}" +
      ".so-share-shot .gi-brandstrip{display:flex!important;flex-wrap:nowrap!important;gap:10px!important;padding:0!important;margin:0 0 16px!important}" +
      ".so-share-shot .gi-brandstrip>*{flex:1 1 0!important;min-width:0!important;height:46px!important;padding:8px 12px!important;display:flex!important;align-items:center!important;justify-content:center!important;box-shadow:none!important}" +
      ".so-share-shot .gi-brandstrip img{max-width:100%!important;height:auto!important;max-height:28px!important;width:auto!important}";
    card.appendChild(still);
    var head = document.createElement("div");
    head.style.cssText = "display:flex;align-items:center;justify-content:space-between;margin-bottom:16px";
    head.innerHTML = '<div style="display:flex;align-items:center;gap:8px"><img src="/assets/stayodds-favicon-128.png?v=5" alt="" style="width:26px;height:26px"><span style="font-weight:800;font-size:27px;line-height:1.2">StayOdds<span style="color:#E8501A">.</span></span></div>' +
      '<span style="font-weight:700;font-size:14px;color:#C2410C">Guest insights</span>';
    var body = sec.cloneNode(true);
    [].forEach.call(body.querySelectorAll(".eyebrow"), function (n) { n.textContent = n.textContent.trim().toUpperCase(); n.style.setProperty("text-transform", "none", "important"); n.style.setProperty("font-family", "Poppins, sans-serif", "important"); n.style.setProperty("padding", "5px 13px", "important"); n.style.setProperty("white-space", "nowrap", "important"); n.style.setProperty("letter-spacing", "0", "important"); n.style.setProperty("font-size", "13px", "important"); });
    // the rank on a photo is a button on the page: in a picture it is just the words
    [].forEach.call(body.querySelectorAll(".so-rl-btn"), function (b) {
      var t = document.createElement("span"), small = b.querySelector("small");
      if (small) small.remove();
      t.className = "so-shot-rank"; t.textContent = b.textContent.trim();
      b.replaceWith(t);
    });
    [].forEach.call(body.querySelectorAll(".so-share, script, button, select, label, .note"), function (n) { n.remove(); });
    [].forEach.call(body.querySelectorAll("[class]"), function (n) { n.classList.remove("so-wait", "so-rise"); });
    body.classList.remove("so-wait", "so-rise");
    // at most four logos in one tidy row, and none where the chart shows them already
    [].forEach.call(body.querySelectorAll(".gi-brandstrip"), function (st) {
      if (sec.querySelector("svg image")) return st.remove();
      [].slice.call(st.children, 4).forEach(function (n) { n.remove(); });
    });
    // photos from other sites cannot go into a picture: use our own copy, named in the photo's fallback
    [].forEach.call(body.querySelectorAll("img"), function (im) {
      var src = im.getAttribute("src") || "", own = ((im.getAttribute("onerror") || "").match(/this\.src='([^']+)'/) || [])[1];
      im.removeAttribute("onerror");
      if (/^https?:/i.test(src) && src.indexOf(location.origin) !== 0) { if (own) im.src = own; else im.remove(); }
    });
    body.style.cssText += ";margin:0!important;box-shadow:none;max-width:none;width:auto;background:#FFFFFF;border-radius:22px;padding:22px!important;border:0";
    var foot = document.createElement("div");
    foot.style.cssText = "display:flex;justify-content:space-between;align-items:center;margin-top:16px;font-size:15px;font-weight:700;color:#1B1A17";
    foot.innerHTML = '<span>stayodds.com/insights</span><span style="font-weight:600;color:#4A443C">Over 4,000 hotels rated</span>';
    card.appendChild(head); card.appendChild(body); card.appendChild(foot);
    document.body.appendChild(card);
    // charts are drawn again for this width; long lists show their first eight, boxes with several hotels in each their first four
    [].forEach.call(body.querySelectorAll(".chart[id]"), function (box) {
      var draw = window.giCharts && window.giCharts[box.id];
      if (draw) draw(box, Math.floor(box.clientWidth), MAX_ROWS);
    });
    [].forEach.call(body.querySelectorAll("div,ol,ul"), function (list) {
      if (list.closest("svg") || list.children.length <= 4 || list.classList.contains("yi-year") || list.classList.contains("yi-strip")) return;
      var box = list.querySelector(":scope > .idea, :scope > .pt, :scope > li .gi-thumb");
      [].slice.call(list.children, box ? 4 : MAX_ROWS).forEach(function (n) { n.remove(); });
    });
    // "hover" and "click" mean nothing in a picture
    [].forEach.call(body.querySelectorAll(".sub"), function (n) {
      n.textContent = n.textContent.replace(/;\s*(hover|tap|click)[^.]*\./gi, ".").replace(/\s*[^.]*\b(hover|tap|click)\b[^.]*\./gi, "").trim();
    });
    plainColours(card);
    return ready(body).then(function () { covers(body); return card; });
  }
  function makeImage(sec) {
    return Promise.all([loadLib(), buildCard(sec)]).then(function (all) {
      var card = all[1];
      return all[0](card, { scale: SCALE, backgroundColor: "#FFE6D6", useCORS: true, logging: false }).then(function (canvas) {
        card.remove();
        return new Promise(function (ok) { canvas.toBlob(ok, "image/png"); });
      }, function (e) { card.remove(); throw e; });
    });
  }
  window.soInsightImage = makeImage;

  function addShare(sec, i, baseUrl) {
    if (sec.querySelector(".so-share")) return;
    var title = sec.querySelector("h2").textContent.trim();
    var url = baseUrl || (location.origin + "/insights/#" + anchorOf(sec, i));
    var bar = document.createElement("div"); bar.className = "so-share";
    var main = document.createElement("button"); main.type = "button"; main.className = "so-share-main";
    main.innerHTML = ICON_SHARE + "<span>Share</span>"; main.title = "Share this insight as an image";
    var copy = document.createElement("button"); copy.type = "button";
    copy.innerHTML = ICON_LINK + "<span>Copy link</span>"; copy.title = "Copy a link to this insight";
    bar.appendChild(main); bar.appendChild(copy);
    sec.insertBefore(bar, sec.firstChild);

    copy.addEventListener("click", function () {
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(
        function () { toast("Link copied"); },
        function () { window.prompt("Copy this link", url); });
    });
    main.addEventListener("click", function () {
      var label = main.querySelector("span"), was = label.textContent;
      label.textContent = "Making image…"; main.disabled = true;
      makeImage(sec).then(function (blob) {
        var name = "stayodds-" + slug(title) + ".png";
        var file = new File([blob], name, { type: "image/png" });
        var text = title + ", from StayOdds guest insights";
        if (navigator.canShare && navigator.canShare({ files: [file] })) {
          return navigator.share({ files: [file], title: text, text: text + " " + url }).catch(function () {});
        }
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
        toast("Image saved");
      }).catch(function () {
        toast("Couldn't make the image, so the link was copied instead");
        if (navigator.clipboard) navigator.clipboard.writeText(url);
      }).then(function () { label.textContent = was; main.disabled = false; });
    });
  }
  sections.forEach(function (sec, i) { addShare(sec, i); });
  window.soAddInsightShare = function (sec, url) { addShare(sec, 0, url); };
})();
