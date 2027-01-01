// What the free services know about a flight: adsb.lol (where the plane is now, volunteer receivers, no key) and adsbdb.com
// (the airline and route of a flight number). Used by plane-position (website, app) and flight-status, so a paid lookup is
// only spent on what these can't tell: the timetable, gates, delays before take-off and the baggage belt (Oliver, 26 Dec
// 2026: "use the free look up to get all the flight details, and then use the actual lookups for gates").

import { elsewhere } from "./heard.ts";

const MIN = 60_000;
export type P = { lat: number; lng: number };
export type Plane = P & { altM: number | null; kmh: number | null; track: number | null; ground: boolean; /** feet a minute: up is more than 0 */ climb: number | null; at: number; type: string | null; reg: string | null; hex?: string;
  /** what the plane itself tells the receivers (Oliver, 27 Dec 2026: "fill out all the info adsb gives"). Each is left out when it is not sent */
  callsign?: string; mach?: number; /** speed through the air */ airKmh?: number; /** air outside, °C */ outC?: number;
  /** where the wind comes from, and how strong */ windFrom?: number; windKmh?: number; /** the height set on the autopilot */ aimM?: number;
  /** feet a minute turned into metres */ climbM?: number; squawk?: string; /** in a turn just now */ turn?: "left" | "right";
  /** the network that heard it, when it was not adsb.lol (heard.ts) */ by?: string };

/** two-letter codes several airlines share (QF is also three small Australian ones; Qantas came third in the free list,
 * so QF2 was never found, 26 Dec 2026): the airline people mean. The same list is in the app's lib/airlineMain.ts */
const MAIN: Record<string, string> = { "4C": "ARE", "4Y": "OCN", "5Y": "GTI", "7C": "JJA", "7G": "SFJ", "AD": "AZU", "AF": "AFR", "AZ": "ITY", "B8": "ERT", "BF": "FBU", "BX": "ABL", "CA": "CCA", "CV": "CLX", "D7": "XAX", "D8": "NSZ", "EC": "EJU", "FY": "FFM", "G3": "GLO", "GF": "GFA", "GL": "GRL", "GR": "AUR", "J9": "JZR", "JJ": "TAM", "JX": "SJX", "LH": "DLH", "LX": "SWR", "MH": "MAS", "MM": "APJ", "MS": "MSR", "MX": "MXY", "NZ": "ANZ", "OB": "BOV", "OD": "MXD", "OZ": "AAR", "PC": "PGT", "PK": "PIA", "PO": "PAC", "QF": "QFA", "QG": "CTV", "QS": "TVS", "SA": "SAA", "SN": "BEL", "SQ": "SIA", "SU": "AFL", "TB": "TUB", "TH": "RMY", "TN": "THT", "TO": "TVF", "TR": "TGW", "TW": "TWB", "VJ": "VJC", "W6": "WZZ", "WK": "EDW", "WY": "OMA", "X3": "TUI", "YP": "APZ", "Z2": "APG", "ZE": "ESR" };

async function get(url: string) {
  const r = await fetch(url, { signal: AbortSignal.timeout(6000), headers: { "User-Agent": "StayOdds" } });
  if (!r.ok) throw new Error(String(r.status));
  return await r.json();
}
const num = (v: unknown, lo: number, hi: number): number | undefined => typeof v === "number" && v >= lo && v <= hi ? v : undefined;
/** the rest of what the plane sends, only believable values, in metric. The three emergency codes are never passed on: a
 * family following a flight should not learn of one from a number on a web page */
function extras(x: any, ground: boolean): Partial<Plane> {
  const o: Partial<Plane> = {};
  const call = String(x.flight ?? "").trim();
  if (/^[A-Z0-9]{3,8}$/.test(call)) o.callsign = call;
  if (/^[0-7]{4}$/.test(x.squawk ?? "") && !/^(7500|7600|7700)$/.test(x.squawk)) o.squawk = x.squawk;
  if (ground) return o;
  const mach = num(x.mach, 0.3, 1), tas = num(x.tas, 80, 650), oat = num(x.oat, -95, 55), wd = num(x.wd, 0, 360), ws = num(x.ws, 0, 260);
  const aim = num(x.nav_altitude_mcp, 1000, 47000), up = num(x.baro_rate, -9000, 9000) ?? num(x.geom_rate, -9000, 9000);
  if (mach != null) o.mach = Math.round(mach * 100) / 100;
  if (tas != null) o.airKmh = Math.round(tas * 1.852);
  if (oat != null) o.outC = Math.round(oat);
  if (wd != null && ws != null) { o.windFrom = Math.round(wd); o.windKmh = Math.round(ws * 1.852); }
  if (aim != null) o.aimM = Math.round(aim * 0.3048);
  if (up != null) o.climbM = Math.round(up * 0.3048);
  const turn = num(x.track_rate, -8, 8);
  if (turn != null && Math.abs(turn) >= 0.8) o.turn = turn > 0 ? "right" : "left";
  return o;
}
export function km(a: P, b: P): number {
  const R = Math.PI / 180, s = Math.sin(((b.lat - a.lat) * R) / 2) ** 2 + Math.cos(a.lat * R) * Math.cos(b.lat * R) * Math.sin(((b.lng - a.lng) * R) / 2) ** 2;
  return 12742 * Math.asin(Math.min(1, Math.sqrt(s)));
}

const codes = new Map<string, string[]>();
/** EK -> UAE. An airline and its cargo arm can share one code, so there can be two */
async function icao(iata: string): Promise<string[]> {
  if (MAIN[iata]) return [MAIN[iata]];
  const had = codes.get(iata);
  if (had) return had;
  const r = await get(`https://api.adsbdb.com/v0/airline/${iata}`);
  const list = (Array.isArray(r?.response) ? r.response : []).filter((x: any) => x?.iata === iata && /^[A-Z]{3}$/.test(x?.icao ?? "")).map((x: any) => x.icao).slice(0, 2);
  if (list.length) codes.set(iata, list);
  return list;
}
/** "QF 1" -> ["QF", "1"] */
export function split(flight: string): [string, string] | null {
  const m = /^([A-Z0-9]{2})0*(\d{1,4}[A-Z]?)$/.exec(flight.toUpperCase().replace(/\s/g, ""));
  return m && !/^\d\d$/.test(m[1]) ? [m[1], m[2]] : null;
}

export type Airport = P & { code: string; city: string; name: string };
export type Route = { airline: string | null; from: Airport; to: Airport };
const routes = new Map<string, { at: number; r: Route | null }>();
/** the airline and airports of a flight number (one leg of a flight that stops on the way) */
export async function routeOf(flight: string): Promise<Route | null> {
  const f = split(flight);
  if (!f) return null;
  const had = routes.get(f.join(""));
  if (had && Date.now() - had.at < (had.r ? 24 * 60 : 30) * MIN) return had.r;
  let r: Route | null = null;
  for (const code of await icao(f[0])) {
    const j = await get(`https://api.adsbdb.com/v0/callsign/${code}${f[1]}`).catch((e) => { if (String(e?.message) === "404") return null; throw e; });
    const w = j?.response?.flightroute;
    const end = (x: any): Airport | null => x?.iata_code && Number.isFinite(x.latitude) ? { code: x.iata_code, city: x.municipality ?? x.iata_code, name: x.name ?? "", lat: x.latitude, lng: x.longitude } : null;
    const a = end(w?.origin), b = end(w?.destination);
    if (a && b) { r = { airline: w.airline?.name ?? null, from: a, to: b }; break; }
  }
  if (routes.size > 3000) routes.clear();
  routes.set(f.join(""), { at: Date.now(), r });
  return r;
}

const KEEP = 4 * MIN, DAY_CAP = 450; // adsb.lol allows 500 requests a day for each address
/** one plane as the volunteer networks send it (the readsb format: adsb.lol and FlyItalyADSB) */
export function reads(x: any, now: number): Plane | null {
  if (typeof x?.lat !== "number" || typeof x.lon !== "number" || !((x.seen_pos ?? 999) < 300)) return null;
  const ground = x.alt_baro === "ground", feet = ground ? 0 : x.alt_baro ?? x.alt_geom; // by air pressure, as pilots, Flightradar24 and our own height chart say it (AM 8: 36,000 ft against 34,200 by satellite, 29 Dec 2026)
  return {
    lat: x.lat, lng: x.lon, ground,
    altM: typeof feet === "number" ? Math.max(0, Math.round(feet * 0.3048)) : null,
    kmh: typeof x.gs === "number" ? Math.round(x.gs * 1.852) : null,
    track: typeof x.track === "number" ? Math.round(x.track) : null,
    climb: typeof x.baro_rate === "number" ? x.baro_rate : typeof x.geom_rate === "number" ? x.geom_rate : null,
    at: Math.round(now - (x.seen_pos ?? 0) * 1000),
    type: typeof x.t === "string" && x.t ? x.t : null, reg: typeof x.r === "string" && x.r ? x.r : null, hex: /^[0-9a-f]{6}$/i.test(x.hex ?? "") ? x.hex : undefined, ...extras(x, ground),
  };
}
// Airlines that fly their short numbers with zeros in front: AM 8 is AMX008, BR 68 is EVA068, IB 169 is IBE0169 (heard on
// adsb.lol, 29 Dec 2026: Oliver's AM 8 was over the Midlands while we listened for AMX8)
const THREE = new Set(["AEA", "AFR", "AHY", "AMX", "CEB", "CPA", "ELY", "EVA", "GFA", "GTI", "KAL", "SJX", "SKY"]), FOUR = new Set(["IBE", "MXY"]);
/** the names one number can go by on the radio, the likeliest first: every airline's two-digit numbers can wear zeros */
export function radioNames(code: string, number: string): string[] {
  const plain = `${code}${number}`, n = number.replace(/\D/g, "").length, more = number.slice(n);
  const zeros = (to: number) => `${code}${number.slice(0, n).padStart(to, "0")}${more}`;
  if (FOUR.has(code) && n < 4) return [zeros(4), plain];
  if (n > 2) return [plain];
  return THREE.has(code) ? [zeros(3), plain] : [plain, zeros(3)];
}
/** what this flight calls itself on the radio: "QF2" -> ["QFA2"], and with `zeros` ["QFA2", "QFA002"] (plane-position asks for both) */
export async function callsOf(flight: string, zeros = false): Promise<string[]> {
  const f = split(flight);
  return f ? (await icao(f[0])).flatMap((code) => (zeros ? radioNames(code, f[1]) : [`${code}${f[1]}`])) : [];
}
const heard = new Map<string, { at: number; all: Plane[] }>();
/** the plane last flying this number, so the next look can ask for that one plane */
const known = new Map<string, { hex: string; type: string | null; reg: string | null; at: number }>();
let day = "", used = 0;
/** every plane using this flight's callsign now (nearly always none or one). adsb.lol first; when it hears nothing, or can't
 * be asked, the other networks in heard.ts. Throws only when nobody could answer */
/** `soon`: this plane is coming in to land, so it is looked for again after a minute, not four (while the day's requests last) */
export async function planesOf(flight: string, to?: string, soon?: (p: Plane) => boolean, zeros = false): Promise<Plane[]> {
  const f = split(flight), now = Date.now();
  if (!f) return [];
  const id = f.join(""), had = heard.get(id);
  // heard a few minutes ago and not just now (low, waiting to land): asked again sooner than one nobody hears at all
  const lately = now - (known.get(id)?.at ?? 0) < 20 * MIN;
  const landing = !!soon && used < DAY_CAP * 0.7 && !!had?.all.some((p) => !p.ground && soon(p));
  if (had && now - had.at < (landing ? 55_000 : had.all.length || !lately ? KEEP : 75_000)) return had.all;
  const today = new Date(now).toISOString().slice(0, 10);
  if (day !== today) { day = today; used = 0; }
  let all: Plane[] = [], failed: unknown = null;
  const calls = await callsOf(flight, zeros);
  try {
    for (const call of calls) {
      if (used >= DAY_CAP) throw new Error("cap");
      used++;
      const r = await get(`https://api.adsb.lol/v2/callsign/${call}`);
      all = (r?.ac ?? []).map((x: any) => reads(x, now)).filter((p: Plane | null): p is Plane => !!p);
      if (all.length) break;
    }
  } catch (e) { failed = e; }
  const k = known.get(id), same = k && now - k.at < 18 * 60 * MIN ? k : undefined;
  if (!all.length && calls.length) {
    all = (await elsewhere(f.join(""), calls, reads, { to: async () => to ?? (await routeOf(flight).catch(() => null))?.to.code })).map((p) => (same && p.hex === same.hex ? { ...p, type: p.type ?? same.type, reg: p.reg ?? same.reg } : p));
    if (!all.length && failed) throw failed;
  }
  if (known.size > 3000) known.clear();
  if (all.length === 1 && all[0].hex) known.set(id, { hex: all[0].hex.toLowerCase(), type: all[0].type ?? same?.type ?? null, reg: all[0].reg ?? same?.reg ?? null, at: now });
  if (heard.size > 2000) heard.clear();
  heard.set(id, { at: now, all });
  return all;
}
export type History = {
  /** the line really flown, [lat, lng] */ trail: [number, number][];
  /** the height and speed on the way: [minutes since 1970, metres, km/h] */ profile: [number, number, number][];
  /** the plane itself: "BOEING 787-10 Dreamliner", 2022 */ name?: string; built?: number };
const trails = new Map<string, { at: number; h: History }>();
const NONE: History = { trail: [], profile: [] };
/** the line this plane has really flown since it took off, as [lat, lng] every 25 km or so (adsb.lol's documented trace, 26 Dec
 * 2026: "does that draw a line as well we can use?"), with its height and speed on the way. Looked at every 15 minutes at most,
 * and only while there are plenty of the day's requests left, as where the plane is now matters more. Empty when nobody heard it */
export async function historyOf(p: Plane, a: P, b: P): Promise<History> {
  if (!p.hex || p.ground) return NONE;
  const now = Date.now(), had = trails.get(p.hex);
  if (had && now - had.at < 15 * MIN) return had.h;
  if (used >= 300) return had?.h ?? NONE;
  used++;
  if (trails.size > 500) trails.clear();
  trails.set(p.hex, { at: now, h: had?.h ?? NONE }); // a miss is not asked again for a while either
  const j = await get(`https://api.adsb.lol/1/trace/full/${p.hex}`), all: any[] = j?.trace ?? [], t0 = Number(j?.timestamp) || 0;
  const t: [number, number][] = [], high: [number, number, number][] = [];
  let last: P | null = null;
  // back from now to the last time it stood on the ground or began a new flight, on this route only
  for (let i = all.length - 1; i >= 0; i--) {
    const x = all[i], q = { lat: x?.[1], lng: x?.[2] };
    if (typeof q.lat !== "number" || typeof q.lng !== "number") continue;
    if (x[3] === "ground" || !onRoute(q, a, b)) break;
    if (!last || km(last, q) >= 25) { t.unshift([+q.lat.toFixed(3), +q.lng.toFixed(3)]); last = q; }
    const m = Math.round((t0 + x[0]) / 60);
    if (t0 && typeof x[3] === "number" && x[3] < 50000 && (!high.length || high[0][0] - m >= 3)) high.unshift([m, Math.max(0, Math.round(x[3] * 0.3048)), typeof x[4] === "number" ? Math.round(x[4] * 1.852) : 0]);
    if (x[6] & 2) break;
  }
  const thin = <T,>(l: T[], most: number) => { const every = Math.ceil(l.length / most); return l.filter((_, i) => i % every === 0 || i === l.length - 1); };
  const year = Number(j?.year), h: History = { trail: thin(t, 150), profile: thin(high, 90) };
  if (typeof j?.desc === "string" && j.desc) h.name = j.desc.slice(0, 60);
  if (year > 1950 && year <= new Date(now).getUTCFullYear()) h.built = year;
  trails.set(p.hex, { at: now, h });
  return h;
}
/** compass direction from one place to another */
export function heading(a: P, b: P): number {
  const R = Math.PI / 180, d = (b.lng - a.lng) * R;
  return (Math.atan2(Math.sin(d) * Math.cos(b.lat * R), Math.cos(a.lat * R) * Math.sin(b.lat * R) - Math.sin(a.lat * R) * Math.cos(b.lat * R) * Math.cos(d)) / R + 360) % 360;
}
/** the same number flies other days and other legs: only a plane that is on this route counts, and one well away from both
 * airports has to be flying towards the destination (the free route list sometimes has the way back; 26 Dec 2026, about one
 * in four short American flights) */
export function onRoute(p: P & { track?: number | null; ground?: boolean; altM?: number | null; climb?: number | null }, a: P, b: P): boolean {
  const far = km(a, b), out = km(a, p), left = km(p, b);
  if (out + left > far * 1.25 + 250) return false;
  if (p.ground || p.track == null || out < 90 || left < 90) return true;
  // circling near the airport until there is room to land: half of every circle points away from it (QF2 over Singapore, 27 Dec
  // 2026, was hidden for this). The next flight out of there would be climbing, so low and not climbing is the one arriving
  if (left < 250 && left < out && p.altM != null && p.altM < 7700 && p.climb != null && p.climb < 400) return true;
  return Math.abs(((p.track - heading(p, b) + 540) % 360) - 180) < 80;
}

/** the moment it should be at the gate, from where it is and how fast it goes (measured on real flights, 26 Dec 2026).
 * The timetable's landing time is the gate, so a few minutes of taxiing are in it. null: too early to say */
export function gateAt(p: Plane, b: P): number | null {
  const far = km(p, b), m = minutesLeft(far, p.kmh, p.climb);
  return p.ground || m == null || far > NEAR ? null : p.at + (m + TAXI) * MIN;
}
export const TAXI = 8;
/** further out than this the wind ahead makes it a guess, so the airline's own time stands */
export const NEAR = 1500;
export function minutesLeft(left: number, kmh: number | null, climb: number | null): number | null {
  if (kmh == null || kmh < 150) return null;
  // still climbing: its speed says nothing yet about the rest of the way
  if (climb != null && climb > 400 && left > 90) return null;
  return left > 250 ? (left * 60) / Math.max(300, kmh) + 9 : (left * 60) / 560 + 4;
}
/** about when it took off, from how far it has come; only within the first hour and a half or so, before the wind makes it a guess */
export function tookOffAt(p: Plane, a: P): number | null {
  const d = km(a, p);
  return p.ground || d > 1200 ? null : Math.round(p.at - ((Math.min(d, 150) * 60) / 520 + 2 + (Math.max(0, d - 150) * 60) / 830) * MIN);
}

/** an answer plane-position saved, if it is about this flight today: heard in the last hour, since it left, and not the plane of the flight
 * before still standing where this one lands */
// deno-lint-ignore no-explicit-any
export function heardOf(x: any, b: P, departUtc: number, arriveUtc: number, now: number): Plane | null {
  if (!x || ![x.lat, x.lng, x.at].every(Number.isFinite) || x.at < departUtc - 15 * 60_000 || now - x.at > 3600_000) return null;
  if (x.ground && km(x, b) < 12 && Number.isFinite(arriveUtc) && x.at < departUtc + 0.4 * (arriveUtc - departUtc)) return null;
  return { ...x, altM: x.altM ?? null, kmh: x.kmh ?? null, track: x.track ?? null, climb: x.climb ?? null, type: x.type ?? null, reg: x.reg ?? null, ground: !!x.ground };
}
