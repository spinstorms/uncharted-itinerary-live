// The other receivers, asked only when adsb.lol hears nothing for a flight (Oliver, 27 Dec 2026: "how to use them combined with
// the other services as some of them are sending the same data. Figure it out"). One answer always comes from ONE network,
// named with it: they are never mixed, so nothing is counted twice and each is credited for what it really heard.
//   1. adsb.lol      everything, with the line flown (air.ts)
//   2. FlyItalyADSB  the same kind of data from other receivers. Needs the secret FLYITALYADSB_KEY (free: 30 a minute)
//   3. OpenSky       strong where adsb.lol has nobody (all of Delhi, 27 Dec 2026). No key: 400 credits a day; with the secrets
//                    OPENSKY_CLIENT_ID and OPENSKY_CLIENT_SECRET (free account) 4,000
//   4. Airframes.io  what planes say by radio and satellite text, sometimes over the sea. Needs AIRFRAMES_KEY (free: 100 an
//                    hour, 500 a day)
// All four are free for StayOdds while it is free. The day tracking is sold, set FREE_ONLY_FEEDS=off: OpenSky and Airframes
// are for non-commercial use, and stop there and then.
import type { Plane } from "./air.ts";

const MIN = 60_000;
const env = (k: string) => { try { return Deno.env.get(k) ?? ""; } catch { return ""; } };
const free = () => env("FREE_ONLY_FEEDS") !== "off";
async function get(url: string, headers: Record<string, string> = {}, ms = 7000) {
  const r = await fetch(url, { signal: AbortSignal.timeout(ms), headers: { "User-Agent": "StayOdds", ...headers } });
  if (!r.ok) { await r.body?.cancel(); throw Object.assign(new Error(String(r.status)), { status: r.status }); }
  return await r.json();
}
// a source that fails or runs out is left alone for a while, so a flight page never waits for it again and again
const rest = new Map<string, number>();
const resting = (k: string) => (rest.get(k) ?? 0) > Date.now();
const pause = (k: string, e: unknown) => rest.set(k, Date.now() + ((e as { status?: number })?.status === 429 ? 60 : 10) * MIN);

let token = { v: "", until: 0 };
async function openskyHeaders(): Promise<Record<string, string>> {
  const id = env("OPENSKY_CLIENT_ID"), secret = env("OPENSKY_CLIENT_SECRET");
  if (!id || !secret) return {};
  if (token.until < Date.now()) {
    const r = await fetch("https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token", {
      method: "POST", signal: AbortSignal.timeout(6000), body: new URLSearchParams({ grant_type: "client_credentials", client_id: id, client_secret: secret }),
    });
    if (!r.ok) { await r.body?.cancel(); return {}; }
    token = { v: String((await r.json()).access_token ?? ""), until: Date.now() + 25 * MIN };
  }
  return token.v ? { Authorization: `Bearer ${token.v}` } : {};
}

/** OpenSky's row for a plane -> ours. Metres and metres a second there */
export function fromOpenSky(s: any[], nowMs: number): Plane | null {
  if (!Array.isArray(s) || typeof s[5] !== "number" || typeof s[6] !== "number" || typeof s[3] !== "number") return null;
  const at = s[3] * 1000;
  if (nowMs - at > 5 * MIN) return null;
  const high = s[13] ?? s[7], up = typeof s[11] === "number" ? s[11] * 60 : null, ground = !!s[8];
  const call = String(s[1] ?? "").trim(), sq = String(s[14] ?? "");
  return {
    lat: s[6], lng: s[5], ground, at,
    altM: ground ? 0 : typeof high === "number" ? Math.max(0, Math.round(high)) : null,
    kmh: typeof s[9] === "number" ? Math.round(s[9] * 3.6) : null,
    track: typeof s[10] === "number" ? Math.round(s[10]) : null,
    climb: up == null ? null : Math.round(up / 0.3048),
    type: null, reg: null, hex: /^[0-9a-f]{6}$/i.test(s[0] ?? "") ? s[0].toLowerCase() : undefined, by: "OpenSky",
    ...(/^[A-Z0-9]{3,8}$/.test(call) ? { callsign: call } : {}),
    ...(/^[0-7]{4}$/.test(sq) && !/^(7500|7600|7700)$/.test(sq) ? { squawk: sq } : {}),
    ...(!ground && up != null ? { climbM: Math.round(up) } : {}),
  };
}
// the whole sky in one look (4 credits), kept a few minutes and shared by every flight asked about meanwhile
let sky: { at: number; by: Map<string, any[]> } | null = null, asking: Promise<void> | null = null;
let day = "", looks = 0;
async function opensky(calls: string[], hex?: string): Promise<Plane[]> {
  if (!free() || resting("opensky")) return [];
  const now = Date.now(), keyed = !!env("OPENSKY_CLIENT_ID");
  const today = new Date(now).toISOString().slice(0, 10);
  if (day !== today) { day = today; looks = 0; }
  try {
    if (hex) { // a plane already known: one credit
      const r = await get(`https://opensky-network.org/api/states/all?icao24=${hex}`, await openskyHeaders());
      const p = fromOpenSky((r?.states ?? [])[0], now);
      // the same airframe on its next flight is not this one
      return p && (!p.callsign || calls.includes(p.callsign)) ? [p] : [];
    }
    if (!sky || now - sky.at > (keyed ? 4 : 10) * MIN) {
      if (!asking) {
        if (looks >= (keyed ? 800 : 80)) return [];
        looks++;
        asking = (async () => {
          const r = await get("https://opensky-network.org/api/states/all", await openskyHeaders(), 8000);
          const by = new Map<string, any[]>();
          for (const s of r?.states ?? []) { const c = String(s?.[1] ?? "").trim(); if (c) by.set(c, s); }
          sky = { at: Date.now(), by };
        })().finally(() => { asking = null; });
      }
      await asking;
    }
    return calls.map((c) => fromOpenSky(sky!.by.get(c) ?? [], now)).filter((p): p is Plane => !!p);
  } catch (e) { pause("opensky", e); return []; }
}

/** Airframes' live flight -> ours */
export function fromAirframes(x: any, nowMs: number): Plane | null {
  const q = x?.position ?? x, lat = Number(q?.latitude ?? q?.lat), lng = Number(q?.longitude ?? q?.lon ?? q?.lng);
  if (q?.latitude == null && q?.lat == null || !Number.isFinite(lat) || !Number.isFinite(lng) || (!lat && !lng)) return null;
  const said = q.timestamp ?? q.at ?? q.time ?? x.positionAt ?? x.lastSeenAt ?? x.updatedAt;
  const n = Number(said), at = Number.isFinite(n) ? (n < 1e11 ? n * 1000 : n) : Date.parse(String(said));
  // a text from the plane can be some minutes old; more than twenty and it says nothing about now
  if (!Number.isFinite(at) || nowMs - at > 20 * MIN) return null;
  const alt = Number(q.altitude ?? x.altitude), gs = Number(q.groundSpeed ?? x.groundSpeed), tr = Number(q.track ?? q.heading ?? x.track);
  const type = x.aircraftType ?? x.airframe?.icaoType, hex = String(x.hex ?? x.airframe?.icao ?? "").toLowerCase();
  return {
    lat, lng, ground: x.phase === "on-ground" || x.phase === "landed" || x.phase === "arrived", at: Math.min(at, nowMs),
    altM: Number.isFinite(alt) && alt > 0 && alt < 50000 ? Math.round(alt * 0.3048) : null,
    kmh: Number.isFinite(gs) && gs > 40 && gs < 750 ? Math.round(gs * 1.852) : null,
    track: Number.isFinite(tr) && (tr || q.track === 0) ? Math.round(tr) : null, climb: null,
    type: type ? String(type) : null, reg: (x.tail ?? x.airframe?.tail) || null, hex: /^[0-9a-f]{6}$/.test(hex) ? hex : undefined, by: "Airframes.io",
  };
}
const plain = (v: unknown) => String(v ?? "").toUpperCase().replace(/\s/g, "").replace(/^([A-Z0-9]{2,3}?)0+(?=\d)/, "$1");
async function airframes(flight: string, calls: string[], where?: () => Promise<string | undefined>): Promise<Plane[]> {
  const key = env("AIRFRAMES_KEY");
  if (!free() || !key || !where || resting("airframes")) return [];
  try {
    const to = await where();
    if (!to) return [];
    const now = Date.now(), r = await get(`https://api.airframes.io/v1/flights/live?airport=${to}&withPosition=true&limit=500`, { "X-API-Key": key });
    return (Array.isArray(r) ? r : []).filter((x: any) => plain(x.flightIata) === plain(flight) || calls.includes(plain(x.flightIcao)))
      .map((x: any) => fromAirframes(x, now)).filter((p: Plane | null): p is Plane => !!p);
  } catch (e) { pause("airframes", e); return []; }
}
async function flyItaly(calls: string[], read: (x: any, now: number) => Plane | null): Promise<Plane[]> {
  const key = env("FLYITALYADSB_KEY");
  if (!key || resting("flyitaly")) return [];
  for (const call of calls) {
    try {
      const r = await get(`https://api.flyitalyadsb.com/v2/callsign/${call}`, { "X-Api-Key": key }), now = Date.now();
      const list = Array.isArray(r?.ac) ? r.ac : r && typeof r === "object" && "hex" in r ? [r] : [];
      const all = list.map((x: any) => read(x, now)).filter((p: Plane | null): p is Plane => !!p).map((p: Plane) => ({ ...p, by: "FlyItalyADSB" }));
      if (all.length) return all;
    } catch (e) {
      if ((e as { status?: number })?.status !== 404) { pause("flyitaly", e); return []; } // 404: simply not in the air
    }
  }
  return [];
}

/** Who else hears it? The first network that does, in the order above */
export async function elsewhere(flight: string, calls: string[], read: (x: any, now: number) => Plane | null, know: { hex?: string; /** the airport it is going to, asked for only when needed */ to?: () => Promise<string | undefined> } = {}): Promise<Plane[]> {
  const a = await flyItaly(calls, read);
  if (a.length) return a;
  const b = await opensky(calls, know.hex);
  if (b.length) return b;
  return await airframes(flight, calls, know.to);
}
