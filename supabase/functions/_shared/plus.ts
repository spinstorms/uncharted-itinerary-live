// The paid version's pass, shared by flight-plus (gives it), flight-status and live-activity-push (check it).
// A pass is "<expiry>.<signature>": it says only until when, never who. Nothing about a buyer is stored anywhere.
// Signed with a key made from the service role key, which every function already has, so there is no new secret.
const enc = new TextEncoder();
const b64u = (b: Uint8Array) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

async function key(secret: string) {
  return await crypto.subtle.importKey("raw", enc.encode(`stayodds-flight-plus-v1|${secret}`), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
}
async function sign(until: number, secret: string) {
  return b64u(new Uint8Array(await crypto.subtle.sign("HMAC", await key(secret), enc.encode(String(until)))));
}
const roleKey = () => Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";

export async function makePass(until: number, secret = roleKey()): Promise<string> {
  if (!secret) throw new Error("no key");
  return `${until}.${await sign(until, secret)}`;
}

export async function passOk(pass: string | null | undefined, secret = roleKey(), now = Date.now()): Promise<boolean> {
  const m = /^(\d{12,14})\.([A-Za-z0-9_-]{43})$/.exec(pass ?? "");
  if (!m || !secret || Number(m[1]) <= now) return false;
  const want = await sign(Number(m[1]), secret);
  let diff = 0;
  for (let i = 0; i < want.length; i++) diff |= want.charCodeAt(i) ^ m[2].charCodeAt(i);
  return diff === 0;
}

export type PlusFlags = { on: boolean; ios: string[]; android: string[]; freeShare: number };
const OFF: PlusFlags = { on: false, ios: [], android: [], freeShare: 1 };
let seen: { at: number; flags: PlusFlags } | null = null;

export function readFlags(j: any): PlusFlags {
  const f = j?.flightPlus;
  const ids = (x: unknown) => (Array.isArray(x) ? x.filter((y): y is string => typeof y === "string" && !!y) : []);
  const share = Number(f?.freeShare);
  return { on: f?.on === true, ios: ids(f?.ios), android: ids(f?.android), freeShare: Number.isFinite(share) && share >= 0 && share <= 1 ? share : 0.5 };
}

/** The same switch the app reads (data/app-flags.json on the website). Unreachable = the last answer, else off. */
export async function plusFlags(): Promise<PlusFlags> {
  if (seen && Date.now() - seen.at < 5 * 60_000) return seen.flags;
  try {
    const r = await fetch("https://stayodds.com/data/app-flags.json", { signal: AbortSignal.timeout(3000) });
    if (!r.ok) throw new Error(String(r.status));
    seen = { at: Date.now(), flags: readFlags(await r.json()) };
  } catch {
    seen = { at: Date.now(), flags: seen?.flags ?? OFF };
  }
  return seen.flags;
}

/** The monthly cap for this caller: people who paid get all of it, everyone else stops at freeShare of it, so free
 *  use can never leave a paying person without live times. While the paywall is off the cap can't go over offMax (the
 *  free data plans' size), whatever the cap secret says, so nothing extra can be spent before anyone pays. */
export async function capFor(cap: number, pass: string | null, offMax: number): Promise<number> {
  const f = await plusFlags();
  if (!f.on) return Math.min(cap, offMax);
  return (await passOk(pass)) ? cap : Math.floor(cap * f.freeShare);
}
