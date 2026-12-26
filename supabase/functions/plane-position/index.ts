// Supabase Edge Function: plane-position
// Where a plane is right now, for the shared flight page and the app (Oliver, 26 Dec 2026: "use it to enhance the other
// data or provide more live updates"). Free: airline codes from adsbdb.com, positions from adsb.lol (ODbL, credited where
// it is shown). No database and no paid lookups: answers are kept in this function's memory for four minutes, so
// everyone following the same flight shares one look. Nothing about who asks is kept.
//   GET ?flight=EK4&ax=25.25&ay=55.36&bx=51.47&by=-0.45   (a = from, b = to; x = latitude, y = longitude)
//   -> { status: "live", lat, lng, altM, kmh, track, ground, at } or { status: "none" }
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};
const KEEP = 4 * 60_000;
const DAY_CAP = 450; // adsb.lol asks for no more than 500 a day from one address
const seen = new Map<string, { at: number; body: Record<string, unknown> }>();
const codes = new Map<string, string[]>();
let day = "", used = 0;

const json = (body: Record<string, unknown>, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json", "Cache-Control": status === 200 ? "public, max-age=60" : "no-store" } });

async function get(url: string) {
  const r = await fetch(url, { signal: AbortSignal.timeout(6000), headers: { "User-Agent": "StayOdds" } });
  if (!r.ok) throw new Error(String(r.status));
  return await r.json();
}
/** two-letter codes several airlines share (QF is also three small Australian ones; Qantas came third in the free list,
 * so QF2 was never found, 26 Dec 2026): the airline people mean. The same list is in assets/flight/find.js and the app's
 * lib/airlineMain.ts */
const MAIN: Record<string, string> = { "4C": "ARE", "4Y": "OCN", "5Y": "GTI", "7C": "JJA", "7G": "SFJ", "AD": "AZU", "AF": "AFR", "AZ": "ITY", "B8": "ERT", "BF": "FBU", "BX": "ABL", "CA": "CCA", "CV": "CLX", "D7": "XAX", "D8": "NSZ", "EC": "EJU", "FY": "FFM", "G3": "GLO", "GF": "GFA", "GL": "GRL", "GR": "AUR", "J9": "JZR", "JJ": "TAM", "JX": "SJX", "LH": "DLH", "LX": "SWR", "MH": "MAS", "MM": "APJ", "MS": "MSR", "MX": "MXY", "NZ": "ANZ", "OB": "BOV", "OD": "MXD", "OZ": "AAR", "PC": "PGT", "PK": "PIA", "PO": "PAC", "QF": "QFA", "QG": "CTV", "QS": "TVS", "SA": "SAA", "SN": "BEL", "SQ": "SIA", "SU": "AFL", "TB": "TUB", "TH": "RMY", "TN": "THT", "TO": "TVF", "TR": "TGW", "TW": "TWB", "VJ": "VJC", "W6": "WZZ", "WK": "EDW", "WY": "OMA", "X3": "TUI", "YP": "APZ", "Z2": "APG", "ZE": "ESR" };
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
function km(a: number, b: number, c: number, d: number) {
  const R = Math.PI / 180, s = Math.sin(((c - a) * R) / 2) ** 2 + Math.cos(a * R) * Math.cos(c * R) * Math.sin(((d - b) * R) / 2) ** 2;
  return 12742 * Math.asin(Math.min(1, Math.sqrt(s)));
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "GET") return json({ error: "GET only" }, 405);
  const q = new URL(req.url).searchParams;
  const flight = (q.get("flight") ?? "").toUpperCase().replace(/\s/g, "");
  const m = /^([A-Z0-9]{2})0*(\d{1,4}[A-Z]?)$/.exec(flight);
  const [ax, ay, bx, by] = ["ax", "ay", "bx", "by"].map((k) => (q.get(k) ? Number(q.get(k)) : NaN));
  if (!m || ![ax, bx].every((v) => Math.abs(v) <= 90) || ![ay, by].every((v) => Math.abs(v) <= 180)) return json({ error: "flight, ax, ay, bx and by are needed" }, 400);

  const key = [m[1] + m[2], ax.toFixed(1), ay.toFixed(1), bx.toFixed(1), by.toFixed(1)].join("|"), now = Date.now();
  const had = seen.get(key);
  if (had && now - had.at < KEEP) return json(had.body);
  const today = new Date(now).toISOString().slice(0, 10);
  if (day !== today) { day = today; used = 0; }
  if (used >= DAY_CAP) return json({ status: "none", why: "cap" });

  let body: Record<string, unknown> = { status: "none" };
  try {
    const whole = km(ax, ay, bx, by);
    for (const code of await icao(m[1])) {
      used++;
      const r = await get(`https://api.adsb.lol/v2/callsign/${code}${m[2]}`);
      // the same number flies other days and other legs: only a plane that is on this route counts
      const p = (r?.ac ?? []).find((x: any) => {
        if (typeof x.lat !== "number" || typeof x.lon !== "number" || !((x.seen_pos ?? 999) < 300)) return false;
        return km(ax, ay, x.lat, x.lon) + km(x.lat, x.lon, bx, by) <= whole * 1.25 + 250;
      });
      if (!p) continue;
      const ground = p.alt_baro === "ground", feet = ground ? 0 : p.alt_geom ?? p.alt_baro;
      body = {
        status: "live", lat: p.lat, lng: p.lon, ground,
        altM: typeof feet === "number" ? Math.max(0, Math.round(feet * 0.3048)) : null,
        kmh: typeof p.gs === "number" ? Math.round(p.gs * 1.852) : null,
        track: typeof p.track === "number" ? Math.round(p.track) : null,
        at: Math.round(now - (p.seen_pos ?? 0) * 1000), source: "adsb.lol",
      };
      break;
    }
  } catch (_) {
    // the free services are down or busy: the page goes by the flight's times, as before
    return json({ status: "none", why: "busy" });
  }
  if (seen.size > 2000) seen.clear();
  seen.set(key, { at: now, body });
  return json(body);
});
