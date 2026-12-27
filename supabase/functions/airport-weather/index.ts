// Supabase Edge Function: airport-weather
// Bad weather at the two airports of a flight, around the time it leaves and lands (Oliver, 27 Dec 2026). Free, no paid lookups, and
// apart from flight-status so it never uses one up. It is told two airports and two times: no flight number, nothing about who asks,
// and nothing is saved. How it is worked out: _shared/airportWeather.ts
//   GET ?from=LHR&to=BKK&departUtc=2026-12-28T11:00:00Z&arriveUtc=2026-12-28T22:30:00Z   (either time can be left out)
//   -> { skies: [{ code: "LHR", at: "leave" | "land", kind: "storms" | "ice" | "snow" | "fog" | "wind" | "dust" | "rain" | "clear",
//        how: "now" | "forecast" | "possible" }] }   worst first for each end; an end with no forecast is not in the list
import { airportWeather } from "../_shared/airportWeather.ts";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const json = (body: Record<string, unknown>, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": status === 200 ? "public, max-age=300" : "no-store" } });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "GET") return json({ error: "GET only" }, 405);
  const q = new URL(req.url).searchParams, code = (k: string) => (q.get(k) ?? "").trim().toUpperCase();
  const from = code("from"), to = code("to"), ms = (k: string) => { const t = Date.parse(q.get(k) ?? ""); return Number.isFinite(t) ? t : null; };
  if (!/^[A-Z]{3}$/.test(from) || !/^[A-Z]{3}$/.test(to)) return json({ error: "from and to: two airport codes" }, 400);
  return json({ skies: await airportWeather(from, to, ms("departUtc"), ms("arriveUtc")).catch(() => []) });
});
