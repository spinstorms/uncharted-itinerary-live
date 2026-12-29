// Supabase Edge Function: stayodds-mcp
// The StayOdds connector for ChatGPT, Claude and any other app that speaks MCP (Model Context Protocol, Streamable
// HTTP, stateless JSON). Oliver 15 Dec 2026, after Tripsy: people use their own ChatGPT or Claude plan to ask about
// hotels, and StayOdds pays nothing for the AI.
// Reads only the public files on stayodds.com (GitHub Pages): never the database, no keys, no secrets, no paid APIs.
// Add it in Claude (Settings > Connectors > Add custom connector) or ChatGPT (developer mode) with this URL:
//   https://yfupehkygkkccybefuam.supabase.co/functions/v1/stayodds-mcp
// Public, so it is deployed with Verify JWT off (the NO_VERIFY_JWT file next to this one).

import { makePosts, POST_TOOLS } from "./posts.ts";

const SITE = "https://stayodds.com";
const PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"];
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, content-type, mcp-protocol-version, mcp-session-id, accept",
  "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
};

type Hotel = Record<string, any>;
type Collection = { slug: string; title: string; short?: string; sub?: string; ids: string[] };

// cached for the life of the instance (the site's data changes a few times a day at most)
const TTL = 30 * 60_000;
let index: { at: number; hotels: Hotel[]; byId: Map<string, Hotel> } | null = null;
let directory: { at: number; byId: Map<string, Hotel> } | null = null;
let collections: { at: number; list: Collection[] } | null = null;

async function getJson(path: string): Promise<any> {
  const r = await fetch(`${SITE}${path}`, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return await r.json();
}
async function loadIndex() {
  if (index && Date.now() - index.at < TTL) return index;
  const d = await getJson("/data/stayodds-index.json");
  const hotels: Hotel[] = d.hotels || [];
  index = { at: Date.now(), hotels, byId: new Map(hotels.map((h) => [h.id, h])) };
  return index;
}
async function loadDirectory() {
  if (directory && Date.now() - directory.at < TTL) return directory;
  const d = await getJson("/data/stayodds-directory.json");
  directory = { at: Date.now(), byId: new Map((d.hotels || []).map((h: Hotel) => [h.id, h])) };
  return directory;
}
async function loadCollections() {
  if (collections && Date.now() - collections.at < TTL) return collections;
  const d = await getJson("/data/stayodds-collections.json");
  collections = { at: Date.now(), list: d.collections || [] };
  return collections;
}

// the usual weather and typical prices through the year (Oliver, 27 Dec 2026): the same two files the app reads
type Year = { usualGbp: number; byMonthGbp: (number | null)[]; cheapestWeek: { from: string; gbp: number }; mostExpensiveWeek: { from: string; gbp: number } };
let years: { at: number; climate: Record<string, [number[], number[], number[]?]>; prices: any } | null = null;
async function loadYears() {
  if (years && Date.now() - years.at < TTL) return years;
  const [c, p] = await Promise.all([getJson("/data/climate-year.json"), getJson("/data/price-year.json")]);
  years = { at: Date.now(), climate: c.v === 1 ? c.h : {}, prices: p.v === 1 ? p : { h: {} } };
  return years;
}
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const D36 = "0123456789abcdefghijklmnopqrstuvwxyz";
const median = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};
const roundPrice = (v: number) => {
  const step = v >= 20000 ? 1000 : v >= 5000 ? 50 : v >= 1000 ? 10 : v >= 100 ? 5 : 1;
  return Math.round(v / step) * step;
};
const plusDays = (d: string, n: number) => new Date(Date.parse(`${d}T00:00:00Z`) + n * 86400000).toISOString().slice(0, 10);
/** the same rules as the app's lib/priceYearMath.ts (hotelYear, monthRatios, extremes): change both together */
function priceYear(f: any, id: string): Year | null {
  const code: string | undefined = f?.h?.[id];
  if (!code || code.length < 104) return null;
  const today = new Date().toISOString().slice(0, 10);
  const weeks: { from: string; gbp: number }[] = [];
  for (let i = 0; i < 52; i++) {
    const from = plusDays(f.from, i * 7), c = code.slice(i * 2, i * 2 + 2);
    if (plusDays(from, 6) < today || c === "--") continue;
    weeks.push({ from, gbp: 20 * Math.pow(2500, (D36.indexOf(c[0]) * 36 + D36.indexOf(c[1])) / 1295) });
  }
  const ahead = weeks.filter((w) => w.from >= today);
  if (weeks.length < 26 || !ahead.length) return null;
  const by: number[][] = Array.from({ length: 12 }, () => []);
  for (const w of weeks) by[Number(plusDays(w.from, 3).slice(5, 7)) - 1].push(w.gbp);
  const low = ahead.reduce((a, b) => (b.gbp < a.gbp ? b : a)), high = ahead.reduce((a, b) => (b.gbp > a.gbp ? b : a));
  const say = (w: { from: string; gbp: number }) => ({ from: w.from, gbp: roundPrice(w.gbp) });
  return { usualGbp: roundPrice(median(weeks.map((w) => w.gbp))), byMonthGbp: by.map((v) => (v.length >= 2 ? roundPrice(median(v)) : null)), cheapestWeek: say(low), mostExpensiveWeek: say(high) };
}
/** twelve months of usual weather and typical price, or null for the part we don't have */
async function yearOf(id: string) {
  try {
    const y = await loadYears();
    const c = y.climate[id], p = priceYear(y.prices, id);
    if (!c && !p) return null;
    return {
      months: MONTHS.map((month, i) => ({ month, afternoonHighC: c ? c[0][i] : null, rainMm: c ? c[1][i] : null, ...(c?.[2] ? { seaC: c[2][i] } : null), typicalNightGbp: p ? p.byMonthGbp[i] : null })),
      usualNightGbp: p?.usualGbp ?? null,
      cheapestWeek: p?.cheapestWeek ?? null,
      mostExpensiveWeek: p?.mostExpensiveWeek ?? null,
      note: YEAR_NOTE,
    };
  } catch {
    return null;
  }
}
const YEAR_NOTE = "Weather is the average of past years, not a forecast. Prices are typical nightly prices in GBP, not live quotes.";

/** hotels that suit one month: warm and dry enough, at a typical price in that month */
async function hotelsByMonth(a: any) {
  const [idx, y] = await Promise.all([loadIndex(), loadYears()]);
  const word = fold(a.month).slice(0, 3);
  const m = /^\d+$/.test(String(a.month ?? "")) ? Number(a.month) - 1 : MONTHS.findIndex((x) => fold(x).startsWith(word));
  if (!word || !(m >= 0 && m < 12)) return { error: "Say which month, for example February." };
  const country = fold(a.country), place = fold(a.place);
  const minHigh = num(a.min_high_c), maxHigh = num(a.max_high_c), maxRain = num(a.max_rain_mm), maxPrice = num(a.max_price_gbp), minScore = num(a.min_score) ?? 0;
  const limit = Math.max(1, Math.min(25, num(a.limit) ?? 10));
  const skip = without(a.exclude_ids);
  const rows = idx.hotels.flatMap((h) => {
    const c = y.climate[h.id];
    if (skip.has(h.id)) return [];
    if (!c || (num(h.stayOdds) ?? 0) < minScore) return [];
    if (country && !fold(h.country).includes(country)) return [];
    if (place && !fold([h.location, h.region, h.country].join(" ")).includes(place)) return [];
    const high = c[0][m], rain = c[1][m];
    if ((minHigh !== null && high < minHigh) || (maxHigh !== null && high > maxHigh) || (maxRain !== null && rain > maxRain)) return [];
    const p = priceYear(y.prices, h.id), night = p?.byMonthGbp[m] ?? null;
    if (maxPrice !== null && (night === null || night > maxPrice)) return [];
    const against = night !== null && p ? Math.round((night / p.usualGbp - 1) * 100) : null;
    return [{ h, high, rain, sea: c[2]?.[m] ?? null, night, against }];
  });
  const value = a.sort === "value";
  rows.sort((p, q) => (value ? (p.against ?? 999) - (q.against ?? 999) : 0) || (num(q.h.stayOdds) ?? 0) - (num(p.h.stayOdds) ?? 0));
  return {
    month: MONTHS[m],
    found: rows.length,
    note: YEAR_NOTE,
    hotels: rows.slice(0, limit).map((x) => ({ ...brief(x.h), inThatMonth: { afternoonHighC: x.high, rainMm: x.rain, ...(x.sea != null ? { seaC: x.sea } : null), typicalNightGbp: x.night, percentAgainstItsUsualPrice: x.against } })),
  };
}

const fold = (s: unknown) =>
  String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ø/g, "o").replace(/æ/g, "ae").toLowerCase();
const without = (v: unknown) => new Set((Array.isArray(v) ? v : []).map(String));
const num = (v: unknown) => (v === null || v === undefined || v === "" ? null : Number(v));
const pageUrl = (id: string) => `${SITE}/stayodds/${id}/`;

/** one line per hotel for lists */
function brief(h: Hotel) {
  return {
    id: h.id,
    name: h.name,
    where: [h.location, h.country].filter(Boolean).join(", "),
    brand: h.brand || null,
    stayOddsScore: num(h.stayOdds),
    guestScore: h.verifiedGuest?.licensed?.normalized100 ?? null,
    guestReviews: h.verifiedGuest?.licensed?.reviewCount ?? null,
    priceFrom: h.priceSnapshot?.label || null,
    standout: h.standout || null,
    watchOut: h.watchOut || null,
    filmedByStayOdds: h.visitedByUs === true,
    page: pageUrl(h.id),
  };
}

function findHotel(idx: NonNullable<typeof index>, ref: string): Hotel | null {
  const k = String(ref || "").trim();
  if (!k) return null;
  const direct = idx.byId.get(k) || idx.byId.get(fold(k).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
  if (direct) return direct;
  const q = fold(k);
  return idx.hotels.find((h) => fold(h.name) === q) || idx.hotels.find((h) => fold(h.name).includes(q)) || null;
}

async function searchHotels(a: any) {
  const idx = await loadIndex();
  const words = fold(a.query).split(/[^a-z0-9]+/).filter((w) => w.length > 1);
  const country = fold(a.country), place = fold(a.place), brand = fold(a.brand);
  const minScore = num(a.min_score) ?? 0;
  const maxPrice = num(a.max_price_gbp);
  const limit = Math.max(1, Math.min(25, num(a.limit) ?? 10));
  const skip = without(a.exclude_ids);
  const rows = idx.hotels
    .filter((h) => !skip.has(h.id))
    .map((h) => {
      const hay = fold([h.name, h.location, h.country, h.region, h.brand, h.standout, h.watchOut].join(" "));
      const hit = words.filter((w) => hay.includes(w)).length;
      return { h, hit, hay };
    })
    .filter(({ h, hit, hay }) =>
      (!words.length || hit > 0) &&
      (!country || fold(h.country).includes(country)) &&
      (!place || fold([h.location, h.region].join(" ")).includes(place) || hay.includes(place)) &&
      (!brand || fold(h.brand).includes(brand)) &&
      (num(h.stayOdds) ?? 0) >= minScore &&
      (maxPrice === null || (h.priceSnapshot?.nightlyGbp ?? Infinity) <= maxPrice))
    .sort((x, y) => y.hit - x.hit || (num(y.h.stayOdds) ?? 0) - (num(x.h.stayOdds) ?? 0))
    .slice(0, limit)
    .map(({ h }) => brief(h));
  return {
    found: rows.length,
    note: "StayOdds score: 0 to 100, how likely you are to love the stay, from guest ratings, critics, awards and creator videos.",
    hotels: rows,
  };
}

async function hotelDetails(a: any) {
  const idx = await loadIndex();
  const h = findHotel(idx, a.hotel);
  if (!h) return { error: `No StayOdds hotel matches "${a.hotel}". Try search_hotels first.` };
  let d: Hotel = {};
  try {
    d = (await loadDirectory()).byId.get(h.id) || {};
  } catch { /* the index alone is enough */ }
  const quotes = (d.guestQuotes?.quotes || []).slice(0, 4).map((q: any) => ({
    date: q.date, score: q.score, traveller: q.travellerType, headline: q.headline, liked: q.liked, disliked: q.disliked,
  }));
  return {
    ...brief(h),
    region: h.region || null,
    keyFacts: h.keyFacts || null,
    redFlags: h.redFlags || [],
    guestRatings: {
      verifiedBookingGuests: h.verifiedGuest?.licensed || null,
      tripadvisor: d.tripadvisor ? { rating: d.tripadvisor.rating, outOf: 5, reviews: d.tripadvisor.reviewCount, url: d.tripadvisor.url } : null,
    },
    critics: (h.editorialRatings || []).map((e: any) => ({ source: e.sourceName, score: e.normalized100 ?? null, url: e.sourceUrl })),
    awards: (h.officialAwards || []).map((x: any) => ({ body: x.awardBody, award: x.label, url: x.sourceUrl })),
    creatorVideos: (d.youtubeReviews || h.youtubeReviews || []).map((y: any) => ({
      creator: y.creatorName, verdict: y.sentiment ?? null, takeaway: y.takeaway ?? null, url: y.sourceUrl,
    })),
    independentReviews: (d.communityMentions || []).map((m: any) => ({ site: m.site, title: m.title, url: m.url })),
    recentGuestQuotes: quotes,
    stayOddsVerdict: d.verdict || null,
    bookingSearch: h.bookingUrl || null,
    ...(await Promise.all([yearOf(h.id), posts.hotelExtras(h, d)]).then(([throughTheYear, more]) => ({ throughTheYear, ...more }))),
  };
}

const posts = makePosts({
  index: loadIndex,
  find: async (ref) => findHotel(await loadIndex(), ref),
  year: async (id) => priceYear((await loadYears()).prices, id),
  climate: async () => (await loadYears()).climate,
  collections: async () => (await loadCollections()).list,
  fold,
});

async function compareHotels(a: any) {
  const idx = await loadIndex();
  const refs: string[] = Array.isArray(a.hotels) ? a.hotels.slice(0, 5) : [];
  return {
    hotels: await Promise.all(refs.map(async (r) => {
      const h = findHotel(idx, r);
      return h ? { ...brief(h), throughTheYear: await yearOf(h.id), critics: (h.editorialRatings || []).length, awards: (h.officialAwards || []).map((x: any) => x.label) } : { notFound: r };
    })),
  };
}

async function listCollections() {
  const c = await loadCollections();
  return { collections: c.list.map((x) => ({ slug: x.slug, title: x.title, about: x.sub || null, hotels: (x.ids || []).length, page: `${SITE}/collections/${x.slug}/` })) };
}

async function getCollection(a: any) {
  const [c, idx] = await Promise.all([loadCollections(), loadIndex()]);
  const want = fold(a.collection);
  const col = c.list.find((x) => x.slug === a.collection) || c.list.find((x) => fold(x.title).includes(want) || fold(x.slug).includes(want));
  if (!col) return { error: `No collection matches "${a.collection}". Use list_collections.` };
  return {
    title: col.title,
    about: col.sub || null,
    page: `${SITE}/collections/${col.slug}/`,
    hotels: (col.ids || []).map((id) => idx.byId.get(id)).filter(Boolean).slice(0, num(a.limit) ?? 30).map((h) => brief(h as Hotel)),
  };
}

// every tool only reads stayodds.com's public JSON. destructiveHint and idempotentHint are spelled out too: Gemini filed
// the tools under "Write/Delete" with readOnlyHint alone (Oliver 15 Dec 2026), as some clients read a missing
// destructiveHint as true
const RO = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const TOOLS = [
  {
    name: "search_hotels",
    title: "Search StayOdds hotels",
    description:
      "Search over 4,000 hotels scored by StayOdds (luxury, boutique and design hotels worldwide). Matches words in the name, town, country, region, brand and highlights, and ranks by the StayOdds score (0-100). Use it for requests like 'igloo hotel in Lapland', 'Aman in Japan' or 'Maldives under £1000'.",
    inputSchema: {
      type: "object",
      properties: {
        query: { type: "string", description: "Free words, e.g. 'glass igloo northern lights' or 'overwater villa'" },
        country: { type: "string", description: "Country name, e.g. Finland" },
        place: { type: "string", description: "Town, island or region, e.g. Rovaniemi, Bali, Lapland" },
        brand: { type: "string", description: "Hotel brand, e.g. Aman, Four Seasons, EDITION" },
        min_score: { type: "number", description: "Lowest StayOdds score to include (0-100)" },
        max_price_gbp: { type: "number", description: "Highest typical nightly price in GBP" },
        exclude_ids: { type: "array", items: { type: "string" }, description: "Hotel ids to leave out, e.g. ones already used" },
        limit: { type: "number", description: "How many to return (1-25, default 10)" },
      },
    },
    annotations: RO,
  },
  {
    name: "get_hotel",
    title: "StayOdds hotel details",
    description:
      "Everything StayOdds knows about one hotel: StayOdds score, verified guest and Tripadvisor ratings, critics (Telegraph, Condé Nast and others), awards, creator YouTube stays with their verdicts, independent blog reviews, recent guest quotes, standout points and things to watch out for, plus photos with their size, source and credit, our own film of it, checked social media names, share cards and links for each network. Pass the hotel's id or name.",
    inputSchema: { type: "object", properties: { hotel: { type: "string", description: "Hotel id (from search_hotels) or name" } }, required: ["hotel"] },
    annotations: RO,
  },
  {
    name: "compare_hotels",
    title: "Compare StayOdds hotels",
    description: "Side-by-side StayOdds scores, guest scores, prices, highlights, awards and each hotel's usual weather and typical price in every month for 2 to 5 hotels (ids or names).",
    inputSchema: { type: "object", properties: { hotels: { type: "array", items: { type: "string" }, minItems: 2, maxItems: 5 } }, required: ["hotels"] },
    annotations: RO,
  },
  {
    name: "find_hotels_by_month",
    title: "Hotels by month, weather and price",
    description:
      "Find StayOdds hotels that suit one month: usual afternoon temperature, rain and the typical nightly price in that month. Use it for 'somewhere warm and dry in February under £300' or 'where is good value in May'.",
    inputSchema: {
      type: "object",
      properties: {
        month: { type: "string", description: "Month name or number, e.g. February or 2" },
        country: { type: "string" },
        place: { type: "string", description: "Town, island or region" },
        min_high_c: { type: "number", description: "Lowest usual afternoon high in Celsius (25 is warm)" },
        max_high_c: { type: "number", description: "Highest usual afternoon high in Celsius" },
        max_rain_mm: { type: "number", description: "Most rain in the month, in mm (60 is dry)" },
        max_price_gbp: { type: "number", description: "Highest typical nightly price in that month, in GBP" },
        min_score: { type: "number", description: "Lowest StayOdds score (0-100)" },
        sort: { type: "string", enum: ["score", "value"], description: "score (default), or value: furthest under the hotel's own usual price first" },
        exclude_ids: { type: "array", items: { type: "string" }, description: "Hotel ids to leave out, e.g. ones already used" },
        limit: { type: "number", description: "How many to return (1-25, default 10)" },
      },
      required: ["month"],
    },
    annotations: RO,
  },
  {
    name: "list_collections",
    title: "StayOdds collections",
    description: "The StayOdds curated lists (e.g. Top 10, Christmas in Lapland, overwater villas) with how many hotels each has.",
    inputSchema: { type: "object", properties: {} },
    annotations: RO,
  },
  {
    name: "get_collection",
    title: "Hotels in a StayOdds collection",
    description: "The hotels in one StayOdds collection, in the list's order. Pass the collection's slug or part of its title.",
    inputSchema: { type: "object", properties: { collection: { type: "string" }, limit: { type: "number" } }, required: ["collection"] },
    annotations: RO,
  },
  ...POST_TOOLS(RO),
];
const HANDLERS: Record<string, (a: any) => Promise<unknown>> = {
  search_hotels: searchHotels,
  get_hotel: hotelDetails,
  compare_hotels: compareHotels,
  find_hotels_by_month: hotelsByMonth,
  list_collections: listCollections,
  get_collection: getCollection,
  get_share_card: posts.getShareCard,
  get_insight_card: posts.getInsightCard,
  get_insights: posts.getInsights,
  spotlight_ideas: posts.spotlightIdeas,
  whats_new: posts.whatsNew,
};

const INSTRUCTIONS =
  "StayOdds scores hotels from guest ratings, critics, awards and creator videos (0-100: how likely you are to love the stay). " +
  "Search first, then get_hotel for the detail. Quote the StayOdds score and link each hotel's StayOdds page. Prices are typical " +
  "nightly prices in GBP, not live quotes: send people to the page or the StayOdds app for live prices. " +
  "For a month, the weather or the cheapest time to go, use find_hotels_by_month, or throughTheYear in get_hotel. " +
  "To write a post: spotlight_ideas or get_insights for the fact, get_share_card or get_insight_card for the picture, whats_new for news.";

async function handle(msg: any): Promise<any | null> {
  const { id, method, params } = msg || {};
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (id === undefined || id === null) return null; // a notification: nothing to answer
  switch (method) {
    case "initialize": {
      const asked = params?.protocolVersion;
      return ok({
        protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0],
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: "stayodds", title: "StayOdds", version: "1.2.0", websiteUrl: SITE },
        instructions: INSTRUCTIONS,
      });
    }
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "resources/list":
      return ok({ resources: [] });
    case "prompts/list":
      return ok({ prompts: [] });
    case "tools/call": {
      const fn = HANDLERS[params?.name];
      if (!fn) return fail(-32602, `Unknown tool ${params?.name}`);
      try {
        const out = await fn(params?.arguments || {});
        const isError = !!(out && typeof out === "object" && "error" in (out as any));
        return ok({ content: [{ type: "text", text: JSON.stringify(out) }], structuredContent: out, isError });
      } catch (e) {
        return ok({ content: [{ type: "text", text: `StayOdds data is unavailable right now (${(e as Error).message}).` }], isError: true });
      }
    }
    default:
      return fail(-32601, `Method not found: ${method}`);
  }
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method === "GET") {
    // no server-sent stream: a plain description for anyone who opens the address in a browser
    const accept = req.headers.get("accept") || "";
    if (accept.includes("text/event-stream")) return new Response(null, { status: 405, headers: CORS });
    return new Response(
      "StayOdds connector (MCP). Add this address as a custom connector in Claude or ChatGPT to ask about StayOdds hotel scores.\n",
      { headers: { ...CORS, "Content-Type": "text/plain; charset=utf-8" } },
    );
  }
  if (req.method === "DELETE") return new Response(null, { status: 204, headers: CORS });
  if (req.method !== "POST") return new Response(null, { status: 405, headers: CORS });
  let body: any;
  try {
    body = await req.json();
  } catch {
    return Response.json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, { status: 400, headers: CORS });
  }
  const batch = Array.isArray(body);
  const answers = (await Promise.all((batch ? body : [body]).map(handle))).filter(Boolean);
  if (!answers.length) return new Response(null, { status: 202, headers: CORS });
  return Response.json(batch ? answers : answers[0], { headers: CORS });
});
