// Supabase Edge Function: flight-status
// Day-of-flight status (gate, terminal, delay, estimated times) from Aviationstack's FREE plan.
// Guardrails (free plan = 100 requests a month, personal use):
//   1. Only answers from 8 h before departure until 90 min after the timetable departure.
//   2. At most 6 paid lookups per flight per day, shared by every device through flight_status_cache:
//        A 8 h → 2 h before, B 2 h → 90 min, C 90 → 45 min (gate), G last 45 min (gate again if still unknown), D 15–90 min after departure (in the air), M halfway through the flight, E 10 min before to 1 h after landing (belt).
//   3. Atomic monthly cap via try_consume_monthly_quota (AVIATIONSTACK_MONTHLY_CAP, default 90).
//   4. No key / cap reached / outside window → { status: "estimate" } and the app keeps its free estimate.
//   5. ?mode=schedule&flight=TG917 (asked only when someone types a flight number into a trip): the usual
//      departure/arrival times, cached for everyone for 60 days, so each flight number costs ~1 request.
//   6. ?mode=route&from=LHR&to=BKK (asked when someone types both airports of a flight leg): every flight on that
//      route with its usual times, so you pick one instead of guessing (Oliver 15 Dec 2026). One request per route,
//      cached for everyone for 60 days; each flight found is saved as its schedule too, so picking it costs nothing.
// Secret (added by Oliver in Supabase → Edge Functions → Secrets): AVIATIONSTACK_KEY

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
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

function normalise(f: any) {
  const d = f?.departure ?? {}, a = f?.arrival ?? {};
  return {
    flightStatus: f?.flight_status ?? null,
    // aircraft type when Aviationstack knows it (e.g. "B789", "A359"); the app shows it with the maker's logo
    aircraft: f?.aircraft?.iata ?? f?.aircraft?.icao ?? null,
    depart: {
      iata: d.iata ?? null, terminal: d.terminal ?? null, gate: d.gate ?? null,
      delay: typeof d.delay === "number" ? d.delay : null,
      scheduled: local(d.scheduled), estimated: local(d.estimated), actual: local(d.actual),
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

async function consume(sbUrl: string, sbKey: string): Promise<{ allowed: boolean; current_count: number } | null> {
  const rawCap = Number(Deno.env.get("AVIATIONSTACK_MONTHLY_CAP") ?? "90");
  const cap = Number.isFinite(rawCap) ? Math.min(Math.max(Math.floor(rawCap), 0), 95) : 90;
  const q = await rest(sbUrl, sbKey, "rpc/try_consume_monthly_quota", {
    method: "POST", body: JSON.stringify({ p_service: SERVICE, p_monthly_cap: cap }),
  });
  return q.ok ? (await q.json())[0] : null;
}

// Usual times for a flight number, shared by everyone (row flight_date = 1970-01-01), refreshed every 60 days.
// A flight's times are only ever given as fact for the exact date they were seen on (Oliver 17 Dec 2026: BA612 showed
// 11:40, one sample day's time reused for every date). "byDate" keeps each date's times; a dated request (&date=) gets
// those, looks again when the flight is today or tomorrow, and otherwise gets the route with day: "unknown" and no
// times, so the app asks for the booking's times instead of guessing.
type DayTimes = { departTime: string; arriveTime: string; fromCode: string | null; toCode: string | null };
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

async function schedule(flight: string, date: string | null = null): Promise<Response> {
  if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight)) return json({ status: "bad_request" }, 400);
  const apiKey = Deno.env.get("AVIATIONSTACK_KEY");
  const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!apiKey || !sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });
  const c = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${flight}&flight_date=eq.1970-01-01&select=payload,fetched_at`);
  const cached = c.ok ? (await c.json())[0] : undefined;
  // a found schedule is kept 60 days; "not found" only 6 hours (one bad answer must not hide a flight for two months)
  // look again when the flight is today or tomorrow and that date isn't known yet (at most every 3 hours)
  const needDate = Boolean(date && soon(date) && !cached?.payload?.byDate?.[date!] && (!cached || Date.now() - Date.parse(cached.fetched_at) > 3 * HOUR));
  const fresh = !needDate && cached && Date.now() - Date.parse(cached.fetched_at) < (cached.payload ? 60 * 24 : 6) * HOUR;
  if (fresh) {
    return cached.payload ? forDate(cached.payload, date) : json({ status: "estimate", reason: "not_found" });
  }
  const quota = await consume(sbUrl, sbKey);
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

// Every flight on a route with its usual local times, shared by everyone (row flight_iata = "LHRBKK", flight_date =
// 1970-01-02), refreshed every 60 days. Each operating flight is also stored as its own schedule (1970-01-01 row).
async function route(from: string, to: string): Promise<Response> {
  if (!/^[A-Z]{3}$/.test(from) || !/^[A-Z]{3}$/.test(to) || from === to) return json({ status: "bad_request" }, 400);
  const apiKey = Deno.env.get("AVIATIONSTACK_KEY");
  const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!apiKey || !sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });
  const key = `${from}${to}`;
  const c = await rest(sbUrl, sbKey, `flight_status_cache?flight_iata=eq.${key}&flight_date=eq.1970-01-02&select=payload,fetched_at`);
  const cached = c.ok ? (await c.json())[0] : undefined;
  const found = (p: any) => Array.isArray(p?.flights) && p.flights.length > 0;
  if (cached && Date.now() - Date.parse(cached.fetched_at) < (found(cached.payload) ? 60 * 24 : 6) * HOUR) {
    return found(cached.payload) ? json({ status: "route", ...cached.payload }) : json({ status: "estimate", reason: "not_found" });
  }
  const quota = await consume(sbUrl, sbKey);
  if (!quota?.allowed) return found(cached?.payload) ? json({ status: "route", ...cached.payload }) : json({ status: "estimate", reason: "cap_reached" });
  const api = await fetch(`https://api.aviationstack.com/v1/flights?access_key=${encodeURIComponent(apiKey)}&dep_iata=${from}&arr_iata=${to}&limit=100`);
  const body = api.ok ? await api.json() : null;
  const rows: any[] = Array.isArray(body?.data) ? body.data : [];
  // one entry per real (operating) flight: codeshare rows (the same plane sold by partners) point at the operator
  const byFlight = new Map<string, any>();
  for (const x of rows) {
    const dep = x?.departure?.scheduled, arr = x?.arrival?.scheduled;
    if (!hm(dep) || !hm(arr)) continue;
    const cs = x?.flight?.codeshared;
    const no = String((cs ? cs.flight_iata : x?.flight?.iata) ?? "").toUpperCase();
    if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(no)) continue;
    const prev = byFlight.get(no);
    if (prev && !prev.codeshare) continue;
    const days = Math.round((Date.parse(String(arr).slice(0, 10)) - Date.parse(String(dep).slice(0, 10))) / 86400000);
    byFlight.set(no, {
      flight: no,
      airline: (cs ? cs.airline_name : x?.airline?.name) ?? null,
      departTime: hm(dep),
      arriveTime: hm(arr),
      days: Number.isFinite(days) ? days : 0,
      aircraft: x?.aircraft?.iata ?? x?.aircraft?.icao ?? null,
      codeshare: Boolean(cs),
    });
  }
  const flights = [...byFlight.values()]
    .sort((a, b) => String(a.departTime).localeCompare(String(b.departTime)))
    .map(({ codeshare: _c, ...f }) => f);
  const payload = { from, to, flights };
  if (api.ok && !body?.error) {
    const now = new Date().toISOString();
    const save = [{ flight_iata: key, flight_date: "1970-01-02", payload, lookups: 1, fetched_at: now }].concat(
      flights.map((f) => ({
        flight_iata: f.flight, flight_date: "1970-01-01", lookups: 1, fetched_at: now,
        payload: { fromCode: from, toCode: to, departTime: f.departTime, arriveTime: f.arriveTime, airline: f.airline, aircraft: f.aircraft },
      })) as any[],
    );
    await rest(sbUrl, sbKey, "flight_status_cache", {
      method: "POST", headers: { Prefer: "resolution=merge-duplicates" }, body: JSON.stringify(save),
    });
  }
  return flights.length ? json({ status: "route", ...payload }) : json({ status: "estimate", reason: api.ok && !body?.error ? "not_found" : "api_error" });
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const u = new URL(req.url);
    const flight = (u.searchParams.get("flight") ?? "").toUpperCase().replace(/\s+/g, "");
    if (u.searchParams.get("mode") === "schedule") return await schedule(flight, u.searchParams.get("date"));
    if (u.searchParams.get("mode") === "route") {
      return await route((u.searchParams.get("from") ?? "").toUpperCase(), (u.searchParams.get("to") ?? "").toUpperCase());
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
    // E: from 10 min before landing to 1 h after (baggage belt, arrival terminal), when the app sends arriveUtc
    const arriveUtc = Date.parse(u.searchParams.get("arriveUtc") ?? "");
    const toLand = isFinite(arriveUtc) ? arriveUtc - now : NaN;
    const inE = isFinite(toLand) && toLand <= 10 * MIN && toLand > -60 * MIN;
    // M: halfway through the flight (40-60% of the way), still on time or late? (Oliver 11 Dec)
    const span = isFinite(arriveUtc) ? Math.max(1, arriveUtc - departUtc) : NaN;
    const flown = isFinite(span) ? (now - departUtc) / span : NaN;
    const inM = !inE && isFinite(flown) && flown >= 0.4 && flown <= 0.6;
    if (!inE && !inM && toGo <= -90 * MIN) return json({ status: "estimate", reason: "departed" });
    if (!inE && !inM && toGo <= 0 && toGo > -15 * MIN) return json({ status: "estimate", reason: "taxiing" });
    // Gate looks moved earlier (Oliver 13 Dec, at Keflavik with no gate 90 min out): B 2 h-90 min, C 90-45 min (the gate),
    // G last 45 min: a second gate look, only when the C answer had no gate yet.
    const window = inE ? "E" : inM ? "M" : toGo > 2 * HOUR ? "A" : toGo > 90 * MIN ? "B" : toGo > 45 * MIN ? "C" : toGo > 0 ? "G" : "D";
    const windowStart = {
      A: departUtc - 8 * HOUR, B: departUtc - 2 * HOUR, C: departUtc - 90 * MIN, G: departUtc - 45 * MIN, D: departUtc + 15 * MIN,
      M: departUtc + 0.4 * (isFinite(span) ? span : 0), E: (isFinite(arriveUtc) ? arriveUtc : departUtc) - 10 * MIN,
    }[window];

    const apiKey = Deno.env.get("AVIATIONSTACK_KEY");
    const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
    const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
    if (!apiKey || !sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });

    // Shared cache: reuse anything fetched inside the current window.
    const cacheRes = await rest(sbUrl, sbKey,
      `flight_status_cache?flight_iata=eq.${flight}&flight_date=eq.${date}&select=payload,lookups,fetched_at`);
    const cached = cacheRes.ok ? (await cacheRes.json())[0] : undefined;
    // G: if the gate is already known, the earlier answer stands (no new call)
    const gateKnown = !!cached?.payload?.depart?.gate;
    if (cached && (Date.parse(cached.fetched_at) >= windowStart || (window === "G" && gateKnown))) {
      return cached.payload
        ? json({ status: "live", fetchedAt: cached.fetched_at, ...cached.payload })
        : json({ status: "estimate", reason: "not_found" });
    }
    if (cached && cached.lookups >= 7) {
      return cached.payload ? json({ status: "live", fetchedAt: cached.fetched_at, ...cached.payload }) : json({ status: "estimate", reason: "not_found" });
    }

    const rawCap = Number(Deno.env.get("AVIATIONSTACK_MONTHLY_CAP") ?? "90");
    const cap = Number.isFinite(rawCap) ? Math.min(Math.max(Math.floor(rawCap), 0), 95) : 90;
    const q = await rest(sbUrl, sbKey, "rpc/try_consume_monthly_quota", {
      method: "POST", body: JSON.stringify({ p_service: SERVICE, p_monthly_cap: cap }),
    });
    const quota = q.ok ? (await q.json())[0] : null;
    if (!quota?.allowed) {
      return cached?.payload
        ? json({ status: "live", fetchedAt: cached.fetched_at, ...cached.payload })
        : json({ status: "estimate", reason: "cap_reached" });
    }

    const api = await fetch(`https://api.aviationstack.com/v1/flights?access_key=${encodeURIComponent(apiKey)}&flight_iata=${flight}&limit=10`);
    const body = api.ok ? await api.json() : null;
    const rows: any[] = Array.isArray(body?.data) ? body.data : [];
    const match = rows.find((r) => r?.flight_date === date) ?? null;
    const payload = match ? normalise(match) : null;
    const fetchedAt = new Date().toISOString();

    await rest(sbUrl, sbKey, "flight_status_cache", {
      method: "POST",
      headers: { Prefer: "resolution=merge-duplicates" },
      body: JSON.stringify({ flight_iata: flight, flight_date: date, payload, lookups: (cached?.lookups ?? 0) + 1, fetched_at: fetchedAt }),
    });

    return payload
      ? json({ status: "live", fetchedAt, ...payload, used: quota.current_count, cap })
      : json({ status: "estimate", reason: api.ok ? "not_found" : "api_error" });
  } catch (e) {
    return json({ status: "estimate", reason: "error", detail: String(e).slice(0, 200) });
  }
});
