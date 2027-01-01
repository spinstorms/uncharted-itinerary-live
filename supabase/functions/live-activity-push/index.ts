// Supabase Edge Function: live-activity-push (N35, Flighty-style Dynamic Island countdown)
//
// The app registers a flight's Live Activity push token (POST {action:"register", token, state, departAt,
// arriveAt, targetAt}). Every 5 minutes pg_cron calls POST {action:"tick"} (at most one tick per 4 minutes runs) and
// this sends each live flight's island the time left ("1h" over "29m") through Apple's push service, until
// an hour after landing (30 minutes after its time when nobody heard it land), then ends it. Free: text-only pushes, Supabase's free Edge Function allowance.
//
// Secrets (Oliver adds them in Supabase → Edge Functions → Secrets):
//   APNS_KEY_P8   the whole .p8 file from Apple (Keys → + → Apple Push Notifications service)
//   APNS_KEY_ID   the key's 10-character Key ID
//   APNS_TEAM_ID  the 10-character Team ID (top right of developer.apple.com/account)
// Deploy with "Verify JWT" OFF (the cron call carries no key; the app sends the publishable key).
// Optional: APNS_SANDBOX=1 for development builds (TestFlight and the App Store use production).

import { spareSlots, startSlots } from "./slots.ts";
import { AGAIN, type Alert, differs, endsAt, hearPlane, keepOld, lateness, type Place, readNews, revive, type Row, sayEnd, stageNow, staleAt, startNow, type State } from "./stages.ts";
import { byFlight, inTurns, pages } from "./turns.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import { facts, packed } from "../_shared/onboard.ts";
import { makePass } from "../_shared/plus.ts";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-cron-secret",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const TOPIC = "com.stayodds.app.push-type.liveactivity";
const MIN = 60_000;
// ActivityKit decodes pushed dates as seconds since 1 Jan 2001 (Swift's reference date)
const REF = Date.UTC(2001, 0, 1);
const swiftDate = (ms: number) => (ms - REF) / 1000;

function json(payload: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { ...CORS, "Content-Type": "application/json" } });
}

const db = () => createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

// ---- Apple push auth: an ES256 token, reused for 50 minutes (Apple allows up to 60) ----
let cachedJwt: { token: string; at: number } | null = null;
const b64url = (buf: ArrayBuffer | Uint8Array) =>
  btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

async function apnsJwt(): Promise<string | null> {
  if (cachedJwt && Date.now() - cachedJwt.at < 50 * MIN) return cachedJwt.token;
  const p8 = Deno.env.get("APNS_KEY_P8"), kid = Deno.env.get("APNS_KEY_ID"), iss = Deno.env.get("APNS_TEAM_ID");
  if (!p8 || !kid || !iss) return null;
  const pem = p8.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  const der = Uint8Array.from(atob(pem), (c) => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("pkcs8", der, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const enc = new TextEncoder();
  const head = b64url(enc.encode(JSON.stringify({ alg: "ES256", kid })));
  const body = b64url(enc.encode(JSON.stringify({ iss, iat: Math.floor(Date.now() / 1000) })));
  const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, enc.encode(`${head}.${body}`));
  cachedJwt = { token: `${head}.${body}.${b64url(sig)}`, at: Date.now() };
  return cachedJwt.token;
}

/**
 * Saves a card's row, unless its phone has signed up again since the row was read: the new sign-up stands then, and false comes back.
 * `reg` is the moment of the sign-up, kept in the state.
 */
async function save(row: Row, state: State, more: { depart_at?: string | null; arrive_at?: string | null } = {}): Promise<boolean> {
  const q = db().from("live_activity_pushes").update({ state, ...more }).eq("token", row.token), reg = row.state?.reg;
  const { data, error } = await (reg ? q.eq("state->>reg", String(reg)) : q.is("state->>reg", null)).select("token");
  return !error && !!data?.length;
}
const forget = (row: Row) => db().from("live_activity_pushes").delete().eq("token", row.token);

// ---- Messaging Wi-Fi (Oliver 18 Dec, "like Flighty"): planes' free messaging Wi-Fi lets Apple's push service through,
// which is how Live Activities are updated. So each tick refreshes the flight's data on the server (the same
// flight-status lookups and caps the app uses) and pushes it: delay, gate, new times, belt, cancelled, all inside
// Apple's 4 KB. A real change also lights the screen with a short alert. The phone needs no internet of its own.
let ownPass: { at: number; v: string } | null = null;
/** says to flight-status that this is our own push sender, which asks for every phone from one address */
async function ownHeader(): Promise<Record<string, string>> {
  try {
    if (!ownPass || Date.now() - ownPass.at > 30 * MIN) ownPass = { at: Date.now(), v: await makePass(Date.now() + 60 * MIN) };
    return { "x-stayodds-own": ownPass.v };
  } catch { return {}; }
}
type Leg = { flightNumber?: unknown; flightDate?: unknown; schedDepartAt?: unknown; schedArriveAt?: unknown; fromCode?: unknown; toCode?: unknown; plusPass?: unknown };
/** flight-status about one flight; null when it has nothing live. Phones on the same flight share one question in a tick. free: never a paid look */
// deno-lint-ignore no-explicit-any
async function askStatus(x: Leg, asked: Map<string, Promise<unknown>>, free = false): Promise<any> {
  const flight = String(x.flightNumber ?? "").toUpperCase().replace(/\s+/g, ""), date = String(x.flightDate ?? "");
  const schedDep = x.schedDepartAt == null ? NaN : Number(x.schedDepartAt), schedArr = x.schedArriveAt == null ? NaN : Number(x.schedArriveAt);
  if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(schedDep)) return null;
  const base = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const key = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  const code = (v: unknown) => /^[A-Z]{3}$/.test(String(v ?? ""));
  const u = `${base}/functions/v1/flight-status?flight=${flight}&date=${date}&departUtc=${encodeURIComponent(new Date(schedDep).toISOString())}${Number.isFinite(schedArr) ? `&arriveUtc=${encodeURIComponent(new Date(schedArr).toISOString())}` : ""}${code(x.fromCode) && code(x.toCode) ? `&from=${x.fromCode}&to=${x.toCode}` : ""}${free ? "&free=1" : ""}`;
  const pass = typeof x.plusPass === "string" ? x.plusPass : "", id = `${u}|${pass}`;
  if (!asked.has(id)) {
    asked.set(id, (async () => {
      const r = await fetch(u, { headers: { apikey: key, Authorization: `Bearer ${key}`, ...(await ownHeader()), ...(pass ? { "x-stayodds-pass": pass } : {}) } });
      const j = r.ok ? await r.json() : null;
      return j?.status === "live" ? j : null;
    })().catch(() => null)); // keep what we have
  }
  return await asked.get(id);
}

// ---- N250 messaging Wi-Fi (Oliver 27 Dec 2026): where the plane is, how high and how fast, in every push while it is up.
// The height is the one by air pressure, as pilots say it.
// Free: our own plane-position answer (volunteer networks), never a paid look-up. Nothing about the plane's place is saved
// with the phone's row; everyone on the same flight shares one look in a tick.
type Facts = Record<string, unknown> | null;
const airports = new Map<string, Promise<Record<string, any>>>();
async function airport(code: unknown): Promise<Place | null> {
  const c = String(code ?? "").toUpperCase();
  if (!/^[A-Z]{3}$/.test(c)) return null;
  if (!airports.has(c[0])) airports.set(c[0], fetch(`https://stayodds.com/assets/flight/airports/${c[0]}.json`, { signal: AbortSignal.timeout(4000) }).then((r) => (r.ok ? r.json() : Promise.reject(new Error("no list")))));
  try { const x = (await airports.get(c[0])!)[c]; return Array.isArray(x) ? { lat: x[0], lng: x[1], zone: x[4] } : null; } catch { airports.delete(c[0]); return null; }
}
/** our own plane-position answer for this card's flight, as it came; null when there is nothing to ask */
async function askPlane(row: Row, asked: Map<string, Promise<unknown>>, a: Place | null, b: Place | null): Promise<unknown> {
  const st = row.state, now = Date.now();
  const depart = row.depart_at ? Date.parse(row.depart_at) : NaN, arrive = row.arrive_at ? Date.parse(row.arrive_at) : NaN;
  const flight = String(st.flightNumber ?? "").toUpperCase().replace(/\s+/g, "");
  if (!a || !b || st.noLive === true || st.cancelled === true || st.phase === "landed" || !/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !(now > depart) || now > arrive + 6 * 60 * MIN) return null;
  // its times, to find a plane that flies under another name (KL 1013 is KLM77C on the radio, 1 Jan 2027)
  const q = `flight=${flight}&ax=${a.lat}&ay=${a.lng}&bx=${b.lat}&by=${b.lng}${arrive > depart ? `&dep=${depart}&arr=${arrive}` : ""}`;
  if (!asked.has(q)) {
    const key = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
    asked.set(q, fetch(`${(Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "")}/functions/v1/plane-position?${q}`, { headers: { apikey: key, Authorization: `Bearer ${key}` }, signal: AbortSignal.timeout(12_000) })
      .then((r) => (r.ok ? r.json() : null)).catch(() => null));
  }
  return await asked.get(q);
}
/** the same for a push: where it is, how high, how fast. Nothing for a plane on the ground */
const onBoard = (row: Row, p: unknown, a: Place | null, b: Place | null): Facts =>
  p && a && b ? facts(String(row.state.flightNumber ?? "").toUpperCase().replace(/\s+/g, ""), p, a, b, Date.parse(row.depart_at ?? ""), Date.now()) : null;
const bytes = (v: unknown) => new TextEncoder().encode(JSON.stringify(v)).length;

// ---- N169 Android: the same flight updates over Google's push service (Firebase Cloud Messaging, free) ----
// Secret FCM_SERVICE_ACCOUNT: the Firebase project's service-account JSON (Project settings › Service accounts ›
// Generate new private key). Rows are "fcm:<token>". Data messages only: the phone's StayOddsFcmService updates its
// live flight notification itself, and shows the alert when there is one.
let fcmAuth: { token: string; at: number } | null = null;
async function fcmAccessToken(): Promise<{ token: string; project: string } | null> {
  const raw = Deno.env.get("FCM_SERVICE_ACCOUNT");
  if (!raw) return null;
  let sa: any;
  try { sa = JSON.parse(raw); } catch { return null; }
  if (fcmAuth && Date.now() - fcmAuth.at < 50 * MIN) return { token: fcmAuth.token, project: sa.project_id };
  const enc = (o: unknown) => b64url(new TextEncoder().encode(JSON.stringify(o)));
  const now = Math.floor(Date.now() / 1000);
  const unsigned = `${enc({ alg: "RS256", typ: "JWT" })}.${enc({ iss: sa.client_email, scope: "https://www.googleapis.com/auth/firebase.messaging", aud: "https://oauth2.googleapis.com/token", iat: now, exp: now + 3600 })}`;
  const pem = String(sa.private_key).replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  const der = Uint8Array.from(atob(pem), (c) => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("pkcs8", der, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, new TextEncoder().encode(unsigned));
  const r = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: `grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=${unsigned}.${b64url(sig)}`,
  });
  const j = r.ok ? await r.json() : null;
  if (!j?.access_token) return null;
  fcmAuth = { token: j.access_token, at: Date.now() };
  return { token: j.access_token, project: sa.project_id };
}
async function pushAndroid(row: Row, alert?: Alert, plane: Facts = null, landedNow = false): Promise<number> {
  const auth = await fcmAccessToken();
  if (!auth) return 0;
  const st = row.state, ending = !!st.endedAt;
  const data: Record<string, string> = {};
  if (row.depart_at) data.departAtMs = String(Date.parse(row.depart_at));
  if (row.arrive_at) data.arriveAtMs = String(Date.parse(row.arrive_at));
  for (const k of ["gate", "departNew", "arriveNew", "baggage", "arriveTerminal", "homeArrive", "flightDate", "divertedTo", "divertedCity"]) if (typeof st[k] === "string" && st[k]) data[k] = st[k];
  const stage = stageNow(row, Date.now()), ahead = row.arrive_at != null && Date.parse(row.arrive_at) > Date.now();
  // "air" is left out while the landing is still to come: the apps already out show it by the clock anyway, and with the word kept they went on
  // saying it after the landing time once the internet was gone. An app that sorts that out itself says so when it signs up (facts)
  data.phase = stage === "air" && ahead && st.facts !== true ? "" : stage;
  if (st.leftAt || stage === "air") data.leftAtMs = String(st.leftAt ?? Date.parse(row.depart_at ?? ""));
  if (st.liveKnown === true) data.liveKnown = "1";
  if (typeof st.delayMinutes === "number") data.delayMinutes = String(st.delayMinutes);
  if (st.cancelled === true) data.cancelled = "1";
  // whose news it is and when it was sent, so a message that comes late can't put old times back (read from the next Android version on)
  if (st.flightNumber) data.flightNumber = String(st.flightNumber).toUpperCase().replace(/\s+/g, "");
  data.sentAtMs = String(Date.now());
  if (st.downAt) data.groundAtMs = String(st.downAt);
  if (st.landedAt) data.landedAtMs = String(st.landedAt);
  if (st.diverted === true) data.diverted = "1";
  if (ending) data.ended = "1";
  if (alert) { data.alertTitle = alert.title; data.alertBody = alert.body; }
  // always sent while it is known, "" otherwise, so an old place never stays on the card
  data.plane = packed(plane, (text) => bytes({ ...data, plane: text }));
  // high priority only when something changed (Android limits high-priority messages that show nothing). A sleeping phone gets the quiet
  // ones when it wakes, for up to an hour: only the newest is kept for it, whichever flight it is about, and never in the place of one with an alert. The last word is
  // kept half a day for an app that checks whose it is; the others put any message on the card they have by then, and clear it by their own clock
  const android = { priority: alert || landedNow || ending ? "high" : "normal", ttl: ending && st.facts === true ? "43200s" : "3600s", ...(alert ? {} : { collapse_key: "flight" }) };
  const r = await fetch(`https://fcm.googleapis.com/v1/projects/${auth.project}/messages:send`, {
    method: "POST",
    headers: { authorization: `Bearer ${auth.token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ message: { token: row.token.slice(4), data, android } }),
  });
  if (r.status === 404 || r.status === 400) await forget(row);
  return r.status;
}

// N259 (Oliver 28 Dec 2026): "Boarding soon" once, 45 minutes before take-off, with StayOdds closed. iPhone cards only: an
// Android phone says it by itself (LiveFlightTicker.kt)
function boardingSoon(row: Row): Alert | undefined {
  const st = row.state, left = row.depart_at ? Date.parse(row.depart_at) - Date.now() : NaN;
  if (!(left > 5 * MIN && left <= 45 * MIN) || st.toldBoarding === true || st.cancelled === true || st.diverted === true || !st.flightNumber) return undefined;
  const code = String(st.flightNumber).toUpperCase().replace(/\s+/g, "").replace(/^([A-Z0-9]{2})(\d)/, "$1 $2");
  return { title: `${code}: boarding soon`, body: st.gate ? `Gate ${st.gate} · ${st.fromCode ?? ""} → ${st.toCode ?? ""}` : `${st.fromCode ?? ""} → ${st.toCode ?? ""}` };
}

// N172: reload the phone's flight widgets (iOS 26 WidgetKit push; same Apple push path, so plane messaging Wi-Fi too).
// Never kept for a phone that is out of reach: Apple keeps one push for an app, and the card's own (its end above all) must be the one.
// The widget then takes the Lock Screen card's new times (N171). Only when something changed: Apple budgets these.
const WIDGETS_AFTER = Number(Deno.env.get("WIDGETS_AFTER_MS") ?? 3000);
async function pushWidgets(token: string, jwt: string): Promise<number> {
  if (!/^[0-9a-f]{32,400}$/i.test(token)) return 0;
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const r = await fetch(`https://${host}/3/device/${token}`, {
    method: "POST",
    headers: { authorization: `bearer ${jwt}`, "apns-topic": "com.stayodds.app.push-type.widgets", "apns-push-type": "widgets", "apns-priority": "5", "apns-expiration": "0" },
    body: JSON.stringify({ aps: { "content-changed": true } }),
  });
  return r.status;
}

async function push(row: Row, jwt: string, alert?: Alert, plane: Facts = null, urgent = false): Promise<number> {
  const now = Date.now(), stage = stageNow(row, now);
  const depart = row.depart_at ? Date.parse(row.depart_at) : null;
  const arrive = row.arrive_at ? Date.parse(row.arrive_at) : null;
  const target = Date.parse(row.target_at);
  // counting down to departure first, then to landing
  const goal = depart && depart > now ? depart : arrive ?? target;
  const left = Math.max(0, goal - now);
  const st = row.state ?? {};
  const ending = !!st.endedAt, since = Number(st.endedAt ?? now);
  const contentState: Record<string, unknown> = {
    subtitle: st.subtitle ?? "",
    targetDate: swiftDate(target),
    hasStarlink: Boolean(st.hasStarlink),
    statusLabel: st.statusLabel ?? "FLIGHT",
    pushedAt: swiftDate(now),
    hoursLeft: Math.floor(left / (60 * MIN)),
    minutesLeft: Math.floor((left % (60 * MIN)) / MIN),
  };
  if (typeof st.stayOdds === "number") contentState.stayOdds = st.stayOdds;
  if (depart) contentState.departAt = swiftDate(depart);
  if (arrive) contentState.arriveAt = swiftDate(arrive);
  if (st.homeArrive) contentState.homeArrive = st.homeArrive;
  if (st.gate) contentState.gate = st.gate;
  // keep what the app last knew (delay, new times, belt, cancelled), so a push never puts the old times back
  // (Oliver 11 Dec, BA800: the island and the Lock Screen disagreed after a push)
  if (typeof st.delayMinutes === "number") contentState.delayMinutes = st.delayMinutes;
  for (const k of ["departNew", "arriveNew", "baggage", "arriveTerminal", "wxTemp", "wxSymbol", "wxWords", "homeTz", "homeName"]) if (typeof st[k] === "string" && st[k]) contentState[k] = st[k];
  // in the air the card puts its own T in front of the terminal ("TT2", Oliver 29 Dec 2026), and only shows it with no weather
  if (contentState.arriveTerminal && !contentState.wxTemp && st.phase !== "landed") delete contentState.arriveTerminal;
  // 1.5.3: the live home clock on the card (Oliver 20 Dec: home time visible at all times); a push must not drop it
  if (typeof st.homeAway === "boolean") contentState.homeAway = st.homeAway;
  if (st.cancelled === true) contentState.cancelled = true;
  if (st.liveKnown === true) contentState.liveKnown = true;
  // "air" only when the clock would not say so by itself, as for Android: a card with no internet says "Landed" at its landing time then
  if (stage === "landed" || (stage === "air" && (st.facts === true || !(depart && depart <= now && arrive && arrive > now)))) contentState.phase = stage;
  // what was heard, and when (the cards read these from 1.9.4 on, the ones before leave them)
  if (stage === "air" && !st.leftAt && depart) contentState.leftAt = swiftDate(depart);
  for (const k of ["downAt", "leftAt", "landedAt"]) if (typeof st[k] === "number") contentState[k] = swiftDate(st[k]);
  for (const k of ["divertedTo", "divertedCity"]) if (typeof st[k] === "string" && st[k]) contentState[k] = st[k];
  // the same moment as the stale date below: the card only knows that it is out of date, not since when (read from 1.9.4 on)
  const stale = Math.floor(staleAt(row, now) / 1000);
  contentState.staleAt = swiftDate(stale * 1000);
  const aps: Record<string, unknown> = {
    timestamp: Math.floor(now / 1000),
    event: ending ? "end" : "update",
    "content-state": contentState,
    // the landing time: with no internet that is the one moment Apple draws the card again, and it says "Landed" (1 Jan 2027)
    "stale-date": stale,
  };
  // gone at once, and said again with the same time, so a phone that comes back into reach hours later takes the card away there and then
  if (ending) aps["dismissal-date"] = Math.floor(since / 1000);
  if (alert && !ending) aps.alert = { title: alert.title, body: alert.body };
  const aboard = ending ? "" : packed(plane, (text) => bytes({ aps: { ...aps, "content-state": { ...contentState, plane: text } } }));
  if (aboard) contentState.plane = aboard;
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const res = await fetch(`https://${host}/3/device/${row.token}`, {
    method: "POST",
    headers: {
      authorization: `bearer ${jwt}`,
      "apns-topic": TOPIC,
      "apns-push-type": "liveactivity",
      // 5 = quiet, doesn't use the Live Activity's high-priority budget; 10 only for an alert, for "in the air" and "landed", and for the end
      "apns-priority": alert || urgent || (ending && now - since < 60 * MIN) ? "10" : "5",
      // how long Apple keeps it for a phone that is out of reach: the end for 12 hours, news for an hour, a plain update until the next ones
      "apns-expiration": String(Math.floor(now / 1000) + (ending ? 12 * 3600 : alert || urgent ? 3600 : 15 * 60)),
    },
    body: JSON.stringify({ aps }),
  });
  if (res.status === 410 || res.status === 400 || (ending && now - since >= AGAIN)) await forget(row);
  return res.status;
}

// ---- N137 push-to-start (Oliver 13 Dec, "like Flighty"): the flight card appears on the Lock Screen by itself ----
// Rows for this live in the same table, token "start:<push-to-start token>:<n>", state {kind:"start", payload}, and
// target_at = when to send: 12 hours before take-off, then every 7.5 hours until it lands (startSlots), because Apple
// ends a card after 8 hours (29 Dec 2026: the card of T-12 h was gone from the island four hours before take-off). Each row is sent once, then deleted.
/** a late flight's rows are kept this long after the timetable's landing */
const LATEST = 8 * 60 * MIN;
const START_FIELDS = ["tripName", "title", "flightCode", "mode", "deepLink", "fromCode", "toCode", "fromCity", "toCity", "departTime",
  "arriveTime", "imageKey", "regionKey", "nights", "seat", "terminal", "arrival", "airlineLogoKey", "aircraftLogoKey", "aircraft",
  "hotelName", "hotelLogoKey", "destFlag"];

/** how the alert reads: true at any hour, the evening before too */
function startTitle(flight: string, depart: number | null, now: number): string {
  const name = flight || "Your flight";
  if (!depart) return name;
  const h = Math.round((depart - now) / (60 * MIN));
  return h >= 2 ? `${name} leaves in ${h} hours` : depart > now ? `${name} leaves soon` : `${name} is on its way`;
}

async function pushStart(row: Row, jwt: string, news: { delay: number; arrDelay: number } = { delay: 0, arrDelay: 0 }): Promise<number> {
  const now = Date.now();
  const device = row.token.split(":")[1] ?? "";
  const p = ((row.state ?? {}) as { payload?: Record<string, unknown> }).payload ?? {};
  // as late as it is known to be (the next tick says so in words)
  const depart = row.depart_at ? Date.parse(row.depart_at) + (news.delay >= 5 ? news.delay : 0) * MIN : null;
  const arrive = row.arrive_at ? Date.parse(row.arrive_at) + (Math.abs(news.arrDelay) >= 5 ? news.arrDelay : 0) * MIN : null;
  const target = arrive ?? (depart ? depart + 3 * 60 * MIN : now + 60 * MIN);
  const attributes: Record<string, unknown> = { tripName: "Your trip", title: "", mode: "flight", deepLink: "stayodds://my-trips" };
  for (const k of START_FIELDS) if (p[k] !== undefined && p[k] !== null && p[k] !== "") attributes[k] = p[k];
  const contentState: Record<string, unknown> = {
    subtitle: String(p.subtitle ?? ""),
    targetDate: swiftDate(target),
    hasStarlink: false,
    statusLabel: String(p.statusLabel ?? "FLIGHT"),
  };
  if (typeof p.stayOdds === "number") contentState.stayOdds = p.stayOdds;
  if (depart) contentState.departAt = swiftDate(depart);
  if (arrive) contentState.arriveAt = swiftDate(arrive);
  if (typeof p.homeArrive === "string") contentState.homeArrive = p.homeArrive;
  if (typeof p.gate === "string" && p.gate) contentState.gate = p.gate;
  // 1.4.2: the weather where you land (temperature, SF Symbol, words), kept on every push
  for (const k of ["wxTemp", "wxSymbol", "wxWords", "homeTz", "homeName"]) if (typeof p[k] === "string" && p[k]) contentState[k] = p[k];
  if (typeof p.homeAway === "boolean") contentState.homeAway = p.homeAway;
  contentState.staleAt = swiftDate(Math.floor(target / 1000) * 1000);
  const flight = String(p.flightNumber ?? "").trim();
  const route = `${p.fromCode ?? ""} → ${p.toCode ?? ""}`;
  const aps: Record<string, unknown> = {
    timestamp: Math.floor(now / 1000),
    event: "start",
    "attributes-type": "StayOddsTripAttributes",
    attributes,
    "content-state": contentState,
    "stale-date": Math.floor(target / 1000),
    alert: { title: startTitle(flight, depart, now), body: p.departTime && news.delay < 5 ? `${route} leaves ${p.departTime}` : route },
  };
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const res = await fetch(`https://${host}/3/device/${device}`, {
    method: "POST",
    headers: { authorization: `bearer ${jwt}`, "apns-topic": TOPIC, "apns-push-type": "liveactivity", "apns-priority": "10",
      // a phone that is off gets it when it is back, but not once the flight is about to land
      "apns-expiration": String(Math.floor(Math.max(now + 15 * MIN, Math.min(now + 7.5 * 60 * MIN, target - 30 * MIN)) / 1000)) },
    body: JSON.stringify({ aps }),
  });
  // kept (marked sent) until the flight lands, not deleted: the card Apple starts registers its own update token with
  // only what's on the card, no flight number or date, so the 5-minute look-ups never ran and the gate never arrived
  // (Oliver 19 Dec, LO 492: gate E20 known, Lock Screen "Gate –"). register fills those in from this row.
  if (res.status === 200) await db().from("live_activity_pushes").update({ state: { ...row.state, kind: "sent" } }).eq("token", row.token);
  else await db().from("live_activity_pushes").delete().eq("token", row.token);
  return res.status;
}

// The flight details a card needs for its look-ups (flight number, local date, airports, timetable times), from the
// push-to-start row Apple's card came from. Matched on the card's flight code and departure time.
async function enrichFromStart(state: Record<string, any>, flightCode: unknown, departAt: number | null): Promise<Record<string, any>> {
  if (state.flightNumber && state.flightDate) return state;
  const code = typeof flightCode === "string" ? flightCode.trim() : "";
  if (!code) return state;
  const { data } = await db().from("live_activity_pushes").select("state,depart_at,arrive_at").like("token", "start:%").eq("state->payload->>flightCode", code).limit(200);
  // other people fly on it too: the row whose words are this card's own comes first
  const like = (r: Row) => ["subtitle", "homeArrive", "statusLabel", "stayOdds"].filter((k) => (r.state.payload?.[k] ?? null) === (state[k] ?? null)).length;
  const hit = ((data ?? []) as Row[]).filter((r) => {
    const p = r.state?.payload;
    if (!p || String(p.flightCode ?? "").trim() !== code) return false;
    const d = r.depart_at ? Date.parse(r.depart_at) : NaN;
    return departAt == null || !Number.isFinite(d) || Math.abs(d - departAt) < 12 * 60 * MIN;
  }).sort((x, y) => like(y) - like(x))[0];
  const p = (hit?.state as any)?.payload;
  if (!p) return state;
  // the weather and home's clock are one person's (°C or °F, their own home): only from a row that is this card's in every word
  const own = like(hit!) === 4;
  return {
    ...state,
    flightNumber: state.flightNumber ?? p.flightNumber ?? code.split(" · ")[0],
    flightDate: state.flightDate ?? p.flightDate ?? null,
    fromCode: state.fromCode ?? p.fromCode ?? null,
    toCode: state.toCode ?? p.toCode ?? null,
    schedDepartAt: state.schedDepartAt ?? (hit!.depart_at ? Date.parse(hit!.depart_at) : null),
    schedArriveAt: state.schedArriveAt ?? (hit!.arrive_at ? Date.parse(hit!.arrive_at) : null),
    // the card's own first: somebody else on the flight has another home
    homeArriveBase: state.homeArriveBase ?? state.homeArrive ?? (own ? p.homeArrive : null) ?? null,
    ...(own ? Object.fromEntries(["wxTemp", "wxSymbol", "wxWords", "homeTz", "homeName", "homeAway"].filter((k) => state[k] == null && p[k] != null).map((k) => [k, p[k]])) : {}),
    gate: state.gate ?? p.gate ?? null,
  };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  let body: any;
  try {
    body = await req.json();
  } catch {
    return json({ error: "bad json" }, 400);
  }

  // yes/no only (never the value): is the Android push key set, and can it sign in to Google? (20 Dec: the GitHub
  // token can't list secret names, so this is how a session checks N169 without asking Oliver)
  if (body?.action === "health") {
    const raw = Deno.env.get("FCM_SERVICE_ACCOUNT");
    const auth = raw ? await fcmAccessToken().catch(() => null) : null;
    const { count } = await db().from("live_activity_pushes").select("token", { count: "exact", head: true }).like("token", "fcm:%");
    return json({ fcmKeySet: !!raw, fcmSignIn: !!auth, fcmPhones: count ?? 0 });
  }

  if (body?.action === "register") {
    const token = String(body.token ?? "");
    if (!/^[0-9a-f]{32,400}$/i.test(token)) return json({ error: "bad token" }, 400);
    const target = Number(body.targetAt);
    if (!Number.isFinite(target)) return json({ error: "bad time" }, 400);
    const iso = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? new Date(v).toISOString() : null);
    // flights only up to 2 days away and no longer than a day in the air: keeps the table (and pushes) small
    if (target > Date.now() + 48 * 60 * MIN) return json({ ok: false, reason: "too far ahead" });
    const given = typeof body.state === "object" && body.state ? body.state : {};
    // a card Apple started by itself sends no flight number or date: take them from the row that started it
    const state = await enrichFromStart({ ...given, flightCode: given.flightCode ?? body.flightCode ?? null }, body.flightCode, typeof body.departAt === "number" ? body.departAt : null).catch(() => given);
    // the app signs the same card up again each time it is opened: an alert already sent stays sent, and what was heard stays heard
    const { data: had } = await db().from("live_activity_pushes").select("state").eq("token", token).maybeSingle();
    const kept = { ...revive(keepOld(state, had?.state), Number(body.arriveAt), Date.now()), reg: Date.now() };
    const { error } = await db().from("live_activity_pushes").upsert({
      token,
      state: kept,
      depart_at: iso(body.departAt),
      arrive_at: iso(body.arriveAt),
      target_at: new Date(target).toISOString(),
    });
    if (error) return json({ error: error.message }, 500);
    // the first update straight away, so the island shows "1h / 29m" within seconds
    const jwt = await apnsJwt();
    if (jwt) {
      const { data } = await db().from("live_activity_pushes").select("*").eq("token", token).single();
      if (data) {
        const row = data as Row, [a, b] = await Promise.all([airport(row.state.fromCode), airport(row.state.toCode)]);
        await push(row, jwt, undefined, onBoard(row, await askPlane(row, new Map(), a, b).catch(() => null), a, b));
      }
    }
    return json({ ok: true });
  }

  if (body?.action === "register_android") {
    const token = String(body.token ?? "");
    if (!/^[\w:-]{20,400}$/.test(token)) return json({ error: "bad token" }, 400);
    const target = Number(body.targetAt);
    if (!Number.isFinite(target) || target > Date.now() + 48 * 60 * MIN) return json({ ok: false, reason: "too far ahead" });
    const iso = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? new Date(v).toISOString() : null);
    const state = typeof body.state === "object" && body.state ? body.state : {};
    const { data: had } = await db().from("live_activity_pushes").select("state").eq("token", `fcm:${token}`).maybeSingle();
    const { error } = await db().from("live_activity_pushes").upsert({ token: `fcm:${token}`, state: { ...revive(keepOld(state, had?.state), Number(body.arriveAt), Date.now()), reg: Date.now() }, depart_at: iso(body.departAt), arrive_at: iso(body.arriveAt), target_at: new Date(target).toISOString() });
    if (error) return json({ error: error.message }, 500);
    return json({ ok: true });
  }

  // the flight was deleted, or its card closed for good: nothing more is sent about it
  if (body?.action === "unregister") {
    const token = String(body.token ?? "");
    if (!/^[\w:-]{20,400}$/.test(token)) return json({ error: "bad token" }, 400);
    await db().from("live_activity_pushes").delete().eq("token", /^[0-9a-f]{32,400}$/i.test(token) ? token : `fcm:${token}`);
    return json({ ok: true });
  }

  if (body?.action === "register_start") {
    const token = String(body.token ?? "");
    if (!/^[0-9a-f]{32,400}$/i.test(token)) return json({ error: "bad token" }, 400);
    const now = Date.now();
    const flights = Array.isArray(body.flights) ? body.flights.slice(0, 6) : [];
    // this phone's list replaces what it sent before
    await db().from("live_activity_pushes").delete().like("token", `start:${token}:%`);
    const rows: Record<string, unknown>[] = [];
    let n = 0;
    // in time order, so a connection knows the flight before it
    const sorted = [...flights].sort((a: any, b: any) => Number(a?.departAt) - Number(b?.departAt));
    let prevLand: number | null = null, prev: Record<string, unknown> | null = null;
    for (const f of sorted) {
      const dep = Number(f?.departAt), arr = f?.arriveAt == null ? null : Number(f.arriveAt);
      if (!Number.isFinite(dep) || dep > now + 8 * 24 * 60 * MIN || typeof f?.payload !== "object") continue;
      const land = arr && Number.isFinite(arr) && arr > dep ? arr : dep + 3 * 60 * MIN;
      // a connection (the flight before lands within 12 hours of this one leaving): its card starts when that flight
      // lands, not 12 hours ahead with both cards on the Lock Screen at once (Oliver 19 Dec, TOS → WAW → LHR)
      const after = prevLand != null && prevLand < dep && prevLand > dep - 12 * 60 * MIN ? prevLand + 5 * MIN : null;
      const before = after != null ? prev : null, p = f.payload as Record<string, unknown>;
      prevLand = land;
      prev = { flightNumber: p.flightNumber ?? null, flightDate: p.flightDate ?? null, fromCode: p.fromCode ?? null, toCode: p.toCode ?? null, schedDepartAt: dep, schedArriveAt: land };
      if (land + LATEST < now) continue;
      const state = { kind: "start", payload: f.payload, ...(before ? { before } : {}) };
      const base = { state, depart_at: new Date(dep).toISOString(), arrive_at: arr && Number.isFinite(arr) && arr > dep ? new Date(arr).toISOString() : null };
      // a time already gone needs no push: the app is open as it signs up, and shows the card itself. Kept as "sent" so a
      // card can still find its flight's details
      for (const at of startSlots(after ?? dep - 12 * 60 * MIN, land)) {
        const past = at < now;
        rows.push({ ...base, state: { ...state, kind: past ? "sent" : "start" }, token: `start:${token}:${n++}`, target_at: new Date(at).toISOString() });
      }
      // for a flight that is very late: looked at then, and used only if it is still to land
      for (const at of spareSlots(after ?? dep - 12 * 60 * MIN, land)) if (at > now) rows.push({ ...base, state: { ...state, spare: true }, token: `start:${token}:${n++}`, target_at: new Date(at).toISOString() });
    }
    if (rows.length) {
      const { error } = await db().from("live_activity_pushes").insert(rows);
      if (error) return json({ error: error.message }, 500);
    }
    return json({ ok: true, flights: rows.length });
  }

  if (body?.action === "tick") {
    // No shared secret to manage: a tick runs at most once every 4 minutes, whoever calls it (pg_cron every 5).
    const now = Date.now();
    const { data: last } = await db().from("live_activity_ticks").select("last_at").eq("id", 1).maybeSingle();
    if (last?.last_at && now - new Date(last.last_at).getTime() < 240_000) return json({ ok: true, skipped: "too soon" });
    await db().from("live_activity_ticks").upsert({ id: 1, last_at: new Date(now).toISOString() });
    const jwt = await apnsJwt();
    // no Apple key: the Android phones still hear
    // every card on show, and only the starts that are due: it used to take the first 500 rows of any kind, and phones past
    // that heard nothing (31 Dec 2026)
    const cards = await pages((a, b) => db().from("live_activity_pushes").select("*").not("token", "like", "start:%").order("token").range(a, b));
    const due = await pages((a, b) => db().from("live_activity_pushes").select("*").like("token", "start:%").lte("target_at", new Date(now).toISOString()).order("token").range(a, b));
    if (!cards || !due) return json({ error: "could not read the list" }, 500);
    let sent = 0, started = 0, late = 0;
    const asked = new Map<string, Promise<unknown>>();
    const until = now + 120_000; // the next tick starts afresh, with the flights in another order
    await inTurns(due as Row[], 10, async (row) => {
      if (Date.now() > until) { late++; return; }
      // N137: due, and the flight hasn't landed yet
      const depart = Date.parse(row.depart_at ?? row.target_at), arrive = row.arrive_at ? Date.parse(row.arrive_at) : depart + 3 * 60 * MIN;
      if (arrive + LATEST < now) { await forget(row); return; }
      if (row.state?.kind === "sent" || !jwt) return; // already started; kept for register's look-up
      // is it still going, and has the flight before it landed? free looks only
      const p = (row.state.payload ?? {}) as Record<string, unknown>, before = row.state.before as Leg | undefined;
      const news = p.noLive === true ? null : await askStatus({ ...p, schedDepartAt: depart, schedArriveAt: row.arrive_at ? arrive : null }, asked, true);
      const first = before && p.noLive !== true ? { arrive: Number(before.schedArriveAt), news: await askStatus(before, asked, true) } : null;
      const what = startNow({ depart, arrive, spare: row.state.spare === true, news, before: first }, now);
      if (what === "wait") return; // asked again at the next tick
      if (what === "skip") { await db().from("live_activity_pushes").update({ state: { ...row.state, kind: "sent" } }).eq("token", row.token); return; }
      if ((await pushStart(row, jwt, news ? lateness(news) : undefined).catch(() => 0)) === 200) started++;
    });
    // the same phone (its widgets' token) has the card of a later flight as well
    const byPhone = new Map<string, Row[]>();
    for (const c of cards as Row[]) { const w = c.state?.widgetToken; if (typeof w === "string" && w) byPhone.set(w, [...(byPhone.get(w) ?? []), c]); }
    const goesOn = (row: Row) => (byPhone.get(row.state.widgetToken) ?? []).some((c) => {
      const later = Date.parse(c.depart_at ?? "") - Date.parse(row.depart_at ?? "");
      return c.token !== row.token && !c.state.endedAt && c.state.cancelled !== true && later > 0 && Date.parse(c.depart_at!) - Date.parse(row.arrive_at ?? row.target_at) < 12 * 60 * MIN;
    });
    const one = async (row: Row) => {
      const android = row.token.startsWith("fcm:");
      if (!android && !jwt) return;
      row.state = row.state ?? {};
      // the end, said again for a phone that was out of reach: nothing is asked any more
      if (row.state.endedAt) { if (android) await forget(row); else if (sayEnd(row.state.endedAt, now)) await push(row, jwt!); return; }
      let next = row;
      if (!row.state.flightNumber && row.state.flightCode) next = { ...row, state: await enrichFromStart(row.state, row.state.flightCode, row.depart_at ? Date.parse(row.depart_at) : null).catch(() => row.state) };
      const [a, b] = await Promise.all([airport(next.state.fromCode), airport(next.state.toCode)]);
      let alert: Alert | undefined;
      // a flight without live updates (the paywall, off for now): its card keeps the timetable countdown
      const l = next.state.noLive === true ? null : await askStatus(next.state, asked);
      if (l) ({ row: next, alert } = readNews(next, l, now, a, b));
      const p = await askPlane(next, asked, a, b).catch(() => null);
      if (p && a && b) next = hearPlane(next, p, a, b, now);
      if (!android && !alert && (alert = boardingSoon(next))) next = { ...next, state: { ...next.state, toldBoarding: true } };
      const over = now >= endsAt(next, now, goesOn(next));
      if (over) next = { ...next, state: { ...next.state, endedAt: now } };
      const changed = differs(row, next), was = Number(row.state.heardUp ?? 0);
      // when it was last heard is written down every ten minutes at most
      const still = JSON.stringify({ ...next.state, heardUp: 0 }) === JSON.stringify({ ...row.state, heardUp: 0 }) && Number(next.state.heardUp ?? 0) - was < 10 * MIN;
      // its phone has just signed up again: what it said stands, and the next tick goes on from there
      if ((changed || !still) && !(await save(row, next.state, { depart_at: next.depart_at, arrive_at: next.arrive_at }))) return;
      const was0 = stageNow(row, now), moved = stageNow(next, now) !== was0, landedNow = moved && next.state.phase === "landed";
      // no old place once it should have landed
      const plane = now < Date.parse(next.arrive_at ?? next.target_at) || stageNow(next, now) === "air" ? onBoard(next, p, a, b) : null;
      const s = android ? await pushAndroid(next, alert, plane, landedNow).catch(() => 0) : await push(next, jwt!, alert, plane, landedNow || (moved && stageNow(next, now) === "air")).catch(() => 0);
      if (s === 200) sent++;
      // the alert went nowhere: the next tick tells it
      else if (alert && !over && (s === 0 || s === 429 || s >= 500)) {
        const o = row.state, back = { toldDelay: o.toldDelay ?? o.delayMinutes ?? 0, toldGate: o.toldGate ?? o.gate ?? "", toldBelt: o.toldBelt ?? o.baggage ?? "", toldLate: o.toldLate ?? 0, toldBoarding: o.toldBoarding ?? null, cancelled: o.cancelled ?? false, diverted: o.diverted ?? false, cancelledAt: o.cancelledAt ?? null, divertedAt: o.divertedAt ?? null };
        await save(next, { ...next.state, ...back }).catch(() => false);
      }
      if (android) { if (over && s === 200) await forget(next); return; }
      const wt = next.state.widgetToken;
      // a moment after the card's push, so the card has drawn and saved its new times for the widgets
      if (changed && typeof wt === "string") { await new Promise((r) => setTimeout(r, WIDGETS_AFTER)); await pushWidgets(wt, jwt!).catch(() => 0); }
    };
    // ten flights at a time; phones on the same flight one after another, so the first one's look-up serves them all
    await inTurns(byFlight(cards), 10, async (rows) => {
      for (const row of rows) { if (Date.now() > until) { late++; continue; } await one(row).catch(() => null); }
    });
    if (late) console.error(`tick ran out of time: ${late} rows left for the next one`);
    return json({ ok: true, flights: cards.length, sent, started, late });
  }

  return json({ error: "unknown action" }, 400);
});
