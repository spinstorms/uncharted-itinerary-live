// The findings on stayodds.com/insights as plain data. Read straight from the live page (the numbers it draws are inside it), so
// every figure is the one the site shows. Used by get_insights here and by scripts/mcp_insight_cards.mjs, which makes the pictures:
// both take a fingerprint of a finding's numbers, so a picture made from older numbers is known to be old.
// deno-lint-ignore-file no-explicit-any
// @ts-nocheck
export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

const gbp = (n) => `£${Number(n).toLocaleString("en-GB")}`;
/** the same rounding as the page's own "about £" prices */
const about = (n) => (n >= 1000 ? Math.round(n / 10) * 10 : Math.round(n / 5) * 5);
const nth = (n) => n + (["th", "st", "nd", "rd"][((n % 100) - 20) % 10] || ["th", "st", "nd", "rd"][n % 100] || "th");
const hrs = (v) => (v >= 1440 ? "the sun does not set" : v <= 0 ? "the sun does not rise" : `${Math.floor(v / 60)} h ${v % 60} min`);
const against = (p) => (Math.abs(p) < 3 ? "usual price" : p < 0 ? `${-p}% below usual` : `${p}% above usual`);
const at = (x) => ({ place: x.place, country: x.country, hotel: { id: x.id, name: x.hotel } });
const spread = (x) => ({ typicalGuestScore: x.median, middleHalf: [x.q1, x.q3], lowest: x.min, highest: x.max, hotels: x.n });
const guest = (x) => ({ id: x.id, name: x.name, guestScore: x.g, guestReviews: x.rc });
const range = (x) => `${x.lo}°C to ${x.hi}°C`;

/** [anchor, tab, what the rows are, rows(D, m, V), headline(rows, D, m)]; m = the month shown, V = brand value list */
export const SECTIONS = {
  h1a: ["h1a", "guests", (D) => D.disappoint.map((r) => ({ id: r.id, name: r.name, country: r.group, rank: r.rank, of: r.of, guestScore: r.guest, guestReviews: r.reviews, awards: r.awards.map((a) => a.t || a) })),
    (r) => `${r[0].name} (${r[0].awards[0]}) ranks ${nth(r[0].rank)} of ${r[0].of} hotels in ${r[0].country} by guest score: ${r[0].guestScore}/100 from ${r[0].guestReviews.toLocaleString("en-GB")} reviews.`],
  h3a: ["brands-chart", "guests", (D) => D.brands.map((b) => ({ brand: b.brand, ...spread(b), bestHotel: b.best, lowestHotel: b.worst })),
    (r) => `The typical ${r[0].brand.replace(/^The /, "")} hotel scores ${r[0].typicalGuestScore}/100 with guests, as high as any of ${r.length} luxury brands.`],
  "brand-value": ["brand-value", "guests", (_D, _m, V) => V.map((v) => ({ brand: v.brand, group: v.group || null, typicalNightGbp: v.price, pointsAgainstSamePrice: v.vs, hotelsPriced: v.n, hotels: v.of, bestHotel: { id: v.best.id, name: v.best.name, guestScore: v.best.g, nightGbp: v.best.gbp } })),
    (r) => `${r[0].brand} hotels score ${r[0].pointsAgainstSamePrice} points above other hotels at the same price, the most of ${r.length} brands. A night is typically ${gbp(r[0].typicalNightGbp)}.`],
  h4a: ["h4a", "guests", (D) => D.scatter.filter((p) => p.g >= 60).map((p) => ({ id: p.id, name: p.n, criticScore: p.c, guestScore: p.g, gap: p.c - p.g })).sort((a, b) => b.gap - a.gap).slice(0, 6),
    (r, D) => `Critics gave ${r[0].name} ${r[0].criticScore}/100 and guests ${r[0].guestScore}/100: no hotel of the ${D.scatter.length} that both have scored is liked so much more by critics.`],
  h5a: ["h5a", "guests", (D) => ["3 MICHELIN Keys", "2 MICHELIN Keys", "1 MICHELIN Key", "Forbes Five-Star", "World's 50 Best Top 100", "No major award"].filter((k) => D.tiers[k]).map((k) => ({ award: k, typicalGuestScore: D.tiers[k].median, middleHalf: [D.tiers[k].q1, D.tiers[k].q3], hotels: D.tiers[k].n, topHotelIds: D.tiers[k].ids })),
    (r) => { const a = r.filter((x) => x.award !== "No major award"), n = r.find((x) => x.award === "No major award"); return n ? `Hotels with a major award have a typical guest score of ${[...new Set([Math.min(...a.map((x) => x.typicalGuestScore)), Math.max(...a.map((x) => x.typicalGuestScore))])].join(" to ")}, against ${n.typicalGuestScore} for hotels with none.` : null; }],
  y1: ["cheapest-months", "prices", (D) => D.year.swing.map((x) => ({ ...at(x), hotelsPriced: x.n, cheapestMonth: MONTHS[x.lo], cheapestPercentLess: -x.loP, cheapestNightGbp: about(x.gbp * (1 + x.loP / 100)), mostExpensiveMonth: MONTHS[x.hi], mostExpensivePercentMore: x.hiP, mostExpensiveNightGbp: about(x.gbp * (1 + x.hiP / 100)) })),
    (r) => `A night in ${r[0].place} is about ${gbp(r[0].cheapestNightGbp)} in ${r[0].cheapestMonth} and ${gbp(r[0].mostExpensiveNightGbp)} in ${r[0].mostExpensiveMonth}.`],
  y2: ["new-year", "prices", (D) => D.year.ny.map((x) => ({ ...at(x), timesTheUsualPrice: x.x })), (r) => `${r[0].place} costs ${r[0].timesTheUsualPrice} times its usual price in the week of New Year's Eve, the most of any place we price.`],
  y3: ["weekends", "prices", (D) => D.year.more.concat(D.year.less.slice().reverse()).map((x) => ({ ...at(x), weekendPercentAgainstWeekdays: x.p })), (r) => `Weekends cost ${r[0].weekendPercentAgainstWeekdays}% more than weekdays in ${r[0].place}.`],
  h6a: ["price-chart", "prices", (D) => D.price.map((b) => ({ priceANight: b.band, ...spread(b), topRated: b.top.map(guest) })), (r) => `The typical guest score is ${r[0].typicalGuestScore} for hotels ${r[0].priceANight} a night and ${r.at(-1).typicalGuestScore} for hotels at ${r.at(-1).priceANight}.`],
  h7a: ["destinations-chart", "guests", (D) => D.areas.map((a) => ({ place: a.area, ...spread(a), topRated: { id: a.bestId, name: a.best } })), (r) => `Guests are happiest in ${r[0].place}: the typical hotel scores ${r[0].typicalGuestScore}/100 (${r[0].hotels} hotels).`],
  h8a: ["favourites", "guests", (D) => D.favourites.map((x) => ({ ...guest(x), place: x.where })), (r) => `Guests give ${r[0].name} ${r[0].guestScore}/100 from ${r[0].guestReviews.toLocaleString("en-GB")} reviews, as high as any hotel with 500 or more.`],
  h9a: ["next-door", "guests", (D) => D.rivals.map((r) => ({ place: r.where, kmApart: r.km, pointsApart: r.gap, higher: guest(r.hi), lower: guest(r.lo) })), (r) => `${r[0].higher.name} and ${r[0].lower.name} are ${r[0].kmApart} km apart and ${r[0].pointsApart} points apart with guests (${r[0].higher.guestScore} and ${r[0].lower.guestScore}).`],
  h10a: ["our-stays", "guests", (D) => D.ours.map((o) => ({ ...guest(o), ourScore: o.ours, gap: o.gap })), (r) => `${r[0].name}: ${r[0].ourScore} from our own stay, ${r[0].guestScore} from other guests, both out of 100.`],
  h11a: ["telegraph", "guests", (D) => [...D.telOver.slice(0, 3), ...D.telUnder.slice(0, 3)].map((t) => ({ ...guest(t), telegraphScore: t.t, gap: t.gap })), (r, D) => { const x = r.reduce((a, b) => (Math.abs(b.gap) > Math.abs(a.gap) ? b : a)); return `The Telegraph gave ${x.name} ${x.telegraphScore}/100 and guests ${x.guestScore}/100, the widest gap of ${D.telN} hotels.`; }],
  h12a: ["dining", "guests", (D) => (D.dining ? [["Starred restaurant on site", D.dining.starred], ["MICHELIN Key, no starred restaurant", D.dining.keyedNoStar], ["All StayOdds hotels", D.dining.all]].map(([group, x]) => ({ group, ...spread(x) })) : []),
    (r) => { const d = r[0].typicalGuestScore - r[1].typicalGuestScore; return d === 0 ? `A MICHELIN-starred restaurant makes no difference to the typical guest score: ${r[0].typicalGuestScore}/100 with or without one.` : `Hotels with a MICHELIN-starred restaurant typically score ${Math.abs(d)} ${Math.abs(d) === 1 ? "point" : "points"} ${d > 0 ? "higher" : "lower"} with guests than other MICHELIN Key hotels.`; }],
  h13a: ["water", "guests", (D) => D.water.map((w) => ({ brand: w.brand, percentWithFreeBottledWater: w.pct, hotelsWithFreeWater: w.free, hotelsChecked: w.n })), (r) => { const all = r.filter((x) => x.percentWithFreeBottledWater === 100).map((x) => x.brand); return all.length ? `${all.join(" and ").replace(/ and (?=.* and )/g, ", ")}: free bottled water at every hotel checked.` : `${r[0].brand}: free bottled water at ${r[0].percentWithFreeBottledWater}% of hotels checked.`; }],
  h14a: ["value", "prices", (D) => D.value.map((v) => ({ ...guest(v), place: v.where, country: v.country, usualNightGbp: v.gbp, cheapestMonth: v.low ? MONTHS[v.low.m] : null, cheapestMonthNightGbp: v.low ? v.low.gbp : null })), (r) => `Guests rate ${r[0].name} in ${r[0].place} ${r[0].guestScore}/100, and a night is usually about ${gbp(r[0].usualNightGbp)}.`],
  y4: ["where-to-go", "weather", (D, m) => D.year.months[m].map((x) => ({ ...at(x), month: MONTHS[m], afternoonHighC: x.t, rainMm: x.r, percentAgainstUsualPrice: x.p, priceSays: against(x.p), ...(x.ramadan ? { note: "Cheaper partly because of Ramadan, when many restaurants open only after sunset." } : null) })), (r, _D, m) => `${MONTHS[m]} in ${r[0].place}: ${r[0].afternoonHighC}°C, ${r[0].rainMm} mm of rain, ${r[0].priceSays}.`],
  w2: ["swimming", "weather", (D, m) => D.year.swim[m].map((x) => ({ ...at(x), month: MONTHS[m], seaC: x.t, afternoonHighC: x.h, rainMm: x.r })), (r, _D, m) => `The sea in ${r[0].place} is usually ${r[0].seaC}°C in ${MONTHS[m]}.`],
  w3: ["warmest-sea", "weather", (D) => D.year.sea.map((x) => ({ ...at(x), warmestMonth: MONTHS[x.m], seaC: x.t, coldestMonthSeaC: x.lo })), (r) => `The sea in ${r[0].place} reaches ${r[0].seaC}°C in ${r[0].warmestMonth}, and ${r[0].coldestMonthSeaC}°C in its coldest month.`],
  w4: ["snowiest", "weather", (D) => D.year.snow.map((x) => ({ ...at(x), daysWithSnowOnTheGround: x.d, deepestCm: x.top })), (r) => `${r[0].place} usually has snow on the ground for ${r[0].daysWithSnowOnTheGround} days a year.`],
  w5: ["white-christmas", "weather", (D) => D.year.xmas.map((x) => ({ ...at(x), percentOfChristmasDaysWithSnow: x.x })), (r) => `${r[0].place} has snow on the ground on ${r[0].percentOfChristmasDaysWithSnow}% of Christmas Days.`],
  y5: ["warm-all-year", "weather", (D) => D.year.sun.map((x) => ({ ...at(x), goodMonths: x.n, afternoonHighC: x.high, rainMm: x.rain })), (r) => `${r[0].place} has ${r[0].goodMonths === 12 ? "good weather in every month" : `${r[0].goodMonths} good months`}: 21 to 32°C and 60 mm of rain or less.`],
  w6: ["rain-and-prices", "weather", (D) => D.year.save.map((x) => ({ ...at(x), percentLessInTheRainyMonths: -x.p, rainiestMonths: x.m.map((m) => MONTHS[m]) })), (r) => `${r[0].place} costs ${r[0].percentLessInTheRainyMonths}% less in its rainiest months.`],
  w7: ["swap-the-rain", "weather", (D) => D.year.swaps.map((x) => ({ month: MONTHS[x.m], wet: { ...at(x), rainMm: x.mm }, dry: { ...at(x.to), rainMm: x.to.mm, afternoonHighC: x.to.t } })), (r) => `In ${r[0].month}, ${r[0].wet.place} has ${r[0].wet.rainMm} mm of rain and ${r[0].dry.place} has ${r[0].dry.rainMm} mm.`],
  w8: ["cool-summers", "weather", (D) => D.year.cool.map((x) => ({ ...at(x), afternoonHighC: x.t, rainMm: x.r, percentAgainstUsualPrice: x.p, priceSays: against(x.p) })), (r) => `${r[0].place} in July and August: ${r[0].afternoonHighC}°C in the afternoon, ${r[0].priceSays}.`],
  w9: ["hottest", "weather", (D) => D.year.hot.map((x) => ({ ...at(x), hottestMonth: MONTHS[x.m], afternoonHighC: x.t })), (r) => `${r[0].place} is usually ${r[0].afternoonHighC}°C in the afternoon in ${r[0].hottestMonth}.`],
  w10: ["humidity", "weather", (D) => D.year.sticky.map((x) => ({ ...at(x), stickyMonths: x.n, stickiestMonth: MONTHS[x.m], humidityPercent: x.rh })), (r) => `${r[0].place} feels sticky for ${r[0].stickyMonths} months of the year.`],
  w11: ["dry-heat", "weather", (D) => D.year.dry.map((x) => ({ ...at(x), month: MONTHS[x.m], afternoonHighC: x.t, humidityPercent: x.rh })), (r) => `${r[0].place} in ${r[0].month}: ${r[0].afternoonHighC}°C but only ${r[0].humidityPercent}% humidity.`],
  w12: ["blue-skies", "weather", (D) => D.year.clear.map((x) => ({ ...at(x), clearSkyPercent: x.c, clearestMonth: MONTHS[x.m], clearestMonthPercent: x.best })), (r) => `${r[0].place} has the clearest skies: ${r[0].clearSkyPercent}% clear over the year.`],
  w13: ["cool-nights", "weather", (D) => D.year.fresh.map((x) => ({ ...at(x), month: MONTHS[x.m], afternoonHighC: x.t, nightLowC: x.lo })), (r) => `${r[0].place} in ${r[0].month}: ${r[0].afternoonHighC}°C in the afternoon, ${r[0].nightLowC}°C at night.`],
  w14: ["daylight", "weather", (D) => D.year.light.map((x) => ({ ...at(x), longestDay: hrs(x.hi), shortestDay: hrs(x.lo) })), (r) => `On its longest day in ${r[0].place}, ${r[0].longestDay}; on its shortest, ${r[0].shortestDay}.`],
  w15: ["hot-and-cold", "weather", (D) => [...D.year.steady.map((x) => ({ ...at(x), group: "Hardly changes", coolestMonthHighC: x.lo, hottestMonthHighC: x.hi })), ...D.year.changes.map((x) => ({ ...at(x), group: "Changes the most", coolestMonthHighC: x.lo, hottestMonthHighC: x.hi }))], (_r, D) => `Afternoons in ${D.year.steady[0].place} stay at ${range(D.year.steady[0])} all year; in ${D.year.changes[0].place} they go from ${range(D.year.changes[0])}.`],
  y6: ["wettest", "weather", (D) => D.year.wet.map((x) => ({ ...at(x), wettestMonth: MONTHS[x.m], rainMm: x.mm, driestMonth: MONTHS[x.dry], driestMonthRainMm: x.dmm })), (r) => `${r[0].place} gets ${r[0].rainMm} mm of rain in ${r[0].wettestMonth} and ${r[0].driestMonthRainMm} mm in ${r[0].driestMonth}.`],
};
/** these two show one month at a time: the page opens on next month */
export const BY_MONTH = new Set(["y4", "w2"]);
export const nextMonth = (now = new Date()) => (now.getMonth() + 1) % 12;

export function readPage(html) {
  const i = html.indexOf("const D = "), j = html.indexOf(";\nconst css", i);
  if (i < 0 || j < 0) throw new Error("the Insights page has changed shape");
  const plain = (s) => s.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&#39;|&#x27;|&rsquo;/g, "'").replace(/&quot;/g, '"').replace(/&pound;/g, "£").replace(/&middot;/g, "·").replace(/\s+/g, " ").trim();
  const words = {};
  for (const m of html.matchAll(/<section class="panel[^"]*"[^>]*aria-labelledby="([^"]+)"[^>]*>([\s\S]*?)<\/section>/g)) {
    const one = (re) => plain((m[2].match(re) || [])[1] || "");
    words[m[1]] = { title: one(/<h2[^>]*>([\s\S]*?)<\/h2>/), topic: one(/class="eyebrow"[^>]*>([\s\S]*?)<\/div>/), about: one(/<p class="sub"[^>]*>([\s\S]*?)<\/p>/).replace(/;\s*(hover|tap|click)[^.]*\./gi, "."), note: one(/<div class="note"[^>]*>([\s\S]*?)<\/div>/) };
  }
  words["brand-value"] = { title: "Which luxury brands give the most for the money?", topic: "Price and quality", about: "Each brand's typical nightly price, and how far its hotels score above or below other StayOdds hotels at the same price level (brands with 3 or more priced hotels). Prices are what a night usually costs over a whole year.", note: "" };
  return { D: JSON.parse(html.slice(i + 10, j)), words, updated: plain((html.match(/id="giUpdated"[^>]*>([\s\S]*?)<\/span>/) || [])[1] || "").replace(/^\W*Updated\s*/, "") };
}
const sha = async (s) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))].slice(0, 8).map((b) => b.toString(16).padStart(2, "0")).join("");

/** one finding: its rows, its sentence and a fingerprint of both */
export async function finding(id, page, value, month) {
  const [anchor, tab, rows, say] = SECTIONS[id], m = BY_MONTH.has(id) ? month : null;
  const list = rows(page.D, m ?? 0, value || []);
  if (!list.length || !page.words[id]) return null;
  return { anchor, tab, month: m === null ? null : MONTHS[m], rows: list, headline: say(list, page.D, m ?? 0), print: await sha(JSON.stringify([page.words[id].title, m, list])) };
}
