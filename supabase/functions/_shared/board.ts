// A whole airport's flights, leaving and landing (Oliver, 31 Dec 2026: "build all the boards"). The same free lists airports.ts
// reads for one flight, and every row goes through the same rules, so a board and a flight's own page never disagree.
// An airport that asks to be left out: add its code to OFF and deploy. Nothing in the app needs changing.
import { amsterdamKey, askTaiwan, clock, FINLAND, fromAmsterdam, fromAvinor, fromClock, fromFinavia, fromGeneva, fromHamburg, fromLyon, fromSwedavia, fromTaiwan, fromTaoyuan, fromTelAviv, keep, NORWAY, readAvinor, readFinavia, same, type Says, SWEDEN, TAIWAN, text, TLV } from "./airports.ts";
const MIN = 60_000, HOUR = 60 * MIN;
export const OFF = new Set<string>([]);

export type Row = {
  /** "BA771" */ f: string; /** the other airport */ to?: string; /** due, on the airport's own clock */ s: string;
  /** a new time */ e?: string; /** left, or landed */ d?: string; /** gate */ g?: string; /** terminal */ t?: string; /** belt */ b?: string; /** cancelled */ x?: 1;
  /** other airlines' numbers for the same plane */ n?: string[];
};
export type Board = { code: string; by: string; url: string; zone: string; /** when this was read */ at: number; D: Row[]; A: Row[]; /** of today's flights that have left: how many, and how many within 15 minutes */ left?: [number, number]; /** flights that left late and are off the board by now: a plane that stops on the way will be late at its next airport too */ late?: Row[] };
/** one flight as its airport lists it: its number, when it is due, the other airport, and what the airport says about it */
type One = { f: string; due: number; to?: string; n?: string[]; says: Says | null; /** a partner airline's number for somebody else's plane */ partner?: boolean };

const iata = (v: unknown) => { const t = String(v ?? "").trim().toUpperCase(); return /^[A-Z]{3}$/.test(t) ? t : undefined; };
const number = (v: unknown) => { const t = same(String(v ?? "")); return /^[A-Z0-9]{2,3}\d{1,4}[A-Z]?$/.test(t) ? t : ""; };
const day = (ms: number, zone: string) => clock(ms, zone).slice(0, 10);

export function rowOf(o: One): Row | null {
  const x = o.says;
  if (!x?.scheduled || !o.f) return null;
  return { f: o.f, to: o.to, s: x.scheduled, e: x.estimated, d: x.done, g: x.gate, t: x.terminal, b: x.belt, x: x.cancelled ? 1 : undefined, n: o.n?.filter((v) => v && v !== o.f).slice(0, 6) || undefined };
}
/** the same plane listed once for every airline that sells it: one row, with the partners' numbers inside */
export function fold(list: One[]): One[] {
  const key = (o: One) => `${o.due} ${o.to} ${o.says?.gate ?? ""} ${o.says?.terminal ?? ""} ${o.says?.done ?? o.says?.estimated ?? ""}`, own = new Map<string, One>();
  for (const o of list) if (!o.partner && !own.has(key(o))) own.set(key(o), { ...o, n: [...(o.n ?? [])] });
  const used = new Set(own.values());
  return [...used, ...list.filter((o) => { const m = own.get(key(o)); if (!o.partner) return m?.f !== o.f; if (m) { m.n!.push(o.f); return false; } return true; })];
}
/** from an hour ago to the end of what is worth reading: a late flight stays until it has gone */
export function pick(list: One[], now: number, ahead = 14 * HOUR, most = 260): Row[] {
  const seen = new Set<string>();
  return list.filter((o) => Number.isFinite(o.due) && o.due < now + ahead && o.due > now - 12 * HOUR)
    .filter((o) => {
      const t = o.says?.done ?? o.says?.estimated, zoneOff = o.says?.scheduled ? Date.parse(`${o.says.scheduled}Z`) - o.due : 0, moved = t ? Date.parse(`${t}Z`) - zoneOff : o.due;
      return o.says?.done ? moved > now - HOUR : Math.max(moved, o.due) > now - (o.says?.cancelled ? 2 : 1) * HOUR;
    })
    .sort((a, b) => a.due - b.due || a.f.localeCompare(b.f))
    .filter((o) => { const k = `${o.f} ${o.due}`; return seen.has(k) ? false : (seen.add(k), true); })
    .map(rowOf).filter((r): r is Row => !!r).slice(0, most)
    .map((r) => JSON.parse(JSON.stringify(r, (_k, v) => (Array.isArray(v) && !v.length && _k === "n" ? undefined : v))));
}
/** flights that left 20 minutes late or more, from one to sixteen hours ago */
export function leftLate(list: One[], now: number): Row[] {
  return list.filter((o) => {
    if (!o.says?.done || !o.says.scheduled || !Number.isFinite(o.due)) return false;
    const by = Date.parse(`${o.says.done}Z`) - Date.parse(`${o.says.scheduled}Z`), at = o.due + by;
    return by >= 20 * MIN && at <= now - HOUR && at > now - 16 * HOUR;
  }).sort((a, b) => a.due - b.due).slice(0, 150).map((o) => ({ f: o.f, to: o.to, s: o.says!.scheduled!, d: o.says!.done }));
}
/** today's flights that have really left: how many, and how many within 15 minutes of the timetable */
export function onTime(list: One[], now: number, zone: string): [number, number] | undefined {
  const gone = list.filter((o) => o.says?.done && o.says.scheduled && day(o.due, zone) === day(now, zone));
  if (gone.length < 10) return undefined;
  return [gone.length, gone.filter((o) => Date.parse(`${o.says!.done}Z`) - Date.parse(`${o.says!.scheduled}Z`) < 15 * MIN).length];
}

type Feed = { zone: string; by: string; url: string; ask: (dir: "D" | "A", now: number) => Promise<any[]>; one: (raw: any, dir: "D" | "A", now: number) => One };
const secret = (k: string) => Deno.env.get(k)?.trim() ?? "";
/** Sweden says no (429) to two questions in the same moment: one after the other, and once more after a breath */
let line: Promise<unknown> = Promise.resolve();
function inTurn<T>(ask: () => Promise<T>): Promise<T> {
  const rest = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
  const mine = line.catch(() => null).then(async () => { try { return await ask(); } catch (e) { if (!/429/.test(String(e))) throw e; await rest(2500); return await ask(); } });
  line = mine.catch(() => null).then(() => rest(700));
  return mine;
}
const JSONs = { Accept: "application/json" };

function feed(code: string): Feed | null {
  if (NORWAY.has(code)) return {
    zone: "Europe/Oslo", by: "Avinor", url: "https://avinor.no",
    ask: async (dir) => (await keep(code, 3, async () => {
      const xml = await text(`https://asrv.avinor.no/XmlFeed/v1.0?airport=${code}&TimeFrom=20&TimeTo=24`, "iso-8859-1");
      const to = [...xml.matchAll(/<flight uniqueID[^>]*>([\s\S]*?)<\/flight>/g)].map((m) => /<airport>([^<]*)</.exec(m[1])?.[1]);
      // the places are read beside the rows; a row readAvinor leaves out would shift them, so each flight is read by itself
      return [...xml.matchAll(/<flight uniqueID[^>]*>[\s\S]*?<\/flight>/g)].flatMap((m, i) => readAvinor(m[0]).map((r) => ({ ...r, to: to[i] })));
    })).filter((r: any) => r.dir === dir),
    one: (r, dir) => ({ f: number(r.flight), due: r.at, to: iata(r.to), says: fromAvinor([r], r.flight, dir, r.at) }),
  };
  if (FINLAND.has(code) && secret("FINAVIA_KEY")) return {
    zone: "Europe/Helsinki", by: "Finavia", url: "https://www.finavia.fi/en",
    ask: (dir) => keep(`${code} ${dir}`, 2, async () => {
      const xml = await text(`https://apigw.finavia.fi/flights/public/v0/flights/${dir === "D" ? "dep" : "arr"}/${code}`, "utf-8", 9000, { app_key: secret("FINAVIA_KEY") });
      return [...xml.matchAll(/<flight>[\s\S]*?<\/flight>/g)].flatMap((m) => readFinavia(m[0], dir).map((r) => ({ ...r, to: /<route_1>([^<]*)</.exec(m[0])?.[1] })));
    }),
    one: (r, _d) => ({ f: number(r.names[0]), n: r.names.slice(1), due: r.at, to: iata(r.to), says: fromFinavia([r], r.names[0], r.at) }),
  };
  if (SWEDEN.has(code) && secret("SWEDAVIA_KEY")) return {
    zone: "Europe/Stockholm", by: "Swedavia", url: "https://www.swedavia.com",
    // 10,001 looks in 30 days, shared with people's own flights: today's list, and tomorrow's only in the evening
    ask: async (dir, now) => (await Promise.all([now, ...(Number(clock(now, "Europe/Stockholm").slice(11, 13)) >= 18 ? [now + 24 * HOUR] : [])].map((at) => {
      const d = clock(at, "Europe/Stockholm").slice(2, 10).replaceAll("-", ""), q = new URLSearchParams({ filter: `airport eq '${code}' and scheduled eq '${d}' and flightType eq '${dir}'`, count: "1000" });
      return keep(`${code} ${dir} ${d}`, 10, () => inTurn(async () => JSON.parse(await text(`https://api.swedavia.se/flightinfo/v2/query?${q}`, "utf-8", 9000, { "Ocp-Apim-Subscription-Key": secret("SWEDAVIA_KEY"), ...JSONs }))?.flights ?? []));
    }))).flat(),
    one: (r, dir) => {
      const f = dir === "D" ? r?.departure : r?.arrival, due = Date.parse((f?.departureTime ?? f?.arrivalTime)?.scheduledUtc ?? ""), id = f?.flightLegIdentifier ?? {};
      return { f: number(f?.flightId), n: (f?.codeShareData ?? []).map(number), due, to: iata(dir === "D" ? id.arrivalAirportIata : id.departureAirportIata), says: fromSwedavia([r], String(f?.flightId ?? ""), dir, due) };
    },
  };
  if (code === "TPE") return {
    zone: "Asia/Taipei", by: "Taoyuan Airport", url: "https://www.taoyuan-airport.com",
    ask: async (dir) => (await keep("TPE", 5, () => text("https://www.taoyuan-airport.com/uploads/flightx/a_flight_v4.txt", "big5"))).split(/\r?\n/).filter((l) => l.split(",")[1]?.trim() === dir),
    one: (l: string, dir) => {
      const c = l.split(",").map((v) => v.trim()), due = Date.parse(`${(c[6] ?? "").replaceAll("/", "-")}T${(c[7] ?? "").slice(0, 5)}:00+08:00`), f = number(`${c[2]}${c[4]}`);
      // the plane's type stands only beside the airline that flies it; on a partner's row it is empty
      return { f, due, to: iata(c[10]), says: fromTaoyuan(l, f, dir, due), partner: !c[14] };
    },
  };
  if (TAIWAN.has(code) && secret("TDX_ID")) return {
    zone: "Asia/Taipei", by: "Taiwan TDX", url: "https://tdx.transportdata.tw",
    ask: async (dir) => (await keep(`TW ${code} ${dir}`, 5, () => askTaiwan(code, dir))).filter((f: any) => !f?.IsCargo),
    one: (r, dir, now) => {
      const f = number(`${r.AirlineID}${r.FlightNumber}`), due = fromClock(r[dir === "D" ? "ScheduleDepartureTime" : "ScheduleArrivalTime"], "Asia/Taipei");
      return { f, n: (Array.isArray(r.CodeShare) ? r.CodeShare : []).map((n: any) => number(`${n?.AirlineID ?? ""}${n?.FlightNumber ?? ""}`)), due, to: iata(dir === "D" ? r.ArrivalAirportID : r.DepartureAirportID), says: fromTaiwan([r], f, dir, due, now) };
    },
  };
  if (code === "AMS" && secret("SCHIPHOL_ID")) return {
    zone: "Europe/Amsterdam", by: "Amsterdam Airport", url: "https://www.schiphol.nl",
    ask: (dir, now) => keep(`AMS ${dir}`, 5, () => amsterdamBoard(dir, now)),
    one: (r, dir) => {
      const due = Date.parse(r?.scheduleDateTime ?? ""), to = r?.route?.destinations ?? [];
      return { f: number(r?.flightName), n: (r?.codeshares?.codeshares ?? []).map(number), due, to: iata(dir === "D" ? to[to.length - 1] : to[0]), says: fromAmsterdam([r], String(r?.flightName ?? ""), dir, due) };
    },
  };
  if (code === "LYS" && secret("LYON_USER") && secret("LYON_PASSWORD")) return {
    zone: "Europe/Paris", by: "Lyon Airport", url: "https://www.lyonaeroports.com/en",
    ask: (dir) => keep(`LYS ${dir}`, 3, async () => {
      const pass = btoa(String.fromCharCode(...new TextEncoder().encode(`${secret("LYON_USER")}:${secret("LYON_PASSWORD")}`)));
      return JSON.parse(await text(`https://data.grandlyon.com/fr/datapusher/ws/rdata/adl_aeroport_lyon.adlvoloperationnel${dir === "D" ? "depart" : "arrivee"}/all.json?maxfeatures=1000&start=1`, "utf-8", 9000, { Authorization: `Basic ${pass}`, ...JSONs }))?.values ?? [];
    }),
    one: (r, dir, now) => {
      const no = r?.flightnumbers_iataflightnumber || r?.flightnumbers_operatoriataflightnumber, due = fromClock(dir === "D" ? r?.timestamps_sobt : r?.timestamps_sibt, "Europe/Paris");
      return { f: number(no), due, to: iata(dir === "D" ? r?.airports_destination_iatacode : r?.airports_origin_iatacode), says: fromLyon([r], String(no ?? ""), dir, due, now) };
    },
  };
  if (code === "HAM" && secret("HAMBURG_KEY")) return {
    zone: "Europe/Berlin", by: "Hamburg Airport", url: "https://www.hamburg-airport.de/en",
    ask: (dir) => keep(`HAM ${dir}`, 5, async () => JSON.parse(await text(`https://rest.api.hamburg-airport.de/v2/flights/${dir === "D" ? "departures" : "arrivals"}`, "utf-8", 9000, { "Ocp-Apim-Subscription-Key": secret("HAMBURG_KEY"), ...JSONs }))),
    one: (r, dir, now) => {
      const raw = String(r?.flightnumber ?? ""), no = /^[A-Z]{3}\s*\d/.test(raw) && r.airline2LCode ? r.airline2LCode + raw.slice(3) : raw;
      const due = Date.parse(String((dir === "D" ? r?.plannedDepartureTime : r?.plannedArrivalTime) ?? "").replace(/\[.*$/, ""));
      return { f: number(no), n: (r?.codeShareInfoFlightNumbers ?? r?.codeShareInfoFlightnumber ?? []).map(number), due, to: iata(dir === "D" ? r?.destinationAirport3LCode : r?.originAirport3LCode), says: fromHamburg([r], raw, dir, due, now) };
    },
  };
  if (code === "GVA" && secret("GENEVA_KEY")) return {
    zone: "Europe/Zurich", by: "Geneva Airport", url: "https://www.gva.ch/en",
    // its days are UTC days
    ask: async (dir, now) => (await Promise.all([0, ...(new Date(now).getUTCHours() >= 12 ? [1] : [])].map((d) => keep(`GVA ${dir} ${d}`, 3, async () =>
      JSON.parse(await text(`https://api.gva.ch/ao/open/api/v1/Flights/${dir === "D" ? "Departures" : "Arrivals"}?dayOffset=${d}`, "utf-8", 9000, { "Ocp-Apim-Subscription-Key": secret("GENEVA_KEY"), ...JSONs })))))).flat(),
    one: (r, dir) => {
      const name = (n: any) => number(`${n?.airlineCode ?? ""}${n?.trackNumber ?? ""}${n?.suffix ?? ""}`), f = name(r?.flightNumber), t = String((dir === "D" ? r?.departure : r?.arrival)?.scheduled ?? "");
      const due = Date.parse(/(Z|[+-]\d\d:\d\d)$/.test(t) ? t : `${t}Z`);
      return { f, n: (r?.codeShares ?? []).map(name), due, to: iata(dir === "D" ? r?.arrivalAirport : r?.departureAirport), says: fromGeneva([r], f, dir, due) };
    },
  };
  if (code === "TLV") return {
    zone: TLV, by: "Israel Airports Authority", url: "https://www.iaa.gov.il/en/",
    ask: (dir) => keep(`TLV ${dir}`, 8, async () => {
      const q = new URLSearchParams({ resource_id: "e83f763b-b7d7-479e-b172-ae981ddc6de5", limit: "5000", filters: JSON.stringify({ CHAORD: dir }), fields: "CHOPER,CHFLTN,CHSTOL,CHPTOL,CHAORD,CHTERM,CHCINT,CHRMINE,CHLOC1" });
      return JSON.parse(await text(`https://data.gov.il/api/3/action/datastore_search?${q}`, "utf-8", 12000))?.result?.records ?? [];
    }),
    one: (r, dir) => { const f = number(`${r?.CHOPER ?? ""}${r?.CHFLTN ?? ""}`), due = fromClock(r?.CHSTOL, TLV); return { f, due, to: iata(r?.CHLOC1), says: fromTelAviv([r], f, dir, due) }; },
  };
  return null;
}
/** Amsterdam gives twenty flights a page, partner numbers included: the next few hours, a few pages at a time */
async function amsterdamBoard(dir: "D" | "A", now: number): Promise<any[]> {
  const key = await amsterdamKey();
  if (!key) return [];
  const t = (ms: number) => clock(ms, "Europe/Amsterdam") + ":00", got: any[] = [];
  const page = async (n: number) => {
    const q = new URLSearchParams({ flightDirection: dir, fromDateTime: t(now - HOUR), toDateTime: t(now + 5 * HOUR), searchDateTimeField: "scheduleDateTime", sort: "+scheduleDateTime", page: String(n) });
    const r = await fetch(`https://api.schiphol.nl/public/public-flights/v4/flights?${q}`, { signal: AbortSignal.timeout(8000), headers: { Authorization: `Bearer ${key}`, ...JSONs } });
    if (r.status !== 200) { await r.body?.cancel(); console.log("Amsterdam board:", r.status, n); return { list: [], last: true }; }
    const list = (await r.json())?.flights ?? [];
    return { list, last: list.length < 20 };
  };
  // forty pages at the very most, for both ways together under their hundred looks a minute
  for (let n = 0; n < 40; n += 8) {
    const got8 = await Promise.all(Array.from({ length: 8 }, (_, i) => page(n + i)));
    got.push(...got8.flatMap((g) => g.list));
    if (got8.some((g) => g.last)) break;
  }
  // passengers only: F, H and M are freight and mail
  return got.filter((f) => (!f.mainFlight || f.mainFlight === f.flightName) && !["F", "H", "M"].includes(f.serviceType));
}

/** airlines that only carry freight: some airports list them with everyone else */
const CARGO = /^(CV|C8|5X|FX|5Y|QY|3S|RU|D0|M6|PO|K4|7L|KZ|MP|GTI|UPS|FDX|CLX|BCS|DHK|TAY|3V|GEC)\d/;

/** on time is counted from leaving the stand. Tel Aviv and Taiwan do not say whether theirs is that or take-off, a quarter of an hour later */
const OFF_STAND = (code: string) => code !== "TLV" && code !== "TPE" && !TAIWAN.has(code);
export const hasBoard = (code: string) => !OFF.has(code) && !!feed(code);
export async function board(code: string, now = Date.now()): Promise<Board | null> {
  const f = OFF.has(code) ? null : feed(code);
  if (!f) return null;
  let listed = 0;
  const both = await Promise.all((["D", "A"] as const).map(async (dir) => {
    const list = await f.ask(dir, now);
    listed += Array.isArray(list) ? list.length : 0;
    return fold((Array.isArray(list) ? list : []).map((r) => { try { return f.one(r, dir, now); } catch { return null; } }).filter((o): o is One => !!o?.f && !CARGO.test(o.f)));
  }));
  const out = { code, by: f.by, url: f.url, zone: f.zone, at: now, D: pick(both[0], now), A: pick(both[1], now), left: OFF_STAND(code) ? onTime(both[0], now, f.zone) : undefined, late: leftLate(both[0], now) };
  // a small airport with nothing left today is still a board; a list that came back with nothing at all is not (Norway's and
  // Finland's lists fail out loud, so an empty one from them is true)
  return listed || NORWAY.has(code) || FINLAND.has(code) ? out : null;
}
