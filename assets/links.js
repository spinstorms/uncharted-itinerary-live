const state = {
  curated: [],
  fromVideos: [],
  activeCategory: "All",
  searchQuery: "",
};

const qs = (sel) => document.querySelector(sel);

function escapeHtml(str = "") {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showToast(message) {
  const toast = qs("#toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.remove("show"), 2400);
}

function formatSyncTime(iso) {
  if (!iso) return "Recently updated";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Recently updated";
  return `Updated ${d.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  })}`;
}

function inferSection(item) {
  const explicit = (item.section || "").toLowerCase();
  if (explicit.includes("shop") || explicit.includes("gear")) return "Shopping & Gear";
  if (explicit.includes("promo") || explicit.includes("offer") || explicit.includes("code")) {
    return "Promotions & Codes";
  }
  const cat = (item.category || "").toLowerCase();
  const url = (item.url || "").toLowerCase();
  if (
    url.includes("amazon") ||
    url.includes("amzn.to") ||
    url.includes("geni.us") ||
    cat.includes("gear") ||
    cat.includes("luggage") ||
    cat.includes("shopping") ||
    cat.includes("resort & beach")
  ) {
    return "Shopping & Gear";
  }
  return "Promotions & Codes";
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    const next = text[i + 1];

    if (inQuotes) {
      if (ch === '"' && next === '"') {
        field += '"';
        i++;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(field.trim());
      field = "";
    } else if (ch === "\n") {
      row.push(field.trim());
      if (row.some((cell) => cell !== "")) rows.push(row);
      row = [];
      field = "";
    } else if (ch !== "\r") {
      field += ch;
    }
  }
  if (field.length || row.length) {
    row.push(field.trim());
    if (row.some((cell) => cell !== "")) rows.push(row);
  }
  if (rows.length < 2) return [];

  const headers = rows[0].map((h) => h.toLowerCase().trim());
  return rows.slice(1).map((vals, idx) => {
    const obj = {};
    headers.forEach((h, i) => {
      obj[h] = (vals[i] || "").trim();
    });
    return { obj, idx: idx + 1 };
  });
}

async function fetchLiveGoogleSheet(csvUrl) {
  const res = await fetch(csvUrl, { cache: "no-store" });
  if (!res.ok) throw new Error(`Sheet HTTP ${res.status}`);
  const csvText = await res.text();
  const parsed = parseCsv(csvText);

  const items = [];
  for (const { obj, idx } of parsed) {
    const active = (obj.active || "true").toLowerCase();
    if (["false", "0", "no", "off"].includes(active)) continue;
    const url = (obj.url || "").trim();
    const title = (obj.title || "").trim();
    if (!url || !title) continue;

    const item = {
      id: `live-sheet-${idx}`,
      source: "curated",
      section: obj.section || "",
      featured: ["true", "1", "yes"].includes((obj.featured || "").toLowerCase()),
      category: obj.category || "Travel & Perks",
      title,
      badge: obj["offer badge"] || obj.badge || "",
      description: obj.description || "",
      promoCode: obj["promo code"] || obj.code || "",
      url,
      buttonLabel: obj["button label"] || "Explore Deal",
      sortOrder: Number(obj["sort order"] || obj.sort || idx) || idx,
    };
    item.section = inferSection(item);
    items.push(item);
  }
  items.sort((a, b) => Number(b.featured) - Number(a.featured) || a.sortOrder - b.sortOrder);
  return items;
}

function publicTrendingCopy(title, category, url) {
  const low = `${title} ${category} ${url}`.toLowerCase();
  if (low.includes("saily")) return ["Travel eSIM", "Fast, reliable international travel eSIM by Nord Security — install in minutes and skip roaming fees.", "Get Saily eSIM"];
  if (low.includes("airalo")) return ["Travel eSIM", "Affordable global and regional travel eSIM data plans across 200+ destinations.", "Explore Airalo"];
  if (low.includes("klook")) return ["Tours & Transfers", "Book airport transfers, island day trips, beach clubs, and local tours across Asia and worldwide.", "Browse Klook"];
  if (low.includes("viator") || low.includes("getyourguide")) return ["Tours & Excursions", "Trusted private drivers, boat excursions, and guided day trips with flexible cancellation.", "Browse Experiences"];
  if (low.includes("wise")) return ["Travel Money", "Multi-currency travel card with the real exchange rate and low fees in IDR, THB, EUR, and USD.", "Get Wise Card"];
  if (low.includes("priority pass")) return ["Airport Lounges", "Access 1,500+ airport lounges worldwide on long-haul economy flights and layovers.", "Explore Priority Pass"];
  if (low.includes("safetywing") || low.includes("heymondo") || low.includes("insurance")) return ["Travel Cover", "Flexible medical and trip protection built for frequent international travelers.", "Check Travel Cover"];
  if (low.includes("nordvpn") || low.includes("surfshark")) return ["Travel Security", "Keep public hotel and airport Wi-Fi private and stream your home apps abroad.", "Get VPN Deal"];
  if (/booking\.com|agoda|trip\.com|expedia|hotels\.com/.test(low)) return ["Hotel Partner", "Compare live luxury resort rates, member deals, and flexible cancellation options.", "Check Live Rates"];
  if (low.includes("mic mini") || low.includes("microphone")) return ["Travel Audio", "Ultra-compact wireless microphone we tested head-to-head on our Bali camera shootout.", "Shop on Amazon"];
  if (low.includes("pocket") || low.includes("dji")) return ["Filming Gear", "Compact 4K pocket gimbal camera gear featured in our real-world travel camera tests.", "Shop on Amazon"];
  if (/amazon|amzn\.to|link\.amazon/.test(low)) return ["Travel Pick", `One of our go-to ${category.toLowerCase()} essentials we pack for luxury resort trips and long-haul flights.`, "Shop on Amazon"];
  return ["Travel Pick", `Recommended ${category.toLowerCase()} partner we use on trips around the world.`, "Explore Offer"];
}

async function fetchTrendingGoogleSheet(csvUrl) {
  const res = await fetch(csvUrl, { cache: "no-store" });
  if (!res.ok) throw new Error(`Trending Sheet HTTP ${res.status}`);
  const csvText = await res.text();
  const parsed = parseCsv(csvText);

  const items = [];
  for (const { obj, idx } of parsed) {
    const rawLink = obj["your affiliate link (paste here)"] || obj["your generated affiliate link"] || obj["affiliate link"] || "";
    const urlMatch = rawLink.match(/https?:\/\/[^\s<>"')\]]+/);
    if (!urlMatch) continue;
    const url = urlMatch[0].replace(/[.,;:!?)>\]]+$/, "");
    const title = obj["travel product / affiliate program"] || obj["product / brand"] || obj.title || "";
    if (!title) continue;
    const codeMatch = rawLink.match(/code\s*[:=]?\s*([A-Z0-9]{4,16})/i);
    const promoCode = codeMatch ? codeMatch[1].toUpperCase() : "";
    const category = obj.category || "Travel & Gear";
    const [badge, description, buttonLabel] = publicTrendingCopy(title, category, url);
    const isPromo = /esim|points|money|tours|hotel|lounge|insurance|security|tpx\.lu|wise\.com|holafly/i.test(`${category} ${url}`);
    const item = {
      id: `live-trending-${idx}`,
      source: "curated",
      section: isPromo ? "Promotions & Codes" : "",
      featured: /saily|airalo|klook|wise|pocket 4|mic mini/i.test(title),
      category,
      title,
      badge,
      description,
      promoCode,
      url,
      buttonLabel,
      sortOrder: 30 + idx,
    };
    item.section = inferSection(item);
    items.push(item);
  }
  return items;
}

function getAllDeals() {
  return [...state.curated, ...state.fromVideos].map((item) => ({
    ...item,
    section: inferSection(item),
  }));
}

// Shelves, in the order a traveller needs them. Codes sit on their own row, so a code for an energy
// company never lands next to the travel cards.
const SHELVES = [
  { id: "trip", title: "For your trip", sub: "Data, money, transfers and tours once you're there.", test: (d) => d.category !== "Our sites" && /esim|connect|tour|experience|travel money|transfer/i.test(`${d.category} ${d.title}`) },
  { id: "getting", title: "Getting there: points, cards & booking", sub: "The cards, points and booking sites that pay for the next stay.", test: (d) => /points|card|hotels? & booking|booking|flight(s)?$|kiwi/i.test(`${d.category} ${d.title}`) && !/pillow|earplug|comfort/i.test(`${d.category} ${d.title}`) },
  { id: "packing", title: "Packing for the trip", sub: "What goes in the case: chargers, trackers, beach kit and comfort for the flight.", test: (d) => /luggage|packing|beach|resort|gadget|tech|comfort/i.test(d.category || "") },
  { id: "kit", title: "Our filming kit", sub: "The cameras and microphones behind every hotel film.", test: (d) => /camera/i.test(d.category || "") },
  { id: "us", title: "From us", sub: "Our free hotel tools and guides.", test: (d) => d.category === "Our sites" },
  { id: "other", title: "Other perks", sub: "Useful offers that aren't about travel.", test: () => true },
];
const OWN_SITE = /(^|\/\/)([a-z0-9-]+\.)?(uncharteditinerary\.com|stayodds\.com)(\/|$)/i;
const MONO_COLOURS = ["#E8501A", "#1F3A5F", "#0F766E", "#7C3AED", "#B45309", "#BE185D", "#334155"];

// "Agoda Hotel Partner (via Travelpayouts)" reads like our admin notes: show the plain name to visitors
function cleanTitle(t) {
  return String(t || "")
    .replace(/\s*\(via Travelpayouts\)/i, "")
    .replace(/\s+Hotel Partner\b/i, "")
    .replace(/\s+Partner Program(me)?\b/i, "")
    .trim();
}

function monogram(title) {
  const t = String(title || "?").replace(/^the\s+/i, "");
  let h = 0;
  for (const ch of t) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return { letter: (t.match(/[A-Za-z0-9]/) || ["?"])[0].toUpperCase(), colour: MONO_COLOURS[h % MONO_COLOURS.length] };
}

function seenIn(deal) {
  const m = (deal.mentionedIn || [])[0];
  if (!m || !m.id) return "";
  const more = (deal.mentionedIn || []).length > 1 ? ` +${deal.mentionedIn.length - 1} more` : "";
  return `<a class="dl-seen" href="https://www.youtube.com/watch?v=${encodeURIComponent(m.id)}" target="_blank" rel="noopener noreferrer">▶ Seen in: ${escapeHtml(m.title.length > 54 ? m.title.slice(0, 54) + "…" : m.title)}${more}</a>`;
}

function renderTicket(deal) {
  const mono = monogram(deal.title);
  return `
    <article class="dl-ticket">
      <div class="dl-ticket-top">
        <span class="dl-mono" style="background:${mono.colour}">${escapeHtml(mono.letter)}</span>
        <div>
          <div class="dl-ticket-benefit">${escapeHtml(deal.badge || "Offer code")}</div>
          <div class="dl-ticket-title">${escapeHtml(deal.title)}</div>
        </div>
      </div>
      <hr />
      <div class="dl-code"><code>${escapeHtml(deal.promoCode)}</code><button class="dl-copy" data-copy-code="${escapeHtml(deal.promoCode)}">Copy</button></div>
      <a class="dl-ticket-link" href="${escapeHtml(deal.url)}" target="_blank" rel="sponsored noopener noreferrer">${escapeHtml(deal.buttonLabel || "Use code")} ↗</a>
    </article>`;
}

function renderRow(deal) {
  const mono = monogram(deal.title);
  return `
    <div class="dl-row">
      <span class="dl-mono" style="background:${mono.colour}" aria-hidden="true">${escapeHtml(mono.letter)}</span>
      <div>
        <h3>${escapeHtml(cleanTitle(deal.title))}</h3>
        ${deal.description ? `<p>${escapeHtml(deal.description)}</p>` : ""}
        ${deal.promoCode ? `<div class="dl-code dl-code-row"><span>Code</span><code>${escapeHtml(deal.promoCode)}</code><button class="dl-copy" data-copy-code="${escapeHtml(deal.promoCode)}">Copy</button></div>` : ""}
        ${seenIn(deal)}
      </div>
      <div class="dl-row-right">
        ${deal.badge ? `<span class="dl-badge">${escapeHtml(deal.badge)}</span>` : ""}
        <a class="dl-get" href="${escapeHtml(deal.url)}" target="_blank" rel="sponsored noopener noreferrer">${escapeHtml(deal.promoCode ? "Use code" : deal.section === "Shopping & Gear" ? "See it" : "Get offer")} ↗</a>
      </div>
    </div>`;
}

function wireCopyButtons(root) {
  root.querySelectorAll("[data-copy-code]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const code = btn.dataset.copyCode || "";
      try {
        await navigator.clipboard.writeText(code);
        btn.textContent = "Copied ✓";
        setTimeout(() => (btn.textContent = "Copy"), 1600);
        showToast(`Copied code: ${code}`);
      } catch {
        showToast(`Promo code: ${code}`);
      }
    });
  });
}

function renderFilters() {
  const nav = qs("#dlNav");
  if (!nav) return;
  nav.querySelectorAll("a[data-shelf]").forEach((a) => a.remove());
  const all = getAllDeals();
  const search = nav.querySelector(".dl-search");
  for (const sh of SHELVES) {
    const n = all.filter((d) => (d.category === "Our sites" || !OWN_SITE.test(d.url || "")) && shelfOf(d) === sh.id).length;
    if (!n) continue;
    const a = document.createElement("a");
    a.href = `#dl-${sh.id}`;
    a.dataset.shelf = sh.id;
    a.textContent = sh.title;
    nav.insertBefore(a, search);
  }
}

function shelfOf(d) {
  for (const sh of SHELVES) if (sh.test(d)) return sh.id;
  return "other";
}

function renderSections() {
  const root = qs("#dlShelves");
  if (!root) return;
  const q = state.searchQuery.trim().toLowerCase();
  const all = getAllDeals()
    .filter((d) => (d.category === "Our sites" || !OWN_SITE.test(d.url || "")))
    .filter((d) => {
      if (!q) return true;
      return [d.title, d.category, d.badge, d.description, d.promoCode].filter(Boolean).join(" ").toLowerCase().includes(q);
    })
    .sort((a, b) => Number(b.featured) - Number(a.featured) || (a.sortOrder || 99) - (b.sortOrder || 99));

  if (!all.length) {
    root.innerHTML = `<div class="container"><div class="dl-empty">Nothing matched "${escapeHtml(state.searchQuery)}". Try another word.</div></div>`;
    return;
  }
  const html = [];
  for (const sh of SHELVES) {
    const items = all.filter((d) => shelfOf(d) === sh.id);
    if (!items.length) continue;
    html.push(`
      <section class="dl-shelf" id="dl-${sh.id}">
        <div class="container">
          <h2>${escapeHtml(sh.title)}</h2>
          <p class="dl-shelf-sub">${escapeHtml(sh.sub)}</p>
          <div class="dl-list">${items.map(renderRow).join("")}</div>
        </div>
      </section>`);
  }
  root.innerHTML = html.join("");
  wireCopyButtons(root);
}

function initCommonUi() {
  if (new URLSearchParams(window.location.search).get("embed") === "1") {
    document.body.classList.add("embed-mode");
  }
  const yearEl = qs("#yearNow");
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  const menuBtn = qs("#mobileMenuBtn");
  const mobileNav = qs("#mobileNav");
  if (menuBtn && mobileNav && !menuBtn.dataset.menuBound) {
    menuBtn.addEventListener("click", () => {
      const open = mobileNav.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
    });
  }
}

async function boot() {
  initCommonUi();

  qs("#dealSearch")?.addEventListener("input", (e) => {
    state.searchQuery = e.target.value || "";
    renderSections();
  });

  let liveCsvUrl = "";

  try {
    const [affRes, cfgRes, vidRes] = await Promise.all([
      fetch(`../data/affiliates.json?v=20261121c`),
      fetch(`../config.json?v=20261121c`).catch(() => null),
      fetch(`../data/videos.json?v=20261121c`).catch(() => null),
    ]);
    if (!affRes.ok) throw new Error(`HTTP ${affRes.status}`);
    const data = await affRes.json();
    const cfg = cfgRes && cfgRes.ok ? await cfgRes.json() : null;
    const vidData = vidRes && vidRes.ok ? await vidRes.json() : null;

    const rail = qs("#linksShortsRail");
    const sec = qs("#linksShortsSection");
    if (rail && vidData?.shorts?.length) {
      rail.innerHTML = vidData.shorts
        .slice(0, 14)
        .map(
          (s) => `
          <a class="short-card" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">
            <div class="short-thumb">
              <img src="${escapeHtml(s.thumbnail)}" alt="${escapeHtml(s.title)}" loading="lazy" />
              <span class="short-badge">Short</span>
            </div>
            <div class="short-info">
              <h3 class="short-title">${escapeHtml(s.title)}</h3>
              <div class="short-date">${escapeHtml(s.viewsText || s.location || "YouTube Short")}</div>
            </div>
          </a>
        `
        )
        .join("");
    } else if (sec) {
      sec.style.display = "none";
    }

    state.curated = data.curated || [];
    state.fromVideos = data.fromVideos || [];
    liveCsvUrl = (cfg?.affiliates?.googleSheetCsvUrl || data.googleSheetCsvUrl || "").trim();
    const trendingCsvUrl = (cfg?.affiliates?.trendingSheetCsvUrl || "").trim();

    if (data.disclosure) {
      const box = qs("#disclosureBox");
      if (box) box.innerHTML = `<strong>Affiliate Disclosure:</strong> ${escapeHtml(data.disclosure)}`;
    }

    const updatedEl = qs("#affiliatesUpdatedText");
    if (updatedEl) updatedEl.textContent = formatSyncTime(data.updatedAt);

    renderFilters();
    renderSections();

    if (liveCsvUrl || trendingCsvUrl) {
      try {
        const [liveItems, trendingItems] = await Promise.all([
          liveCsvUrl ? fetchLiveGoogleSheet(liveCsvUrl).catch(() => []) : Promise.resolve([]),
          trendingCsvUrl ? fetchTrendingGoogleSheet(trendingCsvUrl).catch(() => []) : Promise.resolve([]),
        ]);
        const merged = [...liveItems];
        const seenUrls = new Set(merged.map((x) => (x.url || "").toLowerCase().replace(/\/+$/, "")));
        for (const item of trendingItems) {
          const key = (item.url || "").toLowerCase().replace(/\/+$/, "");
          if (key && !seenUrls.has(key)) {
            seenUrls.add(key);
            merged.push(item);
          }
        }
        if (merged.length) {
          state.curated = merged;
          const statusEl = qs("#sheetStatusText");
          if (statusEl) statusEl.textContent = `Personally curated (${merged.length} active offers)`;
          renderFilters();
          renderSections();
        }
      } catch (sheetErr) {
        console.warn("Curated offers refresh skipped:", sheetErr);
      }
    }
  } catch (err) {
    const grid = qs("#dlShelves");
    if (grid) {
      grid.innerHTML = `<div class="dl-empty">Unable to load deals right now. Please refresh in a moment.</div>`;
    }
    console.error("Failed to load affiliates.json:", err);
  }
}

boot();
