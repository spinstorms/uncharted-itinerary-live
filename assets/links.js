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

// "Agoda Hotel Partner (via Travelpayouts)" reads like our admin notes: show the plain name to visitors
function cleanTitle(t) {
  return String(t || "")
    .replace(/\s*\(via Travelpayouts\)/i, "")
    .replace(/\s+Hotel Partner\b/i, "")
    .replace(/\s+Partner Program(me)?\b/i, "")
    .trim();
}

// The same pictures as the Deals tab in the app (Oliver, 28 Dec 2026: "you can use the same icons or the same logos as you're using
// on the app"). bg = a real place or hotel (assets/deals/at), pic = the maker's own product picture (assets/deals, sources in SOURCES.json).
// Written from components/DealWall.tsx in the app; a new deal with no picture yet gets a plain card with its name.
const FACES = {
  "sheet-1": {"n": "Holafly", "s": "Unlimited phone data", "bg": "hong-kong"},
  "trending-5": {"n": "Airalo", "s": "Phone data in 200+ places", "bg": "japan"},
  "trending-22": {"n": "Saily", "s": "Phone data by Nord Security", "bg": "singapore"},
  "trending-8": {"n": "Klook", "s": "Transfers and day trips", "bg": "vietnam"},
  "trending-7": {"n": "GetYourGuide", "s": "Tours and tickets", "bg": "peru"},
  "trending-9": {"n": "Viator", "s": "Tours by Tripadvisor", "bg": "egypt"},
  "trending-10": {"n": "Wise", "s": "Spend at the real rate", "bg": "thailand"},
  "sheet-2": {"n": "Amex Gold", "s": "Bonus points", "bg": "capella-hanoi"},
  "sheet-3": {"n": "Bonvoy debit card", "s": "Up to 2,000 bonus points", "bg": "st-regis-maldives"},
  "trending-1": {"n": "Booking.com", "s": "Hotels", "bg": "belmond-caruso-amalfi"},
  "trending-2": {"n": "Agoda", "s": "Hotels, strong in Asia", "bg": "six-senses-yao-noi"},
  "trending-3": {"n": "Trip.com", "s": "Hotels and flights", "bg": "joali-maldives"},
  "trending-4": {"n": "Expedia", "s": "Hotels and flights", "bg": "argos-in-cappadocia"},
  "trending-34": {"n": "Hotels.com", "s": "Hotels and resorts", "bg": "sofitel-legend-old-cataract-aswan"},
  "trending-35": {"n": "Kiwi.com", "s": "Flights", "bg": "norway"},
  "sheet-8": {"n": "Luna Ultra", "s": "Insta360, standard kit", "bg": "japan", "pic": 1},
  "sheet-9": {"n": "Luna Ultra", "s": "Creator kit, black", "bg": "italy", "pic": 1},
  "sheet-10": {"n": "Luna Ultra", "s": "Creator kit, white", "bg": "morocco", "pic": 1},
  "sheet-11": {"n": "Wide lens", "s": "For the Luna Ultra", "bg": "new-zealand", "pic": 1},
  "sheet-12": {"n": "Battery handle", "s": "For the Luna Ultra", "bg": "turkey", "pic": 1},
  "sheet-13": {"n": "Osmo Pocket 4P", "s": "DJI vlog combo", "bg": "france", "pic": 1},
  "sheet-14": {"n": "Osmo Pocket 4P", "s": "DJI, pearl white", "bg": "greece", "pic": 1},
  "trending-11": {"n": "Osmo Pocket 3", "s": "DJI creator combo", "bg": "portugal", "pic": 1},
  "trending-32": {"n": "Drone and card", "s": "DJI Mini 4 Pro, SanDisk", "bg": "norway", "pic": 1},
  "trending-33": {"n": "Mic Mini 2", "s": "DJI wireless mic", "bg": "jamaica", "pic": 1},
  "trending-12": {"n": "AirTags", "s": "Find your bags, pack of 4", "bg": "united-kingdom", "pic": 1},
  "trending-13": {"n": "AirFly Pro", "s": "Your earbuds on the plane", "bg": "iceland", "pic": 1},
  "trending-14": {"n": "3-in-1 charger", "s": "Anker, folds flat", "bg": "singapore", "pic": 1},
  "trending-15": {"n": "Power bank", "s": "Anker, fine on planes", "bg": "south-korea", "pic": 1},
  "trending-16": {"n": "Travel adapter", "s": "One plug for everywhere", "bg": "thailand", "pic": 1},
  "trending-17": {"n": "Headphones", "s": "Sony or Bose", "bg": "switzerland", "pic": 1},
  "trending-18": {"n": "Earplugs", "s": "Loop, for sleeping", "bg": "sri-lanka", "pic": 1},
  "trending-19": {"n": "Neck pillow", "s": "Trtl, for the flight", "bg": "canada", "pic": 1},
  "trending-24": {"n": "Packing cubes", "s": "Peak Design", "bg": "austria", "pic": 1},
  "trending-25": {"n": "Carry-on case", "s": "Antler, Level8, Samsonite", "bg": "spain", "pic": 1},
  "trending-26": {"n": "Sunscreen", "s": "Stream2Sea or Sun Bum", "bg": "maldives", "pic": 1},
  "trending-27": {"n": "Bug spray", "s": "No DEET", "bg": "vietnam", "pic": 1},
  "trending-28": {"n": "Dry bag", "s": "10 litres, floating pouch", "bg": "french-polynesia", "pic": 1},
  "trending-29": {"n": "Steamer", "s": "Small, works anywhere", "bg": "indonesia", "pic": 1},
  "trending-30": {"n": "Luggage scale", "s": "Hangs from your hand", "bg": "united-states", "pic": 1},
  "trending-31": {"n": "Kindle and wallet", "s": "Waterproof Paperwhite", "bg": "seychelles", "pic": 1},
  "sheet-4": {"n": "Fuse Energy", "s": "£100 credit, UK"},
  "sheet-5": {"n": "Epidemic Sound", "s": "Music for films, free trial"},
  "sheet-6": {"n": "TubeBuddy", "s": "Grow on YouTube"},
  "sheet-7": {"n": "Freetrade", "s": "Free share, £3 to £200"}
};

// the live sheet numbers its rows by position, so a deal is found by its name, never by its number
const titleKey = (t) => String(t || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const OWN_FACES = {
  "stayodds": { n: "StayOdds", s: "Hotel scores and flights", bg: "st-regis-maldives" },
  "stayodds iphone app": { n: "The StayOdds app", s: "iPhone, iPad and Android", bg: "french-polynesia" },
  "our hotel map": { n: "Our hotel map", s: "Everywhere we have stayed", bg: "indonesia" },
  "travel camera comparison": { n: "Travel cameras", s: "The ones we film with", bg: "iceland", pic: "sheet-13" },
};
const FACE_BY_TITLE = {
  "holafly unlimited travel esim": "sheet-1",
  "american express preferred rewards gold uk": "sheet-2",
  "marriott bonvoy currensea debit card": "sheet-3",
  "insta360 luna ultra standard kit": "sheet-8",
  "fuse energy uk": "sheet-4",
  "epidemic sound royalty free travel music": "sheet-5",
  "tubebuddy youtube seo growth": "sheet-6",
  "freetrade commission free investing": "sheet-7",
  "insta360 luna ultra creator kit black": "sheet-9",
  "insta360 luna ultra creator kit white": "sheet-10",
  "insta360 luna ultra wide angle lens": "sheet-11",
  "insta360 luna ultra battery handle": "sheet-12",
  "dji osmo pocket 4p vlog combo dual lens vlog camera cinematic 4k": "sheet-13",
  "dji osmo pocket 4p vlog combo pearl white dual lens vlog cinematic 4k": "sheet-14",
  "booking com via travelpayouts": "trending-1",
  "agoda hotel partner via travelpayouts": "trending-2",
  "trip com hotels flights": "trending-3",
  "expedia hotels com partner program": "trending-4",
  "airalo global regional esim": "trending-5",
  "getyourguide partner program": "trending-7",
  "klook travel activities transfers": "trending-8",
  "viator tripadvisor experiences": "trending-9",
  "wise multi currency travel card": "trending-10",
  "dji osmo pocket 3 creator combo": "trending-11",
  "apple airtag 4 pack luggage trackers": "trending-12",
  "twelve south airfly pro flight bluetooth adapter": "trending-13",
  "anker maggo qi2 3 in 1 foldable travel charger": "trending-14",
  "anker prime 20 000mah airline safe power bank": "trending-15",
  "universal gan travel adapter usb c pd 65w": "trending-16",
  "sony wh 1000xm5 bose quietcomfort ultra": "trending-17",
  "loop quiet 2 switch travel earplugs": "trending-18",
  "trtl travel pillow plus ergonomic neck pillow": "trending-19",
  "saily esim by nord security": "trending-22",
  "peak design packing cubes travel tech pouch": "trending-24",
  "antler level8 samsonite carry on suitcase": "trending-25",
  "reef safe sunscreen stream2sea sun bum": "trending-26",
  "deet free tropical mosquito repellent incognito picaridin": "trending-27",
  "waterproof 10l dry bag floating phone pouch": "trending-28",
  "dual voltage compact travel steamer": "trending-29",
  "digital hanging luggage scale": "trending-30",
  "kindle paperwhite waterproof bellroy travel wallet": "trending-31",
  "sandisk extreme pro microsd dji mini 4 pro drone": "trending-32",
  "dji mic mini 2 wireless microphone": "trending-33",
  "hotels com hotels resorts": "trending-34",
  "kiwi com flights": "trending-35"
};
const faceOf = (deal) => FACES[faceId(deal)] || OWN_FACES[titleKey(deal.title)];
const faceId = (deal) => FACE_BY_TITLE[titleKey(deal.title)] || "";

function face(deal) {
  const id = faceId(deal), f = faceOf(deal);
  const name = f ? f.n : cleanTitle(deal.title);
  const line = f ? f.s : deal.badge || "";
  const bg = f && f.bg ? `<img class="dl-bg" src="/assets/deals/at/${f.bg}.webp" alt="" loading="lazy" width="720" height="450" />` : "";
  const pic = f && f.pic ? `<img class="dl-pic" src="/assets/deals/${f.pic === 1 ? id : f.pic}.webp" alt="${escapeHtml(cleanTitle(deal.title))}" loading="lazy" />` : "";
  const kind = pic ? "is-thing" : bg ? "is-place" : "is-plain";
  return `<a class="dl-face ${kind}" href="${escapeHtml(deal.url)}" target="_blank" rel="sponsored noopener noreferrer">${bg}${pic}<span class="dl-name"><b>${escapeHtml(name)}</b><small>${escapeHtml(line)}</small></span></a>`;
}

// the full name only where it says more than the picture does, so a card never says "Agoda" twice
function fullTitle(deal) {
  const f = faceOf(deal), full = cleanTitle(deal.title);
  return f && full.length > f.n.length + 12 ? `<h3>${escapeHtml(full)}</h3>` : "";
}

function seenIn(deal) {
  const m = (deal.mentionedIn || [])[0];
  if (!m || !m.id) return "";
  const more = (deal.mentionedIn || []).length > 1 ? ` +${deal.mentionedIn.length - 1} more` : "";
  return `<a class="dl-seen" href="https://www.youtube.com/watch?v=${encodeURIComponent(m.id)}" target="_blank" rel="noopener noreferrer">▶ Seen in: ${escapeHtml(m.title.length > 54 ? m.title.slice(0, 54) + "…" : m.title)}${more}</a>`;
}

function renderRow(deal) {
  const cta = OWN_SITE.test(deal.url || "") || deal.category === "Our sites" ? "Open" : deal.promoCode ? "Use code" : deal.section === "Shopping & Gear" ? "See it" : "Get offer";
  return `
    <article class="dl-card">
      ${face(deal)}
      <div class="dl-body">
      ${fullTitle(deal)}
      ${deal.description ? `<p>${escapeHtml(deal.description)}</p>` : ""}
      ${deal.promoCode ? `<div class="dl-code dl-code-row"><span>Code</span><code>${escapeHtml(deal.promoCode)}</code><button class="dl-copy" data-copy-code="${escapeHtml(deal.promoCode)}">Copy</button></div>` : ""}
      ${seenIn(deal)}
      <a class="dl-get" href="${escapeHtml(deal.url)}" target="_blank" rel="sponsored noopener noreferrer">${escapeHtml(cta)} ↗</a>
      </div>
    </article>`;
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
          <div class="dl-grid">${items.map(renderRow).join("")}</div>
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
              <div class="short-date">${escapeHtml(s.location || "YouTube Short")}</div>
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
