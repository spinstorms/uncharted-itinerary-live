// A pretend world for the whole-flight test: our own database, Apple, Google, the paid flight data and the plane receivers, all inside the
// test, with a clock that can be moved. Anything else that is asked for fails the test: nothing here ever reaches the real internet.
// deno-lint-ignore-file no-explicit-any
const MIN = 60_000;
const RealDate = Date;
export const clock = { now: 0 };
class FakeDate extends RealDate {
  // deno-lint-ignore constructor-super
  constructor(...a: any[]) { if (a.length) super(...(a as [any])); else super(clock.now); }
  static override now() { return clock.now; }
}
type Handler = (r: Request) => Promise<Response>;
const PEM = (b: ArrayBuffer, n: string) => `-----BEGIN ${n}-----\n${btoa(String.fromCharCode(...new Uint8Array(b)))}\n-----END ${n}-----`;

export const world = {
  rows: [] as any[], ticks: [] as any[], cache: [] as any[], /** when each paid look was made */ paid: [] as number[], heardAsks: 0,
  /** what Aviationstack would say now about a flight ("BA700"), or null */ feed: (_: number, _flight = ""): any => null,
  /** a plane as adsb.lol lists it, under its own number ("BAW700") */ plane: (_: number, _call = ""): any => null,
  /** what plane-position would answer (planes under another name too) */ position: (_: number, _flight = ""): any => null,
  /** Tel Aviv's own board */ telAviv: (_: number): any[] => [],
  /** AeroDataBox's rows for the flight (only asked when start() is given its key) */ adb: (_: number): any[] => [],
  /** Aviationstack's month is used up */ dry: false, /** AeroDataBox looks used this month, for the cut-backs */ used: 0,
  /** Apple's answer for a push */ apple: (_: any): number => 200,
  apns: [] as { at: number; token: string; type: string; priority: string; expires: number; aps: any }[],
  fcm: [] as { at: number; data: Record<string, string>; android: any }[],
  odd: [] as string[],
};
export function reset() { Object.assign(world, { rows: [], ticks: [], cache: [], paid: [], heardAsks: 0, feed: () => null, plane: () => null, position: () => null, telAviv: () => [], adb: () => [], dry: false, used: 0, apple: () => 200, apns: [], fcm: [], odd: [] }); }

const at = (row: any, path: string) => {
  const parts = path.split(/->>?/);
  let v = row; for (const p of parts) v = v?.[p];
  return path.includes("->>") && v != null ? String(v) : v;
};
function table(list: any[], u: URL, init: { method: string; body: any; prefer: string; accept: string }): Response {
  const match = (r: any) => [...u.searchParams].every(([k, v]) => {
    if (["select", "order", "limit", "offset", "on_conflict", "columns"].includes(k)) return true;
    const x = at(r, k), not = v.startsWith("not."), w = not ? v.slice(4) : v, [op] = w.split("."), val = w.slice(op.length + 1);
    const like = () => new RegExp(`^${val.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/[*%]/g, ".*")}$`).test(String(x));
    const ok = op === "eq" ? String(x) === val : op === "is" ? x == null : op === "like" ? like() : op === "lte" ? RealDate.parse(x) <= RealDate.parse(val) : (world.odd.push(`filter ${k}=${v}`), false);
    return not ? !ok : ok;
  });
  const out = (rows: any[]) => init.accept.includes("vnd.pgrst.object") ? (rows.length === 1 ? Response.json(rows[0]) : Response.json({ code: "PGRST116", details: `The result contains ${rows.length} rows` }, { status: 406 })) : Response.json(rows);
  if (init.method === "GET") { const rows = list.filter(match), from = Number(u.searchParams.get("offset") ?? 0); return out(structuredClone(rows.slice(from, from + Number(u.searchParams.get("limit") ?? 1000)))); }
  if (init.method === "DELETE") { for (let i = list.length - 1; i >= 0; i--) if (match(list[i])) list.splice(i, 1); return new Response(null, { status: 204 }); }
  if (init.method === "PATCH") { const hit = list.filter(match); hit.forEach((r) => Object.assign(r, structuredClone(init.body))); return init.prefer.includes("return=representation") ? out(structuredClone(hit)) : new Response(null, { status: 204 }); }
  const keys = list === world.cache ? ["flight_iata", "flight_date"] : list === world.ticks ? ["id"] : ["token"];
  for (const r of [init.body].flat()) { const old = list.find((x) => keys.every((k) => x[k] === r[k])); if (old) Object.assign(old, structuredClone(r)); else list.push(structuredClone(r)); }
  return new Response(null, { status: 201 });
}

/** starts both functions inside the test; gives the sender, and flight-status. `from` is the folder of another version of the functions, to
 * play the same flights through the old server (looks.ts); `adb` turns AeroDataBox on */
export async function start(from?: string, adb = false): Promise<{ push: Handler; status: Handler }> {
  const ec = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]) as CryptoKeyPair;
  const rsa = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]) as CryptoKeyPair;
  const env: Record<string, string> = {
    SUPABASE_URL: "https://db.test", SUPABASE_SERVICE_ROLE_KEY: "test-role", SUPABASE_ANON_KEY: "test-anon", APNS_KEY_ID: "TESTKEY", APNS_TEAM_ID: "TESTTEAM",
    APNS_KEY_P8: PEM(await crypto.subtle.exportKey("pkcs8", ec.privateKey), "PRIVATE KEY"), WIDGETS_AFTER_MS: "0", AVIATIONSTACK_KEY: "test", AVIATIONSTACK_MONTHLY_CAP: "90",
    FCM_SERVICE_ACCOUNT: JSON.stringify({ project_id: "test", client_email: "a@b.test", private_key: PEM(await crypto.subtle.exportKey("pkcs8", rsa.privateKey), "PRIVATE KEY") }),
  };
  for (const [k, v] of Object.entries(env)) Deno.env.set(k, v);
  for (const k of ["AERODATABOX_RAPIDAPI_KEY", "AFKLM_KEY", "APNS_SANDBOX"]) Deno.env.delete(k);
  if (adb) Deno.env.set("AERODATABOX_RAPIDAPI_KEY", "test");
  (globalThis as any).Date = FakeDate;
  let status!: Handler;
  globalThis.fetch = async (input: any, init: any = {}) => {
    const req = input instanceof Request ? input : new Request(String(input), { ...init, signal: undefined }), u = new URL(req.url), raw = req.method === "GET" ? "" : await req.text();
    const body = raw && raw[0] !== "g" ? JSON.parse(raw) : null;
    if (u.host === "db.test") {
      const name = u.pathname.split("/").pop()!;
      if (u.pathname.startsWith("/functions/v1/flight-status")) return await status(new Request(u, { headers: req.headers }));
      if (u.pathname.startsWith("/functions/v1/plane-position")) {
        const p = world.position(clock.now, u.searchParams.get("flight") ?? ""); world.heardAsks++;
        if (!p) return Response.json({ status: "none" });
        // the real one keeps what it heard in the flights' own cache table
        const q = u.searchParams, id = [q.get("flight"), ...["ax", "ay", "bx", "by"].map((k) => Number(q.get(k)).toFixed(1))].join("|");
        table(world.cache, new URL("https://db.test/rest/v1/flight_status_cache"), { method: "POST", body: { flight_iata: `pos:${id}`, flight_date: "1970-01-01", payload: p }, prefer: "", accept: "" });
        return Response.json({ status: "live", ...p });
      }
      if (name === "try_consume_monthly_quota") return Response.json([{ allowed: !(world.dry && body?.p_service !== "aerodatabox"), current_count: world.paid.length + 1 }]);
      if (name === "api_monthly_usage") return Response.json([{ request_count: world.used }]);
      const list = ({ live_activity_pushes: world.rows, live_activity_ticks: world.ticks, flight_status_cache: world.cache } as Record<string, any[]>)[name];
      if (list) return table(list, u, { method: req.method, body, prefer: req.headers.get("prefer") ?? "", accept: req.headers.get("accept") ?? "" });
      return Response.json([]); // the month's counters
    }
    if (u.host === "api.push.apple.com") {
      const x = { at: clock.now, token: u.pathname.split("/").pop()!, type: req.headers.get("apns-push-type")!, priority: req.headers.get("apns-priority")!, expires: Number(req.headers.get("apns-expiration") ?? NaN), aps: body.aps };
      world.apns.push(x); return new Response(null, { status: world.apple(x) });
    }
    if (u.host === "oauth2.googleapis.com") return Response.json({ access_token: "x" });
    if (u.host === "fcm.googleapis.com") { world.fcm.push({ at: clock.now, data: body.message.data, android: body.message.android }); return Response.json({}); }
    if (u.host === "stayodds.com") {
      if (u.pathname === "/data/app-flags.json") return Response.json({});
      return new Response(await Deno.readTextFile(new URL(`../../..${u.pathname}`, import.meta.url)));
    }
    if (u.host === "api.aviationstack.com") { world.paid.push(clock.now); const f = world.feed(clock.now, u.searchParams.get("flight_iata") ?? ""); return Response.json({ data: f ? [f] : [] }); }
    if (u.host === "aerodatabox.p.rapidapi.com") { world.paid.push(clock.now); return Response.json(world.adb(clock.now)); }
    if (u.host === "api.adsb.lol") { const p = u.pathname.includes("/callsign/") ? world.plane(clock.now, u.pathname.split("/").pop()) : null; return Response.json({ ac: p ? [p] : [] }); }
    if (u.pathname === "/v0/airline/BA") return Response.json({ response: [{ iata: "BA", icao: "BAW" }] });
    if (u.host === "api.adsbdb.com" || u.host === "nasstatus.faa.gov") return new Response(null, { status: 404 });
    if (u.host === "data.gov.il") return Response.json({ result: { records: world.telAviv(clock.now) } });
    world.odd.push(u.href); return new Response(null, { status: 404 });
  };
  const got: Handler[] = [];
  (Deno as any).serve = (h: Handler) => { got.push(h); return {}; };
  if (from) for (const f of ["flight-status", "live-activity-push"]) { await import(`file://${from}/${f}/index.ts`); status ??= got[0]; }
  else { await import("../flight-status/index.ts"); status = got[0]; await import("./index.ts"); }
  return { push: got[1], status };
}

/** one Apple phone: keeps the newest card it was sent. Apple keeps one push for a phone that is out of reach, the last, until it runs out */
export class Phone {
  card: any = null; shown = false; alerts: string[] = []; private kept: any = null; private seen = 0;
  constructor(private token: string, private away: (t: number) => boolean = () => false) {}
  look() {
    for (const x of world.apns.slice(this.seen)) { if (x.token === this.token && x.type === "liveactivity") { if (this.away(x.at)) this.kept = x; else this.take(x); } }
    this.seen = world.apns.length;
    if (this.kept && !this.away(clock.now)) { if (this.kept.expires * 1000 > clock.now) this.take(this.kept); this.kept = null; }
    if (this.shown && this.card?.gone && clock.now >= this.card.gone) this.shown = false;
  }
  /** what stands on the screen now, by the clock and the last push alone, also with no internet. "shops": iPhone 1.8.11 to 1.9.3 (LiveModel.phase
   * and landingNow); "next": the rule of flight-scenarios-1jan.md. "" when there is no card */
  says(app: "shops" | "next" = "next"): string {
    const c = this.card, now = clock.now; if (!this.shown || !c) return "";
    const d = c.departAt == null ? NaN : swift(c.departAt), a = swift(c.arriveAt ?? c.targetDate), at = (v: any) => (v == null ? 0 : swift(v));
    if (c.cancelled) return "cancelled";
    if (app === "shops") {
      const p = c.phase ?? (a < now ? "landed" : d > now ? (d - now < 45 * MIN ? "boarding" : "before") : "air");
      return p === "air" && a - now <= MIN ? "landing now" : p;
    }
    if (c.divertedTo) return `diverted ${c.divertedTo}`;
    const up = c.phase === "air" ? Math.max(at(c.leftAt), d) : at(c.leftAt);
    if (c.landedAt || c.phase === "landed") return "landed (heard)";
    if (now < d && !(up && up <= now)) return d - now <= 45 * MIN ? "boarding" : "before";
    if (!up && now - at(c.downAt) < 30 * MIN && now < a) return "waiting";
    if (now < a) return up ? "air" : "due";
    return c.phase === "air" && now - at(c.pushedAt) < 5 * MIN ? "landing now" : "landed";
  }
  private take(x: any) {
    this.card = { ...x.aps["content-state"], stale: x.aps["stale-date"] * 1000, gone: x.aps.event === "end" ? x.aps["dismissal-date"] * 1000 : 0 }; this.shown = true;
    if (x.aps.alert) this.alerts.push(`${x.aps.alert.title} / ${x.aps.alert.body}`);
  }
}
export const swift = (v: number) => Math.round(v * 1000 + RealDate.UTC(2001, 0, 1));
export { MIN };
