// Checks a purchase with the store that sold it. Apple signs each purchase, so its proof is checked here with Apple's
// own root certificate and no call to Apple. Google's is a token, so Google is asked.
import "npm:reflect-metadata@0.2.2";
import * as x509 from "npm:@peculiar/x509@1.12.3";

export type Bought = { productId: string; until: number };
export const BUNDLE = "com.stayodds.app";

// Apple Root CA - G3 (https://www.apple.com/certificateauthority/), SHA-256 of the certificate
const APPLE_ROOT = "63343abfb89a6a03ebb57e9b3f5fa7be7c4f5c756f3017b3a8c488c3653e9179";
const APPLE_WWDR_OID = "1.2.840.113635.100.6.2.1"; // on the intermediate
const APPLE_SIGNING_OID = "1.2.840.113635.100.6.11.1"; // on the certificate that signs purchases

const un64u = (s: string) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");

/** Leaf, intermediate, root (base64 DER, as in a JWS "x5c"): the leaf's key, or an error when the chain isn't Apple's. */
export async function appleKey(x5c: string[], at: Date, root = APPLE_ROOT): Promise<CryptoKey> {
  if (!Array.isArray(x5c) || x5c.length !== 3) throw new Error("chain");
  const [leaf, mid, top] = x5c.map((c) => new x509.X509Certificate(c));
  if (hex(await crypto.subtle.digest("SHA-256", top.rawData)) !== root) throw new Error("root");
  if (!mid.getExtension(APPLE_WWDR_OID) || !leaf.getExtension(APPLE_SIGNING_OID)) throw new Error("oid");
  if (!(await mid.verify({ publicKey: top.publicKey, date: at }))) throw new Error("intermediate");
  if (!(await leaf.verify({ publicKey: mid.publicKey, date: at }))) throw new Error("leaf");
  return await leaf.publicKey.export({ name: "ECDSA", namedCurve: "P-256" }, ["verify"]);
}

export async function checkApple(jws: string, ids: string[], now = Date.now(), root = APPLE_ROOT): Promise<Bought | null> {
  const p = jws.split(".");
  if (p.length !== 3 || jws.length > 20_000) return null;
  const text = (s: string) => JSON.parse(new TextDecoder().decode(un64u(s)));
  const head = text(p[0]);
  if (head?.alg !== "ES256") return null;
  const t = text(p[1]);
  const k = await appleKey(head.x5c, new Date(Number(t?.signedDate) || now), root);
  if (!(await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, k, un64u(p[2]), new TextEncoder().encode(`${p[0]}.${p[1]}`)))) return null;
  if (t.bundleId !== BUNDLE || !ids.includes(t.productId) || t.revocationDate) return null;
  const until = Number(t.expiresDate);
  return Number.isFinite(until) && until > now ? { productId: t.productId, until } : null;
}

/** Google's answer about a subscription (purchases.subscriptionsv2.get). A cancelled one stays good until it runs out. */
export function readGoogle(j: any, ids: string[], now = Date.now()): Bought | null {
  const good = ["SUBSCRIPTION_STATE_ACTIVE", "SUBSCRIPTION_STATE_IN_GRACE_PERIOD", "SUBSCRIPTION_STATE_CANCELED"];
  if (!good.includes(j?.subscriptionState)) return null;
  let best: Bought | null = null;
  for (const l of Array.isArray(j.lineItems) ? j.lineItems : []) {
    const until = Date.parse(l?.expiryTime ?? "");
    if (ids.includes(l?.productId) && until > now && until > (best?.until ?? 0)) best = { productId: l.productId, until };
  }
  return best;
}

const pem = (s: string) => Uint8Array.from(atob(s.replace(/-----[^-]+-----|\s/g, "")), (c) => c.charCodeAt(0));
const b64u = (b: Uint8Array | string) => btoa(typeof b === "string" ? b : String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
let token: { value: string; until: number } | null = null;

async function googleToken(sa: { client_email: string; private_key: string }): Promise<string> {
  if (token && token.until > Date.now() + 60_000) return token.value;
  const iat = Math.floor(Date.now() / 1000);
  const body = `${b64u(JSON.stringify({ alg: "RS256", typ: "JWT" }))}.${b64u(JSON.stringify({ iss: sa.client_email, scope: "https://www.googleapis.com/auth/androidpublisher", aud: "https://oauth2.googleapis.com/token", iat, exp: iat + 3600 }))}`;
  const k = await crypto.subtle.importKey("pkcs8", pem(sa.private_key), { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", k, new TextEncoder().encode(body)));
  const r = await fetch("https://oauth2.googleapis.com/token", { method: "POST", body: new URLSearchParams({ grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer", assertion: `${body}.${b64u(sig)}` }), signal: AbortSignal.timeout(8000) });
  if (!r.ok) throw new Error(`google token ${r.status}`);
  const j = await r.json();
  token = { value: j.access_token, until: Date.now() + Number(j.expires_in ?? 3600) * 1000 };
  return token.value;
}

export async function checkGoogle(purchaseToken: string, ids: string[], saJson: string): Promise<Bought | null> {
  if (!/^[A-Za-z0-9._-]{20,2000}$/.test(purchaseToken)) return null;
  const t = await googleToken(JSON.parse(saJson));
  const r = await fetch(`https://androidpublisher.googleapis.com/androidpublisher/v3/applications/${BUNDLE}/purchases/subscriptionsv2/tokens/${encodeURIComponent(purchaseToken)}`, { headers: { Authorization: `Bearer ${t}` }, signal: AbortSignal.timeout(8000) });
  if (r.status === 400 || r.status === 404 || r.status === 410) return null; // not a real purchase, or long gone
  if (!r.ok) throw new Error(`google ${r.status}`);
  return readGoogle(await r.json(), ids);
}
