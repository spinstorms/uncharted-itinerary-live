// Supabase Edge Function: flight-share
// The landing time a traveller read off the plane's own screen, passed on to the page of the flight they shared
// (Oliver, 26 Dec 2026: "it'd be great if we could send that information back so the links on our website are live";
// "it could be saved until there's an internet connection"). The app keeps it until the phone is online, then sends it.
// The key is a random code made by the app for that one link, so only the link's own page can be changed or read, and
// what is kept says nothing about who, or even which flight: a code, a landing moment and when it was read.
// Kept in flight_status_cache under "K:<code>", and cleared three days later.
//   POST { k, land, at }  (ms; land 0 = taken back)   -> { ok: true }
//   GET  ?k=              -> { status: "set", land, at } or { status: "none" }
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
};
const HOUR = 3600_000;
const json = (body: Record<string, unknown>, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": "no-store" } });
const rest = (path: string, init: RequestInit = {}) => {
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  return fetch(`${(Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "")}/rest/v1/${path}`, {
    ...init, headers: { apikey: key, Authorization: `Bearer ${key}`, "Content-Type": "application/json", ...(init.headers ?? {}) },
  });
};
// a gentle brake on writes from this copy of the function: nobody needs more than a few a minute
let minute = 0, writes = 0, cleared = 0;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  const isKey = (v: unknown): v is string => typeof v === "string" && /^[a-z0-9]{12}$/.test(v);
  // one fixed date for these rows: the code alone finds them
  const row = (k: string) => `flight_status_cache?flight_iata=eq.K:${k}&flight_date=eq.1970-01-02`;

  if (req.method === "GET") {
    const k = new URL(req.url).searchParams.get("k");
    if (!isKey(k)) return json({ error: "k is needed" }, 400);
    const r = await rest(`${row(k)}&select=payload`);
    const p = r.ok ? (await r.json())[0]?.payload : null;
    return json(p ? { status: "set", land: p.land, at: p.at } : { status: "none" });
  }
  if (req.method !== "POST") return json({ error: "GET or POST" }, 405);

  const raw = await req.text();
  let b: any = null;
  try { b = raw.length < 300 ? JSON.parse(raw) : null; } catch { /* answered below */ }
  const now = Date.now(), land = Math.round(Number(b?.land)), at = Math.round(Number(b?.at));
  // read in the last day, landing within a long flight of when it was read
  if (!isKey(b?.k) || !(at <= now + 5 * 60_000 && at > now - 24 * HOUR) || !(land === 0 || (land > at - 2 * HOUR && land < at + 24 * HOUR))) return json({ error: "k, land and at are needed" }, 400);
  if (Math.floor(now / 60_000) !== minute) { minute = Math.floor(now / 60_000); writes = 0; }
  if (++writes > 60) return json({ error: "busy" }, 429);

  const had = await rest(`${row(b.k)}&select=payload`);
  const old = had.ok ? (await had.json())[0]?.payload : null;
  if (old && old.at >= at) return json({ ok: true, kept: "newer" });
  const w = await rest("flight_status_cache", {
    method: "POST", headers: { Prefer: "resolution=merge-duplicates" },
    body: JSON.stringify({ flight_iata: `K:${b.k}`, flight_date: "1970-01-02", payload: { land, at }, lookups: 0, fetched_at: new Date(now).toISOString() }),
  });
  if (!w.ok) return json({ error: "not saved" }, 502);
  // only this function's own rows (K:, that one date), three days old or more
  if (now - cleared > 6 * HOUR) {
    cleared = now;
    await rest(`flight_status_cache?flight_iata=like.K:*&flight_date=eq.1970-01-02&fetched_at=lt.${encodeURIComponent(new Date(now - 72 * HOUR).toISOString())}`, { method: "DELETE" }).catch(() => undefined);
  }
  return json({ ok: true });
});
