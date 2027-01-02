// Supabase Edge Function: plane-position
// Where a plane is right now, for the shared flight page and the app (Oliver, 26 Dec 2026: "use it to enhance the other
// data or provide more live updates"). Free: airline codes from adsbdb.com, positions from adsb.lol (ODbL), or when it hears nothing
// from another network (_shared/heard.ts); "source" names the one that heard it, credited where it is shown. No paid lookups: answers are kept in the memory of _shared/air.ts for four minutes (one
// minute for a plane within 150 km of landing, so the map shows it going round), so everyone following the same flight shares one look. The last answer of each flight number is saved (one row, written
// over each time; Oliver, 27 Dec 2026: "make sure that the last data is saved"). Nothing about who asks is kept.
//   GET ?flight=EK4&ax=25.25&ay=55.36&bx=51.47&by=-0.45   (a = from, b = to; x = latitude, y = longitude)
//       &dep=…&arr=…   its take-off and landing (ms since 1970), to find a plane that flies under another name
//   -> { status: "live", lat, lng, altM, kmh, track, ground, at, type, reg, trail: [[lat, lng], …] the line flown so far,
//        profile: [[minutes since 1970, metres, km/h], …], name, built, and what the plane sends itself: callsign, squawk, mach, airKmh,
//        outC, windFrom, windKmh, aimM, climbM, turn } or { status: "none" }
//   altM is the height by air pressure (the flight level), as in profile
//   &brief=1   for a watch: { plane: { at, over, altM, kmh, left, … } | null, landed: ms | null }, the place in words and no lines
//   GET ?mode=number&flight=QF1    everything free about a number, shown as soon as it is typed (no date needed)
//   -> { status: "found", airline, from, to, now: null | { ground, altM, kmh, at, type, reg, on, done, left, gateAt } }
//      on: it is on the from-to leg (a number can have two: QF1 goes on from Singapore to London)
//      toBy: "position" only when "to" is not the route list's airport but the one the plane is really flying to (leg.ts)

import { callsOf, historyOf, km, onRoute, planesOf, routeOf, split } from "../_shared/air.ts";
import { numberBody, othersOf } from "./leg.ts";
import { planeByRoute } from "../_shared/byRoute.ts";
import { facts } from "../_shared/onboard.ts";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const json = (body: Record<string, unknown>, status = 200, fleeting = false) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": status === 200 && !fleeting ? "public, max-age=60" : "no-store" } });

/** the last answer for each flight on each route. Receivers lose a low plane for minutes at a time, and somebody opening the page in
 * such a gap saw nothing at all (QF2 waiting to land, 27 Dec 2026): they get what it last sent, and "at" says when that was */
type Said = Record<string, unknown> & { at: number };
const last = new Map<string, Said>();
const LAST = 3 * 60 * 60_000;
/** the same, saved, as this function's memory is lost whenever it is started again: in the flights' own cache table, one row for
 * each flight number and route, so it never grows with the days */
async function saved(id: string, answer?: Said): Promise<Said | undefined> {
  const url = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, ""), key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!url || !key) return undefined;
  const headers = { apikey: key, Authorization: `Bearer ${key}`, "Content-Type": "application/json", Prefer: "resolution=merge-duplicates" };
  const name = `pos:${id}`, table = `${url}/rest/v1/flight_status_cache`, signal = AbortSignal.timeout(4000);
  if (answer) {
    await fetch(table, { method: "POST", headers, signal, body: JSON.stringify({ flight_iata: name, flight_date: "1970-01-01", payload: answer, lookups: 0, fetched_at: new Date().toISOString() }) });
    return answer;
  }
  const r = await fetch(`${table}?flight_iata=eq.${encodeURIComponent(name)}&flight_date=eq.1970-01-01&select=payload`, { headers, signal });
  return r.ok ? (await r.json())[0]?.payload ?? undefined : undefined;
}

async function number(flight: string): Promise<Response> {
  let busy = false;
  const [route, planes] = await Promise.all([routeOf(flight).catch(() => null), planesOf(flight, undefined, undefined, true).catch(() => { busy = true; return []; })]);
  // the free route list can be out of date (UA 2202, 2 Jan 2027: it said Chicago to Newark, the plane was flying Chicago to
  // Washington): when a plane is heard, our own list's legs from the same airport are checked against where it is (leg.ts)
  const f = split(flight);
  const others = route && f && planes.length ? await othersOf(f[0], f[1], route.from.code, route.to.code).catch(() => []) : [];
  const body = numberBody(route, planes, others);
  return body.status === "none" ? json(body) : json(body, 200, busy);
}

/** the few facts a watch shows (the lines and charts stay out: its memory is small) */
// deno-lint-ignore no-explicit-any
function short(flight: string, p: any, a: { lat: number; lng: number }, b: { lat: number; lng: number }, dep: number) {
  const f = facts(flight, { ...p, status: "live" }, a, b, dep || p.at, Date.now());
  const plane = f && Object.fromEntries(["at", "over", "altM", "kmh", "climbM", "left"].filter((k) => f[k] != null).map((k) => [k, f[k]]));
  return json({ status: "live", plane: plane ?? null, landed: p.ground && km(p, b) < 12 && Date.now() - p.at < 3600_000 ? p.at : null });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "GET") return json({ error: "GET only" }, 405);
  const q = new URL(req.url).searchParams;
  const flight = (q.get("flight") ?? "").toUpperCase().replace(/\s/g, "");
  if (split(flight) && q.get("mode") === "number") return await number(flight);
  const brief = q.get("brief") === "1";
  const [ax, ay, bx, by] = ["ax", "ay", "bx", "by"].map((k) => (q.get(k) ? Number(q.get(k)) : NaN));
  if (!split(flight) || ![ax, bx].every((v) => Math.abs(v) <= 90) || ![ay, by].every((v) => Math.abs(v) <= 180)) return json({ error: "flight, ax, ay, bx and by are needed" }, 400);
  try {
    const a = { lat: ax, lng: ay }, b = { lat: bx, lng: by };
    const id = [flight, ...[ax, ay, bx, by].map((v) => v.toFixed(1))].join("|");
    // somebody else asked a moment ago, perhaps another copy of this function: the same answer, and nobody is asked again (1 Jan 2027).
    // Four minutes as in _shared/air.ts, one when it is about to land
    const just = last.get(id) ?? await saved(id).catch(() => undefined);
    if (just && typeof just.lat === "number" && Date.now() - just.at < (km(just as unknown as { lat: number; lng: number }, b) < 150 ? 60_000 : 4 * 60_000)) {
      last.set(id, just);
      return brief ? short(flight, just, a, b, Number(q.get("dep"))) : json({ status: "live", ...just });
    }
    let down: unknown = null, p = (await planesOf(flight, undefined, (x) => km(x, b) < 150, true).catch((e) => { down = e; return []; })).find((x) => onRoute(x, a, b)) ?? null;
    // not on the air under its number: most European flights have another name (KL 1013 is KLM77C), found by route and time
    const [dep, arr] = ["dep", "arr"].map((k) => Number(q.get(k))), name = split(flight);
    if (!p && name && dep > 1e12 && arr > dep) p = await planeByRoute(name[0], name[1], a, b, { dep, arr }).catch(() => null);
    if (!p && down) throw down;
    if (!p) {
      const before = just;
      if (before && Date.now() - before.at < LAST) {
        last.set(id, before);
        if (brief) return short(flight, before, a, b, dep);
        return json({ status: "live", ...before, calls: await callsOf(flight, true).catch(() => []) });
      }
    }
    // "calls": what the app listens for if it asks OpenSky itself
    if (!p) return json({ status: "none", calls: await callsOf(flight, true).catch(() => []) });
    const { hex: _hex, by: _by, ...said } = p;
    const past = await historyOf(p, a, b).catch(() => ({ trail: [] as [number, number][] }));
    // the line flown is always adsb.lol's, so both are named when another network heard it last
    const answer = { ...said, ...past, source: p.by ? (past.trail.length ? `${p.by}, adsb.lol` : p.by) : "adsb.lol" };
    if (last.size > 1000) last.clear();
    // saved every few minutes at most: the planes are only looked for that often
    if (last.get(id)?.at !== answer.at) await saved(id, answer).catch(() => undefined);
    last.set(id, answer);
    if (brief) return short(flight, answer, a, b, dep);
    return json({ status: "live", ...answer });
  } catch (_) {
    const id = [flight, ...[ax, ay, bx, by].map((v) => v.toFixed(1))].join("|");
    const before = last.get(id) ?? await saved(id).catch(() => undefined);
    if (before && Date.now() - before.at < LAST) return brief ? short(flight, before, { lat: ax, lng: ay }, { lat: bx, lng: by }, Number(q.get("dep"))) : json({ status: "live", ...before });
    // the free services are down, busy or used up for today: the page goes by the flight's times, as before
    return json({ status: "none", why: "busy" });
  }
});
