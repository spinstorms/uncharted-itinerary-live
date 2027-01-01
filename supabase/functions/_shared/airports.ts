// What an airport itself says about a flight, free (Oliver, 27 Dec 2026). The airport decides its gates, belts and desks, so
// where one of these answers, it wins over the paid data, and the paid look is not needed:
//   Avinor     every Avinor airport in Norway. Data from avinor.no, credited and linked where shown. Their rules: at most one
//              look every 3 minutes for an airport, kept here, and people's phones never ask them directly
//   Taoyuan    Taipei (TPE), the airport's own list of today and tomorrow. Taiwan's Open Government Data Licence v1
//   Amsterdam  (AMS) the airport's own flight list, up to 100 looks a minute, free; the keys SCHIPHOL_ID and SCHIPHOL_SECRET are
//              Supabase secrets, and without them it is left out. Their rules: no use of their name or logo, no raw copies sold
//   Finavia    every Finavia airport in Finland, their free Public Flights API; the key FINAVIA_KEY is a Supabase secret, and
//              without it it is left out. New about once a minute, at most one look every 30 seconds
//   Swedavia   their ten airports in Sweden, free up to 10,001 looks in 30 days; the key SWEDAVIA_KEY is a Supabase secret, and
//              without it it is left out
//   Tel Aviv   (TLV) the Israel Airports Authority's list on the government's open data site, free with no key, new every 15 minutes:
//              terminal, desks and times. It has no gates and no belts
//   Lyon       (LYS) Aéroports de Lyon's list on the city's open data site, free, Licence Mobilités (name the source); the login
//              LYON_USER and LYON_PASSWORD are Supabase secrets, and without them it is left out. New every minute or so
//   Hamburg    (HAM) both ways: the airport's free Open API, two days back and one ahead, Creative Commons BY-ND 4.0
//              (name the source, never change their data); the key HAMBURG_KEY is a Supabase secret, and without it it is left out.
//              It has the terminal, the timetable and a new time. It has no gate, no desks and no belt
//   Geneva     (GVA) the airport's free Airport Operations Open API, today and seven days ahead, ten looks a minute at most; the key
//              GENEVA_KEY is a Supabase secret, and without it it is left out. Terminal, gate, desks, belt and times
//   Taiwan     every other airport in Taiwan (Taipei Songshan, Kaohsiung, Taichung and the islands), and Taoyuan when its own list is
//              down: the Ministry of Transportation's TDX service, Open Government Data Licence v1 (name the source); the keys TDX_ID
//              and TDX_SECRET are Supabase secrets, and without them it is left out. One look at an airport every 5 minutes at most
// and FAA NAS Status: delays for a whole American airport, with the reason. That is never said to be about one flight.
const MIN = 60_000;
export type Says = {
  /** who says so */ by: "Avinor" | "Taoyuan Airport" | "Taiwan TDX" | "Amsterdam Airport" | "Finavia" | "Swedavia" | "Israel Airports Authority" | "Lyon Airport" | "Hamburg Airport" | "Geneva Airport" | "Air France" | "KLM"; url: string;
  gate?: string; belt?: string; terminal?: string; /** check-in desks */ desks?: string;
  /** airport's own clock, "2026-12-27T14:05" */ scheduled?: string; /** a new time */ estimated?: string; /** left, or landed */ done?: string;
  cancelled?: boolean;
  /** it can never give the gate or the belt (Hamburg: nor "landed"): the looks for those are still made */ thin?: true;
};
export async function text(url: string, how = "utf-8", ms = 7000, more: Record<string, string> = {}): Promise<string> {
  const r = await fetch(url, { signal: AbortSignal.timeout(ms), headers: { "User-Agent": "StayOdds", ...more } });
  if (!r.ok) { await r.body?.cancel(); throw new Error(String(r.status)); }
  return new TextDecoder(how).decode(await r.arrayBuffer());
}
const kept = new Map<string, { at: number; v: Promise<any> }>();
/** one look for everybody, kept for a few minutes; a failed one is tried again after one minute */
export function keep<T>(key: string, mins: number, ask: () => Promise<T>): Promise<T> {
  const had = kept.get(key);
  if (had && Date.now() - had.at < mins * MIN) return had.v;
  const v = ask();
  if (kept.size > 400) for (const [k, x] of kept) if (Date.now() - x.at > 30 * MIN) kept.delete(k);
  kept.set(key, { at: Date.now(), v });
  v.catch(() => { const k = kept.get(key); if (k?.v === v) k.at = Date.now() - (mins - 1) * MIN; });
  return v;
}
export const same = (v: string) => v.toUpperCase().replace(/\s/g, "").replace(/^([A-Z0-9]{2})0+(?=\d)/, "$1");
// one for each zone, made once: a new one for every time used up the server's two seconds on a whole airport's list (31 Dec 2026)
const clocks = new Map<string, Intl.DateTimeFormat>();
export const clock = (ms: number, zone: string) => {
  let made = clocks.get(zone);
  if (!made) clocks.set(zone, made = new Intl.DateTimeFormat("en-GB", { timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }));
  const p = Object.fromEntries(made.formatToParts(ms).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
};

export const NORWAY = new Set("AES ALF ANX BDU BGO BJF BNN BOO BVG EVE FAN FDE FRO HAA HAU HFT HMR HOV HVG KKN KRS KSU LAK LKL LKN LYR MEH MJF MOL MQN OSL OSY RET RRS RVK SDN SKN SOG SSJ SVG SVJ TOS TRD TRF VAW VDB VDS VRY".split(" "));
export type Avinor = { flight: string; dir: string; at: number; gate?: string; belt?: string; desks?: string; code?: string; time?: number };
export function readAvinor(xml: string): Avinor[] {
  return [...xml.matchAll(/<flight uniqueID[^>]*>([\s\S]*?)<\/flight>/g)].map((m) => {
    const tag = (n: string) => new RegExp(`<${n}>([^<]*)</${n}>`).exec(m[1])?.[1]?.trim() || undefined;
    const st = /<status code="(\w)"(?:\s+time="([^"]*)")?/.exec(m[1]);
    return { flight: same(tag("flight_id") ?? ""), dir: tag("arr_dep") ?? "", at: Date.parse(tag("schedule_time") ?? ""), gate: tag("gate"), belt: tag("belt"), desks: tag("check_in"), code: st?.[1], time: st?.[2] ? Date.parse(st[2]) : undefined };
  }).filter((x) => x.flight && Number.isFinite(x.at));
}
export function fromAvinor(rows: Avinor[], flight: string, dir: "D" | "A", dueMs: number): Says | null {
  // the same number twice in a day: the one due nearest to this flight's own time, and never one from another day
  const x = rows.filter((r) => r.flight === same(flight) && r.dir === dir).sort((a, b) => Math.abs(a.at - dueMs) - Math.abs(b.at - dueMs))[0];
  if (!x || Math.abs(x.at - dueMs) > 6 * 60 * MIN) return null;
  const at = (ms?: number) => (ms ? clock(ms, "Europe/Oslo") : undefined);
  return {
    by: "Avinor", url: "https://avinor.no", gate: x.gate, belt: x.belt, desks: x.desks, scheduled: at(x.at),
    estimated: x.code === "E" ? at(x.time) : undefined, done: x.code === dir ? at(x.time) : undefined, cancelled: x.code === "C" || undefined,
  };
}

const row = (l: string) => l.split(",").map((v) => v.trim());
/** Taoyuan's list: terminal, D/A, airline, name, number, gate, due date, time, expected date, time, place x3, status, plane, x3, belt, desks */
export function fromTaoyuan(list: string, flight: string, dir: "D" | "A", dueMs: number): Says | null {
  const iata = same(flight).slice(0, 2), no = same(flight).slice(2);
  const at = (d: string, h: string) => (/^\d{4}\/\d\d\/\d\d$/.test(d) && /^\d\d:\d\d/.test(h) ? `${d.replaceAll("/", "-")}T${h.slice(0, 5)}` : undefined);
  const ms = (v?: string) => (v ? Date.parse(`${v}:00+08:00`) : NaN);
  const x = list.split(/\r?\n/).filter((l) => l.includes(`,${dir},${iata},`)).map(row).filter((c) => c[4].replace(/^0+/, "") === no)
    .map((c) => ({ c, due: at(c[6], c[7]) })).filter((r) => Math.abs(ms(r.due) - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(ms(a.due) - dueMs) - Math.abs(ms(b.due) - dueMs))[0];
  if (!x) return null;
  const { c, due } = x, status = c[13].toUpperCase(), exp = at(c[8], c[9]);
  const done = /DEPARTED|ARRIVED/.test(status) ? exp : undefined;
  return {
    by: "Taoyuan Airport", url: "https://www.taoyuan-airport.com", gate: c[5] || undefined, terminal: /^[123]$/.test(c[0]) ? c[0] : undefined, scheduled: due,
    belt: dir === "A" && c[18] ? c[18].replace(/^0+(?=\d)/, "") : undefined, desks: dir === "D" ? c[19] || undefined : undefined,
    estimated: !done && exp && exp !== due ? exp : undefined, done, cancelled: /CANCELLED/.test(status) || undefined,
  };
}

// ---- Amsterdam: a key good for 30 minutes is asked for with ours, then used for every look ----
let amsKey: { token: string; till: number } | null = null, amsOff = 0;
export async function amsterdamKey(): Promise<string | null> {
  const id = Deno.env.get("SCHIPHOL_ID")?.trim() ?? "", secret = Deno.env.get("SCHIPHOL_SECRET")?.trim() ?? "";
  // no keys yet (or only a stand-in), or they were refused a moment ago
  if (id.length < 20 || secret.length < 30 || Date.now() < amsOff) return null;
  if (amsKey && Date.now() < amsKey.till) return amsKey.token;
  // the id and secret can go in the form or in the header, and which one a key wants depends on how the portal made it
  const ask = (inHeader: boolean) => fetch("https://api.auth.schiphol.nl/oauth/token", {
    method: "POST", signal: AbortSignal.timeout(6000),
    headers: { "Content-Type": "application/x-www-form-urlencoded", ...(inHeader ? { Authorization: `Basic ${btoa(`${encodeURIComponent(id)}:${encodeURIComponent(secret)}`)}` } : {}) },
    body: new URLSearchParams({ grant_type: "client_credentials", audience: "https://api.schiphol.nl/public", ...(inHeader ? {} : { client_id: id, client_secret: secret }) }),
  });
  let r = await ask(false), why = "";
  if (r.status === 401) { why = String((await r.json().catch(() => null))?.error ?? ""); r = await ask(true); }
  const j = await r.json().catch(() => null);
  // their word for what is wrong ("access_denied", "invalid_client"), never the key
  if (!r.ok || !j?.access_token) { amsOff = Date.now() + 10 * MIN; console.log("Amsterdam: key refused", r.status, why.slice(0, 40), String(j?.error ?? "").slice(0, 40)); return null; }
  amsKey = { token: j.access_token, till: Date.now() + (Number(j.expires_in ?? 1800) - 60) * 1000 };
  return amsKey.token;
}
/** the flight on the day it is due. Low numbers are written both ways ("KL605", "KL0605") */
async function askAmsterdam(flight: string, dir: "D" | "A", dueMs: number): Promise<any[]> {
  const key = await amsterdamKey();
  if (!key) return [];
  const short = same(flight), long = short.slice(0, 2) + short.slice(2).padStart(4, "0");
  for (const name of new Set([short, long])) {
    const q = new URLSearchParams({ flightName: name, flightDirection: dir, scheduleDate: clock(dueMs, "Europe/Amsterdam").slice(0, 10) });
    const r = await fetch(`https://api.schiphol.nl/public/public-flights/v4/flights?${q}`, { signal: AbortSignal.timeout(6000), headers: { Authorization: `Bearer ${key}`, Accept: "application/json" } });
    if (r.status === 401) amsKey = null;
    if (r.status === 401 || r.status === 403 || r.status === 429) { amsOff = Date.now() + 5 * MIN; await r.body?.cancel(); console.log("Amsterdam: look refused", r.status); return []; }
    const list = r.status === 200 ? (await r.json())?.flights : (await r.body?.cancel(), null);
    if (Array.isArray(list) && list.length) return list;
  }
  return [];
}
export function fromAmsterdam(list: any[], flight: string, dir: "D" | "A", dueMs: number): Says | null {
  // times come as the airport's own clock with its offset, "2026-12-27T14:05:00.000+01:00"
  const at = (v: unknown) => (typeof v === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(v) && Number.isFinite(Date.parse(v)) ? clock(Date.parse(v), "Europe/Amsterdam") : undefined);
  const txt = (v: unknown) => (typeof v === "number" || (typeof v === "string" && v.trim()) ? String(v).trim() : undefined);
  const x = (Array.isArray(list) ? list : []).filter((f) => same(String(f?.flightName ?? "")) === same(flight) && f.flightDirection === dir)
    .map((f) => ({ f, due: Date.parse(f.scheduleDateTime) })).filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  if (!x) return null;
  const { f } = x, out = dir === "D", states: string[] = f.publicFlightState?.flightStates ?? [], due = at(f.scheduleDateTime);
  const done = at(out ? f.actualOffBlockTime : f.actualLandingTime), exp = at(out ? f.publicEstimatedOffBlockTime : f.estimatedLandingTime);
  const belts = (f.baggageClaim?.belts ?? []).map(txt).filter(Boolean).join(", ");
  return {
    by: "Amsterdam Airport", url: "https://www.schiphol.nl", gate: txt(f.gate), terminal: txt(f.terminal), belt: !out && belts ? belts : undefined,
    scheduled: due, estimated: !done && exp && exp !== due ? exp : undefined, done, cancelled: states.includes("CNX") || undefined,
  };
}

// ---- Finland: one list for an airport and a direction, times in UTC ----
export const FINLAND = new Set("HEL IVL JOE JYV KAJ KAO KEM KOK KTT KUO MHQ OUL POR RVN TKU TMP VAA".split(" "));
export type Finavia = { names: string[]; at: number; gate?: string; belt?: string; desks?: string; says?: string; soon?: number; done?: number };
export function readFinavia(xml: string, dir: "D" | "A"): Finavia[] {
  return [...xml.matchAll(/<flight>([\s\S]*?)<\/flight>/g)].map((m) => {
    const tag = (n: string) => new RegExp(`<${n}>([^<]*)</${n}>`).exec(m[1])?.[1]?.trim() || undefined;
    const time = (...ns: string[]) => { for (const n of ns) { const t = Date.parse(tag(n) ?? ""); if (Number.isFinite(t)) return t; } return undefined; };
    const a = tag("chkdsk_1"), b = tag("chkdsk_2");
    return {
      // the other airlines selling the same plane have their own numbers: BA6019 is AY450
      names: ["fltnr", "mfltnr", "cflight_1", "cflight_2", "cflight_3", "cflight_4", "cflight_5", "cflight_6"].map(tag).filter((v): v is string => !!v).map(same),
      at: time("sdt") ?? NaN, gate: tag("gate"), /** the part of the hall, "2B" */ belt: dir === "A" ? tag("bltarea") : undefined,
      desks: dir === "D" && a ? (b && b !== a ? `${a}-${b}` : a) : undefined, says: tag("prt"), soon: time("pest_d", "est_d"),
      // leaving: off the gate, as the timetable means it. Landing: touchdown. An airport can fill in the time early: the word decides
      done: dir === "D" ? (tag("prt") === "Departed" ? time("ablk_d", "act_d") : undefined) : tag("prt") === "Landed" ? time("act_d", "ablk_d") : undefined,
    };
  }).filter((x) => x.names.length && Number.isFinite(x.at));
}
export function fromFinavia(rows: Finavia[], flight: string, dueMs: number): Says | null {
  const x = rows.filter((r) => r.names.includes(same(flight)) && Math.abs(r.at - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.at - dueMs) - Math.abs(b.at - dueMs))[0];
  if (!x) return null;
  const at = (ms?: number) => (ms ? clock(ms, "Europe/Helsinki") : undefined);
  return {
    by: "Finavia", url: "https://www.finavia.fi/en", gate: x.gate, belt: x.belt, desks: x.desks, scheduled: at(x.at),
    estimated: !x.done && x.soon && x.soon !== x.at ? at(x.soon) : undefined, done: at(x.done), cancelled: x.says === "Cancelled" || undefined,
  };
}

// ---- Sweden: one list for an airport, a direction and a Swedish day ----
export const SWEDEN = new Set("ARN GOT BMA MMX LLA UME OSD VBY RNB KRN".split(" "));
export function fromSwedavia(list: any[], flight: string, dir: "D" | "A", dueMs: number): Says | null {
  const ZONE = "Europe/Stockholm", ms = (v: unknown) => (typeof v === "string" ? Date.parse(v) : NaN), at = (v: number) => (Number.isFinite(v) ? clock(v, ZONE) : undefined);
  const x = (Array.isArray(list) ? list : []).map((f) => (dir === "D" ? f?.departure : f?.arrival)).filter((f) => f
      // a flight taken out of the timetable stays in their list as "Deleted", now and then next to the real one
      && f.locationAndStatus?.flightLegStatus !== "DEL" && [f.flightId, ...(f.codeShareData ?? [])].some((n) => same(String(n ?? "")) === same(flight)))
    .map((f) => ({ f, t: f.departureTime ?? f.arrivalTime ?? {} })).map((r) => ({ ...r, due: ms(r.t.scheduledUtc) })).filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN)
    .sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  if (!x) return null;
  const { f, t, due } = x, l = f.locationAndStatus ?? {}, says = String(l.flightLegStatusEnglish ?? ""), code = l.flightLegStatus;
  const done = (dir === "D" ? code === "ACT" : code === "LAN") ? ms(t.actualUtc) : NaN;
  // the newest time is often only in the words, "Estimated 17:26", on the airport's own clock and with no date
  let soon = ms(t.estimatedUtc);
  const hm = /^Estimated (\d\d):(\d\d)/.exec(says);
  if (hm) { const c = clock(due, ZONE); let d = Number(hm[1]) * 60 + Number(hm[2]) - Number(c.slice(11, 13)) * 60 - Number(c.slice(14, 16)); if (d < -6 * 60) d += 24 * 60; if (d > 18 * 60) d -= 24 * 60; soon = due + d * MIN; }
  const a = f.checkIn?.checkInDeskFrom, b = f.checkIn?.checkInDeskTo;
  return {
    by: "Swedavia", url: "https://www.swedavia.com", gate: l.gate || undefined, terminal: String(l.terminal ?? "").replace(/^T(?=\d)/, "") || undefined,
    belt: dir === "A" ? f.baggage?.baggageClaimUnit || undefined : undefined, desks: dir === "D" && a ? (b && b !== a ? `${a}-${b}` : String(a)) : undefined,
    // a minute or less off the timetable is no news
    scheduled: at(due), estimated: !Number.isFinite(done) && Math.abs(soon - due) > MIN ? at(soon) : undefined, done: at(done), cancelled: code === "CAN" || undefined,
  };
}

/** "2026-12-27T18:25:00" with no offset: what the clock there says, turned into a moment, summer time and all */
export function fromClock(v: unknown, zone: string): number {
  if (typeof v !== "string" || !/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d/.test(v)) return NaN;
  const as = Date.parse(`${v.slice(0, 10)}T${v.slice(11, 16)}Z`), at = (g: number) => as - (Date.parse(`${clock(g, zone)}Z`) - g);
  return at(at(as));
}

// ---- Lyon: one list for a direction, three days back and one ahead, on the airport's own clock ----
export function fromLyon(list: any[], flight: string, dir: "D" | "A", dueMs: number, now = Date.now()): Says | null {
  const ZONE = "Europe/Paris", l = Array.isArray(list) ? list : [], ms = (v: unknown) => fromClock(v, ZONE), at = (v: number) => (Number.isFinite(v) ? clock(v, ZONE) : undefined);
  // every row says when the list was last filled in. Not for half an hour: it has stopped, and old times are never shown
  if (!(now - Math.max(...l.map((f) => ms(f?.last_update_fme)).filter(Number.isFinite)) < 30 * MIN)) return null;
  const out = dir === "D", x = l.filter((f) => [f?.flightnumbers_iataflightnumber, f?.flightnumbers_operatoriataflightnumber].some((n) => same(String(n ?? "")) === same(flight)))
    .map((f) => ({ f, due: ms(out ? f.timestamps_sobt : f.timestamps_sibt) })).filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  if (!x) return null;
  const { f, due } = x, txt = (v: unknown) => String(v ?? "").trim() || undefined, away = !out && !!txt(f.timestamps_diversiondate);
  // leaving: off the stand, as the timetable means it. Landing: touchdown
  const done = away ? NaN : out ? ms(f.timestamps_aobt) : [ms(f.timestamps_aldt), ms(f.timestamps_aibt)].find(Number.isFinite) ?? NaN;
  const soon = away ? NaN : out ? ms(f.timestamps_eobt) : [ms(f.timestamps_eldt), ms(f.timestamps_eibt)].find(Number.isFinite) ?? NaN;
  // "10.21,10.22,10.23,CCIAF": the numbers are the desks, a run of them as the first and the last
  const desks = (txt(f.airportresources_checkin_desks) ?? "").split(",").map((v) => v.trim()).filter((v) => /^\d+(\.\d+)?$/.test(v));
  const run = desks.length > 2 && desks.every((v, i) => !i || (v.split(".")[0] === desks[i - 1].split(".")[0] && Number(v.split(".")[1]) === Number(desks[i - 1].split(".")[1]) + 1));
  return {
    by: "Lyon Airport", url: "https://www.lyonaeroports.com/en", gate: txt(out ? f.airportresources_boarding_gates : f.airportresources_unboarding_gates), terminal: txt(f.airportresources_terminal)?.replace(/^T(?=\d)/, ""),
    belt: out ? undefined : txt(f.airportresources_baggagedelivery_carrousels)?.replace(/\b0+(?=\d)/g, ""), desks: out && desks.length ? (run ? `${desks[0]}-${desks[desks.length - 1]}` : desks.join(", ")) : undefined,
    scheduled: at(due), estimated: !Number.isFinite(done) && Math.abs(soon - due) > MIN ? at(soon) : undefined, done: at(done), cancelled: !!txt(f.timestamps_cancellationdate) || undefined,
  };
}

// ---- Hamburg: one list for a direction, times with their offset and the zone's name behind, "2019-12-17T22:05:00.000+01:00[Europe/Berlin]" ----
// Landings: the address and the fields are on the front page of portal.api.hamburg-airport.de. Departures: the address was
// checked signed in on 29 Dec 2026; the portal lists no fields, so a flight is only told when its answer has the names read here. The status words (ONB, TFO, DEP and more) are explained nowhere public: they are never used, so never "left" or "landed"
export function fromHamburg(list: any[], flight: string, dir: "D" | "A", dueMs: number, now = Date.now()): Says | null {
  const ZONE = "Europe/Berlin", out = dir === "D", at = (v: number) => (Number.isFinite(v) ? clock(v, ZONE) : undefined);
  const ms = (v: unknown) => { const t = String(v ?? "").replace(/\[.*$/, ""); return /T\d\d:\d\d.*(Z|[+-]\d\d:\d\d)$/.test(t) ? Date.parse(t) : NaN; };
  // some numbers start with the three-letter code, "EJU2990": the two-letter one is beside it. The other airlines selling the same plane count too
  const names = (f: any) => [f?.flightnumber, /^[A-Z]{3}\s*\d/.test(f?.flightnumber ?? "") && f.airline2LCode ? f.airline2LCode + f.flightnumber.slice(3) : "", ...(f?.codeShareInfoFlightNumbers ?? f?.codeShareInfoFlightnumber ?? [])];
  const x = (Array.isArray(list) ? list : []).filter((f) => names(f).some((n) => same(String(n ?? "")) === same(flight)))
    .map((f) => ({ f, due: ms(out ? f.plannedDepartureTime : f.plannedArrivalTime) })).filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  // marked cancelled or diverted: those marks are not in what they publish either, so nothing is said and the other data stands
  if (!x || x.f.cancelled || x.f.diverted) return null;
  const { f, due } = x, soon = ms(out ? f.expectedDepartureTime : f.expectedArrivalTime);
  return {
    by: "Hamburg Airport", url: "https://www.hamburg-airport.de/en", thin: true, terminal: String((out ? f.departureTerminal : f.arrivalTerminal) ?? "").trim() || undefined, scheduled: at(due),
    // a new time already gone by is no longer news: without the status words nobody can say whether it landed then
    estimated: soon > now && Math.abs(soon - due) > MIN ? at(soon) : undefined,
  };
}

// ---- Geneva: one list for a direction and a UTC day, every time in UTC. Fields as its own portal gives them (29 Dec 2026) ----
export function fromGeneva(list: any[], flight: string, dir: "D" | "A", dueMs: number): Says | null {
  const out = dir === "D", at = (v: number) => (Number.isFinite(v) ? clock(v, "Europe/Zurich") : undefined);
  const ms = (v: unknown) => { const t = String(v ?? ""); return /T\d\d:\d\d/.test(t) ? Date.parse(/(Z|[+-]\d\d:\d\d)$/.test(t) ? t : `${t}Z`) : NaN; };
  const txt = (v: unknown) => String(v ?? "").trim() || undefined;
  const names = (f: any) => [f?.flightNumber, ...(f?.codeShares ?? [])].filter(Boolean).map((n: any) => same(`${n.airlineCode ?? ""}${n.trackNumber ?? ""}${n.suffix ?? ""}`));
  const x = (Array.isArray(list) ? list : []).filter((f) => names(f).includes(same(flight))).map((f) => ({ f, due: ms(out ? f.departure?.scheduled : f.arrival?.scheduled) }))
    .filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  // "isCanceled" is also true for a diverted flight: only its status word says cancelled. Diverted: the other data tells that story
  const status = String(x?.f.flightStatus ?? "");
  if (!x || /^(deleted|diverted)$/i.test(status) || (x.f.isCanceled && !/^cancell?ed$/i.test(status))) return null;
  const { f, due } = x, e = (out ? f.departure : f.arrival) ?? {}, cancelled = /^cancell?ed$/i.test(status) || undefined;
  const done = cancelled ? NaN : ms(e.actual), soon = ms(out ? e.publishedEstimated ?? e.estimated : e.latestKnownTimeOfArrival ?? e.estimated);
  return {
    by: "Geneva Airport", url: "https://www.gva.ch/en", gate: txt(out ? e.publishedGate : e.gate), terminal: txt(e.terminal), desks: out ? txt(e.checkInInfo?.checkInRange) : undefined, belt: out ? undefined : txt(e.baggageClaim?.carousel),
    scheduled: at(due), estimated: !cancelled && !Number.isFinite(done) && Math.abs(soon - due) > MIN ? at(soon) : undefined, done: at(done), cancelled,
  };
}

// ---- Taiwan: a key good for a day is asked for with ours; one list for an airport and a direction, on the clock there ----
export const TAIWAN = new Set("TSA KHH RMQ TNN HUN TTT CYI PIF HCN MZG KNH LZN MFK GNI KYD CMJ WOT".split(" "));
let twKey: { token: string; till: number } | null = null, twOff = 0;
async function taiwanKey(): Promise<string | null> {
  const id = Deno.env.get("TDX_ID")?.trim() ?? "", secret = Deno.env.get("TDX_SECRET")?.trim() ?? "";
  if (!id || !secret || Date.now() < twOff) return null;
  if (twKey && Date.now() < twKey.till) return twKey.token;
  const r = await fetch("https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token", {
    method: "POST", signal: AbortSignal.timeout(6000), headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "client_credentials", client_id: id, client_secret: secret }),
  });
  const j = await r.json().catch(() => null);
  // their word for what is wrong ("invalid_client"), never the key
  if (!r.ok || !j?.access_token) { twOff = Date.now() + 10 * MIN; console.log("Taiwan: key refused", r.status, String(j?.error ?? "").slice(0, 40)); return null; }
  twKey = { token: j.access_token, till: Date.now() + (Number(j.expires_in ?? 3600) - 60) * 1000 };
  return twKey.token;
}
export async function askTaiwan(code: string, dir: "D" | "A"): Promise<any[]> {
  const key = await taiwanKey();
  if (!key) return [];
  const q = new URLSearchParams({ $format: "JSON", $top: "2000" });
  const r = await fetch(`https://tdx.transportdata.tw/api/basic/v2/Air/FIDS/Airport/${dir === "D" ? "Departure" : "Arrival"}/${code}?${q}`, { signal: AbortSignal.timeout(8000), headers: { Authorization: `Bearer ${key}`, Accept: "application/json" } });
  if (r.ok) { const l = await r.json(); console.log("Taiwan", code, dir, Array.isArray(l) ? l.length : "no list"); return Array.isArray(l) ? l : []; }
  await r.body?.cancel();
  if (r.status === 401) twKey = null;
  twOff = Date.now() + 5 * MIN;
  console.log("Taiwan: look refused", r.status);
  return [];
}
export function fromTaiwan(list: any[], flight: string, dir: "D" | "A", dueMs: number, now = Date.now()): Says | null {
  const ZONE = "Asia/Taipei", out = dir === "D", part = out ? "Departure" : "Arrival";
  const ms = (v: unknown) => fromClock(v, ZONE), at = (v: number) => (Number.isFinite(v) ? clock(v, ZONE) : undefined);
  // "-" and "--" stand for nothing
  const txt = (v: unknown) => { const t = String(v ?? "").trim(); return /[A-Z0-9]/i.test(t) ? t : undefined; };
  const names = (f: any) => [f, ...(Array.isArray(f?.CodeShare) ? f.CodeShare : [])].map((n: any) => same(`${n?.AirlineID ?? ""}${n?.FlightNumber ?? ""}`));
  const x = (Array.isArray(list) ? list : []).filter((f) => f && !f.IsCargo && names(f).includes(same(flight))).map((f) => ({ f, due: ms(f[`Schedule${part}Time`]) }))
    .filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  if (!x) return null;
  const { f, due } = x, says = `${f[`${part}Remark`] ?? ""} ${f[`${part}RemarkEn`] ?? ""}`;
  const cancelled = /cancel|取消/i.test(says) || undefined, went = ms(f[`Actual${part}Time`]), soon = ms(f[`Estimated${part}Time`]);
  // some airports fill in the "actual" time before it has happened: only one that has gone by, on a flight they say has left or come
  const done = !cancelled && went <= now && /depart|arriv|landed|出發|離站|起飛|已飛|抵達|已到/i.test(says) ? went : NaN;
  return {
    by: "Taiwan TDX", url: "https://tdx.transportdata.tw", gate: txt(f.Gate), terminal: txt(f.Terminal), desks: out ? txt(f.CheckCounter) : undefined, belt: out ? undefined : txt(f.BaggageClaim),
    scheduled: at(due), estimated: !cancelled && !Number.isFinite(done) && Math.abs(soon - due) > MIN ? at(soon) : undefined, done: at(done), cancelled,
  };
}

// ---- Tel Aviv: one list for a direction, from yesterday to three days ahead, on the airport's own clock ----
export const TLV = "Asia/Jerusalem";
export function fromTelAviv(list: any[], flight: string, dir: "D" | "A", dueMs: number): Says | null {
  const ms = (v: unknown) => fromClock(v, TLV);
  const x = (Array.isArray(list) ? list : []).filter((f) => f?.CHAORD === dir && same(`${f.CHOPER}${f.CHFLTN}`) === same(flight)).map((f) => ({ f, due: ms(f.CHSTOL) }))
    .filter((r) => Math.abs(r.due - dueMs) <= 6 * 60 * MIN).sort((a, b) => Math.abs(a.due - dueMs) - Math.abs(b.due - dueMs))[0];
  if (!x) return null;
  const { f } = x, says = String(f.CHRMINE ?? "").toUpperCase(), due = String(f.CHSTOL).slice(0, 16), now = Number.isFinite(ms(f.CHPTOL)) ? String(f.CHPTOL).slice(0, 16) : undefined;
  const cancelled = /^CANCEL/.test(says), done = says === (dir === "D" ? "DEPARTED" : "LANDED") ? now : undefined;
  return {
    // no gates and no belts in its list, so the looks for those go on: the gate until it has left, the belt also after it landed
    by: "Israel Airports Authority", url: "https://www.iaa.gov.il/en/", thin: cancelled || (dir === "D" && done) ? undefined : true, terminal: f.CHTERM ? String(f.CHTERM) : undefined, desks: dir === "D" ? String(f.CHCINT ?? "").trim() || undefined : undefined,
    scheduled: due, estimated: !done && !cancelled && now !== due ? now : undefined, done, cancelled: cancelled || undefined,
  };
}

/** what the airport says about this flight leaving or landing there; null: not one of these airports, or it does not list it */
export async function airportSays(code: string | null | undefined, flight: string, dir: "D" | "A", dueMs: number): Promise<Says | null> {
  if (!code || !Number.isFinite(dueMs)) return null;
  const off = dueMs - Date.now();
  if (off > 23 * 60 * MIN || off < -20 * 60 * MIN) return null;
  try {
    if (NORWAY.has(code)) return fromAvinor(await keep(code, 3, async () => readAvinor(await text(`https://asrv.avinor.no/XmlFeed/v1.0?airport=${code}&TimeFrom=20&TimeTo=24`, "iso-8859-1"))), flight, dir, dueMs);
    const fi = FINLAND.has(code) ? Deno.env.get("FINAVIA_KEY")?.trim() : "";
    if (fi) return fromFinavia(await keep(`${code} ${dir}`, 2, async () => readFinavia(await text(`https://apigw.finavia.fi/flights/public/v0/flights/${dir === "D" ? "dep" : "arr"}/${code}`, "utf-8", 7000, { app_key: fi }), dir)), flight, dueMs);
    const se = SWEDEN.has(code) ? Deno.env.get("SWEDAVIA_KEY")?.trim() : "";
    if (se) {
      const day = clock(dueMs, "Europe/Stockholm").slice(2, 10).replaceAll("-", ""), q = new URLSearchParams({ filter: `airport eq '${code}' and scheduled eq '${day}' and flightType eq '${dir}'`, count: "1000" });
      return fromSwedavia(await keep(`${code} ${dir} ${day}`, 4, async () => JSON.parse(await text(`https://api.swedavia.se/flightinfo/v2/query?${q}`, "utf-8", 7000, { "Ocp-Apim-Subscription-Key": se, Accept: "application/json" }))?.flights ?? []), flight, dir, dueMs);
    }
    if (code === "TPE") {
      const own = await keep("TPE", 5, () => text("https://www.taoyuan-airport.com/uploads/flightx/a_flight_v4.txt", "big5")).then((l) => fromTaoyuan(l, flight, dir, dueMs)).catch(() => null);
      if (own) return own;
    }
    if (code === "TPE" || TAIWAN.has(code)) return fromTaiwan(await keep(`TW ${code} ${dir}`, 5, () => askTaiwan(code, dir)), flight, dir, dueMs);
    if (code === "AMS") return fromAmsterdam(await keep(`AMS ${dir} ${same(flight)} ${Math.round(dueMs / (6 * 60 * MIN))}`, 3, () => askAmsterdam(flight, dir, dueMs)), flight, dir, dueMs);
    const ly = code === "LYS" ? [Deno.env.get("LYON_USER")?.trim(), Deno.env.get("LYON_PASSWORD")?.trim()] : [];
    if (ly[0] && ly[1]) {
      const pass = btoa(String.fromCharCode(...new TextEncoder().encode(ly.join(":"))));
      return fromLyon(await keep(`LYS ${dir}`, 3, async () => JSON.parse(await text(`https://data.grandlyon.com/fr/datapusher/ws/rdata/adl_aeroport_lyon.adlvoloperationnel${dir === "D" ? "depart" : "arrivee"}/all.json?maxfeatures=1000&start=1`, "utf-8", 9000, { Authorization: `Basic ${pass}`, Accept: "application/json" }))?.values ?? []), flight, dir, dueMs);
    }
    const hh = code === "HAM" ? Deno.env.get("HAMBURG_KEY")?.trim() : "";
    if (hh) return fromHamburg(await keep(`HAM ${dir}`, 5, async () => JSON.parse(await text(`https://rest.api.hamburg-airport.de/v2/flights/${dir === "D" ? "departures" : "arrivals"}`, "utf-8", 7000, { "Ocp-Apim-Subscription-Key": hh, Accept: "application/json" }))), flight, dir, dueMs);
    const ge = code === "GVA" ? Deno.env.get("GENEVA_KEY")?.trim() : "";
    if (ge) {
      const day = Math.floor(dueMs / 86400_000) - Math.floor(Date.now() / 86400_000); // its days are UTC days, and it has none that have gone
      if (day < 0) return null;
      return fromGeneva(await keep(`GVA ${dir} ${new Date(dueMs).toISOString().slice(0, 10)}`, 3, async () => JSON.parse(await text(`https://api.gva.ch/ao/open/api/v1/Flights/${dir === "D" ? "Departures" : "Arrivals"}?dayOffset=${day}`, "utf-8", 9000, { "Ocp-Apim-Subscription-Key": ge, Accept: "application/json" }))), flight, dir, dueMs);
    }
    if (code === "TLV") {
      const q = new URLSearchParams({ resource_id: "e83f763b-b7d7-479e-b172-ae981ddc6de5", limit: "5000", filters: JSON.stringify({ CHAORD: dir }), fields: "CHOPER,CHFLTN,CHSTOL,CHPTOL,CHAORD,CHTERM,CHCINT,CHRMINE" });
      return fromTelAviv(await keep(`TLV ${dir}`, 8, async () => JSON.parse(await text(`https://data.gov.il/api/3/action/datastore_search?${q}`))?.result?.records ?? []), flight, dir, dueMs);
    }
  } catch { /* the airport's site is down: the other data stands */ }
  return null;
}

// ---- the FAA's own word on delays at an American airport ----
export type Hold = {
  code: string; /** stop: nothing may leave for it. wait: flights to it are held before take-off. leave, land: queues there. closed */ kind: "stop" | "wait" | "leave" | "land" | "closed";
  /** minutes, as the FAA gives them */ min?: number; max?: number; /** "10:00 pm EST" */ until?: string; why: string; worse?: boolean };
const mins = (v?: string) => { if (!v) return undefined; const h = /(\d+)\s*hour/.exec(v), m = /(\d+)\s*min/.exec(v); return h || m ? Number(h?.[1] ?? 0) * 60 + Number(m?.[1] ?? 0) : undefined; };
const WHY: [RegExp, string][] = [[/thunder|TSTM/i, "thunderstorms"], [/snow|ice|SN\b/i, "snow or ice"], [/ceiling|visib|fog/i, "low cloud or fog"], [/wind/i, "strong wind"], [/weather|WX/i, "bad weather"], [/staff/i, "too few controllers"], [/equip|outage/i, "an equipment fault"], [/runway|RWY|construction/i, "runway work"], [/volume|VOL\b/i, "busy skies"], [/security/i, "a security check"]];
export const reason = (v: string) => WHY.find(([re]) => re.test(v))?.[1] ?? "";
export function readFaa(xml: string): Hold[] {
  const out: Hold[] = [], tag = (b: string, n: string) => new RegExp(`<${n}>([\\s\\S]*?)</${n}>`).exec(b)?.[1]?.trim();
  const each = (n: string, f: (b: string, code: string) => Hold | null) => { for (const m of xml.matchAll(new RegExp(`<${n}>([\\s\\S]*?)</${n}>`, "g"))) { const c = tag(m[1], "ARPT"), h = c && /^[A-Z]{3}$/.test(c) ? f(m[1], c) : null; if (h) out.push(h); } };
  each("Program", (b, code) => ({ code, kind: "stop", until: tag(b, "End_Time"), why: reason(tag(b, "Reason") ?? "") }));
  each("Ground_Delay", (b, code) => ({ code, kind: "wait", min: mins(tag(b, "Avg")), max: mins(tag(b, "Max")), why: reason(tag(b, "Reason") ?? "") }));
  each("Delay", (b, code) => ({ code, kind: /Type="Arr/i.test(b) ? "land" : "leave", min: mins(tag(b, "Min")), max: mins(tag(b, "Max")), worse: /incr/i.test(tag(b, "Trend") ?? "") || undefined, why: reason(tag(b, "Reason") ?? "") }));
  // most "closures" are only for private planes ("CLSD TO NON SKED…"): those are nobody's holiday flight
  each("Airport", (b, code) => { const r = tag(b, "Reason") ?? ""; return /CLSD/.test(r) && !/CLSD TO\b|EXC\b/.test(r) ? { code, kind: "closed", why: reason(r.replace(/^.*?CLSD/, "")) } : null; });
  return out;
}
/** delays at either end, the one that matters most first. Only what holds this flight: leaving queues at the start, landing ones at the end */
export async function holds(from: string | null, to: string | null): Promise<Hold[]> {
  try {
    const all = await keep("FAA", 5, async () => readFaa(await text("https://nasstatus.faa.gov/api/airport-status-information")));
    const rank = { closed: 0, stop: 1, wait: 2, leave: 3, land: 4 };
    return all.filter((h) => (h.code === from && (h.kind === "leave" || h.kind === "closed")) || (h.code === to && h.kind !== "leave")).sort((a, b) => rank[a.kind] - rank[b.kind]).slice(0, 2);
  } catch { return []; }
}

const mark = (v: string | null | undefined) => (v && v.length >= 16 ? Date.parse(`${v.slice(0, 16)}Z`) / MIN : null);
/** the airports' own words on top of the rest. Theirs win for gate, desks, belt, a new departure time, "left", "landed" and
 * "cancelled"; the landing time stays the plane's own while it is in the air, which is newer. Never saved with the paid data */
export function withAirports(payload: any, d: Says | null, a: Says | null, from: string | null, to: string | null, departMs = NaN, nowMs = Date.now()): any {
  if (!d && !a) return payload;
  const out = structuredClone(payload ?? { flightStatus: "scheduled", aircraft: null, depart: {}, arrive: {} });
  out.depart = { iata: from, terminal: null, gate: null, delay: null, scheduled: null, estimated: null, actual: null, runway: null, ...(out.depart ?? {}) };
  out.arrive = { iata: to, terminal: null, gate: null, baggage: null, delay: null, scheduled: null, estimated: null, ...(out.arrive ?? {}) };
  const late = (said?: string, due?: string | null) => { const x = mark(said), y = mark(due); return x == null || y == null ? null : Math.round(x - y); };
  if (d) {
    const due = d.scheduled ?? out.depart.scheduled, now = d.done ?? d.estimated;
    Object.assign(out.depart, { scheduled: due, gate: d.gate ?? out.depart.gate, terminal: d.terminal ?? out.depart.terminal, ...(d.desks ? { desks: d.desks } : {}) });
    if (now) Object.assign(out.depart, { delay: Math.max(0, late(now, due) ?? 0), estimated: now });
    if (d.done) {
      out.depart.actual = out.depart.actual ?? d.done;
      // off its stand is not in the air: for the first quarter of an hour it may still be driving to the runway (BA612, 25 minutes)
      const driving = nowMs < departMs + ((late(d.done, due) ?? 0) + 15) * MIN && !out.depart.runway;
      if (!/landed|diverted|active/.test(out.flightStatus ?? "")) out.flightStatus = driving ? "scheduled" : "active";
    }
  }
  if (a) {
    const due = a.scheduled ?? out.arrive.scheduled, now = a.done ?? (out.arrive.by === "plane" ? undefined : a.estimated);
    Object.assign(out.arrive, { scheduled: due, gate: a.gate ?? out.arrive.gate, terminal: a.terminal ?? out.arrive.terminal, baggage: a.belt ?? out.arrive.baggage });
    if (now) { Object.assign(out.arrive, { estimated: now, delay: late(now, due) }); delete out.arrive.by; }
    if (a.done) out.flightStatus = "landed";
  }
  if ((d?.cancelled || a?.cancelled) && !d?.done && !a?.done) out.flightStatus = "cancelled";
  out.airports = [d, a].filter((x): x is Says => !!x).map((x) => ({ by: x.by, url: x.url })).filter((x, i, l) => l.findIndex((y) => y.by === x.by) === i);
  return out;
}
