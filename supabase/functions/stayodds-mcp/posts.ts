// The connector's tools for writing posts (Oliver, 29 Dec 2026): share cards, Insights as data, spotlight ideas and what's new.
// The same rule as index.ts: public files on stayodds.com and uncharteditinerary.com only, never the database, nothing written.
// deno-lint-ignore-file no-explicit-any
import { BY_MONTH, finding, MONTHS, nextMonth, readPage, SECTIONS } from "./insights.js";

const SITE = "https://stayodds.com";
const CARDS = "https://yfupehkygkkccybefuam.supabase.co/functions/v1/stayodds-card";
const TTL = 30 * 60_000;
type Hotel = Record<string, any>;
export type Tools = {
  index: () => Promise<{ hotels: Hotel[]; byId: Map<string, Hotel> }>;
  find: (ref: string) => Promise<Hotel | null>;
  year: (id: string) => Promise<{ usualGbp: number; byMonthGbp: (number | null)[]; cheapestWeek: { from: string; gbp: number }; mostExpensiveWeek: { from: string; gbp: number } } | null>;
  climate: () => Promise<Record<string, [number[], number[], number[]?]>>;
  collections: () => Promise<{ slug: string; title: string; ids: string[] }[]>;
  fold: (s: unknown) => string;
};

export const SIZES: Record<string, [string, number, number]> = { "4:5": ["4x5", 1080, 1350], "1:1": ["1x1", 1080, 1080], "9:16": ["9x16", 1080, 1920], "16:9": ["16x9", 1920, 1080] };
const sizeOf = (v: unknown) => {
  const k = String(v ?? "4:5").trim().replace(/[x\/]/i, ":");
  return SIZES[k] ? k : null;
};
const BAD_SIZE = "Size must be 4:5, 1:1, 9:16 or 16:9.";
const money = (n: number) => `£${n.toLocaleString("en-GB")}`;
const today = () => new Date().toISOString().slice(0, 10);
const longDay = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
export const closed = (h: Hotel) => /closed/i.test(`${h.propertyStatus?.operatingStatus ?? ""} ${h.propertyStatus?.status ?? ""}`);

// ---- files, kept for half an hour ----
const kept = new Map<string, { at: number; job: Promise<any> }>();
function keep<T>(key: string, get: () => Promise<T>): Promise<T> {
  const k = kept.get(key);
  if (k && Date.now() - k.at < TTL) return k.job;
  const job = get();
  kept.set(key, { at: Date.now(), job });
  job.catch(() => kept.delete(key));
  return job;
}
const file = (url: string) =>
  keep(url, async () => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${new URL(url).pathname} -> ${r.status}`);
    return await r.json();
  });
const optional = (url: string) => file(url).catch(() => null);
const films = () => optional(`${SITE}/assets/connector/films.json`);
const news = () => file(`${SITE}/assets/connector/whats-new.json`);
const cardList = () => optional(`${SITE}/assets/insight-cards/manifest.json`);
const lookups = () => optional(`${SITE}/assets/connector/lookups.json`);
const page = () =>
  keep("insights", async () => {
    const [r, b] = await Promise.all([fetch(`${SITE}/insights/`), optional(`${SITE}/insights/brands/index.json`)]);
    if (!r.ok) throw new Error(`/insights/ -> ${r.status}`);
    return { ...readPage(await r.text()), value: b?.value || [] };
  });

/** a page address that says which network the visitor came from (assets/stayodds-utm.js reads it) */
export const tagged = (url: string, campaign: string, content?: string) =>
  Object.fromEntries(["instagram", "threads", "facebook"].map((n) => {
    const [base, hash] = url.split("#");
    return [n, `${base}?utm_source=${n}&utm_medium=social&utm_campaign=${campaign}${content ? `&utm_content=${content}` : ""}${hash ? `#${hash}` : ""}`];
  }));

/** our own score is the total of the five parts, never an average; a part we did not score takes its 5 points off the total too */
const ownTotal = (h: Hotel) => {
  const v = Object.values(h.scores || {}).filter((x): x is number => typeof x === "number");
  return v.length ? { total: Math.round(v.reduce((x, z) => x + z, 0) * 100) / 100, outOf: v.length * 5 } : null;
};

// ---- 1. pictures ----
export function cardsOf(id: string, sharp: boolean) {
  return Object.fromEntries(Object.entries(SIZES).map(([k, [f]]) => [k, `${CARDS}/${id}-${f}${sharp ? "-sharp" : ""}.jpg`]));
}
const ENGLISH = "Cards are in English: the website has no other language for them yet.";

export const makePosts = (t: Tools) => {
  const small = (h: Hotel) => ({ id: h.id, name: h.name, where: [h.location, h.country].filter(Boolean).join(", "), stayOddsScore: h.stayOdds ?? null, page: `${SITE}/stayodds/${h.id}/` });

  async function getShareCard(a: any) {
    const size = sizeOf(a.size);
    if (!size) return { error: BAD_SIZE };
    const h = await t.find(String(a.hotel ?? ""));
    if (!h) return { error: `No StayOdds hotel matches "${a.hotel ?? ""}". Try search_hotels first.` };
    const [f, width, height] = SIZES[size];
    const sharp = !!(await optional(`${SITE}/assets/connector/sharp.json`))?.[h.id];
    return {
      hotel: small(h), size, width, height, format: "image/jpeg",
      url: `${CARDS}/${h.id}-${f}.jpg`,
      sharperUrl: sharp ? `${CARDS}/${h.id}-${f}-sharp.jpg` : null,
      language: "en",
      note: `The card the website's Share button draws. ${sharp ? "sharperUrl is the same card drawn from the full-size original of the same photo: best for 4:5 and 9:16. " : ""}${a.lang && !/^en/i.test(String(a.lang)) ? ENGLISH : ""}`.trim(),
    };
  }

  const sectionId = (v: unknown) => {
    const k = t.fold(v).trim().replace(/^#/, "");
    if (!k) return null;
    return Object.keys(SECTIONS).find((id) => id === k || (SECTIONS as any)[id][0] === k) ?? null;
  };
  const sections = () => Object.entries(SECTIONS as any).map(([id, s]: any) => (id === s[0] ? id : `${id} (${s[0]})`)).join(", ");
  const pictures = (id: string, card: any) =>
    card ? Object.fromEntries(Object.entries(card.sizes).map(([f]) => [f === "full" ? "full" : f.replace("x", ":"), `${SITE}/assets/insight-cards/${id}-${f}.jpg?v=${card.print}`])) : null;

  async function getInsightCard(a: any) {
    const id = sectionId(a.section), size = String(a.size ?? "4:5").toLowerCase() === "full" ? "full" : sizeOf(a.size);
    if (!id) return { error: `No Insights finding "${a.section ?? ""}". Use one of: ${sections()}.` };
    if (!size) return { error: `${BAD_SIZE} Or full, for the website's own card at its natural height.` };
    const [p, list] = await Promise.all([page(), cardList()]);
    const f = await finding(id, p, p.value, nextMonth()), card = list?.cards?.[id];
    const url = pictures(id, card)?.[size];
    if (!f || !url) return { error: `There is no picture of ${id} yet. get_insights has its numbers.` };
    const [width, height] = card.sizes[size === "full" ? "full" : SIZES[size][0]];
    const same = card.print === f.print;
    return {
      section: id, title: (p.words as any)[id].title, ...(card.month ? { month: card.month } : null), headline: same ? f.headline : null, size, width, height, format: "image/jpeg", url,
      matchesThePageNow: same, pictureMade: card.made.slice(0, 10), pageUpdated: p.updated,
      page: `${SITE}/insights/#${f.anchor}`, shareLinks: tagged(`${SITE}/insights/#${f.anchor}`, "insights", f.anchor),
      note: same
        ? size === "full" ? "The picture the page's Share button makes." : "The page's own Share card set out for this shape, with as many rows as can be read at that size. get_insights has every row."
        : "The page's numbers have changed since this picture was made. Do not post it with today's numbers: the next daily run makes a new one.",
    };
  }

  // ---- 2. Insights as data ----
  async function getInsights(a: any) {
    const asked = String(a.section ?? "").trim(), tab = ["guests", "prices", "weather"].find((x) => x === t.fold(asked));
    const one = asked && !tab ? sectionId(asked) : null;
    if (asked && !tab && !one) return { error: `No Insights finding "${asked}". Use guests, prices, weather, or one of: ${sections()}.` };
    const [p, list] = await Promise.all([page(), cardList()]), m = nextMonth();
    const out = [];
    for (const id of one ? [one] : Object.keys(SECTIONS)) {
      if (tab && (SECTIONS as any)[id][1] !== tab) continue;
      const f = await finding(id, p, p.value, m);
      if (!f) continue;
      const hotels = new Map<string, string>();
      JSON.stringify(one ? f.rows : f.rows.slice(0, 3), (_k, v) => (v && typeof v === "object" && typeof v.id === "string" && typeof v.name === "string" && hotels.set(v.id, v.name), v));
      const card = list?.cards?.[id], w = (p.words as any)[id];
      out.push({
        id, anchor: f.anchor, topic: f.tab, title: w.title, ...(BY_MONTH.has(id) ? { month: f.month } : null), headline: f.headline, about: w.about, ...(w.note ? { note: w.note } : null),
        rowsInAll: f.rows.length, rows: one ? f.rows : f.rows.slice(0, 3),
        hotels: [...hotels].map(([i, name]) => ({ id: i, name, page: `${SITE}/stayodds/${i}/` })),
        page: `${SITE}/insights/#${f.anchor}`, shareLinks: tagged(`${SITE}/insights/#${f.anchor}`, "insights", f.anchor),
        cards: pictures(id, card), cardsMatchThePageNow: card ? card.print === f.print : null,
      });
    }
    return {
      updated: p.updated, source: `${SITE}/insights/`, found: out.length,
      note: `Every number is the one the page shows. Prices are what a night typically costs in GBP, not live quotes; weather is the average of past years. In place findings the hotel is the one pictured, not the subject.${one ? "" : " Three rows of each are given: ask for one finding by its id to get them all."}`,
      findings: out,
    };
  }

  // ---- 3. spotlight ideas ----
  type Hook = { kind: string; hook: string; surprise: number; month?: number[]; source: Record<string, unknown> };
  const SEASONS: Record<string, [number[], string]> = {
    "northern-lights": [[8, 9, 10, 11, 0, 1, 2], "is far enough north to see the northern lights on clear, dark nights from September to March"],
    "christmas-in-lapland": [[11], "is on our list of the best hotels for Christmas in Lapland"],
    "winter-sun": [[11, 0], "is one of the 100 best-scored hotels where December and January are warm and sunny"],
  };
  const creatorScore = (y: any) => {
    const m = /^Verified .*?(\d+(?:\.\d+)?)\/100/.exec(String(y.takeaway ?? "")) || /^Verified .*?\((\d+(?:\.\d+)?)\/100\)/.exec(String(y.takeaway ?? ""));
    return m ? Number(m[1]) : null;
  };

  async function spotlightIdeas(a: any) {
    const count = Math.max(1, Math.min(25, Math.round(Number(a.count ?? 5)) || 5));
    const skip = new Set((Array.isArray(a.exclude_ids) ? a.exclude_ids : []).map(String));
    const region = t.fold(a.region), minScore = Number(a.min_score ?? (a.filmed_only ? 70 : 85)) || 0;
    let month: number | null = null;
    if (a.month !== undefined && a.month !== null && a.month !== "") {
      const w = t.fold(a.month);
      month = /^\d+$/.test(w) ? Number(w) - 1 : w.length >= 3 ? MONTHS.findIndex((x: string) => t.fold(x).startsWith(w.slice(0, 3))) : -1;
      if (!(month >= 0 && month < 12)) return { error: "Say which month, for example February." };
    }
    const [idx, climate, cols, p, film, fresh] = await Promise.all([t.index(), t.climate(), t.collections(), page().catch(() => null), films(), news().catch(() => null)]);
    const inCol = new Map(cols.filter((c) => SEASONS[c.slug]).map((c) => [c.slug, new Set(c.ids)]));
    const by = (list: any[] | undefined) => new Map((list || []).map((x) => [x.id, x]));
    const scatter = by(p?.D.scatter), value = by(p?.D.value), ours = by(p?.D.ours);
    const since = new Date(Date.now() - 21 * 864e5).toISOString().slice(0, 10);
    const recent = new Map<string, any[]>();
    for (const c of fresh?.changes || []) if (c.date >= since) recent.set(c.id, [...(recent.get(c.id) || []), c]);

    const rows: { h: Hotel; best: Hook; also: Hook[] }[] = [];
    for (const h of idx.hotels) {
      if (skip.has(h.id) || closed(h) || (h.stayOdds ?? 0) < minScore || !h.thumbnail) continue;
      if (region && !t.fold([h.location, h.country, h.region].join(" ")).includes(region)) continue;
      if (a.filmed_only && !film?.[h.id]) continue;
      const hooks: Hook[] = [], g = h.verifiedGuest?.licensed, n = g?.reviewCount ?? 0, guest = g?.normalized100 ?? null;
      const add = (kind: string, surprise: number, hook: string, source: Record<string, unknown>, months?: number[]) => hooks.push({ kind, hook, surprise: Math.round(Math.min(99, surprise)), source, ...(months ? { month: months } : null) });

      const y = await t.year(h.id);
      if (y) {
        // both weeks must agree with their whole month, so one odd price can never make a headline
        const lo = y.cheapestWeek, hi = y.mostExpensiveWeek, mid = (d: string) => new Date(Date.parse(`${d}T00:00:00Z`) + 3 * 864e5).getUTCMonth();
        const mLo = y.byMonthGbp[mid(lo.from)], mHi = y.byMonthGbp[mid(hi.from)], times = hi.gbp / lo.gbp;
        if (mLo && mHi && times >= 2 && times <= 5 && mHi / mLo >= 1.7 && lo.gbp >= mLo * 0.75 && hi.gbp <= mHi * 1.35) {
          add("price_by_week", 35 + 13 * (times - 1), `A night at ${h.name} is typically about ${money(lo.gbp)} in the week of ${longDay(lo.from)} and about ${money(hi.gbp)} in the week of ${longDay(hi.from)}.`,
            { field: "throughTheYear.cheapestWeek and mostExpensiveWeek (get_hotel)", cheapestWeek: lo, mostExpensiveWeek: hi, timesAsMuch: Math.round(times * 10) / 10, estimated: true }, [mid(lo.from), mid(hi.from)]);
        }
        if (month !== null && climate[h.id] && y.byMonthGbp[month]) {
          const high = climate[h.id][0][month], rain = climate[h.id][1][month], off = Math.round((y.byMonthGbp[month]! / y.usualGbp - 1) * 100);
          if (off <= -15 && high >= 21 && high <= 33 && rain <= 60) {
            add("good_month", 40 + -off, `${MONTHS[month]} at ${h.name}: usually ${high}°C with ${rain} mm of rain, and a night is typically about ${money(y.byMonthGbp[month]!)}, ${-off}% below its usual ${money(y.usualGbp)}.`,
              { field: "throughTheYear.months (get_hotel)", month: MONTHS[month], afternoonHighC: high, rainMm: rain, typicalNightGbp: y.byMonthGbp[month], usualNightGbp: y.usualGbp, percentAgainstItsUsualPrice: off, estimated: true }, [month]);
          }
        }
      }
      const s = scatter.get(h.id);
      if (s && Math.abs(s.c - s.g) >= 10 && n >= 200) {
        const gap = s.g - s.c, scored = (h.editorialRatings || []).filter((e: any) => e.normalized100 != null);
        const named = scored.length === 1 ? (/telegraph/i.test(scored[0].sourceName) ? "The Telegraph" : scored[0].sourceName) : "";
        add("guests_against_critics", 40 + 2 * Math.abs(gap), `${named ? `${named} gives` : "Critics give"} ${h.name} ${s.c}/100. Guests give it ${s.g}/100, from ${n.toLocaleString("en-GB")} reviews.`,
          { field: "Insights, Where critics and guests disagree (h4a)", criticScore: s.c, guestScore: s.g, guestReviews: n, gap, critics: scored.map((e: any) => ({ source: e.sourceName, score: e.normalized100, url: e.sourceUrl })), url: `${SITE}/insights/#h4a` });
      }
      const o = ours.get(h.id), mine = ownTotal(h);
      if (o && mine && Math.abs(o.gap) >= 8) {
        add("our_stay_against_guests", 42 + 2 * Math.abs(o.gap), `We stayed at ${h.name} and gave it ${mine.total} out of ${mine.outOf}. Other guests give it ${o.g}/100.`, { field: "Insights, Where we and other guests disagree most (h10a)", ourTotal: mine.total, ourTotalOutOf: mine.outOf, ourScoreAsOnInsights: o.ours, guestScore: o.g, guestReviews: o.rc, url: `${SITE}/insights/#our-stays` });
      }
      if (guest >= 99 && n >= 500) add("guest_favourite", guest === 100 ? 78 : 62, `Guests give ${h.name} ${guest}/100, from ${n.toLocaleString("en-GB")} reviews.`, { field: "guestRatings.verifiedBookingGuests (get_hotel)", guestScore: guest, guestReviews: n });
      const v = value.get(h.id);
      if (v) add("value", 74, `Guests rate ${h.name} ${v.g}/100, from ${v.rc.toLocaleString("en-GB")} reviews, and a night is usually about ${money(v.gbp)}.`, { field: "Insights, Guest scores of 95+ for the lowest prices (h14a)", guestScore: v.g, guestReviews: v.rc, usualNightGbp: v.gbp, estimated: true, url: `${SITE}/insights/#value` });
      for (const r of h.youtubeReviews || []) {
        const c = creatorScore(r);
        if (c === null || guest === null || n < 100) continue;
        const gap = Math.abs(c - guest);
        if (gap >= 12 || c >= 95) add("creator_verdict", c >= 95 ? 55 : 35 + 1.5 * gap, `${String(r.creatorName).replace(/\s*\(@.*\)$/, "")} stayed at ${h.name} and scored it ${c}/100. Guests give it ${guest}/100.`, { field: "creatorVideos (get_hotel)", creator: r.creatorName, creatorScore: c, guestScore: guest, guestReviews: n, url: r.sourceUrl });
      }
      for (const [slug, [months, words]] of Object.entries(SEASONS)) {
        if (!inCol.get(slug)?.has(h.id) || !months.includes(month ?? new Date().getUTCMonth())) continue;
        add("season", 50, `${h.name} ${words}.`, { field: `collection ${slug} (get_collection)`, url: `${SITE}/collections/${slug}/` }, months);
      }
      for (const c of recent.get(h.id) || []) {
        if (c.kind === "award_added") add("new_award", 80, `${h.name} now has ${c.award} on StayOdds, added on ${longDay(c.date)}.`, { field: "whats_new, award_added", award: c.award, added: c.date, url: c.url ?? null });
        if (c.kind === "score_change" && c.to - c.from >= 3 && c.to === h.stayOdds) add("score_rise", 45 + 3 * (c.to - c.from), `The StayOdds score of ${h.name} went from ${c.from} to ${c.to} on ${longDay(c.date)}.`, { field: "whats_new, score_change", from: c.from, to: c.to, date: c.date, because: c.because });
      }
      if (!hooks.length) continue;
      const rank = (x: Hook) => x.surprise - (month !== null && !x.month?.includes(month) ? 30 : 0);
      hooks.sort((x, z) => rank(z) - rank(x));
      hooks.forEach((x) => (x.surprise = Math.max(1, rank(x))));
      rows.push({ h, best: hooks[0], also: hooks.slice(1) });
    }
    rows.sort((x, z) => z.best.surprise - x.best.surprise || (z.h.stayOdds ?? 0) - (x.h.stayOdds ?? 0) || (x.h.id < z.h.id ? -1 : 1));
    // most surprising first, but not five of one kind or one country in a row
    const picked: typeof rows = [], used: Record<string, number> = {}, left = rows.slice(0, 400);
    while (picked.length < count && left.length) {
      let at = 0, top = -Infinity;
      left.forEach((r, i) => {
        const v = r.best.surprise - 9 * (used[r.best.kind] || 0) - 6 * (used[r.h.country] || 0);
        if (v > top) top = v, at = i;
      });
      const [r] = left.splice(at, 1);
      used[r.best.kind] = (used[r.best.kind] || 0) + 1;
      used[r.h.country] = (used[r.h.country] || 0) + 1;
      picked.push(r);
    }
    const sharp = await optional(`${SITE}/assets/connector/sharp.json`);
    return {
      found: rows.length, ...(month !== null ? { month: MONTHS[month] } : null),
      note: "Each hook is built from the numbers in its source, as they stand today: quote it as it is or check it with get_hotel. estimated means a typical price in GBP, not a live quote. surprise is our own ranking from 1 to 99, for choosing only: do not publish it.",
      ideas: picked.map(({ h, best, also }) => ({
        hotel: small(h), filmedByStayOdds: !!film?.[h.id], ourVideo: film?.[h.id] ?? null, hook: best.hook, kind: best.kind, surprise: best.surprise, source: best.source,
        otherHooks: also.slice(0, 2).map((x) => ({ kind: x.kind, hook: x.hook, source: x.source })), cards: cardsOf(h.id, !!sharp?.[h.id]),
      })),
    };
  }

  // ---- 5. what's new ----
  const KINDS: Record<string, string> = { hotel_added: "Hotels added to StayOdds", score_change: "StayOdds scores that changed", award_added: "Awards and MICHELIN Keys added", our_video: "Our own new films", video_added: "Creator videos added", price_drop: "Prices that fell for the same date" };
  async function whatsNew(a: any) {
    const since = a.since ? String(a.since).trim().slice(0, 10) : new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
    if (!/^\d{4}-\d\d-\d\d$/.test(since) || Number.isNaN(Date.parse(since)) || new Date(since).toISOString().slice(0, 10) !== since) return { error: "Give the date as YYYY-MM-DD, for example 2026-12-22." };
    if (since > today()) return { error: "That date is in the future." };
    const kinds = (Array.isArray(a.kinds) && a.kinds.length ? a.kinds : Object.keys(KINDS)).map(String), odd = kinds.filter((k: string) => !KINDS[k]);
    if (odd.length) return { error: `Unknown kind ${odd.join(", ")}. Use ${Object.keys(KINDS).join(", ")}.` };
    const limit = Math.max(1, Math.min(50, Math.round(Number(a.limit ?? 10)) || 10)), skip = new Set((Array.isArray(a.exclude_ids) ? a.exclude_ids : []).map(String));
    const [f, idx] = await Promise.all([news(), t.index()]);
    const live = (f.changes as any[]).filter((c) => c.date >= since && idx.byId.has(c.id) && !skip.has(c.id) && !closed(idx.byId.get(c.id)!) && !(c.kind === "price_drop" && c.checkIn < today()));
    const worth = (c: any) => (c.kind === "price_drop" ? -c.percent : c.kind === "score_change" ? Math.abs(c.to - c.from) : 0);
    return {
      since, recordsFrom: f.recordsFrom, checkedTo: f.upToDate,
      note: `Dates are when the change reached StayOdds, not when a hotel opened, an award was given or a creator filmed; our_video dates are the day we published. ${since < f.recordsFrom ? `Our records start on ${longDay(f.recordsFrom)}, so nothing before that is listed. ` : ""}Score changes from ${f.scoringChanged.map(longDay).join(" and ")} are left out, because the scoring itself changed then. Price drops compare two checks of the same check-in date, and only count when the new price is well below the weeks around it: say "when we checked", as they can move again.`,
      changes: Object.fromEntries(kinds.map((k: string) => {
        const all = live.filter((c) => c.kind === k).sort((x, z) => (k === "price_drop" ? worth(z) - worth(x) : z.date < x.date ? -1 : z.date > x.date ? 1 : worth(z) - worth(x)));
        return [k, { about: KINDS[k], found: all.length, items: all.slice(0, limit).map(({ id, kind: _kind, ...rest }) => ({ hotel: small(idx.byId.get(id)!), ...rest })) }];
      })),
    };
  }

  // ---- 4. more in get_hotel ----
  const LABEL: Record<string, [string, string]> = {
    liteapi: ["LiteAPI (Nuitee), our booking photo partner", "Licensed for display with bookings"],
    official: ["The hotel's or brand's own website", "The hotel's copyright: ask before reposting"],
    michelin: ["MICHELIN Guide / Tablet Hotels", "Their copyright: ask before reposting"],
    booking: ["Booking.com", "Their copyright: ask before reposting"],
    expedia: ["Expedia", "Their copyright: ask before reposting"],
    press: ["The brand's press room", "Press picture: follow the press room's terms"],
    own: ["The Uncharted Itinerary", "Our own photo"],
  };
  /** width and height from the first bytes of a JPEG or WebP; asked only of our photo partner and our own site */
  async function measure(url: string): Promise<[number, number] | null> {
    if (!/^https:\/\/(static\.cupid\.travel|uncharteditinerary\.com|stayodds\.com)\//.test(url)) return null;
    return await keep(`size ${url}`, async () => {
      const r = await fetch(url, { headers: { Range: "bytes=0-65535" }, signal: AbortSignal.timeout(2500) });
      if (!r.ok || !r.body) throw new Error("no picture");
      const b = new Uint8Array(65536), rd = r.body.getReader();
      let n = 0;
      while (n < b.length) {
        const { done, value } = await rd.read();
        if (done) break;
        b.set(value.subarray(0, b.length - n), n);
        n += value.length;
      }
      rd.cancel().catch(() => {});
      if (b[0] === 0xff && b[1] === 0xd8) {
        for (let i = 2; i < Math.min(n, b.length) - 9; ) {
          if (b[i] !== 0xff) { i++; continue; }
          const m = b[i + 1];
          if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) return [b[i + 7] * 256 + b[i + 8], b[i + 5] * 256 + b[i + 6]] as [number, number];
          i += m === 0xff ? 1 : 2 + b[i + 2] * 256 + b[i + 3];
        }
      }
      const tag = new TextDecoder().decode(b.subarray(8, 16));
      if (tag === "WEBPVP8 ") return [(b[26] | b[27] << 8) & 0x3fff, (b[28] | b[29] << 8) & 0x3fff] as [number, number];
      if (tag === "WEBPVP8X") return [1 + (b[24] | b[25] << 8 | b[26] << 16), 1 + (b[27] | b[28] << 8 | b[29] << 16)] as [number, number];
      if (tag === "WEBPVP8L") return [1 + (b[21] | (b[22] & 0x3f) << 8), 1 + (b[22] >> 6 | b[23] << 2 | (b[24] & 0xf) << 10)] as [number, number];
      throw new Error("size not found");
    }).catch(() => null);
  }
  const gallery = () => keep("gallery", async () => {
    const d = await (await fetch("https://uncharteditinerary.com/data/hotel-gallery.json")).json();
    return new Map<string, any>(Object.entries(d.hotels));
  });
  async function photosOf(h: Hotel, credit: any) {
    const [g, sharp] = await Promise.all([gallery().then((m) => m.get(h.id)).catch(() => null), optional(`${SITE}/assets/connector/sharp.json`)]);
    const seen = new Set<string>(), all: { url: string; src: string; caption?: string; credit?: string; main?: boolean }[] = [];
    const put = (x: (typeof all)[number]) => !seen.has(x.url) && (seen.add(x.url), all.push(x));
    if (sharp?.[h.id]) put({ url: `https://static.cupid.travel/hotels/${sharp[h.id]}`, src: "liteapi", main: true });
    for (const x of g?.photos || []) put({ url: x.u, src: g.src, caption: x.c || undefined, credit: x.cr || undefined });
    const out = await Promise.all(all.map(async (x) => {
      const s = await measure(x.url), [source, use] = LABEL[x.src] || [x.src, "Ask before reposting"];
      return { url: x.url, width: s?.[0] ?? null, height: s?.[1] ?? null, ...(x.main ? { sameAsTheCardPhoto: true } : null), ...(x.caption ? { caption: x.caption } : null), source, credit: x.credit ?? null, use };
    }));
    out.sort((x, z) => (z.width ?? 0) * (z.height ?? 0) - (x.width ?? 0) * (x.height ?? 0));
    if (credit?.text) out.push({ url: `${SITE}/${h.thumbnail}`, width: null, height: null, source: "Wikimedia Commons, through our card photo", credit: credit.text, use: `Free licence: show the credit (${credit.url})` });
    return out;
  }
  async function hotelExtras(h: Hotel, d: Hotel) {
    const [film, social, look, cols, photos, sharp] = await Promise.all([films(), optional(`${SITE}/assets/connector/social.json`), lookups(), t.collections().catch(() => []), photosOf(h, d.photoCredit).catch(() => []), optional(`${SITE}/assets/connector/sharp.json`)]);
    const brand = look?.brands?.[h.brand], slug = look?.pages?.[h.id] ?? h.id;
    return {
      stayOddsAwards: [...tier(h, d), ...(cols.find((c) => c.slug === "top-10")?.ids.includes(h.id) ? ["Top 10"] : [])],
      ourVideo: film?.[h.id] ?? null,
      ourScore: ownTotal(h),
      social: { hotel: social?.hotels?.[h.id] ?? null, brand: brand && social?.brands?.[brand] ? { name: brand, ...social.brands[brand] } : null, checked: social?.checked ?? null, note: "Only names found on the official website or listed as official on Wikidata. A missing one is not known to us: do not guess it." },
      photos, cards: cardsOf(h.id, !!sharp?.[h.id]),
      shareLinks: tagged(`${SITE}/stayodds/${slug}/`, "spotlight", h.id),
      appLink: `stayodds://hotel/${h.id}`,
      appLinkNote: "shareLinks also open the StayOdds app on a phone that has it, and the page everywhere else: use those in posts.",
    };
  }
  return { getShareCard, getInsightCard, getInsights, spotlightIdeas, whatsNew, hotelExtras };
};

/** StayOdds Gold and Recommended: the rule in scripts/score_logo.py, change both together */
function tier(h: Hotel, d: Hotel): string[] {
  const score = h.stayOdds ?? 0;
  if (closed(h)) return [];
  const n = ((d.verifiedGuest || h.verifiedGuest)?.licensed?.sources || []).map((s: any) => Number(s.reviewCount) || 0);
  const enough = n.filter((x: number) => x >= 100).length >= 3 && n.reduce((x: number, z: number) => x + z, 0) >= 1000;
  const award = (h.officialAwards || []).some((x: any) => {
    const url = String(x.sourceUrl ?? ""), lab = String(x.label ?? "");
    return url.startsWith("http") && (/[123] MICHELIN|Five-Star/.test(lab) || (/No\. \d+ (Hotel )?in the World/.test(lab) && !url.includes("travelandleisure")));
  });
  const stayed = h.visitedByUs && (h.coverageType === "Full Review" || ["hiliwatu-ubud", "park-hyatt-maldives", "cap-karoso-sumba"].includes(h.id));
  return [...(score >= 97 && award && enough ? ["StayOdds Gold"] : []), ...(stayed && score >= 90 ? ["StayOdds Recommended"] : [])];
}

const SIZE = { type: "string", enum: Object.keys(SIZES), description: "4:5 (default, feed post), 1:1, 9:16 (story) or 16:9" };
const SKIP = { type: "array", items: { type: "string" }, description: "Hotel ids to leave out, e.g. ones already posted" };
export const POST_TOOLS = (RO: Record<string, boolean>) => [
  {
    name: "get_share_card", title: "Hotel share card", annotations: RO,
    description: "The picture StayOdds draws when someone shares a hotel (photo, name, StayOdds score, awards and what guests say), as a ready JPEG address at full size. Pass the hotel's id or name and a size.",
    inputSchema: { type: "object", properties: { hotel: { type: "string", description: "Hotel id (from search_hotels) or name" }, size: SIZE, lang: { type: "string", description: "Only en exists today" } }, required: ["hotel"] },
  },
  {
    name: "get_insight_card", title: "Insights card", annotations: RO,
    description: "A ready picture of one StayOdds Insights finding (chart or list) at full size, as a JPEG address. section is the finding's id or its name in the page address, such as h1a, destinations-chart or swimming: get_insights lists them all. It says if the picture is older than the page's numbers.",
    inputSchema: { type: "object", properties: { section: { type: "string", description: "e.g. h1a, destinations-chart, cheapest-months" }, size: { type: "string", enum: [...Object.keys(SIZES), "full"], description: "4:5 (default), 1:1, 9:16, 16:9, or full: the website's own card at its natural height" } }, required: ["section"] },
  },
  {
    name: "get_insights", title: "Insights as data", annotations: RO,
    description: "The findings on stayodds.com/insights as data: title, one plain sentence, the numbers, the hotels named with their ids, the date updated, the page link and the pictures. Leave section out for all of them in short, give guests, prices or weather for one topic, or one id for every row of a finding.",
    inputSchema: { type: "object", properties: { section: { type: "string", description: "guests, prices, weather, or a finding's id such as h1a or destinations-chart" } } },
  },
  {
    name: "spotlight_ideas", title: "Hotel spotlight ideas", annotations: RO,
    description: "Hotels worth a post, each with one ready fact and the numbers and source behind it: cheapest against most expensive week, a good month, a seasonal reason, guests against critics, a new award, a creator's verdict and more, most surprising first. Pass exclude_ids for hotels already posted.",
    inputSchema: {
      type: "object",
      properties: {
        count: { type: "number", description: "How many (1-25, default 5)" }, exclude_ids: SKIP,
        region: { type: "string", description: "Country, island, town or continent, e.g. Japan, Bali, Europe" },
        month: { type: "string", description: "Month name or number: facts about that month come first" },
        filmed_only: { type: "boolean", description: "Only hotels The Uncharted Itinerary has filmed" },
        min_score: { type: "number", description: "Lowest StayOdds score (default 85, or 70 with filmed_only)" },
      },
    },
  },
  {
    name: "whats_new", title: "What's new on StayOdds", annotations: RO,
    description: "What changed on StayOdds since a date, each with its real date: hotels added, scores that changed and why, awards and MICHELIN Keys added, creator videos, our own films and price drops for the same check-in date.",
    inputSchema: {
      type: "object",
      properties: {
        since: { type: "string", description: "YYYY-MM-DD (default: 7 days ago)" },
        kinds: { type: "array", items: { type: "string", enum: ["hotel_added", "score_change", "award_added", "our_video", "video_added", "price_drop"] } },
        limit: { type: "number", description: "How many of each kind (1-50, default 10)" }, exclude_ids: SKIP,
      },
    },
  },
];
