// Supabase Edge Function: flight-status
// Day-of-flight status (gate, terminal, delay, estimated times) from Aviationstack's FREE plan.
// Guardrails (free plan = 100 requests a month, personal use):
//   1. Only answers from 8 h before departure until 90 min after the timetable departure.
//   2. At most 6 paid lookups per flight per day, shared by every device through flight_status_cache:
//        A 8 h → 2 h before, B 2 h → 90 min, C 90 → 45 min (gate), G last 45 min (gate again if still unknown), D 15–90 min after departure (in the air), M halfway through the flight, E 10 min before to 1 h after landing (belt).
//   3. Atomic monthly cap via try_consume_monthly_quota (AVIATIONSTACK_MONTHLY_CAP, default 90).
//      With the paywall on (data/app-flags.json), callers without a paid pass stop at freeShare of the cap, so paying
//      people always have some left (_shared/plus.ts). A bigger data plan = raise the two cap secrets
//      (they count only once the paywall is on; until then 95 and 195 a month are the most, whatever they say).
//   3b. FREE FIRST (Oliver, 26 Dec 2026): from the timetable departure on, the plane itself is looked for on adsb.lol. Once
//      it is heard in the air there is no paid look for the take-off or half way; its position gives the landing time, and
//      the one paid look left is the belt, near the real landing. Before take-off gates and delays still need the paid data.
//   3c. THE AIRPORT ITSELF (Oliver, 27 Dec 2026): Norway's, Finland's and Sweden's airports, Taipei, Tel Aviv, Amsterdam, Lyon and Hamburg (landings) publish their own boards free (_shared/airports.ts).
//      Where one answers, its gate, desks, belt and times win, and only the first paid look (A) is still made. American
//      airports: the FAA's word on delays there comes back as "holds", about the whole airport, never this one flight.
//   4. No key / cap reached / outside window → { status: "estimate" } and the app keeps its free estimate.
//   5. ?mode=schedule&flight=TG917 (asked only when someone types a flight number into a trip): the usual
//      departure/arrival times, cached for everyone for 60 days, so each flight number costs ~1 request.
//   6. ?mode=route&from=LHR&to=BKK (asked when someone types both airports of a flight leg): every flight on that
//      route with its usual times, so you pick one instead of guessing (Oliver 15 Dec 2026). One request per route,
//      cached for everyone for 60 days; each flight found is saved as its schedule too, so picking it costs nothing.
// Secrets (added by Oliver in Supabase → Edge Functions → Secrets): AVIATIONSTACK_KEY, AERODATABOX_RAPIDAPI_KEY (timetables, 17 Dec 2026)

import { capFor, passOk } from "../_shared/plus.ts";
import { againAfter, belts, monthlyCalls, MOST_CALLS, saving, soonDown, step, tooMany, worthIt } from "../_shared/budget.ts";
import { gateAt, heardOf, km, tookOffAt, onRoute, type Plane, planesOf, routeOf } from "../_shared/air.ts";
import { airportSays, holds, withAirports } from "../_shared/airports.ts";
import { airlineSays, clockAt } from "../_shared/airline.ts";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-stayodds-pass, x-stayodds-own",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const SERVICE = "aviationstack";
const MIN = 60_000;
const HOUR = 3600_000;

function json(payload: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

// Aviationstack labels airport-local times with "+00:00"; keep them as plain local "YYYY-MM-DDTHH:MM".
function local(v: unknown): string | null {
  return typeof v === "string" && v.length >= 16 ? v.slice(0, 16) : null;
}

/** a registration as painted on the plane, or nothing */
const regOf = (v: unknown): string | null => (typeof v === "string" && /^[A-Z0-9]{1,3}-?[A-Z0-9]{2,6}$/i.test(v.trim()) ? v.trim().toUpperCase() : null);
function normalise(f: any) {
  const d = f?.departure ?? {}, a = f?.arrival ?? {};
  return {
    flightStatus: f?.flight_status ?? null,
    // aircraft type when Aviationstack knows it (e.g. "B789", "A359"); the app shows it with the maker's logo
    aircraft: f?.aircraft?.iata ?? f?.aircraft?.icao ?? null,
    // which plane it will be ("G-XWBJ"), in the same answer: before take-off the app looks for it on the free network (30 Dec 2026)
    reg: regOf(f?.aircraft?.registration),
    depart: {
      iata: d.iata ?? null, terminal: d.terminal ?? null, gate: d.gate ?? null,
      delay: typeof d.delay === "number" ? d.delay : null,
      scheduled: local(d.scheduled), estimated: local(d.estimated), actual: local(d.actual),
      // took off (actual = left the gate; BA612 18 Dec pushed back 09:24 then sat 25 min with a runway closed)
      runway: local(d.actual_runway),
    },
    arrive: {
      iata: a.iata ?? null, terminal: a.terminal ?? null, gate: a.gate ?? null, baggage: a.baggage ?? null,
      delay: typeof a.delay === "number" ? a.delay : null,
      scheduled: local(a.scheduled), estimated: local(a.estimated),
    },
  };
}

async function rest(url: string, key: string, path: string, init: RequestInit = {}) {
  return fetch(`${url}/rest/v1/${path}`, {
    ...init,
    headers: { apikey: key, Authorization: `Bearer ${key}`, "Content-Type": "application/json", ...(init.headers ?? {}) },
  });
}

const hm = (v: unknown) => (typeof v === "string" && v.length >= 16 ? v.slice(11, 16) : null);

async function consume(sbUrl: string, sbKey: string, pass: string | null): Promise<{ allowed: boolean; current_count: number } | null> {
  const rawCap = Number(Deno.env.get("AVIATIONSTACK_MONTHLY_CAP") ?? "90");
  const cap = Number.isFinite(rawCap) ? Math.min(Math.max(Math.floor(rawCap), 0), 1_000_000) : 90;
  const q = await rest(sbUrl, sbKey, "rpc/try_consume_monthly_quota", {
    method: "POST", body: JSON.stringify({ p_service: SERVICE, p_monthly_cap: await capFor(cap, pass, 95) }),
  });
  return q.ok ? (await q.json())[0] : null;
}


// ---- AeroDataBox (RapidAPI Pro plan, $8 a month: 5,000 units, hard limit, commercial use allowed; Oliver 29 Dec 2026) ----
// Used for timetables (the flight list on a route and date, a flight number's times on a date); Aviationstack stays
// for the day-of-flight looks (gate, delay, belt). Each reads the other's answers from the shared cache and takes
// over when the other has run out. Times are the airline's timetable for that exact date, never another day's.
// Secret: AERODATABOX_RAPIDAPI_KEY. Calls cost 2 units each (Tier 2), so the cap counts calls (2,400 = 4,800 units).
// The limit has a new name (it was AERODATABOX_MONTHLY_CALLS), so an old number saved for the free plan cannot hold it down.
const ADB = "https://aerodatabox.p.rapidapi.com";
const adbCap = () => monthlyCalls(Deno.env.get("AERODATABOX_PRO_MONTHLY_CALLS"));
async function adbConsume(sbUrl: string, sbKey: string, pass: string | null): Promise<boolean> {
  const q = await rest(sbUrl, sbKey, "rpc/try_consume_monthly_quota", {
    method: "POST", body: JSON.stringify({ p_service: "aerodatabox", p_monthly_cap: await capFor(adbCap(), pass, MOST_CALLS) }),
  });
  return q.ok ? Boolean((await q.json())[0]?.allowed) : false;
}
/** calls used so far this month, asked at most once a minute (one tiny row). Unknown = the last answer, else none */
let spent: { at: number; n: number } | null = null;
async function used(sbUrl: string, sbKey: string): Promise<number> {
  if (spent && Date.now() - spent.at < MIN) return spent.n;
  try {
    const r = await rest(sbUrl, sbKey, `api_monthly_usage?service=eq.aerodatabox&usage_month=eq.${new Date().toISOString().slice(0, 7)}-01&select=request_count`);
    if (r.ok) spent = { at: Date.now(), n: Number((await r.json())[0]?.request_count ?? 0) };
  } catch { /* the last answer */ }
  return spent?.n ?? 0;
}
// The data company is down or says "slow down": nobody asks it again for a while, so failed calls can't use up the month
// (each one counts). Kept in the shared table too, because every copy of this function has its own memory.
const PAUSE = "X:ADBPAUSE";
let pausedTill = 0, pauseRead = 0;
async function paused(sbUrl: string, sbKey: string): Promise<boolean> {
  if (Date.now() < pausedTill) return true;
  if (Date.now() - pauseRead < 30_000) return false;
  pauseRead = Date.now();
  try {
    const r = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${PAUSE}&flight_date=eq.1970-01-01&select=payload`);
    if (r.ok) pausedTill = Math.max(pausedTill, Number((await r.json())[0]?.payload?.till ?? 0));
  } catch { /* carry on */ }
  return Date.now() < pausedTill;
}
async function pause(sbUrl: string, sbKey: string, ms: number) {
  pausedTill = Date.now() + ms;
  await rest(sbUrl, sbKey, "flight_status_cache", {
    method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
    body: JSON.stringify({ flight_iata: PAUSE, flight_date: "1970-01-01", payload: { till: pausedTill }, lookups: 0, fetched_at: new Date().toISOString() }),
  }).catch(() => null);
}
let adbLast = 0;
async function adbGet(path: string, sbUrl: string, sbKey: string, pass: string | null): Promise<{ ok: boolean; status: number; body: any }> {
  const key = Deno.env.get("AERODATABOX_RAPIDAPI_KEY");
  if (!key) return { ok: false, status: 0, body: null };
  if (await paused(sbUrl, sbKey)) return { ok: false, status: 503, body: null };
  if (!(await adbConsume(sbUrl, sbKey, pass))) return { ok: false, status: 429, body: null };
  // the Pro plan allows two requests a second
  const wait = adbLast + 550 - Date.now();
  if (wait > 0) await new Promise((r) => setTimeout(r, wait));
  adbLast = Date.now();
  const r = await fetch(`${ADB}${path}`, { headers: { "X-RapidAPI-Key": key, "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com" }, signal: AbortSignal.timeout(12_000) }).catch(() => null);
  if (!r || r.status === 429 || r.status >= 500) {
    await r?.body?.cancel().catch(() => null);
    await pause(sbUrl, sbKey, r?.status === 429 ? MIN : 10 * MIN);
    return { ok: false, status: r?.status ?? 503, body: null };
  }
  const text = await r.text();
  let body: any = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = null; }
  // 204 = nothing on that date
  return { ok: r.ok, status: r.status, body };
}
// "2026-12-20 07:00+00:00" (airport-local) → date and HH:MM
const adbLocal = (t: any): string | null => {
  const v = t?.scheduledTime?.local ?? t?.scheduledTimeLocal ?? null;
  return typeof v === "string" && v.length >= 16 ? v : null;
};
const adbNo = (n: unknown) => String(n ?? "").toUpperCase().replace(/\s+/g, "");

// One flight number on one date: { fromCode, toCode, departTime, arriveTime, airline, aircraft } or null
async function adbFlight(flight: string, date: string, sbUrl: string, sbKey: string, pass: string | null) {
  const r = await adbGet(`/flights/number/${flight}/${date}?dateLocalRole=Departure&withAircraftImage=false&withLocation=false`, sbUrl, sbKey, pass);
  if (!r.ok || !Array.isArray(r.body)) return { hit: null as any, status: r.status };
  const rows = r.body.filter((x: any) => adbLocal(x?.departure)?.slice(0, 10) === date && adbLocal(x?.arrival));
  const x = rows.find((y: any) => adbNo(y?.number) === flight && y?.codeshareStatus !== "IsCodeshared") ?? rows[0];
  if (!x) return { hit: null as any, status: r.status };
  const d = adbLocal(x.departure)!, a = adbLocal(x.arrival)!;
  // one number, two flights (QF1 is Sydney to Singapore, then Singapore to London): every leg, in order. Their dates are
  // each airport's own, so the second leg may leave the day after
  const own = r.body.filter((y: any) => adbNo(y?.number) === flight && y?.codeshareStatus !== "IsCodeshared" && adbLocal(y?.departure) && adbLocal(y?.arrival));
  const legs = own.length > 1
    ? own.map((y: any) => ({ fromCode: y.departure?.airport?.iata ?? null, toCode: y.arrival?.airport?.iata ?? null, date: adbLocal(y.departure)!.slice(0, 10), departTime: adbLocal(y.departure)!.slice(11, 16), arriveTime: adbLocal(y.arrival)!.slice(11, 16) }))
      .filter((y: any) => y.fromCode && y.toCode).sort((p: any, q: any) => `${p.date}${p.departTime}`.localeCompare(`${q.date}${q.departTime}`)).slice(0, 4)
    : undefined;
  return {
    status: r.status,
    hit: {
      ...(legs && legs.length > 1 ? { legs } : {}),
      fromCode: x.departure?.airport?.iata ?? null, toCode: x.arrival?.airport?.iata ?? null,
      departTime: d.slice(11, 16), arriveTime: a.slice(11, 16),
      airline: x.airline?.name ?? null, aircraft: x.aircraft?.model ?? null,
    },
  };
}

// Every flight from one airport to another leaving on one date (two 12-hour departure boards, the plan's limit)
async function adbRoute(from: string, to: string, date: string, sbUrl: string, sbKey: string, pass: string | null) {
  const out = new Map<string, any>();
  let status = 0, rows = 0;
  for (const [a, b] of [["00:00", "11:59"], ["12:00", "23:59"]]) {
    const r = await adbGet(`/flights/airports/iata/${from}/${date}T${a}/${date}T${b}?withLeg=true&direction=Departure&withCancelled=true&withCodeshared=false&withCargo=false&withPrivate=false&withLocation=false`, sbUrl, sbKey, pass);
    status = r.status;
    if (!r.ok) { if (r.status === 204) continue; return { flights: null as any[] | null, status, rows }; }
    const list: any[] = Array.isArray(r.body?.departures) ? r.body.departures : [];
    rows += list.length;
    for (const x of list) {
      const dep = x?.departure ?? x?.movement ?? null;
      const arr = x?.arrival ?? null;
      const dest = String(arr?.airport?.iata ?? x?.movement?.airport?.iata ?? "").toUpperCase();
      if (dest !== to || x?.codeshareStatus === "IsCodeshared" || x?.isCargo) continue;
      const no = adbNo(x?.number);
      const d = adbLocal(dep), aa = adbLocal(arr);
      if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(no) || !d || !aa || d.slice(0, 10) !== date) continue;
      const days = Math.round((Date.parse(aa.slice(0, 10)) - Date.parse(date)) / 86400000);
      out.set(no, { flight: no, airline: x?.airline?.name ?? null, departTime: d.slice(11, 16), arriveTime: aa.slice(11, 16), days: Number.isFinite(days) ? days : 0, aircraft: x?.aircraft?.model ?? null, cancelled: /cancel/i.test(String(x?.status ?? "")) || undefined });
    }
  }
  return { flights: [...out.values()].sort((p, q) => String(p.departTime).localeCompare(String(q.departTime))), status, rows };
}

// Usual times for a flight number, shared by everyone (row flight_date = 1970-01-01), refreshed every 60 days.
// A flight's times are only ever given as fact for the exact date they were seen on (Oliver 17 Dec 2026: BA612 showed
// 11:40, one sample day's time reused for every date). "byDate" keeps each date's times; a dated request (&date=) gets
// those, looks again when the flight is today or tomorrow, and otherwise gets the route with day: "unknown" and no
// times, so the app asks for the booking's times instead of guessing.
type DayTimes = { /** when the airline's timetable was asked */ at?: string; departTime: string; arriveTime: string; fromCode: string | null; toCode: string | null };
function forDate(payload: any, date: string | null): Response {
  const base = { ...payload, byDate: undefined, byDay: undefined, varies: undefined };
  // no date, no times: a time from another day must never be shown as this flight's
  if (!date) return json({ status: "schedule", ...base, departTime: null, arriveTime: null, day: "unknown" });
  const d: DayTimes | undefined = payload?.byDate?.[date];
  if (d) return json({ status: "schedule", ...base, ...d, day: "matched" });
  return json({ status: "schedule", ...base, departTime: null, arriveTime: null, day: "unknown" });
}
const soon = (date: string | null) => {
  if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
  const ms = Date.parse(`${date}T12:00:00Z`) - Date.now();
  return ms > -36 * HOUR && ms < 60 * HOUR;
};

async function schedule(flight: string, date: string | null, pass: string | null, again = false, site = false): Promise<Response> {
  if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight)) return json({ status: "bad_request" }, 400);
  const apiKey = Deno.env.get("AVIATIONSTACK_KEY") ?? "";
  const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });
  const c = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${flight}&flight_date=eq.1970-01-01&select=payload,fetched_at`);
  const cached = c.ok ? (await c.json())[0] : undefined;
  if (site) return cached?.payload ? forDate(cached.payload, date) : json({ status: "estimate", reason: "not_found" });
  // a found schedule is kept 60 days; "not found" only 6 hours (one bad answer must not hide a flight for two months)
  // look again when the flight is today or tomorrow and that date isn't known yet (at most every 3 hours)
  const needDate = Boolean(date && soon(date) && !cached?.payload?.byDate?.[date!] && (!cached || Date.now() - Date.parse(cached.fetched_at) > 3 * HOUR));
  // "Check my flights" in the app (Oliver, 26 Dec 2026): that day's timetable is asked again, at most every 12 hours for everyone
  const known = date ? cached?.payload?.byDate?.[date] : null;
  const recheck = again && !!date && !!known && !(known.at && Date.now() - Date.parse(known.at) < 12 * HOUR);
  const fresh = !needDate && cached && Date.now() - Date.parse(cached.fetched_at) < (cached.payload ? 60 * 24 : 6) * HOUR;
  if (fresh && !recheck && (!date || cached?.payload?.byDate?.[date])) {
    return cached.payload ? forDate(cached.payload, date) : json({ status: "estimate", reason: "not_found" });
  }
  // the exact date's timetable from AeroDataBox (any date up to a year ahead), kept under that date
  if (date && /^\d{4}-\d{2}-\d{2}$/.test(date) && (recheck || !cached?.payload?.byDate?.[date])) {
    const { hit } = await adbFlight(flight, date, sbUrl, sbKey, pass);
    if (hit) {
      const prev = cached?.payload ?? {};
      const byDate = { ...(prev.byDate ?? {}), [date]: { at: new Date().toISOString(), departTime: hit.departTime, arriveTime: hit.arriveTime, fromCode: hit.fromCode, toCode: hit.toCode, ...(hit.legs ? { legs: hit.legs } : {}) } };
      const payload = { ...prev, fromCode: hit.fromCode, toCode: hit.toCode, airline: hit.airline ?? prev.airline ?? null, aircraft: prev.aircraft ?? hit.aircraft ?? null, departTime: hit.departTime, arriveTime: hit.arriveTime, byDate };
      await rest(sbUrl, sbKey, "flight_status_cache", {
        method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
        body: JSON.stringify({ flight_iata: flight, flight_date: "1970-01-01", payload, lookups: 1, fetched_at: cached?.fetched_at ?? new Date().toISOString() }),
      });
      return forDate(payload, date);
    }
  }
  if (fresh) {
    return cached.payload ? forDate(cached.payload, date) : json({ status: "estimate", reason: "not_found" });
  }
  const quota = apiKey ? await consume(sbUrl, sbKey, pass) : null;
  if (!quota?.allowed) return cached?.payload ? forDate(cached.payload, date) : json({ status: "estimate", reason: "cap_reached" });
  const api = await fetch(`https://api.aviationstack.com/v1/flights?access_key=${encodeURIComponent(apiKey)}&flight_iata=${flight}&limit=100`);
  const body = api.ok ? await api.json() : null;
  const rows: any[] = Array.isArray(body?.data) ? body.data : [];
  const timed = rows.filter((x) => hm(x?.departure?.scheduled) && hm(x?.arrival?.scheduled));
  // the airline's own row first: a codeshare row (e.g. Qatar Airways selling BA800) gave the wrong airline (Oliver 10 Dec)
  const own = (x: any) => !x?.flight?.codeshared && String(x?.flight?.iata ?? "").toUpperCase() === flight;
  const sameCarrier = (x: any) => String(x?.airline?.iata ?? "").toUpperCase() === flight.slice(0, 2);
  const r = timed.find(own) ?? timed.find(sameCarrier) ?? timed[0] ?? null;
  const airline = r ? (sameCarrier(r) ? r.airline?.name : r.flight?.codeshared?.airline_name ?? r.airline?.name) ?? null : null;
  // the airline's own rows, each kept under its own date (never reused for another date)
  const mine = timed.filter(own).length ? timed.filter(own) : timed.filter(sameCarrier).length ? timed.filter(sameCarrier) : timed;
  const byDate: Record<string, DayTimes> = { ...(cached?.payload?.byDate ?? {}) };
  for (const x of mine) {
    const d = String(x.departure.scheduled).slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) continue;
    byDate[d] = { departTime: hm(x.departure.scheduled)!, arriveTime: hm(x.arrival.scheduled)!, fromCode: x.departure?.iata ?? null, toCode: x.arrival?.iata ?? null };
  }
  // drop dates more than 30 days old
  for (const d of Object.keys(byDate)) if (Date.parse(`${d}T00:00:00Z`) < Date.now() - 30 * 24 * HOUR) delete byDate[d];
  const payload = r
    ? { fromCode: r.departure?.iata ?? null, toCode: r.arrival?.iata ?? null, departTime: hm(r.departure.scheduled), arriveTime: hm(r.arrival.scheduled), airline, aircraft: r.aircraft?.iata ?? r.aircraft?.icao ?? null, byDate }
    : cached?.payload ?? null;
  // only remember a real answer: an API error (or error body) must not be stored as "not found"
  if (api.ok && !body?.error) {
    await rest(sbUrl, sbKey, "flight_status_cache", {
      method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
      body: JSON.stringify({ flight_iata: flight, flight_date: "1970-01-01", payload, lookups: 1, fetched_at: new Date().toISOString() }),
    });
  }
  return payload ? forDate(payload, date) : json({ status: "estimate", reason: api.ok && !body?.error ? "not_found" : "api_error" });
}

// Every flight on a route ON ONE DATE with that date's timetable (Oliver 17 Dec 2026: "No guesses ever. If we run
// out of lookups, then we have to say, sorry, we can't get the correct times"). Today and tomorrow come from the
// live flights list; dates 7+ days out from the future timetable; anything the data can't give says so (reason),
// and the app shows "check with your airline" instead of a time. Each answer is kept for that route and date only.
async function route(from: string, to: string, date: string | null, pass: string | null): Promise<Response> {
  if (!/^[A-Z]{3}$/.test(from) || !/^[A-Z]{3}$/.test(to) || from === to) return json({ status: "bad_request" }, 400);
  if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return json({ status: "estimate", reason: "need_date" });
  const apiKey = Deno.env.get("AVIATIONSTACK_KEY") ?? "";
  const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });
  const key = `R:${from}${to}`;
  const c = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${key}&flight_date=eq.${date}&select=payload,fetched_at`);
  const cached = c.ok ? (await c.json())[0] : undefined;
  const found = (p: any) => Array.isArray(p?.flights) && p.flights.length > 0;
  if (cached && found(cached.payload) && Date.now() - Date.parse(cached.fetched_at) < 12 * HOUR) {
    return json({ status: "route", ...cached.payload });
  }
  const daysOut = (Date.parse(`${date}T12:00:00Z`) - Date.now()) / (24 * HOUR);
  // flights already flown can be added too (Oliver 19 Dec, Tromsø: "I can't add a flight in the past"): up to a year back,
  // from AeroDataBox's history only (Aviationstack's live list holds yesterday and today, so it isn't asked)
  if (daysOut < -366) return json({ status: "estimate", reason: "past" });
  const past = daysOut < -1;
  // AeroDataBox: that date's departure boards at the first airport, filtered to the second
  const adb = await adbRoute(from, to, date, sbUrl, sbKey, pass);
  if (adb.flights && adb.flights.length) {
    const payload = { from, to, date, flights: adb.flights, source: "aerodatabox" };
    await rest(sbUrl, sbKey, "flight_status_cache", {
      method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
      body: JSON.stringify({ flight_iata: key, flight_date: date, payload, lookups: 2, fetched_at: new Date().toISOString() }),
    });
    return json({ status: "route", ...payload });
  }
  // the boards were read and hold no flight to that airport: say so (no Aviationstack call needed)
  if (adb.flights && adb.rows > 0) return json({ status: "estimate", reason: "not_found", seen: { rows: adb.rows, source: "aerodatabox" } });
  if (past) return json({ status: "estimate", reason: "past", code: adb.status });
  if (!apiKey) return json({ status: "estimate", reason: adb.status === 429 ? "cap_reached" : "api_error", code: adb.status });
  // today: the live list (it holds yesterday and today only); any later date: the future timetable
  const today = new Date().toISOString().slice(0, 10);
  const future = date > today;
  const call = async (url: string) => {
    const quota = await consume(sbUrl, sbKey, pass);
    if (!quota?.allowed) return { api: null as Response | null, body: { error: { code: "usage_limit_reached" } } as any };
    const api = await fetch(url);
    return { api, body: await api.json().catch(() => null) };
  };
  const base = `https://api.aviationstack.com/v1`;
  const k = `access_key=${encodeURIComponent(apiKey)}`;
  // the future timetable lists one airport's day, and the free plan allows one such call a minute: ask for the
  // arrival airport's arrivals (usually the shorter list). Flights not in it are left out, never guessed.
  const tries = future
    ? [`${base}/flightsFuture?${k}&iataCode=${to}&type=arrival&date=${date}`]
    : [`${base}/flights?${k}&dep_iata=${from}&arr_iata=${to}&limit=100`];
  let api: Response | null = null;
  let body: any = null;
  const all: any[] = [];
  for (const u of tries) {
    const side = u.includes("type=arrival") ? "arrival" : "departure";
    if (future && side === "departure" && all.some((x) => String(x?.departure?.iataCode ?? "").toUpperCase() === from)) break;
    const r = await call(u);
    api = r.api;
    body = r.body;
    if (!api || !api.ok || body?.error) break;
    const page: any[] = Array.isArray(body?.data) ? body.data : [];
    all.push(...page);
    // this side's day is complete when a page comes back short
    if (future && page.length < 100) {
      if (side === "arrival") { if (all.some((x) => String(x?.departure?.iataCode ?? "").toUpperCase() === from)) break; else continue; }
      break;
    }
    if (!future) break;
  }
  if (all.length) body = { data: all };
  const errCode = String(body?.error?.code ?? "");
  if (!all.length && errCode === "function_access_restricted" || errCode === "https_access_restricted") return json({ status: "estimate", reason: "plan" });
  if (!all.length && errCode === "usage_limit_reached" || (api?.status === 429 && !errCode)) return json({ status: "estimate", reason: "cap_reached", code: errCode || 429, msg: String(body?.error?.message ?? body?.message ?? "").slice(0, 200) });
  if (!all.length && errCode === "rate_limit_reached") return json({ status: "estimate", reason: "busy", code: errCode, msg: String(body?.error?.message ?? "").slice(0, 200) });
  if (!all.length && errCode && /date/i.test(errCode)) return json({ status: "estimate", reason: "not_yet", code: errCode });
  if (!all.length && (!api || !api.ok || body?.error)) return json({ status: "estimate", reason: "api_error", code: errCode || api?.status });
  const rows: any[] = Array.isArray(body?.data) ? body.data : [];
  const byFlight = new Map<string, any>();
  for (const x of rows) {
    let no: string, dep: string | null, arr: string | null, days = 0, airline: string | null, aircraft: string | null;
    if (future) {
      if (String(x?.arrival?.iataCode ?? "").toUpperCase() !== to || String(x?.departure?.iataCode ?? "").toUpperCase() !== from || x?.codeshared) continue;
      no = String(x?.flight?.iataNumber ?? "").toUpperCase();
      dep = /^\d{2}:\d{2}/.test(x?.departure?.scheduledTime ?? "") ? x.departure.scheduledTime.slice(0, 5) : null;
      arr = /^\d{2}:\d{2}/.test(x?.arrival?.scheduledTime ?? "") ? x.arrival.scheduledTime.slice(0, 5) : null;
      if (dep && arr && arr < dep) days = 1;
      airline = x?.airline?.name ?? null;
      aircraft = x?.aircraft?.modelCode ?? null;
    } else {
      // only this date's own flights, never another day's
      if (String(x?.departure?.scheduled ?? "").slice(0, 10) !== date || x?.flight?.codeshared) continue;
      no = String(x?.flight?.iata ?? "").toUpperCase();
      dep = hm(x?.departure?.scheduled);
      arr = hm(x?.arrival?.scheduled);
      const d = Math.round((Date.parse(String(x?.arrival?.scheduled).slice(0, 10)) - Date.parse(date)) / 86400000);
      days = Number.isFinite(d) ? d : 0;
      airline = x?.airline?.name ?? null;
      aircraft = x?.aircraft?.iata ?? x?.aircraft?.icao ?? null;
    }
    if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(no) || !dep || !arr) continue;
    byFlight.set(no, { flight: no, airline, departTime: dep, arriveTime: arr, days, aircraft });
  }
  const flights = [...byFlight.values()].sort((a, b) => String(a.departTime).localeCompare(String(b.departTime)));
  const payload = flights.length ? { from, to, date, flights } : null;
  // only a real list is kept; a miss is asked again next time
  if (payload) await rest(sbUrl, sbKey, "flight_status_cache", {
    method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
    body: JSON.stringify({ flight_iata: key, flight_date: date, payload, lookups: 1, fetched_at: new Date().toISOString() }),
  });
  // what the data held (counts and dates only), so a "not found" can be checked
  const seen = { rows: rows.length, dates: [...new Set(rows.map((x) => String(future ? date : x?.departure?.scheduled ?? "").slice(0, 10)))].slice(0, 8), to: [...new Set(rows.map((x) => String((future ? x?.arrival?.iataCode : x?.arrival?.iata) ?? "")))].slice(0, 12) };
  return flights.length ? json({ status: "route", from, to, date, flights }) : json({ status: "estimate", reason: "not_found", seen });
}

// ---- the plane itself, free (see 3b) ----
type Air = { to: string; at: number; asked: number; up: boolean; down: boolean; gateAt: number | null; /** about when it took off, when it was heard early enough to say */ off?: number | null; type: string | null; reg: string | null; /** known only by its other name, from what plane-position saved */ other?: boolean };
const placeFiles = new Map<string, Promise<any>>();
/** an airport's position and time zone, from the website's own list */
async function place(code: string | null | undefined): Promise<{ lat: number; lng: number; zone: string; city?: string } | null> {
  if (!code || !/^[A-Z]{3}$/.test(code)) return null;
  const k = code[0];
  if (!placeFiles.has(k)) placeFiles.set(k, fetch(`https://stayodds.com/assets/flight/airports/${k}.json`, { signal: AbortSignal.timeout(4000) }).then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status))))));
  try {
    const x = (await placeFiles.get(k)!)[code];
    return Array.isArray(x) ? { lat: x[0], lng: x[1], zone: x[4], city: x[5] } : null;
  } catch { placeFiles.delete(k); return null; }
}
const localMin = (v: string | null | undefined) => (v && v.length >= 16 ? Date.parse(`${v.slice(0, 16)}Z`) / MIN : null);
const lastAsked = new Map<string, number>();
/** how far out the landing time can be: five minutes, or 3% of the time left (the wind further on is not known) */
const give = (left: number) => Math.max(5 * MIN, left * 0.03);

/** what plane-position last heard of this flight, if it was since this one left and within the last hour */
async function lastHeard(flight: string, a: { lat: number; lng: number }, b: { lat: number; lng: number }, departUtc: number, arriveUtc: number): Promise<Plane | null> {
  const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, ""), sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  const id = [flight, ...[a.lat, a.lng, b.lat, b.lng].map((v) => v.toFixed(1))].join("|");
  const r = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${encodeURIComponent(`pos:${id}`)}&flight_date=eq.1970-01-01&select=payload`).catch(() => null);
  return r?.ok ? heardOf((await r.json())[0]?.payload, b, departUtc, arriveUtc, Date.now()) : null;
}

/** look for the plane when it is due another look: seldom far out, often near landing. Null: not heard, nothing changes */
async function lookUp(flight: string, date: string, from: string | null, to: string | null, departUtc: number, arriveUtc: number, had: Air | null, again = false): Promise<Air | null> {
  const now = Date.now();
  if (now < departUtc - 5 * MIN || had?.down || now > (isFinite(arriveUtc) ? arriveUtc : departUtc + 16 * HOUR) + 6 * HOUR) return had;
  const left = had?.gateAt ? had.gateAt - now : 0;
  const key = `${flight}|${date}|${from}|${to}`, every = again ? MIN : Math.min(20 * MIN, Math.max(4 * MIN, left / 8));
  if (now - Math.max(had?.asked ?? 0, lastAsked.get(key) ?? 0) < every) return had;
  if (lastAsked.size > 2000) lastAsked.clear();
  lastAsked.set(key, now);
  const [a, b] = await Promise.all([place(from), place(to)]);
  if (!a || !b) return had;
  try {
    // it can't have flown further than its own departure allows: yesterday's late plane, or another leg, is not this flight
    const ours = (x: Plane) => onRoute(x, a, b) && km(a, x) <= Math.max(0, (x.at - departUtc) / HOUR + 0.35) * 1080 + 30;
    // not on the air under its number: our own plane-position knows it by its other name (KL 1013 is KLM77C), and what it last heard is
    // saved. Read from there, so nobody is asked again (1 Jan 2027)
    const own = (await planesOf(flight, to ?? undefined).catch(() => [] as Plane[])).find(ours), other = !own;
    const p = own ?? await lastHeard(flight, a, b, departUtc, arriveUtc).then((x) => (x && ours(x) ? x : undefined));
    if (!p) return had;
    const near = km(p, b) < 10 && km(a, b) > 40;
    if (p.ground) return had?.up || near ? { ...(had ?? { up: true, gateAt: null, type: null, reg: null }), to: to!, at: p.at, asked: now, down: near, gateAt: near ? Math.min(had?.gateAt ?? Infinity, now) : had?.gateAt ?? null, type: p.type ?? had?.type ?? null, reg: p.reg ?? had?.reg ?? null, other } : had;
    let g = gateAt(p, b);
    // small wobbles are not news: a new time only when it moved by more than the sum can be out (see give)
    if (g != null && had?.gateAt && Math.abs(g - had.gateAt) < give(g - p.at)) g = had.gateAt;
    return { to: to!, at: p.at, asked: now, up: true, down: false, off: had?.off ?? tookOffAt(p, a), gateAt: g ?? had?.gateAt ?? null, type: p.type, reg: p.reg, other };
  } catch { return had; }
}
/** the flight's data with the plane's own news on top. The airline's data and the plane cross-check each other: what the
 * plane does wins for "in the air", the landing time and "landed"; gates, belts and a cancellation stay the airline's */
async function withAir(payload: any, air: Air | null, from: string | null, to: string | null, departUtc: number, arriveUtc: number): Promise<any> {
  if (!air) return payload;
  const [a, b] = await Promise.all([place(from), place(to)]);
  const out = structuredClone(payload ?? {
    flightStatus: null, aircraft: null,
    depart: { iata: from, terminal: null, gate: null, delay: null, scheduled: a ? clockAt(departUtc, a.zone) : null, estimated: null, actual: null, runway: null },
    arrive: { iata: to, terminal: null, gate: null, baggage: null, delay: null, scheduled: b && isFinite(arriveUtc) ? clockAt(arriveUtc, b.zone) : null, estimated: null },
  });
  out.air = air;
  out.aircraft = out.aircraft ?? air.type;
  if (!["landed", "diverted", "cancelled"].includes(out.flightStatus)) out.flightStatus = air.down ? "landed" : "active";
  if (air.gateAt && b && out.arrive) {
    const est = clockAt(air.gateAt, b.zone), sch = localMin(out.arrive.scheduled);
    const late = sch == null ? null : Math.round(localMin(est)! - sch);
    // more than a day out: these are not the same flight's times
    if (late == null || Math.abs(late) < 20 * 60) out.arrive = { ...out.arrive, ...(late != null && Math.abs(late) * MIN < give(air.gateAt - air.at) ? { estimated: out.arrive.scheduled, delay: 0 } : { estimated: est, delay: late }), by: "plane" };
  }
  return out;
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const u = new URL(req.url);
    const flight = (u.searchParams.get("flight") ?? "").toUpperCase().replace(/\s+/g, "");
    const pass = req.headers.get("x-stayodds-pass");
    // the website never spends a paid lookup (Oliver, 26 Dec 2026: "through the website, I don't want any paid searches"): it
    // gets what the app has already found out, and the plane itself, which is free. A browser always says which site it is
    // on (Origin); the app never does. So pages kept from before this rule are covered as well.
    const site = !!req.headers.get("origin") || u.searchParams.get("free") === "1";
    // how far through the month's paid looks we are, in steps only (50, 75, 90, 100), for the warning that goes to Oliver
    if (u.searchParams.get("mode") === "budget") {
      const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, ""), sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
      const n = await used(sbUrl, sbKey), cap = adbCap();
      return json({ status: "budget", month: new Date().toISOString().slice(0, 7), step: step(n, cap), plan: cap, saving: saving(n, cap), paused: await paused(sbUrl, sbKey) });
    }
    // one address can't spend everybody's month; our own push sender, which asks for every phone, says who it is
    const own0 = await passOk(req.headers.get("x-stayodds-own"));
    const who = own0 ? null : (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim() || null;
    if (u.searchParams.get("mode") === "schedule") return await schedule(flight, u.searchParams.get("date"), pass, u.searchParams.get("fresh") === "1", site);
    if (u.searchParams.get("mode") === "route") {
      if (site) return json({ status: "estimate", reason: "app_only" });
      return await route((u.searchParams.get("from") ?? "").toUpperCase(), (u.searchParams.get("to") ?? "").toUpperCase(), u.searchParams.get("date"), pass);
    }
    const date = u.searchParams.get("date") ?? "";            // local departure date YYYY-MM-DD
    const departUtc = Date.parse(u.searchParams.get("departUtc") ?? "");
    if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || !isFinite(departUtc)) {
      return json({ status: "bad_request" }, 400);
    }

    const now = Date.now();
    const toGo = departUtc - now;
    if (toGo > 8 * HOUR) return json({ status: "estimate", reason: "too_early", opensAt: new Date(departUtc - 8 * HOUR).toISOString() });
    // Four looks per flight (Oliver 11 Dec, happy to use more calls): A 8 h-2 h (times, terminal, any delay),
    // B 2 h-60 min (fresh delay), C last 60 min (the gate), D 15-90 min after the timetable departure (took off,
    // actual departure, new landing estimate). Each window answers once for every device.
    // E: from 5 min after landing to 1 h after (baggage belt, arrival terminal), when the app sends arriveUtc
    const arriveUtc = Date.parse(u.searchParams.get("arriveUtc") ?? "");
    const toLand = isFinite(arriveUtc) ? arriveUtc - now : NaN;
    // (1 Jan 2027: from 5 minutes after landing. Belts come later than that one look did, and a belt nobody had yet was never asked for again)
    let inE = belts(toLand), nearE = soonDown(toLand);
    // M: halfway through the flight (40-60% of the way), still on time or late? (Oliver 11 Dec)
    const span = isFinite(arriveUtc) ? Math.max(1, arriveUtc - departUtc) : NaN;
    const flown = isFinite(span) ? (now - departUtc) / span : NaN;
    const inM = !inE && !nearE && isFinite(flown) && flown >= 0.4 && flown <= 0.6;
    const apiKey = Deno.env.get("AVIATIONSTACK_KEY");
    const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
    const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
    if (!sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });

    // Shared cache: reuse anything fetched inside the current window.
    const cacheRes = await rest(sbUrl, sbKey,
      `flight_status_cache?flight_iata=eq.${flight}&flight_date=eq.${date}&select=payload,lookups,fetched_at`);
    let cached = cacheRes.ok ? (await cacheRes.json())[0] : undefined;
    // one number can be two flights in a day (QF1 is Sydney to Singapore, then Singapore to London). The saved answer was
    // whichever leg was asked first, so London was given Singapore's landing time (28 Dec 2026). An app that says where it
    // leaves from gets its own leg, kept in a row of its own when the shared one is about the other
    const iata3 = (v: unknown) => (/^[A-Z]{3}$/.test(String(v ?? "").toUpperCase()) ? String(v).toUpperCase() : null);
    const leaves = iata3(u.searchParams.get("from"));
    let row = flight;
    if (leaves && cached?.payload?.depart?.iata && iata3(cached.payload.depart.iata) !== leaves) {
      row = `${flight}:${leaves}`;
      const mine = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${row}&flight_date=eq.${date}&select=payload,lookups,fetched_at`);
      cached = mine.ok ? (await mine.json())[0] : undefined;
    }
    // somebody pressed "Check again": one paid look outside the usual times, at most twice for a flight and never within
    // 30 minutes of the last one
    const again = u.searchParams.get("fresh") === "1";
    const checks = Number(cached?.payload?.checks ?? 0);
    const extra = again && checks < 2 && toGo > -20 * HOUR && !(cached && now - Date.parse(cached.fetched_at) < 30 * MIN);
    // free first: the plane itself
    const code = (v: unknown) => (/^[A-Z]{3}$/.test(String(v ?? "").toUpperCase()) ? String(v).toUpperCase() : null);
    let from = code(cached?.payload?.depart?.iata) ?? code(u.searchParams.get("from")), to = code(cached?.payload?.arrive?.iata) ?? code(u.searchParams.get("to"));
    const before: Air | null = cached?.payload?.air?.to === to ? cached.payload.air : null;
    // the airline's own data only: what the plane says is kept beside it and put on top in the answer, never saved into it
    // (times typed in by one person must not become everybody's timetable)
    const real = cached?.payload?.depart ? cached.payload : null;
    const sure = !!(from && to);
    if (!sure) {
      const r = await routeOf(flight).catch(() => null);
      if (r) { from = from ?? r.from.code; to = to ?? r.to.code; }
    }
    const air = toGo <= 5 * MIN ? await lookUp(flight, date, from, to, departUtc, arriveUtc, before, again) : null;
    if (air && air !== before) {
      const payload = { ...(cached?.payload ?? {}), air };
      // fetched_at stays the last PAID look: the windows below go by it
      await rest(sbUrl, sbKey, "flight_status_cache", {
        method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
        body: JSON.stringify({ flight_iata: row, flight_date: date, payload, lookups: cached?.lookups ?? 0, fetched_at: cached?.fetched_at ?? new Date(departUtc - 9 * HOUR).toISOString() }),
      });
      cached = { ...(cached ?? { lookups: 0, fetched_at: new Date(departUtc - 9 * HOUR).toISOString() }), payload };
    }
    // Air France and KLM about their own flights: their answer stands alone, so the airports are only asked without it
    const own = await airlineSays(flight, from, to, departUtc, async (c) => (await place(c))?.zone);
    // what the airports at either end say themselves
    const left = !!(air ?? before)?.up;
    const [saysD, saysA, all] = await Promise.all([
      own ? own.d : airportSays(from, flight, "D", departUtc), own ? own.a : airportSays(to, flight, "A", arriveUtc),
      sure && toGo < 4 * HOUR && toGo > -20 * HOUR && !(air ?? before)?.down ? holds(from, to) : [],
    ]);
    // once it has left, only what waits at the other end can still matter
    const gone = left || !!saysD?.done || !!real?.depart?.runway, held = all.filter((h) => !gone || (h.code === to && (h.kind === "land" || h.kind === "closed")));
    const send = (body: Record<string, unknown>, status = 200) => json(held.length ? { ...body, holds: held } : body, status);
    if (own) {
      const told = withAirports(null, own.d, own.a, from, to, departUtc), plane = air ?? before;
      if (own.diverted) { told.flightStatus = "diverted"; const z = own.divertedTo ? await place(own.divertedTo) : null; if (own.divertedTo) Object.assign(told, { divertedTo: own.divertedTo, ...(z?.city ? { divertedCity: z.city } : {}) }); }
      if (own.off) told.depart.runway = own.off;
      // where the plane is, seen by receivers on the ground, is its own thing beside the airline's words. Not put in the shared table, and nothing is spent
      return send({ status: "live", ...told, aircraft: own.aircraft, ...(plane ? { air: plane } : {}), fetchedAt: new Date().toISOString() });
    }
    const answer = withAirports(await withAir(real, air ?? before, from, to, departUtc, arriveUtc), saysD, saysA, from, to, departUtc);
    const asOf = air ? new Date(air.at).toISOString() : cached?.fetched_at;
    if (site) return answer ? send({ status: "live", ...answer, fetchedAt: asOf }) : send({ status: "estimate", reason: "not_found" });
    // one belt look for a flight, not one at the timetable landing and another when it is really there: had it been paid for already?
    let landing = arriveUtc;
    const spent = !!cached && isFinite(arriveUtc) && Date.parse(cached.fetched_at) >= arriveUtc + 5 * MIN;
    if (air?.up) {
      // the belt is worth one paid look, from 5 min after the plane is really there (a late flight used to spend it early)
      const gate = air.gateAt ?? (isFinite(arriveUtc) ? arriveUtc : NaN);
      landing = gate;
      // heard just now and too far out to say when it lands: it is not landing, whatever the timetable says
      const far = air.gateAt == null && !air.down && now - air.at < 30 * MIN;
      inE = !far && !spent && belts(gate - now); nearE = !far && soonDown(gate - now);
      // it left late and the airline's data hasn't said so: one paid look for the real departure time (an on-time flight
      // never needs it, and it is never guessed from the plane)
      const late = !air.other && air.off != null && air.off > departUtc + 35 * MIN && toGo > -3 * HOUR && !real?.depart?.actual && !saysD?.done && !(Number(real?.depart?.delay) >= 5);
      if (!inE && (!late || nearE) && !extra) return send({ status: "live", ...answer, fetchedAt: asOf });
    } else {
      // the airline has said it lands later than the timetable: the belt look waits for that
      const [sch, est] = [localMin(real?.arrive?.scheduled), localMin(real?.arrive?.estimated)];
      const by = Math.max(0, sch != null && est != null ? est - sch : 0, Number(real?.arrive?.delay) || 0, Number(real?.depart?.delay) || 0);
      if (by >= 15 && by < 16 * 60 && isFinite(arriveUtc) && toLand <= 10 * MIN) {
        landing = arriveUtc + by * MIN;
        inE = belts(landing - now) && !spent; nearE = landing - now > -5 * MIN;
      }
    }
    // a cancelled flight has no belt
    if (inE && real?.flightStatus === "cancelled" && !extra) return send({ status: "live", ...answer, fetchedAt: asOf });
    // about to land, or just down: the one look for the belt comes in a few minutes, so nothing is paid for until then
    if (nearE && !inE && !extra) return answer ? send({ status: "live", ...answer, fetchedAt: saysD || saysA ? new Date().toISOString() : asOf }) : send({ status: "estimate", reason: "not_found" });
    // (an airport that has just spoken is always passed on: a delay of hours, a cancellation and a late flight's belt were dropped here)
    if (!inE && !inM && !air?.up && !extra && toGo <= -90 * MIN) return air || saysD || saysA ? send({ status: "live", ...answer, fetchedAt: saysD || saysA ? new Date().toISOString() : asOf }) : send({ status: "estimate", reason: "departed" });
    if (!apiKey) return send({ status: "estimate", reason: "not_configured" });
    // H: from the timetable departure until 15 min after it, still at the gate or taxiing. It used to answer
    // nothing here, so a delay announced after the last pre-departure look never showed (Oliver 18 Dec, BA612).
    // Gate looks moved earlier (Oliver 13 Dec, at Keflavik with no gate 90 min out): B 2 h-90 min, C 90-45 min (the gate),
    // G last 45 min: a second gate look, only when the C answer had no gate yet.
    const window = inE ? "E" : inM && !air?.up ? "M" : toGo > 2 * HOUR ? "A" : toGo > 90 * MIN ? "B" : toGo > 45 * MIN ? "C" : toGo > 0 ? "G" : toGo > -15 * MIN ? "H" : "D";
    const windowStart = {
      A: departUtc - 8 * HOUR, B: departUtc - 2 * HOUR, C: departUtc - 90 * MIN, G: departUtc - 45 * MIN, H: departUtc, D: departUtc + 15 * MIN,
      M: departUtc + 0.4 * (isFinite(span) ? span : 0), E: (isFinite(landing) ? landing : departUtc) + 5 * MIN,
    }[window];

    // the airport itself has told us, fresher than a paid look could: nothing is spent. Hamburg and Tel Aviv have no gates or belts, so there the looks go on
    const told0 = window === "E" || window === "M" ? saysA : window !== "A" ? saysD : null;
    if (answer && told0 && !told0.thin) return send({ status: "live", ...answer, fetchedAt: new Date().toISOString() });

    // G: if the gate is already known, the earlier answer stands (no new call)
    const gateKnown = !!cached?.payload?.depart?.gate;
    // G with no gate yet: look again every 15 min until departure (Oliver 18 Dec, BA612: boarded with "Gate TBC"
    // because G looked once at 44 min out, before Heathrow had published it, and never again)
    // the less there is left, the fewer paid looks; the free ones above carry on as always
    const level = saving(await used(sbUrl, sbKey), adbCap()), every = againAfter(level);
    const gRetry = (window === "G" && gateKnown && !!cached && toGo <= 25 * MIN && Date.parse(cached.fetched_at) < departUtc - 25 * MIN) // the gate can change: one more look
      || (window === "G" && !gateKnown && cached && now - Date.parse(cached.fetched_at) >= every)
      // at or past the timetable departure with no take-off yet (a delay): look again every 15 min until it leaves
      || ((window === "H" || window === "D") && cached && !cached.payload?.depart?.runway && cached.payload?.flightStatus !== "active" && !air?.up && now - Date.parse(cached.fetched_at) >= every);
    if (cached && !gRetry && !extra && (Date.parse(cached.fetched_at) >= windowStart || (window === "G" && gateKnown))) {
      return answer
        ? send({ status: "live", ...answer, fetchedAt: asOf })
        : send({ status: "estimate", reason: "not_found" });
    }
    if (cached && cached.lookups >= 12) {
      return answer ? send({ status: "live", ...answer, fetchedAt: asOf }) : send({ status: "estimate", reason: "not_found" });
    }

    if ((!worthIt(window, level) && !(extra && level < 2)) || tooMany(who)) {
      return answer ? send({ status: "live", ...answer, fetchedAt: asOf }) : send({ status: "estimate", reason: "cap_reached" });
    }

    const rawCap = Number(Deno.env.get("AVIATIONSTACK_MONTHLY_CAP") ?? "90");
    const cap = Number.isFinite(rawCap) ? Math.min(Math.max(Math.floor(rawCap), 0), 1_000_000) : 90;
    const q = await rest(sbUrl, sbKey, "rpc/try_consume_monthly_quota", {
      method: "POST", body: JSON.stringify({ p_service: SERVICE, p_monthly_cap: await capFor(cap, pass, 95) }),
    });
    const quota = q.ok ? (await q.json())[0] : null;
    // Aviationstack used up for the month: AeroDataBox is asked instead, before departure, in the air and for the belt
    const near = window === "C" || window === "G" || window === "H" || window === "D";
    if (!quota?.allowed && !Deno.env.get("AERODATABOX_RAPIDAPI_KEY")) {
      return answer
        ? send({ status: "live", ...answer, fetchedAt: asOf })
        : send({ status: "estimate", reason: "cap_reached" });
    }

    const api = quota?.allowed ? await fetch(`https://api.aviationstack.com/v1/flights?access_key=${encodeURIComponent(apiKey)}&flight_iata=${flight}&limit=10`).catch(() => null) : null;
    const body = api?.ok ? await api.json() : null;
    const rows: any[] = Array.isArray(body?.data) ? body.data : [];
    // the leg that was asked for, by the date it leaves its own airport; never another leg's times
    const match = (leaves
      ? rows.find((r) => iata3(r?.departure?.iata) === leaves && String(r?.departure?.scheduled ?? r?.flight_date ?? "").slice(0, 10) === date)
      : rows.find((r) => r?.flight_date === date)) ?? null;
    let payload: any = match ? normalise(match) : null;
    // Near departure AeroDataBox is asked as well (its free feed often has the airport's gate first). One call, 2 units. It
    // also stands alone when Aviationstack has nothing (Oliver, 26 Dec 2026: Iceland and Norway were flown with no gate; its
    // gate used to be thrown away then).
    let second = false;
    if (!quota?.allowed || (near && (!payload || !payload.depart?.gate || !payload.depart?.runway))) {
      try {
        const r = await adbGet(`/flights/number/${flight}/${date}?dateLocalRole=Departure&withAircraftImage=false&withLocation=false`, sbUrl, sbKey, pass);
        second = r.ok;
        const rowsA: any[] = r.ok && Array.isArray(r.body) ? r.body : [];
        const own = rowsA.find((y: any) => adbLocal(y?.departure)?.slice(0, 10) === date && adbNo(y?.number) === flight && (!leaves || iata3(y?.departure?.airport?.iata) === leaves));
        const x = own ?? (leaves ? null : rowsA[0]);
        const at = (t: any) => (typeof t?.local === "string" && t.local.length >= 16 ? t.local.slice(0, 16).replace(" ", "T") : null);
        if (!payload && own) {
          const d = own.departure ?? {}, a = own.arrival ?? {};
          payload = real ? { ...real, depart: { ...real.depart }, arrive: { ...real.arrive } } : {
            flightStatus: "scheduled", aircraft: null,
            depart: { iata: d.airport?.iata ?? null, terminal: null, gate: null, delay: null, scheduled: at(d.scheduledTime), estimated: null, actual: null, runway: null },
            arrive: { iata: a.airport?.iata ?? null, terminal: a.terminal ?? null, gate: a.gate ?? null, baggage: a.baggageBelt ?? null, delay: null, scheduled: at(a.scheduledTime), estimated: null },
          };
          payload.depart.gate = null; // what it says now is put in below
        }
        const gate = x?.departure?.gate ?? null, term = x?.departure?.terminal ?? null;
        if (payload && x) {
          // the two can differ for a while when a gate changes: the one that has just changed is right
          const mine = payload.depart?.gate ?? null, had = real?.depart?.gates ?? {}, old = real?.depart?.gate ?? null;
          const newA = !!mine && mine !== had.a, newB = !!gate && gate !== had.b;
          const best = mine && gate && mine !== gate ? (newB && !newA ? gate : newA ? mine : old ?? mine) : mine ?? gate ?? old;
          payload.depart = { ...(payload.depart ?? {}), gate: best, gates: { a: mine ?? had.a ?? null, b: gate ?? had.b ?? null }, terminal: payload.depart?.terminal ?? term };
          if (!payload.reg) payload.reg = regOf(x?.aircraft?.reg);
          if (x?.arrival?.gate && payload.arrive && !payload.arrive.gate) payload.arrive.gate = x.arrival.gate;
          // the only one asked: what it says of the arrival and of the flight itself counts too
          if (own && !quota?.allowed) {
            const said = ({ EnRoute: "active", Departed: "active", Approaching: "active", Arrived: "landed", Canceled: "cancelled", Diverted: "diverted" } as Record<string, string>)[String(own.status)];
            if (said) payload.flightStatus = said;
            const lands = at(own.arrival?.revisedTime) ?? at(own.arrival?.predictedTime);
            payload.arrive = { ...(payload.arrive ?? {}), baggage: own.arrival?.baggageBelt ?? payload.arrive?.baggage ?? null, terminal: own.arrival?.terminal ?? payload.arrive?.terminal ?? null, estimated: lands ?? payload.arrive?.estimated ?? null };
          }
          // a new departure time from AeroDataBox when Aviationstack still says on time
          const sch = Date.parse(x?.departure?.scheduledTime?.utc ?? "");
          const rev = Date.parse(x?.departure?.revisedTime?.utc ?? x?.departure?.runwayTime?.utc ?? "");
          const rw = at(x?.departure?.runwayTime);
          if (rw && !payload.depart?.runway) payload.depart = { ...payload.depart, runway: rw };
          if (isFinite(sch) && isFinite(rev) && !payload.depart?.actual) {
            const late = Math.round((rev - sch) / MIN);
            if (late >= 5 && !(Number(payload.depart?.delay) >= late)) {
              const est = at(x?.departure?.revisedTime);
              payload.depart = { ...payload.depart, delay: late, ...(est ? { estimated: est } : {}) };
              const aEst = at(x?.arrival?.revisedTime);
              if (payload.arrive && aEst) payload.arrive = { ...payload.arrive, estimated: aEst, delay: payload.arrive.delay ?? late };
            }
          }
        }
      } catch { /* the Aviationstack answer stands */ }
    }
    // a gate once known is kept when a later answer leaves it out
    if (payload?.depart && !payload.depart.gate && real?.depart?.gate) payload.depart = { ...payload.depart, gate: real.depart.gate, gates: real.depart.gates };
    if (payload && !payload.reg && real?.reg) payload.reg = real.reg;
    // neither could be asked (both used up): nothing is saved as a look
    if (!api && !second) return answer ? send({ status: "live", ...answer, fetchedAt: asOf }) : send({ status: "estimate", reason: "cap_reached" });
    const fetchedAt = new Date().toISOString();
    // nothing found this time: keep what was known
    payload = payload ?? real;
    const told = withAirports(await withAir(payload, air, from, to, departUtc, arriveUtc), saysD, saysA, from, to, departUtc);

    await rest(sbUrl, sbKey, "flight_status_cache", {
      method: "POST",
      headers: { Prefer: "resolution=merge-duplicates" },
      body: JSON.stringify({ flight_iata: row, flight_date: date, payload: air || checks || extra ? { ...(payload ?? {}), ...(air ? { air } : {}), ...(checks || extra ? { checks: checks + (extra ? 1 : 0) } : {}) } : payload, lookups: (cached?.lookups ?? 0) + 1, fetched_at: fetchedAt }),
    });

    return told
      ? send({ status: "live", ...told, fetchedAt, used: quota?.current_count, cap })
      : send({ status: "estimate", reason: api?.ok || second ? "not_found" : "api_error" });
  } catch (e) {
    return json({ status: "estimate", reason: "error", detail: String(e).slice(0, 200) });
  }
});
