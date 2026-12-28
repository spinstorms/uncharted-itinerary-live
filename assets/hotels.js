/* Forgiving search (5 Dec 2026): used only when the exact search finds nothing. "ritz carlton" finds
   "Ritz-Carlton", "ritc cartlon maldives" still finds The Ritz-Carlton Maldives. Same rules as the app (lib/fuzzy.ts). */
function soNorm(s) {
  return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, " ").trim();
}
function soClose(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return false;
  let prev2 = [], prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i]; let best = i;
    for (let j = 1; j <= b.length; j++) {
      let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, prev2[j - 2] + 1);
      cur.push(v); if (v < best) best = v;
    }
    if (best > max) return false;
    prev2 = prev; prev = cur;
  }
  return prev[b.length] <= max;
}
/* Searching for a country shows hotels in that country only (Oliver 10 Dec 2026: "Iceland" found Maldives hotels whose
 * write-ups mention Iceland). Same rule as the app's lib/countrySearch.ts. */
var SO_COUNTRY_ALIASES = { usa: 'united states', us: 'united states', america: 'united states', 'united states of america': 'united states', uae: 'united arab emirates', emirates: 'united arab emirates', uk: 'united kingdom', britain: 'united kingdom', 'great britain': 'united kingdom', england: 'united kingdom', scotland: 'united kingdom', wales: 'united kingdom', 'northern ireland': 'united kingdom', holland: 'netherlands', 'the netherlands': 'netherlands', turkiye: 'turkey', 'the maldives': 'maldives', 'the bahamas': 'bahamas', 'st barts': 'saint barthelemy', 'st barths': 'saint barthelemy', 'st barth': 'saint barthelemy', 'saint barths': 'saint barthelemy', 'st lucia': 'saint lucia', 'turks and caicos': 'turks and caicos islands', 'turks caicos': 'turks and caicos islands', czechia: 'czech republic', korea: 'south korea' };
var SO_COUNTRY_AMBIGUOUS = { jordan: 1, chile: 1, turkey: 1, us: 1 };
var SO_COUNTRY_FILLER = { hotel: 1, hotels: 1, resort: 1, resorts: 1, 'in': 1, luxury: 1, best: 1, the: 1, stay: 1, stays: 1, villa: 1, villas: 1 };
function soCountryNorm(x) { return String(x || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
function soCanonicalCountry(c) { var n = soCountryNorm(c); return SO_COUNTRY_ALIASES[n] || n; }
var __soCountryCacheFor = null, __soCountryNames = [];
function soCountryFilter(query, hotels) {
  var all = { keep: function () { return true; }, rest: String(query || ''), country: null };
  var q = ' ' + soCountryNorm(query) + ' ';
  if (q.trim().length < 2 || !hotels) return all;
  if (__soCountryCacheFor !== hotels) {
    var set = {};
    hotels.forEach(function (h) { var n = soCountryNorm(h.country); if (n) set[n] = 1; });
    var canon = {}; Object.keys(set).forEach(function (n) { canon[soCanonicalCountry(n)] = 1; });
    Object.keys(SO_COUNTRY_ALIASES).forEach(function (a) { if (canon[SO_COUNTRY_ALIASES[a]]) set[a] = 1; });
    __soCountryNames = Object.keys(set).sort(function (a, b) { return b.length - a.length; });
    __soCountryCacheFor = hotels;
  }
  for (var i = 0; i < __soCountryNames.length; i++) {
    var name = __soCountryNames[i];
    if (name === 'georgia') continue; // also a US state: left to the normal search
    if ((name.length < 3 || SO_COUNTRY_AMBIGUOUS[name]) && q.trim() !== name) continue;
    if (q.indexOf(' ' + name + ' ') === -1) continue;
    var country = soCanonicalCountry(name);
    var rest = q.replace(' ' + name + ' ', ' ').split(' ').filter(function (w) { return w && !SO_COUNTRY_FILLER[w]; }).join(' ');
    return {
      country: country,
      rest: rest,
      keep: function (h) { return soCanonicalCountry(h.country) === country || (' ' + soCountryNorm(h.location) + ' ').indexOf(' ' + country + ' ') !== -1; },
    };
  }
  return all;
}

function soFuzzyMatch(text, query) {
  const q = soNorm(query); if (!q) return true;
  const t = soNorm(text);
  if (t.includes(q) || t.replace(/ /g, "").includes(q.replace(/ /g, ""))) return true;
  const words = t.split(" ");
  return q.split(" ").every((tok) => {
    if (tok.length <= 2) return words.some((w) => w.startsWith(tok));
    const max = tok.length >= 7 ? 2 : tok.length >= 4 ? 1 : 0;
    return words.some((w) => w.startsWith(tok) || (max > 0 && (soClose(tok, w, max) || (w.length > tok.length && soClose(tok, w.slice(0, tok.length), max)))));
  });
}

import {
  MACRO_REGIONS,
  computeStayOdds,
  formatPersonalScore,
  getPriceDisplay,
  isFirstHandVerified,
  isScoreUnverified,
  isVisitedProperty,
  fetchLiveHotelRates,
} from "./stayodds-engine.js?v=14";
import { didYouMeanHtml } from "./stayodds-suggest.js?v=2";
import { word } from "./stayodds-compare-map.js?v=2";
import { TRAVEL_STYLES, matchesTravelStyle } from "./stayodds-categories.js?v=4";
import { awardLinkAttrs, awardListHref, awardShortLabel, awardTag } from "./stayodds-awards.js?v=1";
import { svgIcon, ytOverlay, ytWatchBtn, ytStaticOverlay } from "./stayodds-icons.js?v=2";
import {
  MONTH_LABELS,
  getBrandCategories,
  matchesBrandCategory,
  getPartnerPrograms,
  matchesBestMonth,
  getGuestProfile,
  exportHotelsToCsv,
  parseNaturalTripQuery,
  narrowToTown,
  pillLabel,
} from "./stayodds-insights.js?v=12";

const PAGE_SIZE = 24;
const MAP_STATE_KEY = "stayodds_map_state_v1";
const oddsCache = new WeakMap();
let suppressMapSave = false;

function getOdds(h) {
  let c = oddsCache.get(h);
  if (!c) {
    c = computeStayOdds(h);
    oddsCache.set(h, c);
  }
  return c;
}

const state = {
  hotels: [],
  scope: "all", // "all" | "visited" | "global" (legacy: "michelin" | "w50" | "dining" | "michelin1-3")
  awards: [], // multi-select award filters: "keys" | "stars" | "w50" | "tl100" | "laliste" | "forbes5"
  awardMatch: "all", // "all" = hotel must have every selected award, "any" = at least one
  region: "All",
  brand: "All",
  style: "all",
  profileFilter: "all", // "all" | "adults" | "family" | "preferred" | "points"
  month: 0, // 0 = All Months, 1..12 = Jan..Dec
  coverage: "All",
  sortBy: "stayodds",
  tableSortKey: null, // null | "name" | "location" | "odds" | "overall" | "critic" | "guest" | "gap" | "michelin" | "w50" | "forbes"
  tableSortDir: "desc",
  search: "",
  smartPrompt: "",
  smartExcludeCountries: [],
  smartIncludeLocations: [],
  smartTown: null,
  smartMaxGbp: null,
  viewMode: "cards",
  visibleLimit: PAGE_SIZE,
  map: null,
  markersLayer: null,
  markerById: new Map(),
};

const qs = (sel) => document.querySelector(sel);

function saveMapState() {
  if (suppressMapSave) return;
  try {
    const center = state.map ? state.map.getCenter() : null;
    const zoom = state.map ? state.map.getZoom() : null;
    const payload = {
      scope: state.scope,
      awards: state.awards,
      awardMatch: state.awardMatch,
      region: state.region,
      brand: state.brand,
      style: state.style,
      profileFilter: state.profileFilter,
      month: state.month,
      coverage: state.coverage,
      sortBy: state.sortBy,
      search: state.search,
      smartPrompt: state.smartPrompt,
      viewMode: state.viewMode,
      lat: center ? Number(center.lat.toFixed(4)) : null,
      lng: center ? Number(center.lng.toFixed(4)) : null,
      zoom: typeof zoom === "number" ? zoom : null,
    };
    sessionStorage.setItem(MAP_STATE_KEY, JSON.stringify(payload));
  } catch (_) {}
}

function readSavedMapState() {
  try {
    const raw = sessionStorage.getItem(MAP_STATE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch (_) {
    return null;
  }
}

function clearSavedMapState() {
  try {
    sessionStorage.removeItem(MAP_STATE_KEY);
  } catch (_) {}
}

function escapeHtml(str = "") {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const isEmbedParam = new URLSearchParams(window.location.search).get("embed") === "1";

function getSeoHref(h) {
  const q = new URLSearchParams({ from: "map" });
  if (isEmbedParam) q.set("embed", "1");
  return `../stayodds/${encodeURIComponent(h.id)}/?${q.toString()}`;
}

function getTripAdvisorUrl(h) {
  const q = `${h.name || ""} ${h.location || h.country || ""}`.trim();
  return `https://www.tripadvisor.com/Search?q=${encodeURIComponent(q)}&ssrc=h`;
}

function matchRegionParam(rawRegion, hotels) {
  if (!rawRegion) return null;
  const target = rawRegion.trim().toLowerCase();
  if (!target || target === "all") return "All";
  const regions = Array.from(new Set(hotels.map((h) => h.region).filter(Boolean)));
  const exact = regions.find((r) => r.toLowerCase() === target);
  if (exact) return exact;
  const partial = regions.find((r) => r.toLowerCase().includes(target));
  return partial || null;
}

function syncUrlParams() {
  try {
    const url = new URL(window.location.href);
    if (state.region && state.region !== "All") url.searchParams.set("region", state.region);
    else url.searchParams.delete("region");
    if (state.scope && state.scope !== "all") url.searchParams.set("scope", state.scope);
    else url.searchParams.delete("scope");
    if (state.awards.length) url.searchParams.set("awards", state.awards.join(","));
    else url.searchParams.delete("awards");
    if (state.awards.length > 1 && state.awardMatch === "any") url.searchParams.set("match", "any");
    else url.searchParams.delete("match");
    if (state.style && state.style !== "all") url.searchParams.set("style", state.style);
    else url.searchParams.delete("style");
    window.history.replaceState({}, "", url.toString());
  } catch (_) {}
  saveMapState();
}

function resolveThumb(thumb) {
  if (!thumb) return "../assets/placeholders/default-stayodds.webp?v=169";
  if (/^https?:\/\//i.test(thumb)) return thumb;
  const rel = thumb.startsWith("../") || thumb.startsWith("/") ? thumb : `../${thumb}`;
  return rel.includes("?") ? rel : `${rel}?v=169`;
}

function getReviewHref(h) {
  if (!h.videoId) return "";
  if (h.coverageType === "Short Tour") {
    return `https://www.youtube.com/shorts/${encodeURIComponent(h.videoId)}`;
  }
  if (h.inLiveFeed) return `../?video=${encodeURIComponent(h.videoId)}`;
  return `https://www.youtube.com/watch?v=${encodeURIComponent(h.videoId)}`;
}

function isExternalReview(h) {
  if (h.coverageType === "Short Tour") return true;
  return !(h.inLiveFeed && h.videoId);
}

function getMichelinKeyCount(h) {
  let best = null;
  for (const a of h.officialAwards || []) {
    const txt = `${a.awardBody || ""} ${a.label || ""}`;
    if (/michelin/i.test(txt)) {
      const m = String(a.label || "").match(/([123])\s*michelin\s*key/i);
      const val = m ? Number(m[1]) : 1;
      if (best == null || val > best) best = val;
    }
  }
  return best;
}

function getW50BestRank(h) {
  let best = null;
  for (const a of h.officialAwards || []) {
    const txt = `${a.awardBody || ""} ${a.label || ""}`;
    if (/50\s*best/i.test(txt)) {
      const m = String(a.label || "").match(/(?:No\.?|#)\s*(\d{1,3})/i);
      const val = m ? Number(m[1]) : 999;
      if (best == null || val < best) best = val;
    }
  }
  return best;
}

function getForbesRank(h) {
  let best = null;
  for (const a of h.officialAwards || []) {
    const txt = `${a.awardBody || ""} ${a.label || ""}`;
    if (/forbes/i.test(txt)) {
      let val = 1;
      if (/five[- ]star/i.test(txt)) val = 5;
      else if (/four[- ]star/i.test(txt)) val = 4;
      else if (/recommended/i.test(txt)) val = 3;
      if (best == null || val > best) best = val;
    }
  }
  return best;
}

function hasMichelinKey(h) {
  return getMichelinKeyCount(h) != null;
}

function getTLRank(h) {
  for (const a of h.officialAwards || []) {
    if (/travel\s*\+\s*leisure/i.test(a.awardBody || "")) {
      const m = String(a.label || "").match(/No\.\s*(\d+)\s+Hotel in the World/i);
      if (m) return Number(m[1]);
    }
  }
  return null;
}

function getLaListeScore(h) {
  for (const a of h.officialAwards || []) {
    if (/la\s*liste/i.test(`${a.awardBody || ""} ${a.label || ""}`)) {
      const m = String(a.label || "").match(/(\d+(?:\.\d+)?)\s*\/\s*100/);
      return m ? Number(m[1]) : 0;
    }
  }
  return null;
}

function hasW50Best(h) {
  return getW50BestRank(h) != null;
}

function hasStarRestaurant(h) {
  return Array.isArray(h.dining) && h.dining.some((r) => /MICHELIN Star/.test(r.distinction || ""));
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

function initMap() {
  const mapEl = qs("#hotelMap");
  if (!mapEl || typeof L === "undefined") return;

  const map = L.map("hotelMap", {
    scrollWheelZoom: false,
    worldCopyJump: true,
    preferCanvas: true,
  }).setView([20.0, 20.0], 2);

  const satImg = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    {
      attribution: "Tiles &copy; Esri &mdash; Esri, Maxar, Earthstar Geographics",
      maxZoom: 18,
    }
  );
  const satLabels = L.tileLayer(
    "https://basemaps.cartocdn.com/rastertiles/voyager_only_labels/{z}/{x}/{y}{r}.png?key=cb1_5db3_1_c3957b21042bb79553569521",
    {
      attribution: '&copy; <a href="https://carto.com/">CARTO</a>',
      maxZoom: 18,
      pane: "overlayPane",
    }
  );
  const satelliteHybrid = L.layerGroup([satImg, satLabels]);

  const cleanMap = L.tileLayer(
    "https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=cb1_5db3_1_c3957b21042bb79553569521",
    {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/">CARTO</a>',
      maxZoom: 19,
    }
  );

  satelliteHybrid.addTo(map);
  L.control
    .layers({ "Satellite Hybrid": satelliteHybrid, "Clean Map": cleanMap }, null, { position: "topright", collapsed: true })
    .addTo(map);

  map.on("moveend zoomend", () => saveMapState());
  map.on("popupopen", () => window.stayOddsShortlist?.syncButtons?.());
  state.map = map;
  state.canvasRenderer = L.canvas({ padding: 0.5 });
  state.markersLayer = L.layerGroup().addTo(map);
  initDatePrices();
  map.on("zoomend", () => setTimeout(spreadPrices, 60));
}

const AWARD_FILTERS = [
  { id: "keys", badge: "KEY", tone: "michelin", label: "MICHELIN Keys", test: (h) => hasMichelinKey(h) },
  { id: "stars", badge: "★", tone: "michelin", label: "MICHELIN Dining", test: (h) => hasStarRestaurant(h) },
  { id: "w50", badge: "50", tone: "gold", label: "World's 50 Best", test: (h) => hasW50Best(h) },
  { id: "tl100", badge: "T+L", tone: "ink", label: "T+L Best 100", test: (h) => getTLRank(h) != null },
  { id: "laliste", badge: "LL", tone: "ink", label: "LA LISTE 1000", test: (h) => getLaListeScore(h) != null },
  { id: "forbes5", badge: "5★", tone: "gold", label: "Forbes Five-Star", test: (h) => getForbesRank(h) === 5 },
];

function applyAwardFilters(list) {
  const sel = AWARD_FILTERS.filter((f) => state.awards.includes(f.id));
  if (!sel.length) return list;
  return state.awardMatch === "any" ? list.filter((h) => sel.some((f) => f.test(h))) : list.filter((h) => sel.every((f) => f.test(h)));
}

function migrateLegacyScope() {
  const legacy = { michelin: "keys", w50: "w50", dining: "stars", tl100: "tl100", laliste: "laliste" };
  if (legacy[state.scope]) {
    if (!state.awards.includes(legacy[state.scope])) state.awards = [...state.awards, legacy[state.scope]];
    state.scope = "all";
  }
}

function getScopedHotels() {
  return applyAwardFilters(getScopeBaseHotels());
}

function getScopeBaseHotels() {
  if (state.scope === "visited") return state.hotels.filter(isVisitedProperty);
  if (state.scope === "global") return state.hotels.filter((h) => !isVisitedProperty(h));
  if (state.scope === "michelin") return state.hotels.filter(hasMichelinKey);
  if (state.scope === "w50") return state.hotels.filter(hasW50Best);
  if (state.scope === "dining") return state.hotels.filter(hasStarRestaurant);
  if (state.scope === "tl100") return state.hotels.filter((h) => getTLRank(h) != null);
  if (state.scope === "laliste") return state.hotels.filter((h) => getLaListeScore(h) != null);
  const mk = /^michelin([123])$/.exec(state.scope || "");
  if (mk) return state.hotels.filter((h) => getMichelinKeyCount(h) === Number(mk[1]));
  return state.hotels;
}

function getAwardsCompositeRank(h) {
  const m = getMichelinKeyCount(h);
  const w50 = getW50BestRank(h);
  const f = getForbesRank(h);
  if (m == null && w50 == null && f == null && !(h.officialAwards && h.officialAwards.length)) return null;
  let score = 0;
  if (m != null) score += m * 300;
  if (w50 != null) score += w50 <= 50 ? 250 + (51 - w50) * 3 : 180;
  if (f != null) score += f === 5 ? 140 : f === 4 ? 80 : 40;
  score += (h.officialAwards || []).length * 10;
  return score;
}

function getFilteredHotels() {
  const __cf = soCountryFilter(state.search, getScopedHotels());
  const q = __cf.rest.trim().toLowerCase();
  let __fz = false;
  const __keep = (h) => {
    if (!__cf.keep(h)) return false;
    if (state.region !== "All" && h.region !== state.region) return false;
    if (state.smartExcludeCountries.length && state.smartExcludeCountries.includes(String(h.country || "").toLowerCase())) return false;
    if (state.smartIncludeLocations.length) {
      const locBlob = `${h.name || ""} ${h.location || ""} ${h.country || ""}`.toLowerCase();
      if (!state.smartIncludeLocations.some((term) => locBlob.includes(term))) return false;
    }
    if (typeof state.smartMaxGbp === "number" && state.smartMaxGbp > 0) {
      const pd = getPriceDisplay(h);
      if (pd.numericGbp == null || pd.numericGbp > state.smartMaxGbp) return false;
    }
    if (state.brand !== "All" && !matchesBrandCategory(h, state.brand)) return false;
    if (!matchesTravelStyle(h, state.style)) return false;
    if (state.month && !matchesBestMonth(h, state.month)) return false;
    if (state.profileFilter !== "all") {
      const gp = getGuestProfile(h);
      const pp = getPartnerPrograms(h);
      if (state.profileFilter === "adults" && !gp.isAdultsOnly) return false;
      if (state.profileFilter === "family" && !gp.isFamilyFriendly) return false;
      if (state.profileFilter === "preferred" && !pp.hasPreferredPerks) return false;
      if (state.profileFilter === "points" && !pp.isPointsEligible) return false;
    }
    if (state.coverage !== "All" && (h.coverageType || "Global Directory") !== state.coverage) {
      return false;
    }
    if (!q) return true;
    const hay = [
      h.name,
      h.location,
      h.country,
      h.region,
      h.brand,
      h.verdict,
      h.standout,
      ...(h.officialAwards || []).map((a) => a.label),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return __fz ? soFuzzyMatch(hay, q) : hay.includes(q);
  };
  let list = getScopedHotels().filter(__keep);
  if (!list.length && q) {
    __fz = true;
    list = getScopedHotels().filter(__keep);
  }
  list = narrowToTown(list, state);

  const getDisagreementPts = (o) => {
    const absDelta = o.opinionGap && o.opinionGap.delta100 != null ? Math.abs(Number(o.opinionGap.delta100)) : null;
    const spread = o.spread100 != null ? Number(o.spread100) : null;
    if (absDelta == null && spread == null) return null;
    return Math.max(absDelta ?? -1, spread ?? -1);
  };

  const cmpNullableNum = (va, vb, dir) => {
    const aNull = va == null || Number.isNaN(va);
    const bNull = vb == null || Number.isNaN(vb);
    if (aNull && bNull) return 0;
    if (aNull) return 1; // Always keep missing/unscored rows at the bottom
    if (bNull) return -1;
    return dir === "asc" ? va - vb : vb - va;
  };

  list.sort((a, b) => {
    const oa = getOdds(a);
    const ob = getOdds(b);
    const rank = (o) => (o.firstHand ? 2 : o.visited ? 1 : 0);

    if (state.tableSortKey) {
      const k = state.tableSortKey;
      const d = state.tableSortDir;
      let diff = 0;
      if (k === "name") {
        diff = d === "asc" ? a.name.localeCompare(b.name) : b.name.localeCompare(a.name);
      } else if (k === "location") {
        const la = `${a.location || ""}, ${a.country || ""}`;
        const lb = `${b.location || ""}, ${b.country || ""}`;
        diff = d === "asc" ? la.localeCompare(lb) : lb.localeCompare(la);
      } else if (k === "odds") {
        diff = cmpNullableNum(oa.greatStayOdds, ob.greatStayOdds, d);
      } else if (k === "overall") {
        diff = cmpNullableNum(
          oa.firstHand && a.overall != null ? Number(a.overall) : null,
          ob.firstHand && b.overall != null ? Number(b.overall) : null,
          d
        );
      } else if (k === "critic") {
        diff = cmpNullableNum(oa.critic100, ob.critic100, d);
      } else if (k === "guest") {
        diff = cmpNullableNum(oa.guest100, ob.guest100, d);
      } else if (k === "awards") {
        diff = cmpNullableNum(getAwardsCompositeRank(a), getAwardsCompositeRank(b), d);
      } else if (k === "price") {
        diff = cmpNullableNum(getPriceDisplay(a).numericGbp, getPriceDisplay(b).numericGbp, d);
      }
      if (diff !== 0) return diff;
      return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
    }

    if (state.sortBy === "name") return a.name.localeCompare(b.name);
    if (state.sortBy === "odds") {
      return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
    }
    if (state.sortBy === "gap") {
      const ga = getDisagreementPts(oa) ?? -1;
      const gb = getDisagreementPts(ob) ?? -1;
      if (gb !== ga) return gb - ga;
      if (rank(ob) !== rank(oa)) return rank(ob) - rank(oa);
      return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
    }
    if (state.sortBy === "overall") {
      const av = oa.firstHand ? Number(a.overall || 0) : -1;
      const bv = ob.firstHand ? Number(b.overall || 0) : -1;
      if (bv !== av) return bv - av;
      return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
    }
    if (state.sortBy === "awards") {
      const aa = (a.officialAwards || []).length;
      const ba = (b.officialAwards || []).length;
      if (ba !== aa) return ba - aa;
      return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
    }
    // Default "stayodds": First-Hand Verified first, then Short Tours, then Global Directory by StayOdds %
    if (rank(ob) !== rank(oa)) return rank(ob) - rank(oa);
    return (ob.greatStayOdds ?? -1) - (oa.greatStayOdds ?? -1) || a.name.localeCompare(b.name);
  });

  return list;
}

/* the size of the whole directory is never pinned (Oliver, 28 Dec 2026): 4,344 reads "Over 4,000 hotels" */
function overThousands(n) {
  return `Over ${(Math.floor(n / 1000) * 1000).toLocaleString("en-GB")} hotels`;
}

function renderScopeTabs() {
  const container = qs("#mapScopeTabs");
  if (!container) return;
  const visitedCnt = state.hotels.filter(isVisitedProperty).length;

  const tabs = [
    { id: "all", label: "All hotels" },
    { id: "visited", label: `My First-Hand Stays (${visitedCnt})` },
    { id: "global", label: "Global Directory" },

  ];
  for (const n of [3, 2, 1]) {
    const id = `michelin${n}`;
    if (state.scope === id) {
      const cnt = state.hotels.filter((h) => getMichelinKeyCount(h) === n).length;
      tabs.push({ id, label: `${n} MICHELIN Key${n > 1 ? "s" : ""} (${cnt})` });
    }
  }

  const base = getScopeBaseHotels();
  const awardChips = AWARD_FILTERS.map((f) => {
    const on = state.awards.includes(f.id);
    const cnt = base.filter(f.test).length;
    return cnt || on
      ? `<button class="scope-pill award-pill is-award-tile ${on ? "active" : ""}" data-award="${f.id}" type="button" aria-pressed="${on}"><span class="award-emblem is-${f.tone}">${escapeHtml(f.badge)}</span><span>${escapeHtml(f.label)}</span><span class="award-cnt">${cnt}</span></button>`
      : "";
  }).join("");
  const matchCnt = applyAwardFilters(base).length;
  const matchToggle = state.awards.length > 1
    ? `<span class="award-match">Show hotels with
        <button type="button" class="award-match-btn ${state.awardMatch === "all" ? "active" : ""}" data-match="all" aria-pressed="${state.awardMatch === "all"}">all of these</button>
        <button type="button" class="award-match-btn ${state.awardMatch === "any" ? "active" : ""}" data-match="any" aria-pressed="${state.awardMatch === "any"}">any of these</button>
        · ${matchCnt} hotel${matchCnt === 1 ? "" : "s"}</span>`
    : "";
  container.innerHTML =
    tabs
      .map(
        (t) =>
          `<button class="scope-pill ${state.scope === t.id ? "active" : ""}" data-scope="${t.id}" type="button">${escapeHtml(
            t.label
          )}</button>`
      )
      .join("") +
    `<div class="award-row"><span class="award-row-label">Awards (pick one or more):</span>${awardChips}${
      state.awards.length ? `<button type="button" class="award-clear" data-award-clear="1">Clear</button>` : ""
    }${matchToggle}</div>`;

  const afterFilterChange = () => {
    const scoped = getScopedHotels();
    if (state.region !== "All" && !scoped.some((h) => h.region === state.region)) state.region = "All";
    state.visibleLimit = PAGE_SIZE;
    syncUrlParams();
    renderScopeTabs();
    renderRegionPills();
    renderStylePills();
    renderAll(true);
  };
  container.querySelectorAll("[data-award]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.award;
      state.awards = state.awards.includes(id) ? state.awards.filter((a) => a !== id) : [...state.awards, id];
      if (typeof window.trackEvent === "function") window.trackEvent("use_filter", "filter", `awards:${state.awards.join("+")}`);
      afterFilterChange();
    });
  });
  container.querySelectorAll("[data-match]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.awardMatch = btn.dataset.match === "any" ? "any" : "all";
      afterFilterChange();
    });
  });
  container.querySelector("[data-award-clear]")?.addEventListener("click", () => {
    state.awards = [];
    afterFilterChange();
  });

  container.querySelectorAll("[data-scope]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.scope = btn.dataset.scope || "all";
      if (typeof window.trackEvent === "function") {
        window.trackEvent("use_filter", "filter", `scope:${state.scope}`);
      }
      const scoped = getScopedHotels();
      if (state.region !== "All" && !scoped.some((h) => h.region === state.region)) {
        state.region = "All";
      }
      state.visibleLimit = PAGE_SIZE;
      syncUrlParams();
      renderScopeTabs();
      renderRegionPills();
      renderStylePills();
      renderAll(true);
    });
  });
}

function renderRegionPills() {
  const container = qs("#regionPills");
  if (!container) return;
  const scoped = getScopedHotels();
  const present = new Set(scoped.map((h) => h.region).filter(Boolean));
  const ordered = MACRO_REGIONS.filter((r) => present.has(r));
  for (const r of present) {
    if (!ordered.includes(r)) ordered.push(r);
  }
  const regionBannerMap = {
    All: "/assets/banners/seychelles.jpg",
    "Maldives & Indian Ocean": "/assets/banners/maldives.jpg",
    Asia: "/assets/banners/bali.jpg",
    "Australia & Pacific": "/assets/banners/bora-bora.jpg",
  };
  const regions = ["All", ...ordered];
  container.innerHTML = regions
    .map((r) => {
      const cnt = r === "All" ? scoped.length : scoped.filter((h) => h.region === r).length;
      const sampleHotel = r === "All" ? null : scoped.find((h) => h.region === r && h.thumbnail);
      const rawThumb = regionBannerMap[r] || (sampleHotel?.thumbnail ? (sampleHotel.thumbnail.startsWith("http") || sampleHotel.thumbnail.startsWith("/") ? sampleHotel.thumbnail : `/${sampleHotel.thumbnail}`) : "/assets/banners/seychelles.jpg");
      const shortLbl = r === "All" ? "All Regions" : r.split("&")[0].trim();
      return `<button class="pill region-story-btn ${state.region === r ? "active" : ""}" data-region="${escapeHtml(
        r
      )}" role="tab"><span class="region-story-ring"><img class="region-story-thumb" src="${escapeHtml(
        rawThumb
      )}" alt="" loading="eager" decoding="async" /></span><span class="region-story-lbl">${escapeHtml(
        shortLbl
      )}</span><span class="region-story-cnt">${cnt >= 1000 && r === "All" ? `${Math.floor(cnt / 1000)},000+` : cnt}</span></button>`;
    })
    .join("");

  container.querySelectorAll(".pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.region = btn.dataset.region || "All";
      if (typeof window.trackEvent === "function") {
        window.trackEvent("use_filter", "filter", `region:${state.region}`);
      }
      state.visibleLimit = PAGE_SIZE;
      syncUrlParams();
      renderRegionPills();
      renderStylePills();
      renderAll(true);
    });
  });
}

function renderStylePills() {
  const container = qs("#mapStylePills");
  if (!container) return;
  const base = getScopedHotels().filter((h) => state.region === "All" || h.region === state.region);
  container.innerHTML = TRAVEL_STYLES.map((s) => {
    const cnt = s.id === "all" ? base.length : base.filter(s.match).length;
    if (s.id !== "all" && cnt === 0 && state.style !== s.id) return "";
    return `<button class="feature-pill style-pill ${state.style === s.id ? "active" : ""}" data-style="${escapeHtml(
      s.id
    )}" type="button">${s.iconKey ? `${svgIcon(s.iconKey, 14)} ` : ""}${escapeHtml(s.label)}${s.id === "all" ? "" : ` (${cnt})`}</button>`;
  }).join("");
  container.querySelectorAll("[data-style]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.style = btn.dataset.style || "all";
      if (typeof window.trackEvent === "function") {
        window.trackEvent("use_filter", "filter", `style:${state.style}`);
      }
      state.visibleLimit = PAGE_SIZE;
      syncUrlParams();
      renderStylePills();
      renderAll(true);
    });
  });
}

function populateBrands() {
  const sel = qs("#brandFilter");
  if (!sel) return;
  const parentSet = new Set(["Marriott Bonvoy", "World of Hyatt", "Hilton Honors", "IHG One Rewards", "Accor", "LVMH Hospitality"]);
  const parentCounts = new Map();
  const brandCounts = new Map();
  for (const h of state.hotels) {
    const { primaryBrand, allBrands } = getBrandCategories(h);
    if (primaryBrand && !parentSet.has(primaryBrand)) {
      brandCounts.set(primaryBrand, (brandCounts.get(primaryBrand) || 0) + 1);
    }
    for (const b of allBrands) {
      if (parentSet.has(b)) {
        parentCounts.set(b, (parentCounts.get(b) || 0) + 1);
      }
    }
  }
  const parents = Array.from(parentCounts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const brands = Array.from(brandCounts.entries()).sort((a, b) => a[0].localeCompare(b[0]));

  sel.innerHTML =
    `<option value="All">All Hotel Brands &amp; Groups (${brands.length + parents.length})</option>` +
    `<optgroup label="★ Parent Hotel &amp; Loyalty Groups">` +
    parents.map(([b, c]) => `<option value="${escapeHtml(b)}">${escapeHtml(b)} (${c})</option>`).join("") +
    `</optgroup>` +
    `<optgroup label="Luxury Hotel Brands">` +
    brands.map(([b, c]) => `<option value="${escapeHtml(b)}">${escapeHtml(b)} (${c})</option>`).join("") +
    `</optgroup>`;
}

function buildPopupHtml(h) {
  const o = getOdds(h);
  const live = datePrices.got[h.id];
  const priceInfo = live ? { label: `£${Number(live.perNight).toLocaleString("en-GB")}/nt` } : getPriceDisplay(h);
  const awardsBadges = (h.officialAwards || [])
    .slice(0, 1)
    .map((a) => `<span style="font-size:10.5px;display:inline-flex">${awardTag(a, "tag tag-teal", `${svgIcon("trophy", 12)} ${escapeHtml(awardShortLabel(a))}`, escapeHtml)}</span>`)
    .join(" ");

  const reviewHref = getReviewHref(h);
  const ext = isExternalReview(h) ? ' target="_blank" rel="noopener noreferrer"' : "";

  return `
    <div class="map-popup-card">
      <div class="map-popup-media">
        <img src="${escapeHtml(resolveThumb(h.thumbnail))}" alt="${escapeHtml(h.name)}" loading="lazy" decoding="async" />
        ${ytOverlay(h)}
        <span class="map-popup-score">${
          o.greatStayOdds != null
            ? `${o.greatStayOdds}% ${o.scoreTrack === "verified" ? "Verified" : "StayOdds"}`
            : escapeHtml(o.scoreTrackLabel)
        }</span>
        <button type="button" class="card-heart-fab is-popup shortlist-btn" data-shortlist-id="${escapeHtml(h.id)}" data-shortlist-icon-only="1" data-resort-name="${escapeHtml(h.name)}" aria-label="Save ${escapeHtml(h.name)} to shortlist" aria-pressed="false" title="Save to shortlist">&#9825;</button>
      </div>
      <div class="map-popup-body">
        <div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:4px;">
          <span class="tag ${o.scoreTrack === "verified" ? "tag-accent" : "tag-slate"}" style="font-size:10.5px;">${escapeHtml(o.scoreTrackLabel)}</span>
          ${o.personalScoreLabel ? `<span class="tag tag-accent" style="font-size:10.5px;">My Stay ${escapeHtml(o.personalScoreLabel)}</span>` : ""}
          ${priceInfo.label ? `<span class="price-chip-indicative" style="font-size:10.5px;padding:2px 6px;">${escapeHtml(priceInfo.label)}</span>` : ""}
          ${awardsBadges}
        </div>
        <h4>${escapeHtml(h.name)}</h4>
        <div class="map-popup-loc">${escapeHtml(h.location)}, ${escapeHtml(h.country)}${
    h.brand ? ` &bull; ${escapeHtml(h.brand)}` : ""
  }</div>
        <p>${escapeHtml(h.whereWeDiffer || h.verdict || h.standout || o.opinionGap.headline)}</p>
        <div class="map-popup-actions">
          <a class="btn btn-primary" href="${getSeoHref(h)}">StayOdds Page</a>
          <a class="btn btn-outline" href="../compare/?a=${encodeURIComponent(h.id)}">Compare VS</a>
          <button type="button" class="btn btn-outline shortlist-btn" data-shortlist-id="${escapeHtml(h.id)}" data-shortlist-compact="1" data-resort-name="${escapeHtml(h.name)}" aria-pressed="false">&#9825; Save</button>
          ${reviewHref ? `${ytWatchBtn(h, `Video`)}` : ""}
          ${checkPricesBtn(h)}
        </div>
        <div style="margin-top:8px;">
          <a class="tripadvisor-link" href="${escapeHtml(getTripAdvisorUrl(h))}" target="_blank" rel="noopener noreferrer">TripAdvisor &nearr;</a>
        </div>
      </div>
    </div>
  `;
}

/** Price labels never cover each other: the best score keeps its label, the rest are dots until there is room (zoom in). */
function spreadPrices() {
  const pins = [...document.querySelectorAll(".so-price-pin")];
  pins.forEach((p) => p.classList.remove("is-dot"));
  const kept = [];
  pins.map((p) => ({ p, r: p.getBoundingClientRect(), n: Number(p.dataset.rank) })).sort((a, b) => b.n - a.n).forEach(({ p, r }) => {
    if (kept.some((k) => r.left < k.right + 3 && r.right > k.left - 3 && r.top < k.bottom + 3 && r.bottom > k.top - 3)) p.classList.add("is-dot");
    else kept.push(r);
  });
}

/** Prices for your dates on the map, as in the app: looked up only when someone asks, at most 20 hotels a tap. */
const datePrices = { got: {}, asked: new Set(), key: "", busy: false };
const PRICE_LIMIT = 20;
function initDatePrices() {
  const shell = qs(".map-shell");
  if (!shell || !state.map) return;
  const day = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return d.toLocaleDateString("en-CA"); };
  const box = document.createElement("form");
  box.className = "so-dates";
  shell.before(box);
  let said = "Move the map to the hotels you want, pick your nights, then tap Show prices.";
  const paintWords = () => {
    box.querySelector("[data-w=title]").textContent = word("Prices for your dates");
    box.querySelector("[data-w=go]").textContent = word("Show prices");
    box.querySelector("[data-w=say]").textContent = Array.isArray(said) ? word(...said) : word(said);
  };
  box.innerHTML = `<strong data-w="title"></strong><label>Check-in<input type="date" name="in" required min="${day(0)}" value="${day(45)}" /></label><label>Check-out<input type="date" name="out" required min="${day(1)}" value="${day(47)}" /></label><button type="submit" class="btn btn-primary" data-w="go"></button><p data-w="say" role="status"></p>`;
  paintWords();
  new MutationObserver(paintWords).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  const say = (x) => { said = x; paintWords(); };
  box.elements.in.addEventListener("change", () => {
    const i = box.elements.in.value, o = box.elements.out;
    if (!i) return;
    const next = new Date(`${i}T12:00:00`);
    next.setDate(next.getDate() + 1);
    o.min = next.toLocaleDateString("en-CA");
    if (o.value <= i) { next.setDate(next.getDate() + 1); o.value = next.toLocaleDateString("en-CA"); }
  });
  box.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (datePrices.busy) return;
    const key = `${box.elements.in.value}|${box.elements.out.value}`;
    if (key !== datePrices.key) Object.assign(datePrices, { key, got: {}, asked: new Set() });
    const view = state.map.getBounds(), mid = state.map.getCenter();
    const inView = getFilteredHotels().filter((h) => h.nuiteeHotelId && !datePrices.asked.has(h.id) && typeof h.lat === "number" && view.contains([h.lat, h.lng]));
    const want = inView.sort((a, b) => mid.distanceTo([a.lat, a.lng]) - mid.distanceTo([b.lat, b.lng])).slice(0, PRICE_LIMIT);
    if (!want.length) return say(Object.keys(datePrices.got).length ? ["Prices shown for {n} hotels. Move the map and tap again for more.", { n: Object.keys(datePrices.got).length }] : "No live prices for the hotels in view. Move the map or try other nights.");
    datePrices.busy = true;
    const go = box.querySelector("button");
    go.disabled = true;
    box.classList.add("is-busy");
    const sets = [];
    for (let i = 0; i < want.length; i += 5) sets.push(want.slice(i, i + 5));
    const answers = await Promise.all(sets.map((s) => fetchLiveHotelRates(s.map((h) => h.nuiteeHotelId), box.elements.in.value, box.elements.out.value, 2)));
    let down = 0, found = 0;
    answers.forEach((r, i) => {
      if (r.status !== "ok") { down++; return; }
      for (const h of sets[i]) {
        datePrices.asked.add(h.id);
        const p = r.rates?.[h.nuiteeHotelId];
        if (p?.perNight) { datePrices.got[h.id] = p; found++; }
      }
    });
    datePrices.busy = false;
    go.disabled = false;
    box.classList.remove("is-busy");
    renderMapMarkers(getFilteredHotels(), false);
    spreadPrices();
    const n = Object.keys(datePrices.got).length;
    say(down === answers.length ? "Live prices are busy just now. Please try again later." : !found ? "No live prices for the hotels in view. Move the map or try other nights." : ["Prices shown for {n} hotels. Move the map and tap again for more.", { n }]);
  });
}

function renderMapMarkers(hotels, fitBounds = true) {
  if (!state.map || !state.markersLayer) return;
  state.markersLayer.clearLayers();
  state.markerById.clear();

  const bounds = [];
  for (const h of hotels) {
    if (typeof h.lat !== "number" || typeof h.lng !== "number" || (h.lat === 0 && h.lng === 0)) {
      continue;
    }
    bounds.push([h.lat, h.lng]);

    const o = getOdds(h);
    const isVisited = isVisitedProperty(h);
    const isMichelin = hasMichelinKey(h);

    let marker;
    const live = datePrices.got[h.id];
    if (live) {
      const icon = L.divIcon({ className: "hotel-score-pin-wrap", html: `<span class="so-price-pin" data-rank="${o.greatStayOdds || 0}">£${Number(live.perNight).toLocaleString("en-GB")}${o.greatStayOdds != null ? `<b>${o.greatStayOdds}%</b>` : ""}</span>`, iconSize: [0, 0], popupAnchor: [0, -34] });
      marker = L.marker([h.lat, h.lng], { icon, zIndexOffset: 900, title: h.name });
    } else if (isVisited) {
      const pinClass = o.firstHand ? "" : "is-short";
      const pinText = o.personalScoreLabel
        ? o.personalScoreLabel.replace(/ /g, "")
        : h.coverageType === "Short Tour"
        ? "Short"
        : "Filmed";
      const zOffset = o.firstHand ? 600 : 500;

      const icon = L.divIcon({
        className: "hotel-score-pin-wrap",
        html: `<div class="hotel-score-pin ${pinClass}"><span>${pinText}</span></div>`,
        iconSize: [40, 34],
        iconAnchor: [20, 34],
        popupAnchor: [0, -30],
      });

      marker = L.marker([h.lat, h.lng], { icon, zIndexOffset: zOffset });
    } else {
      // 60fps Canvas circleMarker for all 264 Global Directory properties (zero DOM lag!)
      marker = L.circleMarker([h.lat, h.lng], {
        renderer: state.canvasRenderer,
        radius: isMichelin ? 7.5 : 6.5,
        fillColor: "#0f766e",
        color: isMichelin ? "#fbbf24" : "#ffffff",
        weight: isMichelin ? 2.5 : 2,
        opacity: 1,
        fillOpacity: 0.92,
      });
      marker.bindTooltip(
        `<strong>${escapeHtml(h.name)}</strong>${o.greatStayOdds != null ? ` • ${o.greatStayOdds}%` : ""}`,
        { direction: "top", offset: [0, -8] }
      );
    }

    marker
      .bindPopup(() => buildPopupHtml(h), { className: "uncharted-popup", maxWidth: 310 })
      .addTo(state.markersLayer);

    state.markerById.set(h.id, marker);
  }

  if (fitBounds && bounds.length) {
    if (state.region === "All" && state.scope === "all" && !state.awards.length && !state.search && state.brand === "All") {
      state.map.setView([20.0, 20.0], 2, { animate: false });
    } else if (bounds.length === 1) {
      state.map.setView(bounds[0], 11, { animate: true });
    } else {
      state.map.fitBounds(bounds, { padding: [36, 36], maxZoom: 11, animate: true });
    }
  }
}

function renderScorecards(hotels) {
  const grid = qs("#scorecardGrid");
  const tableWrap = qs("#scorecardTableWrap");
  if (!grid || !tableWrap) return;

  if (!hotels.length) {
    grid.style.display = "";
    tableWrap.style.display = "none";
    grid.innerHTML = `<div class="empty-state">No hotels matched those filters. Try switching back to "All Luxury Hotels".</div>`;
    const typed = state.search || qs("#mapSmartTripInput")?.value || "";
    grid.insertAdjacentHTML("beforeend", didYouMeanHtml(typed, state.hotels));
    grid.querySelectorAll("[data-mean]").forEach((b) => b.addEventListener("click", () => {
      const own = qs("#hotelSearch");
      if (state.search && own) {
        own.value = b.dataset.mean;
        own.dispatchEvent(new Event("input", { bubbles: true }));
      } else applyMapPrompt(b.dataset.mean);
    }));
    return;
  }

  const visible = hotels.slice(0, state.visibleLimit);
  const remaining = hotels.length - visible.length;

  if (state.viewMode === "table") {
    grid.style.display = "none";
    tableWrap.style.display = "";

    const cols = [
      { key: "name", label: "Hotel", defaultDir: "asc" },
      { key: "location", label: "Destination", defaultDir: "asc" },
      { key: "odds", label: "StayOdds", defaultDir: "desc" },
      { key: "overall", label: "My Stay", defaultDir: "desc" },
      { key: "critic", label: "Critics", defaultDir: "desc" },
      { key: "guest", label: "Guests", defaultDir: "desc" },
      { key: "awards", label: "Awards", defaultDir: "desc" },
      { key: "price", label: "Indicative Rate", defaultDir: "asc" },
    ];

    const thHtml = cols
      .map((c) => {
        const isActive = state.tableSortKey === c.key;
        const arrow = isActive ? (state.tableSortDir === "asc" ? "▲" : "▼") : "⇅";
        const ariaSort = isActive ? (state.tableSortDir === "asc" ? "ascending" : "descending") : "none";
        return `<th class="is-sortable ${isActive ? "is-sorted" : ""}" data-sort-col="${c.key}" data-default-dir="${c.defaultDir}" aria-sort="${ariaSort}"><button type="button" class="sort-th-btn">${escapeHtml(c.label)} <span class="sort-arrow">${arrow}</span></button></th>`;
      })
      .join("");

    tableWrap.innerHTML = `
      <table class="comparison-table">
        <thead>
          <tr>
            ${thHtml}
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          ${visible
            .map((h) => {
              const o = getOdds(h);
              const mKeys = getMichelinKeyCount(h);
              const w50Rank = getW50BestRank(h);
              const forbesRank = getForbesRank(h);
              const priceInfo = getPriceDisplay(h);
              const criticCell =
                o.critic100 != null
                  ? `<strong>${o.critic100}/100</strong><div class="table-sub">${escapeHtml(
                      o.scoredEditorial && o.scoredEditorial.length === 1
                        ? o.scoredEditorial[0].sourceName
                        : o.scoredEditorial && o.scoredEditorial.length > 1
                        ? `${o.scoredEditorial.length} critics`
                        : "Verified"
                    )}</div>`
                  : o.unverifiedEditorial && o.unverifiedEditorial.length > 0
                  ? `<span class="table-sub">Unverified</span>`
                  : "—";
              const awardPills = [
                mKeys != null ? `<span class="table-rank-pill is-key">${mKeys}K</span>` : "",
                w50Rank != null ? `<span class="table-rank-pill is-50">${w50Rank < 999 ? `#${w50Rank}` : "50B"}</span>` : "",
                forbesRank === 5
                  ? `<span class="table-rank-pill is-forbes">5★</span>`
                  : forbesRank === 4
                  ? `<span class="table-rank-pill is-forbes">4★</span>`
                  : "",
              ]
                .filter(Boolean)
                .join(" ");
              const oddsTrackSub =
                o.scoreTrack === "verified"
                  ? `Verified${o.founderVsMarketDelta != null ? ` (${o.founderVsMarketDelta > 0 ? "+" : ""}${o.founderVsMarketDelta})` : ""}`
                  : o.marketSourceCount === 1
                  ? "Guest scores combined"
                  : o.marketSourceCount >= 2
                  ? `${o.marketSourceCount} Sources`
                  : "StayOdds";

              return `
                <tr data-resort-name="${escapeHtml(h.name)}">
                  <td><strong><a href="${getSeoHref(h)}">${escapeHtml(h.name)}</a></strong><div class="table-sub">${escapeHtml(h.brand || "")}</div></td>
                  <td>${escapeHtml(h.location)}, ${escapeHtml(h.country)}</td>
                  <td><strong>${o.greatStayOdds != null ? `${o.greatStayOdds}%` : "Live"}</strong><div class="table-sub">${escapeHtml(oddsTrackSub)}</div></td>
                  <td>${o.personalScoreLabel ? `<strong>${escapeHtml(o.personalScoreLabel)}</strong>` : `<span class="table-sub">${escapeHtml(o.visited ? o.tierLabel : "—")}</span>`}</td>
                  <td>${criticCell}</td>
                  <td>${o.verifiedGuest ? `<strong>${o.verifiedGuest.rating.toFixed(1)}/${o.verifiedGuest.scale}</strong>` : `<span class="table-sub">Live</span>`}</td>
                  <td style="white-space:nowrap;">${awardPills || "—"}</td>
                  <td style="white-space:nowrap;">${priceInfo.label ? `<strong>${escapeHtml(priceInfo.label)}</strong>` : `<span class="table-sub">—</span>`}</td>
                  <td style="white-space:nowrap;">
                    <a class="btn btn-primary" style="padding:6px 10px;font-size:12px;" href="${getSeoHref(h)}">Open</a>
                    <button type="button" class="btn btn-outline shortlist-btn" style="padding:6px 10px;font-size:12px;" data-shortlist-id="${escapeHtml(h.id)}" data-shortlist-icon-only="1" data-resort-name="${escapeHtml(h.name)}" aria-label="Save ${escapeHtml(h.name)}" aria-pressed="false">&#9825;</button>
                    ${checkPricesBtn(h, true)}
                    <a class="tripadvisor-link" style="margin-left:4px;" href="${escapeHtml(getTripAdvisorUrl(h))}" target="_blank" rel="noopener noreferrer">TripAdvisor ↗</a>
                  </td>
                </tr>
              `;
            })
            .join("")}
        </tbody>
      </table>
      ${
        remaining > 0
          ? `<div style="display:flex;gap:12px;justify-content:center;padding:18px 0;">
              <button class="btn btn-primary" id="mapLoadMoreBtn" type="button">Show ${Math.min(PAGE_SIZE, remaining)} More${hotels.length >= 1000 ? "" : ` (${visible.length} of ${hotels.length} shown)`}</button>
              <button class="btn btn-outline" id="mapShowAllBtn" type="button">Show All${hotels.length >= 1000 ? "" : ` ${hotels.length}`}</button>
            </div>`
          : ""
      }
    `;

    tableWrap.querySelectorAll("th[data-sort-col]").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.dataset.sortCol;
        const defDir = th.dataset.defaultDir || "desc";
        if (state.tableSortKey === col) {
          state.tableSortDir = state.tableSortDir === "asc" ? "desc" : "asc";
        } else {
          state.tableSortKey = col;
          state.tableSortDir = defDir;
        }
        state.visibleLimit = Math.max(state.visibleLimit, 50);
        if (typeof window.trackEvent === "function") {
          window.trackEvent("use_filter", "table_sort", `${col}:${state.tableSortDir}`);
        }
        renderScorecards(getFilteredHotels());
      });
    });
  } else {
    grid.style.display = "";
    tableWrap.style.display = "none";

    const cardsHtml = visible
      .map((h) => {
        const o = getOdds(h);
        const reviewHref = getReviewHref(h);
        const ext = isExternalReview(h) ? ' target="_blank" rel="noopener noreferrer"' : "";
        const s = h.scores;
        const priceInfo = getPriceDisplay(h);
        const trackCls = o.scoreTrack === "verified" ? "is-verified-track" : "is-market-track";
        const deltaToneCls =
          o.founderVsMarketDelta != null
            ? o.founderVsMarketDelta < -4
              ? "is-neg"
              : o.founderVsMarketDelta > 4
              ? "is-pos"
              : ""
            : "";

        const bar = (lbl, val) => {
          if (val == null || Number.isNaN(Number(val))) return "";
          const pct = Math.round((Number(val) / 5) * 100);
          return `
            <div class="score-bar-row">
              <span class="score-bar-label">${lbl}</span>
              <div class="score-bar-track"><div class="score-bar-fill" style="width:${pct}%"></div></div>
              <strong class="score-bar-val">${formatPersonalScore(val)}/5</strong>
            </div>
          `;
        };

        const topAwardChip = (h.officialAwards || []).length
          ? `<a class="tag tag-teal" ${awardLinkAttrs(h.officialAwards[0], escapeHtml)} style="text-decoration:none;">${svgIcon("trophy", 12)} ${escapeHtml(awardShortLabel(h.officialAwards[0]))}${awardListHref(h.officialAwards[0]) ? "" : " ↗"}</a>`
          : "";

        const editorialUrlSet = new Set((o.editorialRatings || []).map((e) => e.sourceUrl));
        const linkedReviewsHtml = [
          ...(h.officialAwards || []).map(
            (a) => `<a class="source-chip" ${awardLinkAttrs(a, escapeHtml)}>${svgIcon("trophy", 12)} ${escapeHtml(awardShortLabel(a))}${awardListHref(a) ? "" : " ↗"}</a>`
          ),
          ...(o.editorialRatings || []).map((e) => {
            const suffix = isScoreUnverified(e)
              ? " (unverified)"
              : e.rawScore
              ? ` (${escapeHtml(e.rawScore)})`
              : "";
            if (!e.sourceUrl || /isthewaterfree\.com/i.test(e.sourceUrl)) {
              return `<span class="source-chip">${escapeHtml(e.sourceName)}${suffix}</span>`;
            }
            return `<a class="source-chip" href="${escapeHtml(e.sourceUrl)}" target="_blank" rel="noopener noreferrer">${svgIcon("link", 12)} ${escapeHtml(e.sourceName)}${suffix} ↗</a>`;
          }),
          ...(o.youtubeReviews || [])
            .filter((y) => !editorialUrlSet.has(y.sourceUrl))
            .slice(0, 2)
            .map(
              (y) =>
                `<a class="source-chip" href="${escapeHtml(y.sourceUrl)}" target="_blank" rel="noopener noreferrer">▶ ${escapeHtml(y.creatorName)} ↗</a>`
            ),
        ].join("");

        const takeawayLine = h.whereWeDiffer || h.standout || o.opinionGap.headline || "";

        return `
          <article class="scorecard-card so-opt-a-card ${trackCls}" data-resort-name="${escapeHtml(h.name)}">
            <div class="so-opt-a-head">
              <div class="so-opt-a-score">
                <strong class="so-opt-a-pct">${
                  o.greatStayOdds != null
                    ? `${o.greatStayOdds}%`
                    : o.officialAwards.length
                    ? "★"
                    : "—"
                }</strong>
                <span class="so-opt-a-lbl">${o.scoreTrack === "verified" ? "VERIFIED" : "STAYODDS"}</span>
              </div>
              <div class="so-opt-a-id">
                <h3 class="scorecard-title"><a href="${getSeoHref(h)}">${escapeHtml(h.name)}</a></h3>
                <div class="scorecard-location">${escapeHtml(h.location)}, ${escapeHtml(h.country)}${h.brand ? ` &bull; ${escapeHtml(h.brand)}` : ""}</div>
              </div>
              <button type="button" class="so-opt-a-heart shortlist-btn" data-shortlist-id="${escapeHtml(h.id)}" data-shortlist-icon-only="1" data-resort-name="${escapeHtml(h.name)}" aria-label="Save ${escapeHtml(h.name)} to shortlist" aria-pressed="false" title="Save to shortlist">&#9825;</button>
            </div>

            <div class="scorecard-media so-opt-a-photo">
              <a href="${getSeoHref(h)}">
                <img src="${escapeHtml(resolveThumb(h.thumbnail))}" alt="${escapeHtml(h.name)}" loading="lazy" decoding="async" />
              </a>
              ${ytOverlay(h)}
              <button class="map-focus-btn" data-focus-id="${escapeHtml(h.id)}" type="button" title="Locate on map">
                ${svgIcon("mapPin", 13)} Map
              </button>
            </div>

            <div class="scorecard-body so-opt-a-body">
              <div class="so-opt-a-pills">
                ${o.verifiedGuest ? `<span class="so-opt-a-pill"><b>${o.verifiedGuest.rating.toFixed(1)}/${o.verifiedGuest.scale}</b> Guests</span>` : ""}
                <span class="so-opt-a-pill is-deep">${escapeHtml(o.scoreTrackLabel)}</span>
                ${o.personalScoreLabel ? `<span class="so-opt-a-pill is-deep">My Stay ${escapeHtml(o.personalScoreLabel)}</span>` : ""}
                ${
                  o.founderVsMarketLabel
                    ? `<span class="founder-delta-pill ${deltaToneCls}">${escapeHtml(o.founderVsMarketLabel)}</span>`
                    : topAwardChip || ""
                }
                ${priceInfo.label ? `<span class="so-opt-a-pill is-deep">${escapeHtml(priceInfo.label)}</span>` : ""}
              </div>

              ${
                o.firstHand && s
                  ? `<div class="score-bars-list">
                      ${bar("Value", s.value)}
                      ${bar("Room Quality", s.rooms)}
                      ${bar("Vibe / Layout", s.grounds)}
                      ${bar("Food", s.food)}
                      ${bar("Service", s.service)}
                    </div>`
                  : takeawayLine
                  ? `<p class="card-takeaway-line" style="margin:8px 0 10px;"><strong>${escapeHtml(o.opinionGap.title)}:</strong> ${escapeHtml(takeawayLine)}</p>`
                  : ""
              }

              ${
                o.firstHand && takeawayLine
                  ? `<p class="card-takeaway-line" style="margin:6px 0 10px;"><strong>My Take:</strong> ${escapeHtml(takeawayLine)}</p>`
                  : ""
              }

              <details class="card-details-expander" style="margin-bottom:12px;">
                <summary>Sources &amp; Details &#9662;</summary>
                <div class="card-details-body">
                  ${h.standout && h.standout !== takeawayLine ? `<div style="font-size:12.5px;margin-bottom:5px;"><strong>Standout:</strong> ${escapeHtml(h.standout)}</div>` : ""}
                  ${h.watchOut ? `<div style="font-size:12.5px;margin-bottom:6px;"><strong>Watch out:</strong> ${escapeHtml(h.watchOut)}</div>` : ""}
                  <div class="consensus-sources">
                    ${linkedReviewsHtml}
                    <a class="tripadvisor-link" href="${escapeHtml(getTripAdvisorUrl(h))}" target="_blank" rel="noopener noreferrer">TripAdvisor &nearr;</a>
                  </div>
                </div>
              </details>

              <div class="scorecard-actions">
                <a class="btn btn-primary" href="${getSeoHref(h)}">Breakdown</a>
                ${
                  reviewHref
                    ? `${ytWatchBtn(h, `${h.coverageType === "Short Tour" ? "Short" : "Review"}`)}`
                    : `<a class="btn btn-outline" href="../compare/?a=${encodeURIComponent(h.id)}">VS</a>`
                }
                <button type="button" class="btn btn-outline shortlist-btn" data-shortlist-id="${escapeHtml(h.id)}" data-shortlist-compact="1" data-resort-name="${escapeHtml(h.name)}" aria-pressed="false">&#9825; Save</button>
                ${checkPricesBtn(h)}
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    const pagerHtml =
      remaining > 0
        ? `<div style="grid-column:1 / -1;display:flex;gap:12px;justify-content:center;padding:18px 0;flex-wrap:wrap;">
            <button class="btn btn-primary" id="mapLoadMoreBtn" type="button">Show ${Math.min(PAGE_SIZE, remaining)} More${hotels.length >= 1000 ? "" : ` (${visible.length} of ${hotels.length} shown)`}</button>
            <button class="btn btn-outline" id="mapShowAllBtn" type="button">Show All${hotels.length >= 1000 ? "" : ` ${hotels.length}`}</button>
          </div>`
        : "";

    grid.innerHTML = cardsHtml + pagerHtml;

    grid.querySelectorAll("[data-focus-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const marker = state.markerById.get(btn.dataset.focusId);
        if (marker && state.map) {
          qs("#hotelMap")?.scrollIntoView({ behavior: "smooth", block: "center" });
          state.map.setView(marker.getLatLng(), 11, { animate: true });
          setTimeout(() => marker.openPopup(), 350);
        }
      });
    });
  }

  window.stayOddsShortlist?.syncButtons?.();

  qs("#mapLoadMoreBtn")?.addEventListener("click", () => {
    state.visibleLimit += PAGE_SIZE;
    renderScorecards(hotels);
  });
  qs("#mapShowAllBtn")?.addEventListener("click", () => {
    state.visibleLimit = hotels.length;
    renderScorecards(hotels);
  });
}

function renderHotelShorts(hotels) {
  const rail = qs("#hotelShortsRail");
  const sec = qs("#hotelShortsSection");
  if (!rail || !sec) return;
  const items = [];
  const seen = new Set();
  for (const h of hotels) {
    for (const sh of h.shorts || []) {
      if (!seen.has(sh.id)) {
        seen.add(sh.id);
        items.push({ ...sh, hotelName: h.name, thumb: h.thumbnail });
      }
    }
  }
  if (!items.length) {
    sec.style.display = "none";
    return;
  }
  sec.style.display = "";
  rail.innerHTML = items
    .slice(0, 24)
    .map(
      (sh) => `
      <a class="short-card" href="https://www.youtube.com/shorts/${encodeURIComponent(sh.id)}" target="_blank" rel="noopener noreferrer" data-yt-id="${escapeHtml(sh.id)}" data-yt-short="1" data-yt-title="${escapeHtml(sh.title)}">
        <div class="short-thumb">
          <img src="https://i.ytimg.com/vi/${encodeURIComponent(sh.id)}/oar2.jpg" data-fb1="https://i.ytimg.com/vi/${encodeURIComponent(sh.id)}/hqdefault.jpg" data-fb2="${escapeHtml(resolveThumb(sh.thumb))}" onerror="if(this.dataset.fb1){this.src=this.dataset.fb1;this.dataset.fb1='';this.style.transform='scale(1.16)'}else if(this.dataset.fb2){this.src=this.dataset.fb2;this.dataset.fb2='';this.style.transform='none'}" onload="if(this.naturalWidth&&this.naturalWidth<=120&&this.onerror)this.onerror()" alt="${escapeHtml(sh.title || sh.hotelName)}" loading="lazy" decoding="async" />
          ${ytStaticOverlay("Short")}
        </div>
        <div class="short-info">
          <h3 class="short-title">${escapeHtml(sh.title)}</h3>
          <div class="short-date">${escapeHtml(sh.hotelName.split(",")[0])} &bull; Short</div>
        </div>
      </a>
    `
    )
    .join("");
}

function renderMapActiveFiltersAndBadge() {
  const badge = qs("#mapFilterCountBadge");
  const strip = qs("#mapActiveFiltersStrip");
  const chips = [];
  if (state.brand !== "All") chips.push({ key: "brand", label: `Brand: ${state.brand}` });
  if (state.coverage !== "All") chips.push({ key: "coverage", label: `Tier: ${state.coverage}` });
  if (state.profileFilter !== "all") {
    const mapP = { adults: "Adults-Only", family: "Family & Kids", preferred: "Preferred Perks", points: "Points Brands" };
    chips.push({ key: "profile", label: mapP[state.profileFilter] || state.profileFilter });
  }
  if (state.style !== "all") {
    const sObj = TRAVEL_STYLES.find((s) => s.id === state.style);
    chips.push({ key: "style", label: sObj ? `${sObj.label}` : state.style });
  }
  if (state.month >= 1 && state.month <= 12) {
    chips.push({ key: "month", label: `Best in ${MONTH_LABELS[state.month - 1]}` });
  }
  if (badge) {
    badge.textContent = String(chips.length);
    badge.hidden = chips.length === 0;
  }
  if (strip) {
    if (!chips.length) {
      strip.hidden = true;
      strip.innerHTML = "";
    } else {
      strip.hidden = false;
      strip.innerHTML =
        chips
          .map(
            (c) =>
              `<button type="button" class="active-filter-chip" data-clear-map-filter="${escapeHtml(c.key)}">${escapeHtml(c.label)} &times;</button>`
          )
          .join("") +
        `<button type="button" class="btn-link-clear" id="mapStripClearAll">Clear all</button>`;

      strip.querySelectorAll("[data-clear-map-filter]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const k = btn.dataset.clearMapFilter;
          if (k === "brand") {
            state.brand = "All";
            const el = qs("#brandFilter");
            if (el) el.value = "All";
          } else if (k === "coverage") {
            state.coverage = "All";
            const el = qs("#coverageFilter");
            if (el) el.value = "All";
          } else if (k === "profile") {
            state.profileFilter = "all";
            const el = qs("#mapProfileFilter");
            if (el) el.value = "all";
          } else if (k === "style") {
            state.style = "all";
            renderStylePills();
          } else if (k === "month") {
            state.month = 0;
            window._renderMapMonthPills?.();
          }
          state.visibleLimit = PAGE_SIZE;
          syncUrlParams();
          renderAll(true);
        });
      });
      strip.querySelector("#mapStripClearAll")?.addEventListener("click", () => {
        qs("#mapClearDrawerFiltersBtn")?.click();
      });
    }
  }
}

function renderAll(fitBounds = false) {
  renderMapActiveFiltersAndBadge();
  const filtered = getFilteredHotels();
  const badge = qs("#hotelCountBadge");
  if (badge) {
    badge.textContent = filtered.length >= 1000 ? overThousands(filtered.length) : `${filtered.length} Mapped Hotel${filtered.length === 1 ? "" : "s"}`;
  }
  renderMapMarkers(filtered, fitBounds);
  renderScorecards(filtered);
  renderHotelShorts(filtered);
  saveMapState();
}

function renderMapUnderstood(p, matchCount) {
  const out = qs("#mapSmartTripUnderstood");
  const clr = qs("#mapSmartTripClearBtn");
  if (clr) clr.hidden = !state.smartPrompt;
  if (!out) return;
  if (!state.smartPrompt) {
    out.hidden = true;
    out.innerHTML = "";
    return;
  }
  out.hidden = false;
  out.innerHTML =
    `<span class="smart-understood-label">Understood (${matchCount} on map):</span>` +
    p.chips.map((c) => `<span class="smart-understood-pill">${c.iconKey ? svgIcon(c.iconKey, 13) : ""}${escapeHtml(pillLabel(c, state))}</span>`).join("") +
    `<button type="button" class="btn-link-clear" id="mapSmartResetInline">Reset</button>`;
  out.querySelector("#mapSmartResetInline")?.addEventListener("click", clearMapPrompt);
}

function syncMapControlsFromState() {
  const sf = qs("#hotelSearch");
  if (sf) sf.value = state.search;
  const bf = qs("#brandFilter");
  if (bf) bf.value = [...bf.options].some((o) => o.value === state.brand) ? state.brand : "All";
  const cf = qs("#coverageFilter");
  if (cf) cf.value = state.coverage;
  const pf = qs("#mapProfileFilter");
  if (pf) pf.value = state.profileFilter;
}

function applyMapPrompt(raw) {
  const text = String(raw || "").trim();
  if (!text) {
    clearMapPrompt();
    return;
  }
  const p = parseNaturalTripQuery(text);
  state.smartPrompt = text;
  state.region = p.region || "All";
  state.smartExcludeCountries = p.excludeCountries || [];
  state.smartIncludeLocations = p.includeLocations || [];
  state.smartTown = p.town || null;
  state.smartMaxGbp = p.maxGbp;
  state.search = p.search || "";
  state.brand = p.brand || "All";
  state.style = p.style || "all";
  state.month = p.month || 0;
  state.coverage = "All";
  state.scope = "all";
  state.awards = [];
  state.profileFilter = "all";
  const f = p.feature || "all";
  if (/^michelin[123]$/.test(f)) state.scope = f;
  else if (f.startsWith("michelin")) state.awards = ["keys"];
  else if (f.startsWith("50best")) state.awards = ["w50"];
  else if (f === "video") state.scope = "visited";
  else if (["adults", "family", "preferred", "points"].includes(f)) state.profileFilter = f;
  state.visibleLimit = PAGE_SIZE;
  state.tableSortKey = null;
  const inp = qs("#mapSmartTripInput");
  if (inp && inp.value !== text) inp.value = text;
  syncMapControlsFromState();
  renderScopeTabs();
  renderRegionPills();
  renderStylePills();
  window._renderMapMonthPills?.();
  renderAll(true);
  renderMapUnderstood(p, getFilteredHotels().length);
  if (typeof window.trackEvent === "function") window.trackEvent("use_filter", "map_smart_trip", text.slice(0, 80));
}

function clearMapPrompt() {
  const inp = qs("#mapSmartTripInput");
  if (inp) inp.value = "";
  state.smartPrompt = "";
  state.smartExcludeCountries = [];
  state.smartIncludeLocations = [];
  state.smartTown = null;
  state.smartMaxGbp = null;
  renderMapUnderstood({ chips: [] }, 0);
  qs("#resetMapViewBtn")?.click();
}

async function boot() {
  initCommonUi();
  initMap();

  const params = new URLSearchParams(window.location.search);
  const hasExplicitUrlFilter = Boolean(
    params.get("region") || params.get("scope") || params.get("awards") || params.get("style") || params.get("month") || params.get("q")
  );
  if (["all", "visited", "global", "michelin", "w50", "dining", "michelin3", "michelin2", "michelin1", "tl100", "laliste"].includes(params.get("scope"))) {
    state.scope = params.get("scope");
  }
  if (params.get("awards")) state.awards = params.get("awards").split(",").filter((a) => AWARD_FILTERS.some((f) => f.id === a));
  if (params.get("match") === "any") state.awardMatch = "any";
  migrateLegacyScope();

  qs("#resetMapViewBtn")?.addEventListener("click", () => {
    clearSavedMapState();
    suppressMapSave = true;
    state.scope = "all";
    state.awards = [];
    state.awardMatch = "all";
    state.region = "All";
    state.brand = "All";
    state.coverage = "All";
    state.profileFilter = "all";
    state.style = "all";
    state.month = 0;
    state.search = "";
    state.smartPrompt = "";
    state.smartExcludeCountries = [];
    state.smartIncludeLocations = [];
    state.smartTown = null;
    state.smartMaxGbp = null;
    const smartInp = qs("#mapSmartTripInput");
    if (smartInp) smartInp.value = "";
    renderMapUnderstood({ chips: [] }, 0);
    state.sortBy = "stayodds";
    state.tableSortKey = null;
    state.visibleLimit = PAGE_SIZE;
    const bf = qs("#brandFilter");
    if (bf) bf.value = "All";
    const cf = qs("#coverageFilter");
    if (cf) cf.value = "All";
    const pf = qs("#mapProfileFilter");
    if (pf) pf.value = "all";
    const sf = qs("#hotelSearch");
    if (sf) sf.value = "";
    const sc = qs("#sortControl");
    if (sc) sc.value = "stayodds";
    renderScopeTabs();
    renderRegionPills();
    renderStylePills();
    window._renderMapMonthPills?.();
    renderAll(false);
    if (state.map) state.map.setView([20.0, 20.0], 2, { animate: true });
    suppressMapSave = false;
    syncUrlParams();
  });

  qs("#mapSmartTripForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    applyMapPrompt(qs("#mapSmartTripInput")?.value || "");
  });
  qs("#mapSmartTripClearBtn")?.addEventListener("click", clearMapPrompt);
  document.querySelectorAll("[data-map-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => applyMapPrompt(btn.dataset.mapPrompt || ""));
  });

  const mapDrawerBtn = qs("#mapMoreFiltersBtn");
  const mapDrawerEl = qs("#mapMoreFiltersDrawer");
  if (mapDrawerBtn && mapDrawerEl) {
    mapDrawerBtn.addEventListener("click", () => {
      const nextHidden = !mapDrawerEl.hidden;
      mapDrawerEl.hidden = nextHidden;
      mapDrawerBtn.setAttribute("aria-expanded", String(!nextHidden));
      mapDrawerBtn.classList.toggle("is-open", !nextHidden);
    });
  }
  qs("#mapClearDrawerFiltersBtn")?.addEventListener("click", () => {
    state.brand = "All";
    state.coverage = "All";
    state.profileFilter = "all";
    state.style = "all";
    state.month = 0;
    const bf = qs("#brandFilter");
    if (bf) bf.value = "All";
    const cf = qs("#coverageFilter");
    if (cf) cf.value = "All";
    const pf = qs("#mapProfileFilter");
    if (pf) pf.value = "all";
    state.visibleLimit = PAGE_SIZE;
    syncUrlParams();
    renderStylePills();
    window._renderMapMonthPills?.();
    renderAll(true);
  });

  qs("#brandFilter")?.addEventListener("change", (e) => {
    state.brand = e.target.value || "All";
    if (typeof window.trackEvent === "function") {
      window.trackEvent("use_filter", "filter", `brand:${state.brand}`);
    }
    state.visibleLimit = PAGE_SIZE;
    renderAll(true);
  });
  qs("#coverageFilter")?.addEventListener("change", (e) => {
    state.coverage = e.target.value || "All";
    if (typeof window.trackEvent === "function") {
      window.trackEvent("use_filter", "filter", `coverage:${state.coverage}`);
    }
    state.visibleLimit = PAGE_SIZE;
    renderAll(true);
  });
  qs("#sortControl")?.addEventListener("change", (e) => {
    state.sortBy = e.target.value || "stayodds";
    state.tableSortKey = null;
    if (typeof window.trackEvent === "function") {
      window.trackEvent("use_filter", "filter", `sort:${state.sortBy}`);
    }
    state.visibleLimit = PAGE_SIZE;
    renderAll(false);
  });
  let searchTimer = null;
  qs("#hotelSearch")?.addEventListener("input", (e) => {
    state.search = e.target.value || "";
    state.visibleLimit = PAGE_SIZE;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => renderAll(false), 120);
  });
  qs("#mapProfileFilter")?.addEventListener("change", (e) => {
    state.profileFilter = e.target.value || "all";
    state.visibleLimit = PAGE_SIZE;
    renderAll(true);
  });
  qs("#mapExportCsvBtn")?.addEventListener("click", () => {
    const list = getFilteredHotels();
    if (!list.length) return;
    exportHotelsToCsv(
      list,
      getOdds,
      { getMichelinKeyCount, getW50BestRank, getForbesRank },
      "stayodds-hotel-map.csv"
    );
  });
  qs("#viewCardsBtn")?.addEventListener("click", () => {
    state.viewMode = "cards";
    qs("#viewCardsBtn")?.classList.add("active");
    qs("#viewTableBtn")?.classList.remove("active");
    renderScorecards(getFilteredHotels());
    saveMapState();
  });
  qs("#viewTableBtn")?.addEventListener("click", () => {
    state.viewMode = "table";
    qs("#viewTableBtn")?.classList.add("active");
    qs("#viewCardsBtn")?.classList.remove("active");
    renderScorecards(getFilteredHotels());
    saveMapState();
  });

  function renderMapMonthPills() {
    const container = qs("#mapMonthPills");
    if (!container) return;
    const base = getScopedHotels().filter((h) => state.region === "All" || h.region === state.region);
    container.innerHTML = [
      `<button class="feature-pill month-pill ${state.month === 0 ? "active" : ""}" data-month="0" type="button">All Months</button>`,
      ...MONTH_LABELS.map((lbl, idx) => {
        const m = idx + 1;
        const cnt = base.filter((h) => matchesBestMonth(h, m)).length;
        return `<button class="feature-pill month-pill ${state.month === m ? "active" : ""}" data-month="${m}" type="button">${lbl} (${cnt})</button>`;
      }),
    ].join("");
    container.querySelectorAll("[data-month]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.month = Number(btn.dataset.month || 0);
        state.visibleLimit = PAGE_SIZE;
        renderMapMonthPills();
        renderAll(true);
      });
    });
  }
  window._renderMapMonthPills = renderMapMonthPills;

  try {
    const IDX_CACHE_KEY = "stayodds_index_cache_v20261125a";
    const IDX_TTL_MS = 6 * 60 * 60 * 1000;
    let payload = null;
    try {
      const raw = localStorage.getItem(IDX_CACHE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && parsed.ts && Date.now() - parsed.ts < IDX_TTL_MS && parsed.data && Array.isArray(parsed.data.hotels)) {
          payload = parsed.data;
        }
      }
    } catch (_) {}
    if (!payload) {
      const res = await fetch(`../data/stayodds-index.json?v=20261125a`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      payload = await res.json();
      try {
        localStorage.setItem(IDX_CACHE_KEY, JSON.stringify({ ts: Date.now(), data: payload }));
      } catch (_) {}
    }
    state.hotels = payload.hotels || [];

    populateBrands();

    // Restore prior World Map view & filters when returning from Compare VS / Breakdown (unless explicit URL filters passed)
    let restoredViewport = null;
    if (!hasExplicitUrlFilter) {
      const saved = readSavedMapState();
      if (saved) {
        suppressMapSave = true;
        if (["all", "visited", "global", "michelin", "w50", "dining", "michelin3", "michelin2", "michelin1", "tl100", "laliste"].includes(saved.scope)) state.scope = saved.scope;
        if (Array.isArray(saved.awards)) state.awards = saved.awards.filter((a) => AWARD_FILTERS.some((f) => f.id === a));
        if (saved.awardMatch === "any") state.awardMatch = "any";
        migrateLegacyScope();
        const matchedSavedRegion = matchRegionParam(saved.region, getScopedHotels());
        if (matchedSavedRegion) state.region = matchedSavedRegion;
        if (typeof saved.brand === "string" && saved.brand) {
          state.brand = saved.brand;
          const bf = qs("#brandFilter");
          if (bf) bf.value = saved.brand;
        }
        if (typeof saved.coverage === "string" && saved.coverage) {
          state.coverage = saved.coverage;
          const cf = qs("#coverageFilter");
          if (cf) cf.value = saved.coverage;
        }
        if (typeof saved.profileFilter === "string" && saved.profileFilter) {
          state.profileFilter = saved.profileFilter;
          const pf = qs("#mapProfileFilter");
          if (pf) pf.value = saved.profileFilter;
        }
        if (saved.style && TRAVEL_STYLES.some((s) => s.id === saved.style)) state.style = saved.style;
        if (typeof saved.month === "number" && saved.month >= 0 && saved.month <= 12) state.month = saved.month;
        if (typeof saved.smartPrompt === "string" && saved.smartPrompt) {
          const sp = parseNaturalTripQuery(saved.smartPrompt);
          state.smartPrompt = saved.smartPrompt;
          state.smartExcludeCountries = sp.excludeCountries || [];
          state.smartIncludeLocations = sp.includeLocations || [];
          state.smartTown = sp.town || null;
          state.smartMaxGbp = sp.maxGbp;
          const si = qs("#mapSmartTripInput");
          if (si) si.value = saved.smartPrompt;
        }
        if (typeof saved.search === "string") {
          state.search = saved.search;
          const sf = qs("#hotelSearch");
          if (sf) sf.value = saved.search;
        }
        if (typeof saved.sortBy === "string" && saved.sortBy) {
          state.sortBy = saved.sortBy;
          const sc = qs("#sortControl");
          if (sc) sc.value = saved.sortBy;
        }
        if (saved.viewMode === "table") {
          state.viewMode = "table";
          qs("#viewTableBtn")?.classList.add("active");
          qs("#viewCardsBtn")?.classList.remove("active");
        }
        if (typeof saved.lat === "number" && typeof saved.lng === "number" && typeof saved.zoom === "number") {
          restoredViewport = { lat: saved.lat, lng: saved.lng, zoom: saved.zoom };
        }
        suppressMapSave = false;
      }
    } else {
      const matchedRegion = matchRegionParam(params.get("region"), getScopedHotels());
      if (matchedRegion) state.region = matchedRegion;
      const styleParam = params.get("style");
      if (styleParam && TRAVEL_STYLES.some((s) => s.id === styleParam)) state.style = styleParam;
      const monthParam = Number(params.get("month") || 0);
      if (monthParam >= 1 && monthParam <= 12) state.month = monthParam;
    }

    renderScopeTabs();
    renderRegionPills();
    renderStylePills();
    renderMapMonthPills();
    if (state.smartPrompt) {
      renderMapUnderstood(parseNaturalTripQuery(state.smartPrompt), getFilteredHotels().length);
    }
    // Opened from a hotel-list search ("Map of Singapore", ?q=Singapore): show just those hotels, zoomed to them
    const qParam = (params.get("q") || "").trim().slice(0, 80);
    if (qParam) {
      state.search = qParam;
      const sf = qs("#hotelSearch");
      if (sf) sf.value = qParam;
      state.visibleLimit = PAGE_SIZE;
      renderAll(true);
    } else if (restoredViewport && state.map) {
      renderAll(false);
      state.map.setView([restoredViewport.lat, restoredViewport.lng], restoredViewport.zoom, { animate: false });
    } else {
      renderAll(true);
    }
  } catch (err) {
    const grid = qs("#scorecardGrid");
    if (grid) grid.innerHTML = `<div class="empty-state">Unable to load the hotel world map right now.</div>`;
    console.error("Failed to load stayodds-index.json:", err);
  }
}

boot();

// "Check prices" button for hotel cards: booking-site link (monetised by Travelpayouts Drive), with the indicative price when known
function checkPricesBtn(h, small) {
  if (!h || !h.bookingUrl) return "";
  const p = h.priceSnapshot && h.priceSnapshot.nightlyGbp ? ` · from £${Number(h.priceSnapshot.nightlyGbp).toLocaleString("en-GB")}` : "";
  const st = `background:#E8501A;border-color:#E8501A;color:#fff;font-weight:700;${small ? "padding:6px 10px;font-size:12px;" : ""}`;
  return `<a class="btn btn-primary check-prices-btn" style="${st}" href="${escapeHtml(h.bookingUrl)}" target="_blank" rel="sponsored noopener noreferrer" data-track="check-prices">Check prices${p} &nearr;</a>`;
}
