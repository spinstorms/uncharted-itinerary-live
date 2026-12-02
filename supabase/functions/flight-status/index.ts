// Supabase Edge Function: flight-status
// Day-of-flight status (gate, terminal, delay, estimated times) from Aviationstack's FREE plan.
// Guardrails (free plan = 100 requests a month, personal use):
//   1. Only answers from 8 h before departure until departure. Never before, never in flight.
//   2. At most 2 paid lookups per flight per day, shared by every device through flight_status_cache:
//        window A: 8 h → 2 h before departure, window B: last 2 h before departure.
//   3. Atomic monthly cap via try_consume_monthly_quota (AVIATIONSTACK_MONTHLY_CAP, default 90).
//   4. No key / cap reached / outside window → { status: "estimate" } and the app keeps its free estimate.
// Secret (added by Oliver in Supabase → Edge Functions → Secrets): AVIATIONSTACK_KEY

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const SERVICE = "aviationstack";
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

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const u = new URL(req.url);
    const flight = (u.searchParams.get("flight") ?? "").toUpperCase().replace(/\s+/g, "");
    const date = u.searchParams.get("date") ?? "";            // local departure date YYYY-MM-DD
    const departUtc = Date.parse(u.searchParams.get("departUtc") ?? "");
    if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || !isFinite(departUtc)) {
      return json({ status: "bad_request" }, 400);
    }

    const now = Date.now();
    const toGo = departUtc - now;
    if (toGo > 8 * HOUR) return json({ status: "estimate", reason: "too_early", opensAt: new Date(departUtc - 8 * HOUR).toISOString() });
    if (toGo <= 0) return json({ status: "estimate", reason: "departed" });
    const window = toGo > 2 * HOUR ? "A" : "B";
    const windowStart = window === "A" ? departUtc - 8 * HOUR : departUtc - 2 * HOUR;

    const apiKey = Deno.env.get("AVIATIONSTACK_KEY");
    const sbUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
    const sbKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
    if (!apiKey || !sbUrl || !sbKey) return json({ status: "estimate", reason: "not_configured" });

    // Shared cache: reuse anything fetched inside the current window.
    const cacheRes = await rest(sbUrl, sbKey,
      `flight_status_cache?flight_iata=eq.${flight}&flight_date=eq.${date}&select=payload,lookups,fetched_at`);
    const cached = cacheRes.ok ? (await cacheRes.json())[0] : undefined;
    if (cached && Date.parse(cached.fetched_at) >= windowStart) {
      return cached.payload
        ? json({ status: "live", fetchedAt: cached.fetched_at, ...cached.payload })
        : json({ status: "estimate", reason: "not_found" });
    }
    if (cached && cached.lookups >= 2) {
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
