// Finding a plane whose radio name is not its flight number. Most European airlines fly under names of letters and figures: KL 1013
// is "KLM77C", and asking for KLM1013 hears nothing for the whole flight (Oliver, 1 Jan 2027: "we don't have any ADS-B data").
// So: every plane of that airline near the route now, each one's own route from adsb.lol's free route list, and the one that flies
// between these two airports at this flight's time. Two that fit as well as each other, or none: nothing is said. Never a guess:
// another KLM jet of the same type left Amsterdam the same minute, for Leeds.

import { km, type P, type Plane, reads } from "./air.ts";

const MIN = 60_000;
/** the names an airline and the companies that fly for it use. Only airlines that fly under letters and figures: the others' names
 * are their numbers, and are found by them */
const NAMES: Record<string, string[]> = {
  A3: ["AEE"], AF: ["AFR", "HOP"], AY: ["FIN"], AZ: ["ITY"], BA: ["BAW", "SHT", "CFE", "EFW"], BT: ["BTI"], DY: ["NOZ", "NSZ"], EI: ["EIN", "EAI"], EW: ["EWG"],
  FR: ["RYR", "RUK"], HV: ["TRA"], IB: ["IBE", "IBS", "ANE"], KL: ["KLM", "KLC"], LH: ["DLH", "CLH"], LO: ["LOT"], LS: ["EXS"], LX: ["SWR"], OA: ["OAL"], OS: ["AUA"],
  SK: ["SAS"], SN: ["BEL"], TK: ["THY"], TP: ["TAP"], U2: ["EZY", "EJU", "EZS"], UX: ["AEA"], VS: ["VIR"], VY: ["VLG"], W6: ["WZZ", "WMT", "WUK"], WF: ["WIF"],
};
export const flownAs = (code: string): string[] => NAMES[code] ?? [];

export type Times = { dep: number; arr: number };
/** how many minutes this plane is from where the flight should be by its times: under 0 it is ahead. Null when it can't be this flight */
export function offBy(p: P & { ground: boolean }, a: P, b: P, t: Times, now: number): number | null {
  const gone = (now - t.dep) / MIN, whole = (t.arr - t.dep) / MIN, done = km(a, p), left = km(p, b);
  if (!(whole > 20) || gone < -20) return null;
  if (p.ground) return done < 9 && gone <= 50 ? Math.max(0, gone - 15) : null; // at the gate or driving out; on the ground anywhere else it is not on its way
  if (done + left > km(a, b) * 1.3 + 120) return null;
  const off = gone - 10 - (done / (done + left)) * Math.max(20, whole - 20);
  return off > -25 && off < 35 ? off : null;
}
/** the one that fits, when no other fits nearly as well */
export function theOne<T>(found: { off: number; x: T }[]): T | null {
  const [one, two] = [...found].sort((a, b) => Math.abs(a.off) - Math.abs(b.off));
  return one && (!two || Math.abs(two.off) - Math.abs(one.off) >= 20) ? one.x : null;
}

const get = async (url: string) => {
  const r = await fetch(url, { signal: AbortSignal.timeout(6000), headers: { "User-Agent": "StayOdds" } });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(String(r.status));
  return await r.json();
};
/** the airports a radio name flies between, from adsb.lol's list of routes (plain files, open data). Kept for the day */
const routes = new Map<string, { at: number; way: P[] }>();
async function wayOf(call: string): Promise<P[]> {
  const had = routes.get(call);
  if (had && Date.now() - had.at < 24 * 60 * MIN) return had.way;
  const j = await get(`https://vrs-standing-data.adsb.lol/routes/${call.slice(0, 2)}/${call}.json`);
  const way = (j?._airports ?? []).filter((x: any) => Number.isFinite(x?.lat) && Number.isFinite(x?.lon)).map((x: any) => ({ lat: x.lat, lng: x.lon }));
  if (routes.size > 3000) routes.clear();
  routes.set(call, { at: Date.now(), way });
  return way;
}
/** the name a flight was found under, so it is asked for by name after that */
const found = new Map<string, { call: string; at: number }>();
const asked = new Map<string, number>();

export async function planeByRoute(code: string, number: string, a: P, b: P, t: Times, now = Date.now()): Promise<Plane | null> {
  const names = flownAs(code), id = `${code}${number}|${Math.round(t.dep / (6 * 60 * MIN))}`;
  if (!names.length || now < t.dep - 20 * MIN || now > t.arr + 3 * 60 * MIN) return null;
  const known = found.get(id);
  if (known && now - known.at < 18 * 60 * MIN) {
    const r = await get(`https://api.adsb.lol/v2/callsign/${known.call}`);
    return (r?.ac ?? []).map((x: any) => reads(x, now))[0] ?? null;
  }
  // nobody fits: looked for again after two minutes
  if (now - (asked.get(id) ?? 0) < 2 * MIN) return null;
  if (asked.size > 2000) asked.clear();
  asked.set(id, now);
  // the middle of a short route, or the part of a long one where it should be now (the free network looks 250 nautical miles round)
  const long = km(a, b), part = long < 750 ? 0.5 : Math.min(1, Math.max(0, (now - t.dep) / (t.arr - t.dep)));
  const dx = ((b.lng - a.lng + 540) % 360) - 180, at = { lat: a.lat + (b.lat - a.lat) * part, lng: a.lng + dx * part };
  const r = await get(`https://api.adsb.lol/v2/point/${at.lat.toFixed(2)}/${at.lng.toFixed(2)}/${long < 750 ? Math.min(250, Math.ceil(long / 3.7 + 25)) : 250}`);
  const near: { off: number; call: string; x: Plane }[] = [];
  for (const raw of r?.ac ?? []) {
    const call = String(raw.flight ?? "").trim();
    // a name that is only figures is another flight's number
    if (!names.includes(call.slice(0, 3)) || !/^[A-Z]{3}\d+[A-Z]+$/.test(call)) continue;
    const x = reads(raw, now), off = x && offBy(x, a, b, t, now);
    if (x && off != null) near.push({ off, call, x });
  }
  const fit: { off: number; x: { call: string; x: Plane } }[] = [];
  for (let i = 0; i < near.length && i < 48; i += 8) {
    await Promise.all(near.slice(i, i + 8).map(async (n) => {
      const way = await wayOf(n.call).catch(() => [] as P[]);
      if (way.some((w, k) => k + 1 < way.length && km(w, a) < 12 && km(way[k + 1], b) < 12)) fit.push({ off: n.off, x: n });
    }));
  }
  const one = theOne(fit);
  if (!one) return null;
  if (found.size > 3000) found.clear();
  found.set(id, { call: one.call, at: now });
  return one.x;
}
