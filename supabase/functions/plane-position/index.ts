// Supabase Edge Function: plane-position
// Where a plane is right now, for the shared flight page and the app (Oliver, 26 Dec 2026: "use it to enhance the other
// data or provide more live updates"). Free: airline codes from adsbdb.com, positions from adsb.lol (ODbL), or when it hears nothing
// from another network (_shared/heard.ts); "source" names the one that heard it, credited where it is shown. No database and no paid lookups: answers are kept in the memory of _shared/air.ts for four minutes, so
// everyone following the same flight shares one look. Nothing about who asks is kept.
//   GET ?flight=EK4&ax=25.25&ay=55.36&bx=51.47&by=-0.45   (a = from, b = to; x = latitude, y = longitude)
//   -> { status: "live", lat, lng, altM, kmh, track, ground, at, type, reg, trail: [[lat, lng], …] the line flown so far,
//        profile: [[minutes since 1970, metres, km/h], …], name, built, and what the plane sends itself: callsign, squawk, mach, airKmh,
//        outC, windFrom, windKmh, aimM, climbM, turn } or { status: "none" }
//   GET ?mode=number&flight=QF1    everything free about a number, shown as soon as it is typed (no date needed)
//   -> { status: "found", airline, from, to, now: null | { ground, altM, kmh, at, type, reg, on, done, left, gateAt } }
//      on: it is on the from-to leg (a number can have two: QF1 goes on from Singapore to London)

import { callsOf, gateAt, historyOf, km, onRoute, planesOf, routeOf, split } from "../_shared/air.ts";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const json = (body: Record<string, unknown>, status = 200, fleeting = false) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": status === 200 && !fleeting ? "public, max-age=60" : "no-store" } });

/** the last answer for each flight on each route. Receivers lose a low plane for minutes at a time, and somebody opening the page in
 * such a gap saw nothing at all (QF2 waiting to land, 27 Dec 2026): they get what it last sent, and "at" says when that was */
const last = new Map<string, Record<string, unknown> & { at: number }>();
const LAST = 45 * 60_000;

async function number(flight: string): Promise<Response> {
  let busy = false;
  const [route, planes] = await Promise.all([routeOf(flight).catch(() => null), planesOf(flight).catch(() => { busy = true; return []; })]);
  const p = (route && planes.find((x) => onRoute(x, route.from, route.to))) || planes[0] || null;
  if (!route && !p) return json({ status: "none" });
  const on = !!(p && route && onRoute(p, route.from, route.to));
  return json({
    status: "found", airline: route?.airline ?? null, from: route?.from ?? null, to: route?.to ?? null,
    now: p ? {
      ground: p.ground, altM: p.altM, kmh: p.kmh, at: p.at, type: p.type, reg: p.reg, lat: p.lat, lng: p.lng, on,
      ...(on ? { done: Math.round(km(route!.from, p)), left: Math.round(km(p, route!.to)), gateAt: gateAt(p, route!.to) } : {}),
    } : null, source: `${p?.by ?? "adsb.lol"}, adsbdb.com`,
  }, 200, busy);
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "GET") return json({ error: "GET only" }, 405);
  const q = new URL(req.url).searchParams;
  const flight = (q.get("flight") ?? "").toUpperCase().replace(/\s/g, "");
  if (split(flight) && q.get("mode") === "number") return await number(flight);
  const [ax, ay, bx, by] = ["ax", "ay", "bx", "by"].map((k) => (q.get(k) ? Number(q.get(k)) : NaN));
  if (!split(flight) || ![ax, bx].every((v) => Math.abs(v) <= 90) || ![ay, by].every((v) => Math.abs(v) <= 180)) return json({ error: "flight, ax, ay, bx and by are needed" }, 400);
  try {
    const a = { lat: ax, lng: ay }, b = { lat: bx, lng: by };
    const p = (await planesOf(flight)).find((x) => onRoute(x, a, b));
    const id = [flight, ...[ax, ay, bx, by].map((v) => v.toFixed(1))].join("|"), before = last.get(id);
    if (!p && before && Date.now() - before.at < LAST) return json({ status: "live", ...before });
    // "calls": what the app listens for if it asks OpenSky itself
    if (!p) return json({ status: "none", calls: await callsOf(flight).catch(() => []) });
    const { hex: _hex, by: _by, ...said } = p;
    const past = await historyOf(p, a, b).catch(() => ({ trail: [] as [number, number][] }));
    // the line flown is always adsb.lol's, so both are named when another network heard it last
    const answer = { ...said, ...past, source: p.by ? (past.trail.length ? `${p.by}, adsb.lol` : p.by) : "adsb.lol" };
    if (last.size > 1000) last.clear();
    last.set(id, answer);
    return json({ status: "live", ...answer });
  } catch (_) {
    // the free services are down, busy or used up for today: the page goes by the flight's times, as before
    return json({ status: "none", why: "busy" });
  }
});
