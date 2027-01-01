// Supabase Edge Function: live-activity-push (N35, Flighty-style Dynamic Island countdown)
//
// The app registers a flight's Live Activity push token (POST {action:"register", token, state, departAt,
// arriveAt, targetAt}). Every 5 minutes pg_cron calls POST {action:"tick"} (at most one tick per 4 minutes runs) and
// this sends each live flight's island the time left ("1h" over "29m") through Apple's push service, until
// 20 minutes after landing, then ends it. Free: text-only pushes, Supabase's free Edge Function allowance.
//
// Secrets (Oliver adds them in Supabase → Edge Functions → Secrets):
//   APNS_KEY_P8   the whole .p8 file from Apple (Keys → + → Apple Push Notifications service)
//   APNS_KEY_ID   the key's 10-character Key ID
//   APNS_TEAM_ID  the 10-character Team ID (top right of developer.apple.com/account)
// Deploy with "Verify JWT" OFF (the cron call carries no key; the app sends the publishable key).
// Optional: APNS_SANDBOX=1 for development builds (TestFlight and the App Store use production).

import { startSlots } from "./slots.ts";
import { dataClockMove } from "./dataClock.ts";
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

type Row = {
  token: string;
  state: Record<string, unknown>;
  depart_at: string | null;
  arrive_at: string | null;
  target_at: string;
};

// ---- Messaging Wi-Fi (Oliver 18 Dec, "like Flighty"): planes' free messaging Wi-Fi lets Apple's push service through,
// which is how Live Activities are updated. So each tick refreshes the flight's data on the server (the same
// flight-status lookups and caps the app uses) and pushes it: delay, gate, new times, belt, cancelled, all inside
// Apple's 4 KB. A real change also lights the screen with a short alert. The phone needs no internet of its own.
const hhmm = (iso: string | null | undefined) => (iso && iso.length >= 16 ? iso.slice(11, 16) : "");
const isoMin = (x: string | null | undefined) => (x && x.length >= 16 ? Date.UTC(+x.slice(0, 4), +x.slice(5, 7) - 1, +x.slice(8, 10), +x.slice(11, 13), +x.slice(14, 16)) / MIN : null);
let ownPass: { at: number; v: string } | null = null;
/** says to flight-status that this is our own push sender, which asks for every phone from one address */
async function ownHeader(): Promise<Record<string, string>> {
  try {
    if (!ownPass || Date.now() - ownPass.at > 30 * MIN) ownPass = { at: Date.now(), v: await makePass(Date.now() + 60 * MIN) };
    return { "x-stayodds-own": ownPass.v };
  } catch { return {}; }
}
async function refreshFromFlightData(row: Row): Promise<{ row: Row; alert?: { title: string; body: string }; changed?: boolean }> {
  const st = (row.state ?? {}) as Record<string, any>;
  // a flight without live updates (the paywall, off for now): its card keeps the timetable countdown
  if (st.noLive === true) return { row };
  const flight = String(st.flightNumber ?? "").toUpperCase().replace(/\s+/g, "");
  const date = String(st.flightDate ?? "");
  const schedDep = Number(st.schedDepartAt), schedArr = Number(st.schedArriveAt);
  if (!/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(schedDep)) return { row };
  const base = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "");
  const key = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  let l: any = null;
  try {
    const u = `${base}/functions/v1/flight-status?flight=${flight}&date=${date}&departUtc=${encodeURIComponent(new Date(schedDep).toISOString())}${Number.isFinite(schedArr) ? `&arriveUtc=${encodeURIComponent(new Date(schedArr).toISOString())}` : ""}${/^[A-Z]{3}$/.test(String(st.fromCode ?? "")) && /^[A-Z]{3}$/.test(String(st.toCode ?? "")) ? `&from=${st.fromCode}&to=${st.toCode}` : ""}`;
    const r = await fetch(u, { headers: { apikey: key, Authorization: `Bearer ${key}`, ...(await ownHeader()), ...(typeof st.plusPass === "string" ? { "x-stayodds-pass": st.plusPass } : {}) } });
    const j = r.ok ? await r.json() : null;
    if (j?.status === "live") l = j;
  } catch { /* keep what we have */ }
  if (!l) return { row };
  const act = isoMin(l.depart?.actual), sch = isoMin(l.depart?.scheduled);
  const delay = act != null && sch != null ? Math.max(0, Math.round(act - sch)) : Math.max(0, Math.round(l.depart?.delay ?? 0));
  // ONE landing rule, the same as the app's applyLiveTimes (lib/flightStatus.ts), so the Flights page, Lock Screen card,
  // watch and Android all show one arrival time (Oliver 19 Dec: Flights said "21:37, 23m early" while the card said 22:00
  // and LO 1285 landed after 22:00). Minutes late (negative = early): the data's own estimate when it differs from the
  // timetable, else its arrival delay, else a late departure (15+ min) carried over. While the departure is 15+ min late
  // (before or after take-off) it never lands sooner than the timetable plus (that delay - 20): about 20 minutes can be
  // made up, and a stale early estimate is ignored.
  const tookOff = !!(l.depart?.runway || l.depart?.actual) || l.flightStatus === "active" || l.flightStatus === "landed";
  const estMin = isoMin(l.arrive?.estimated), schMinA = isoMin(l.arrive?.scheduled);
  const noArr = l.arrive?.delay == null && (estMin == null || estMin === schMinA);
  const fromData = estMin != null && schMinA != null && estMin !== schMinA ? Math.round(estMin - schMinA) : typeof l.arrive?.delay === "number" ? Math.round(l.arrive.delay) : noArr && delay >= 15 ? delay : 0;
  // (a landing time worked out from the plane itself needs no such floor: it is what the plane is doing)
  const arrDelay = l.flightStatus !== "landed" && l.arrive?.by !== "plane" && delay >= 15 ? Math.max(fromData, delay - 20, 0) : fromData;
  const term = l.arrive?.terminal ? String(l.arrive.terminal).trim() : "";
  // "12:55 at home" moves with the landing (BA612 18 Dec: the card said 14:05 in Tromsø but still 12:55 at home)
  // a trip that already holds the new time goes onto the data's timetable first, or the minutes count twice (AM 8, 29 Dec 2026:
  // the card printed 03:29 and counted down to 02:19)
  const depMove = dataClockMove(st.departDue, l.depart?.scheduled), arrMove = dataClockMove(st.landDue, l.arrive?.scheduled);
  const landLate = arrDelay + arrMove;
  const homeBase = typeof st.homeArriveBase === "string" ? st.homeArriveBase : typeof st.homeArrive === "string" ? st.homeArrive : "";
  const hm = /^(\d{1,2}):(\d{2})/.exec(homeBase);
  const homeMoved = hm ? homeBase.replace(hm[0], (() => { const t = (((+hm[1] * 60 + +hm[2] + landLate) % 1440) + 1440) % 1440; return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`; })()) : "";
  const next: Record<string, unknown> = {
    delayMinutes: delay >= 5 ? delay : 0,
    departNew: delay >= 5 ? hhmm(l.depart?.actual || l.depart?.estimated) : "",
    // only the airport it leaves from has spoken: the timetable's landing, as the app sent it (29 Dec 2026)
    arriveNew: (Math.abs(arrDelay) >= 5 || arrMove) && (l.arrive?.scheduled || st.landDue) ? new Date(Date.parse((l.arrive?.scheduled || st.landDue) + "Z") + (Math.abs(arrDelay) >= 5 ? arrDelay : 0) * MIN).toISOString().slice(11, 16) : "",
    // the stage from the flight data, so the card never says "Landed" while the flight is in the air (and never stays
    // "in the air" more than 20 minutes past the landing time if the data stops)
    phase: l.flightStatus === "landed" ? "landed" : tookOff && Number.isFinite(schedArr) && Date.now() < schedArr + (landLate + 20) * MIN ? "air" : "",
    ...(l.depart?.gate ? { gate: String(l.depart.gate) } : {}),
    ...(l.arrive?.baggage ? { baggage: String(l.arrive.baggage) } : {}),
    ...(term ? { arriveTerminal: /^\d+[A-Z]?$/i.test(term) ? `T${term}` : term } : {}),
    cancelled: l.flightStatus === "cancelled",
    // live data has been heard: the cards say "On time" only from here on, "Scheduled" before (N254)
    liveKnown: true,
    ...(homeMoved ? { homeArrive: homeMoved } : {}),
  };
  const changed = Object.entries(next).filter(([k, v]) => (st[k] ?? (typeof v === "string" ? "" : typeof v === "number" ? 0 : false)) !== v);
  if (!changed.length) return { row };
  const ch = Object.fromEntries(changed);
  const state = { ...st, ...(homeBase && !st.homeArriveBase ? { homeArriveBase: homeBase } : {}), ...next };
  const depart_at = new Date(schedDep + (depMove + (delay >= 5 ? delay : 0)) * MIN).toISOString();
  const arrive_at = Number.isFinite(schedArr) ? new Date(schedArr + (arrMove + (Math.abs(arrDelay) >= 5 ? arrDelay : 0)) * MIN).toISOString() : row.arrive_at;
  const code = flight.replace(/^([A-Z0-9]{2})(\d)/, "$1 $2");
  let alert: { title: string; body: string } | undefined;
  if (ch.cancelled === true) alert = { title: `${code} is cancelled`, body: "Check the airline app for your new flight" };
  else if (typeof ch.delayMinutes === "number" && ch.delayMinutes >= 5 && ch.delayMinutes - Number(st.delayMinutes ?? 0) >= 10) alert = { title: `${code} delayed ${ch.delayMinutes} min`, body: next.departNew ? `Now leaves ${next.departNew}` : "New times on your Lock Screen" };
  else if (ch.gate) alert = { title: `${code}: gate ${ch.gate}`, body: `${st.fromCode ?? ""} → ${st.toCode ?? ""}`.trim() };
  // the plane's own landing time moves by a few minutes now and then: the card always follows, the screen only lights up
  // for ten minutes or more
  else if (ch.arriveNew && (l.arrive?.by !== "plane" || Math.abs(arrDelay - Number(st.toldLate ?? 0)) >= 10)) alert = { title: `${code} now lands ${ch.arriveNew}`, body: st.toCode ? `Arriving ${st.toCode}` : "New landing time" };
  else if (ch.baggage) alert = { title: `Bags on belt ${ch.baggage}`, body: `${code}${next.arriveTerminal ? ` · ${next.arriveTerminal}` : ""}` };
  if (alert) (state as Record<string, unknown>).toldLate = arrDelay;
  await db().from("live_activity_pushes").update({ state, depart_at, arrive_at }).eq("token", row.token);
  return { row: { ...row, state, depart_at, arrive_at }, alert, changed: true };
}

// ---- N250 messaging Wi-Fi (Oliver 27 Dec 2026): where the plane is, how high and how fast, in every push while it is up.
// The height is the one by air pressure, as pilots say it.
// Free: our own plane-position answer (volunteer networks), never a paid look-up. Nothing about the plane's place is saved
// with the phone's row; everyone on the same flight shares one look in a tick.
type Facts = Record<string, unknown> | null;
const airports = new Map<string, Promise<Record<string, any>>>();
async function airport(code: unknown): Promise<{ lat: number; lng: number } | null> {
  const c = String(code ?? "").toUpperCase();
  if (!/^[A-Z]{3}$/.test(c)) return null;
  if (!airports.has(c[0])) airports.set(c[0], fetch(`https://stayodds.com/assets/flight/airports/${c[0]}.json`, { signal: AbortSignal.timeout(4000) }).then((r) => (r.ok ? r.json() : Promise.reject(new Error("no list")))));
  try { const x = (await airports.get(c[0])!)[c]; return Array.isArray(x) ? { lat: x[0], lng: x[1] } : null; } catch { airports.delete(c[0]); return null; }
}
async function planeFacts(row: Row, asked: Map<string, Promise<unknown>>): Promise<Facts> {
  const st = (row.state ?? {}) as Record<string, any>, now = Date.now();
  const depart = row.depart_at ? Date.parse(row.depart_at) : NaN, arrive = row.arrive_at ? Date.parse(row.arrive_at) : NaN;
  const flight = String(st.flightNumber ?? "").toUpperCase().replace(/\s+/g, "");
  if (st.noLive === true || st.cancelled === true || st.phase === "landed" || !/^[A-Z0-9]{2}\d{1,4}[A-Z]?$/.test(flight) || !(now > depart) || now > arrive + 30 * MIN) return null;
  const [a, b] = await Promise.all([airport(st.fromCode), airport(st.toCode)]);
  if (!a || !b) return null;
  // its times, to find a plane that flies under another name (KL 1013 is KLM77C on the radio, 1 Jan 2027)
  const q = `flight=${flight}&ax=${a.lat}&ay=${a.lng}&bx=${b.lat}&by=${b.lng}${arrive > depart ? `&dep=${depart}&arr=${arrive}` : ""}`;
  if (!asked.has(q)) {
    const key = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
    asked.set(q, fetch(`${(Deno.env.get("SUPABASE_URL") ?? "").replace(/\/$/, "")}/functions/v1/plane-position?${q}`, { headers: { apikey: key, Authorization: `Bearer ${key}` }, signal: AbortSignal.timeout(12_000) })
      .then((r) => (r.ok ? r.json() : null)).catch(() => null));
  }
  return facts(flight, await asked.get(q), a, b, depart, now);
}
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
async function pushAndroid(row: Row, alert?: { title: string; body: string }, plane: Facts = null): Promise<number> {
  const auth = await fcmAccessToken();
  if (!auth) return 0;
  const now = Date.now();
  const arrive = row.arrive_at ? Date.parse(row.arrive_at) : Date.parse(row.target_at);
  if (now - arrive > 20 * MIN) {
    await db().from("live_activity_pushes").delete().eq("token", row.token);
    return 0;
  }
  const st = (row.state ?? {}) as Record<string, any>;
  const data: Record<string, string> = {};
  if (row.depart_at) data.departAtMs = String(Date.parse(row.depart_at));
  if (row.arrive_at) data.arriveAtMs = String(Date.parse(row.arrive_at));
  for (const k of ["gate", "departNew", "arriveNew", "baggage", "arriveTerminal", "homeArrive"]) if (typeof st[k] === "string" && st[k]) data[k] = st[k];
  if (typeof st.phase === "string") data.phase = st.phase;
  if (st.liveKnown === true) data.liveKnown = "1";
  if (typeof st.delayMinutes === "number") data.delayMinutes = String(st.delayMinutes);
  if (st.cancelled === true) data.cancelled = "1";
  if (alert) { data.alertTitle = alert.title; data.alertBody = alert.body; }
  // always sent while it is known, "" otherwise, so an old place never stays on the card
  data.plane = packed(plane, (text) => bytes({ ...data, plane: text }));
  const r = await fetch(`https://fcm.googleapis.com/v1/projects/${auth.project}/messages:send`, {
    method: "POST",
    headers: { authorization: `Bearer ${auth.token}`, "Content-Type": "application/json" },
    // high priority only when something changed (Android limits high-priority messages that show nothing)
    body: JSON.stringify({ message: { token: row.token.slice(4), data, android: { priority: alert ? "high" : "normal", ttl: alert ? "3600s" : "600s" } } }),
  });
  if (r.status === 404 || r.status === 400) await db().from("live_activity_pushes").delete().eq("token", row.token);
  return r.status;
}

// N259 (Oliver 28 Dec 2026): "Boarding soon" once, 45 minutes before take-off, with StayOdds closed. iPhone cards only: an
// Android phone says it by itself (LiveFlightTicker.kt)
async function boardingSoon(row: Row): Promise<{ title: string; body: string } | undefined> {
  const st = (row.state ?? {}) as Record<string, any>;
  const left = row.depart_at ? Date.parse(row.depart_at) - Date.now() : NaN;
  if (!(left > 5 * MIN && left <= 45 * MIN) || st.toldBoarding === true || st.cancelled === true || !st.flightNumber) return undefined;
  const { error } = await db().from("live_activity_pushes").update({ state: { ...st, toldBoarding: true } }).eq("token", row.token);
  if (error) return undefined;
  row.state = { ...st, toldBoarding: true };
  const code = String(st.flightNumber).toUpperCase().replace(/\s+/g, "").replace(/^([A-Z0-9]{2})(\d)/, "$1 $2");
  return { title: `${code}: boarding soon`, body: st.gate ? `Gate ${st.gate} · ${st.fromCode ?? ""} → ${st.toCode ?? ""}` : `${st.fromCode ?? ""} → ${st.toCode ?? ""}` };
}

// N172: reload the phone's flight widgets (iOS 26 WidgetKit push; same Apple push path, so plane messaging Wi-Fi too).
// The widget then takes the Lock Screen card's new times (N171). Only when something changed: Apple budgets these.
async function pushWidgets(token: string, jwt: string): Promise<number> {
  if (!/^[0-9a-f]{32,400}$/i.test(token)) return 0;
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const r = await fetch(`https://${host}/3/device/${token}`, {
    method: "POST",
    headers: { authorization: `bearer ${jwt}`, "apns-topic": "com.stayodds.app.push-type.widgets", "apns-push-type": "widgets", "apns-priority": "5" },
    body: JSON.stringify({ aps: { "content-changed": true } }),
  });
  return r.status;
}

async function push(row: Row, jwt: string, alert?: { title: string; body: string }, plane: Facts = null): Promise<number> {
  const now = Date.now();
  const depart = row.depart_at ? Date.parse(row.depart_at) : null;
  const arrive = row.arrive_at ? Date.parse(row.arrive_at) : null;
  const target = Date.parse(row.target_at);
  // counting down to departure first, then to landing
  const goal = depart && depart > now ? depart : arrive ?? target;
  const left = Math.max(0, goal - now);
  const landedFor = arrive ? now - arrive : now - target;
  const ending = landedFor > 20 * MIN;
  const st = row.state ?? {};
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
  if (st.phase === "air" || st.phase === "landed") contentState.phase = st.phase;
  const aps: Record<string, unknown> = {
    timestamp: Math.floor(now / 1000),
    event: ending ? "end" : "update",
    "content-state": contentState,
    // N140: stale 15 minutes after this push (never after landing). While pushes arrive the plane moves on the bar;
    // when they stop (no Wi-Fi) the card goes stale and Apple's own moving timer bar takes over
    // (1.4.0+ cards only, which say so with shortStale: older cards read "stale" as "landed")
    "stale-date": Math.floor((st.shortStale === true ? Math.min(arrive ?? target + 60 * MIN, Math.max(now, depart ?? now) + 15 * MIN) : arrive ?? target) / 1000),
  };
  if (ending) aps["dismissal-date"] = Math.floor(now / 1000) + 15 * 60;
  if (alert && !ending) aps.alert = { title: alert.title, body: alert.body };
  const onBoard = ending ? "" : packed(plane, (text) => bytes({ aps: { ...aps, "content-state": { ...contentState, plane: text } } }));
  if (onBoard) contentState.plane = onBoard;
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const res = await fetch(`https://${host}/3/device/${row.token}`, {
    method: "POST",
    headers: {
      authorization: `bearer ${jwt}`,
      "apns-topic": TOPIC,
      "apns-push-type": "liveactivity",
      // 5 = quiet, doesn't use the Live Activity's high-priority budget; 10 only for a real change with an alert
      "apns-priority": alert ? "10" : "5",
    },
    body: JSON.stringify({ aps }),
  });
  if (ending || res.status === 410 || res.status === 400) {
    await db().from("live_activity_pushes").delete().eq("token", row.token);
  }
  return res.status;
}

// ---- N137 push-to-start (Oliver 13 Dec, "like Flighty"): the flight card appears on the Lock Screen by itself ----
// Rows for this live in the same table, token "start:<push-to-start token>:<n>", state {kind:"start", payload}, and
// target_at = when to send: 12 hours before take-off, then every 7.5 hours until it lands (startSlots), because Apple
// ends a card after 8 hours (29 Dec 2026: the card of T-12 h was gone from the island four hours before take-off). Each row is sent once, then deleted.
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

async function pushStart(row: Row, jwt: string): Promise<number> {
  const now = Date.now();
  const device = row.token.split(":")[1] ?? "";
  const p = ((row.state ?? {}) as { payload?: Record<string, unknown> }).payload ?? {};
  const depart = row.depart_at ? Date.parse(row.depart_at) : null;
  const arrive = row.arrive_at ? Date.parse(row.arrive_at) : null;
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
  for (const k of ["wxTemp", "wxSymbol", "wxWords"]) if (typeof p[k] === "string" && p[k]) contentState[k] = p[k];
  const flight = String(p.flightNumber ?? "").trim();
  const route = `${p.fromCode ?? ""} → ${p.toCode ?? ""}`;
  const aps: Record<string, unknown> = {
    timestamp: Math.floor(now / 1000),
    event: "start",
    "attributes-type": "StayOddsTripAttributes",
    attributes,
    "content-state": contentState,
    "stale-date": Math.floor(Math.min(arrive ?? target, Math.max(now, depart ?? now) + 15 * MIN) / 1000),
    alert: { title: startTitle(flight, depart, now), body: p.departTime ? `${route} leaves ${p.departTime}` : route },
  };
  const host = Deno.env.get("APNS_SANDBOX") === "1" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const res = await fetch(`https://${host}/3/device/${device}`, {
    method: "POST",
    headers: { authorization: `bearer ${jwt}`, "apns-topic": TOPIC, "apns-push-type": "liveactivity", "apns-priority": "10" },
    body: JSON.stringify({ aps }),
  });
  // kept (marked sent) until the flight lands, not deleted: the card Apple starts registers its own update token with
  // only what's on the card, no flight number or date, so the 5-minute look-ups never ran and the gate never arrived
  // (Oliver 19 Dec, LO 492: gate E20 known, Lock Screen "Gate –"). register fills those in from this row.
  if (res.status === 200) await db().from("live_activity_pushes").update({ state: { kind: "sent", payload: p } }).eq("token", row.token);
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
  const hit = ((data ?? []) as Row[]).find((r) => {
    const p = (r.state as any)?.payload;
    if (!p || String(p.flightCode ?? "").trim() !== code) return false;
    const d = r.depart_at ? Date.parse(r.depart_at) : NaN;
    return departAt == null || !Number.isFinite(d) || Math.abs(d - departAt) < 6 * 60 * MIN;
  });
  const p = (hit?.state as any)?.payload;
  if (!p) return state;
  return {
    ...state,
    flightNumber: state.flightNumber ?? p.flightNumber ?? code.split(" · ")[0],
    flightDate: state.flightDate ?? p.flightDate ?? null,
    fromCode: state.fromCode ?? p.fromCode ?? null,
    toCode: state.toCode ?? p.toCode ?? null,
    schedDepartAt: state.schedDepartAt ?? (hit!.depart_at ? Date.parse(hit!.depart_at) : null),
    schedArriveAt: state.schedArriveAt ?? (hit!.arrive_at ? Date.parse(hit!.arrive_at) : null),
    homeArriveBase: state.homeArriveBase ?? p.homeArrive ?? null,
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
    // the app signs the same card up again each time it is opened: an alert already sent stays sent
    const { data: had } = await db().from("live_activity_pushes").select("state").eq("token", token).maybeSingle();
    const old = (had?.state ?? {}) as Record<string, any>;
    if (old.flightNumber && old.flightNumber === (state as any).flightNumber && old.flightDate === (state as any).flightDate) {
      for (const k of ["toldBoarding", "toldLate", "liveKnown"]) if (old[k] !== undefined && (state as any)[k] == null) (state as any)[k] = old[k];
    }
    const { error } = await db().from("live_activity_pushes").upsert({
      token,
      state,
      depart_at: iso(body.departAt),
      arrive_at: iso(body.arriveAt),
      target_at: new Date(target).toISOString(),
    });
    if (error) return json({ error: error.message }, 500);
    // the first update straight away, so the island shows "1h / 29m" within seconds
    const jwt = await apnsJwt();
    if (jwt) {
      const { data } = await db().from("live_activity_pushes").select("*").eq("token", token).single();
      if (data) await push(data as Row, jwt, undefined, await planeFacts(data as Row, new Map()).catch(() => null));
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
    const { error } = await db().from("live_activity_pushes").upsert({ token: `fcm:${token}`, state, depart_at: iso(body.departAt), arrive_at: iso(body.arriveAt), target_at: new Date(target).toISOString() });
    if (error) return json({ error: error.message }, 500);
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
    let prevLand: number | null = null;
    for (const f of sorted) {
      const dep = Number(f?.departAt), arr = f?.arriveAt == null ? null : Number(f.arriveAt);
      if (!Number.isFinite(dep) || dep > now + 8 * 24 * 60 * MIN || typeof f?.payload !== "object") continue;
      const land = arr && Number.isFinite(arr) && arr > dep ? arr : dep + 3 * 60 * MIN;
      // a connection (the flight before lands within 12 hours of this one leaving): its card starts when that flight
      // lands, not 12 hours ahead with both cards on the Lock Screen at once (Oliver 19 Dec, TOS → WAW → LHR)
      const after = prevLand != null && prevLand < dep && prevLand > dep - 12 * 60 * MIN ? prevLand + 5 * MIN : null;
      prevLand = land;
      if (land < now) continue;
      const base = { state: { kind: "start", payload: f.payload }, depart_at: new Date(dep).toISOString(), arrive_at: arr && Number.isFinite(arr) && arr > dep ? new Date(arr).toISOString() : null };
      // a time already gone needs no push: the app is open as it signs up, and shows the card itself. Kept as "sent" so a
      // card can still find its flight's details
      for (const at of startSlots(after ?? dep - 12 * 60 * MIN, land)) {
        const past = at < now;
        rows.push({ ...base, state: { kind: past ? "sent" : "start", payload: f.payload }, token: `start:${token}:${n++}`, target_at: new Date(at).toISOString() });
      }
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
    if (!jwt) return json({ ok: false, reason: "APNs key not set" });
    // every card on show, and only the starts that are due: it used to take the first 500 rows of any kind, and phones past
    // that heard nothing (31 Dec 2026)
    const cards = await pages((a, b) => db().from("live_activity_pushes").select("*").not("token", "like", "start:%").order("token").range(a, b));
    const due = await pages((a, b) => db().from("live_activity_pushes").select("*").like("token", "start:%").lte("target_at", new Date(now).toISOString()).order("token").range(a, b));
    if (!cards || !due) return json({ error: "could not read the list" }, 500);
    let sent = 0, started = 0, late = 0;
    const asked = new Map<string, Promise<unknown>>();
    const until = now + 120_000; // the next tick starts afresh, with the flights in another order
    await inTurns(due, 10, async (row) => {
      if (Date.now() > until) { late++; return; }
      // N137: due, and the flight hasn't landed yet
      const over = (row.arrive_at ? Date.parse(row.arrive_at) : Date.parse(row.depart_at ?? row.target_at) + 3 * 60 * MIN) < now;
      if (over) await db().from("live_activity_pushes").delete().eq("token", row.token);
      else if ((row.state as any)?.kind === "sent") { /* already started; kept for register's look-up */ }
      else if ((await pushStart(row, jwt).catch(() => 0)) === 200) started++;
    });
    const one = async (row: Row) => {
      if (!(row.state as any)?.flightNumber && (row.state as any)?.flightCode) {
        const st = await enrichFromStart(row.state as Record<string, any>, (row.state as any).flightCode, row.depart_at ? Date.parse(row.depart_at) : null).catch(() => null);
        if (st && st.flightNumber) { await db().from("live_activity_pushes").update({ state: st }).eq("token", row.token); row.state = st; }
      }
      const fresh = await refreshFromFlightData(row).catch(() => ({ row } as { row: Row; alert?: { title: string; body: string }; changed?: boolean }));
      const plane = await planeFacts(fresh.row, asked).catch(() => null);
      if (row.token.startsWith("fcm:")) {
        if ((await pushAndroid(fresh.row, fresh.alert, plane).catch(() => 0)) === 200) sent++;
        return;
      }
      const s = await push(fresh.row, jwt, fresh.alert ?? (await boardingSoon(fresh.row)), plane).catch(() => 0);
      const wt = (fresh.row.state as Record<string, any>)?.widgetToken;
      // a moment after the card's push, so the card has drawn and saved its new times for the widgets
      if (fresh.changed && typeof wt === "string") { await new Promise((r) => setTimeout(r, 3000)); await pushWidgets(wt, jwt).catch(() => 0); }
      if (s === 200) sent++;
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
