// Which leg a plane heard under a flight number is really flying, for ?mode=number.
// The free route list (adsbdb.com, by callsign) can be out of date: on 2 Jan 2027 it still had UA 2202 as Chicago to Newark while
// the plane flew Chicago to Washington Dulles, and the app said "Chicago to New York, in the air". Our own free list of numbers
// (stayodds.com/assets/flight/numbers/UA.json: "2202": "BZN ORD IAD") had it right. So when a plane is heard, the legs our list
// gives from the same airport are compared with where the plane really is, and the landing airport is only changed when the
// plane's place clearly says so. Nothing paid: two small files from our own website, kept in memory.

import { type Airport, gateAt, heading, km, onRoute, type P, type Plane, type Route } from "../_shared/air.ts";

const SITE = "https://stayodds.com/assets/flight", HOUR = 3600_000;
const files = new Map<string, { at: number; v: Promise<Record<string, unknown> | null> }>();
/** one file of the website's flight lists, asked for once and kept half a day (a miss is asked again after ten minutes) */
function file(path: string): Promise<Record<string, unknown> | null> {
  const had = files.get(path), now = Date.now();
  if (had && now - had.at < 12 * HOUR) return had.v;
  if (files.size > 400) files.clear();
  const v = fetch(`${SITE}/${path}`, { signal: AbortSignal.timeout(2500), headers: { "User-Agent": "StayOdds" } })
    .then(async (r) => { if (!r.ok) { await r.body?.cancel(); throw new Error(String(r.status)); } return await r.json() as Record<string, unknown>; })
    .catch(() => { files.set(path, { at: now - 12 * HOUR + 10 * 60_000, v: Promise.resolve(null) }); return null; });
  files.set(path, { at: now, v });
  return v;
}

/** "BZN ORD IAD|ORD DEN", from ORD -> ["IAD", "DEN"]: where this number goes next from an airport, every trip of our list */
export function nexts(entry: unknown, from: string): string[] {
  const out: string[] = [];
  if (typeof entry !== "string") return out;
  for (const trip of entry.split("|")) {
    const stops = trip.trim().split(/\s+/);
    stops.forEach((s, i) => { if (s === from && /^[A-Z0-9]{3}$/.test(stops[i + 1] ?? "") && stops[i + 1] !== from && !out.includes(stops[i + 1])) out.push(stops[i + 1]); });
  }
  return out;
}

/** the airports our own list says this number flies to from `from` (the route list's own landing airport left out) */
export async function othersOf(airline: string, number: string, from: string, not: string): Promise<Airport[]> {
  const codes = nexts((await file(`numbers/${airline}.json`))?.[number], from).filter((c) => c !== not).slice(0, 6);
  const found = await Promise.all(codes.map(async (code): Promise<Airport | null> => {
    const a = (await file(`airports/${code[0]}.json`))?.[code];
    if (!Array.isArray(a) || !Number.isFinite(a[0]) || !Number.isFinite(a[1]) || Math.abs(a[0]) > 90 || Math.abs(a[1]) > 180) return null;
    const name = typeof a[2] === "string" ? a[2] : "";
    return { code, lat: a[0], lng: a[1], name, city: typeof a[5] === "string" && a[5] ? a[5] : name || code };
  }));
  return found.filter((a): a is Airport => !!a);
}

/** how far a place is from the straight (great circle) line between two airports, in km; beyond either end, from that end */
export function off(p: P, a: P, b: P): number {
  const far = km(a, b), out = km(a, p), left = km(p, b), R = 6371, rad = Math.PI / 180;
  if (far < 1 || out < 1) return out;
  const turn = (heading(a, p) - heading(a, b)) * rad;
  const across = Math.asin(Math.max(-1, Math.min(1, Math.sin(out / R) * Math.sin(turn))));
  const along = Math.acos(Math.max(-1, Math.min(1, Math.cos(out / R) / Math.cos(across)))) * R * (Math.cos(turn) < 0 ? -1 : 1);
  return along < 0 ? out : along > far ? left : Math.abs(across) * R;
}

type Heard = P & { track?: number | null; ground?: boolean; altM?: number | null; climb?: number | null };
/** how well a plane's place fits one leg: on it at all (onRoute), km off its line, and degrees between its nose and the landing airport */
function fit(p: Heard, a: P, b: P) {
  const aim = p.track == null || km(p, b) < 90 ? 0 : Math.abs(((p.track - heading(p, b) + 540) % 360) - 180);
  return { on: onRoute(p, a, b), off: off(p, a, b), aim, far: km(a, b) };
}

/** The landing airport the plane's own place points to, when that is clearly not the route list's: one of `others` (same
 * take-off airport, from our own list). null whenever it cannot be decided, and today's answer stands.
 *  - in the air: it has to be well away from where it took off (all legs look alike at first), close to the other leg's line
 *    and pointing at that airport, while the listed leg is either not being flown at all or its line is far off;
 *  - on the ground: standing at the other airport, and nowhere near either end of the listed leg. */
export function better(p: Heard, route: { from: P; to: P }, others: Airport[]): Airport | null {
  const from = route.from;
  if (p.ground) {
    if (km(p, route.to) < 40 || km(p, from) < 40) return null;
    const at = others.filter((c) => km(p, c) < 12);
    return at.length === 1 ? at[0] : null;
  }
  if (km(from, p) < 90) return null;
  const listed = fit(p, from, route.to);
  const good = others.map((c) => ({ c, f: fit(p, from, c) }))
    .filter(({ f }) => f.on && f.off <= Math.max(50, f.far * 0.05) && f.aim <= 35)
    .sort((x, y) => x.f.off - y.f.off);
  if (!good.length) return null;
  const best = good[0];
  // two of our own legs fit about as well: the list is wrong, but which is right cannot be said
  if (good[1] && good[1].f.off - best.f.off < 80) return null;
  const lost = !listed.on || (listed.off >= Math.max(100, listed.far * 0.1) && listed.off - best.f.off >= 80);
  return lost ? best.c : null;
}

/** the answer of ?mode=number. `others`: our own list's landing airports from route.from (othersOf), none when it was not asked */
export function numberBody(listed: Route | null, planes: Plane[], others: Airport[] = []): Record<string, unknown> {
  let p = (listed && planes.find((x) => onRoute(x, listed.from, listed.to))) || planes[0] || null;
  if (!listed && !p) return { status: "none" };
  let by: string | null = null, route = listed;
  if (route && others.length) {
    // the plane today's answer shows first; another one under the same name only when that one decides nothing
    for (const x of p ? [p, ...planes.filter((y) => y !== p)] : []) {
      const to = better(x, route, others);
      if (to) { route = { ...route, to }; p = x; by = "position"; break; }
    }
  }
  const on = !!(p && route && onRoute(p, route.from, route.to));
  return {
    status: "found", airline: route?.airline ?? null, from: route?.from ?? null, to: route?.to ?? null,
    now: p ? {
      ground: p.ground, altM: p.altM, kmh: p.kmh, at: p.at, type: p.type, reg: p.reg, lat: p.lat, lng: p.lng, on,
      ...(on ? { done: Math.round(km(route!.from, p)), left: Math.round(km(p, route!.to)), gateAt: gateAt(p, route!.to) } : {}),
    } : null, source: `${p?.by ?? "adsb.lol"}, adsbdb.com${by ? ", stayodds.com" : ""}`,
    // only when the landing airport was changed: the route list named another one and the plane's place said otherwise
    ...(by ? { toBy: by } : {}),
  };
}
