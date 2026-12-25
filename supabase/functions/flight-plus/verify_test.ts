// deno test -A supabase/functions/flight-plus
import "npm:reflect-metadata@0.2.2";
import * as x509 from "npm:@peculiar/x509@1.12.3";
import { assertEquals, assertRejects } from "jsr:@std/assert@1";
import { capFor, makePass, passOk, readFlags } from "../_shared/plus.ts";
import { appleKey, checkApple, readGoogle } from "./verify.ts";

const alg = { name: "ECDSA", namedCurve: "P-256", hash: "SHA-256" }, big = { name: "ECDSA", namedCurve: "P-384", hash: "SHA-384" };
const now = Date.now(), DAY = 86_400_000;
const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const b64u = (s: Uint8Array | string) => btoa(typeof s === "string" ? s : String.fromCharCode(...s)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const mark = (oid: string) => new x509.Extension(oid, false, new Uint8Array([5, 0]));

async function chain(oids = ["1.2.840.113635.100.6.11.1", "1.2.840.113635.100.6.2.1"]) {
  const [r, m, l] = [await crypto.subtle.generateKey(big, true, ["sign", "verify"]), await crypto.subtle.generateKey(big, true, ["sign", "verify"]), await crypto.subtle.generateKey(alg, true, ["sign", "verify"])] as CryptoKeyPair[];
  const when = { notBefore: new Date(now - 30 * DAY), notAfter: new Date(now + 30 * DAY) };
  const root = await x509.X509CertificateGenerator.createSelfSigned({ serialNumber: "01", name: "CN=Root", keys: r, signingAlgorithm: big, ...when });
  const mid = await x509.X509CertificateGenerator.create({ serialNumber: "02", subject: "CN=Mid", issuer: "CN=Root", publicKey: m.publicKey, signingKey: r.privateKey, signingAlgorithm: big, extensions: [mark(oids[1])], ...when });
  const leaf = await x509.X509CertificateGenerator.create({ serialNumber: "03", subject: "CN=Leaf", issuer: "CN=Mid", publicKey: l.publicKey, signingKey: m.privateKey, signingAlgorithm: big, extensions: [mark(oids[0])], ...when });
  const print = hex(await crypto.subtle.digest("SHA-256", root.rawData));
  const x5c = [leaf, mid, root].map((c) => c.toString("base64"));
  const jws = async (t: Record<string, unknown>, key = l.privateKey, head: Record<string, unknown> = {}) => {
    const body = `${b64u(JSON.stringify({ alg: "ES256", x5c, ...head }))}.${b64u(JSON.stringify({ bundleId: "com.stayodds.app", productId: "year", signedDate: now, expiresDate: now + 9 * DAY, ...t }))}`;
    return `${body}.${b64u(new Uint8Array(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, new TextEncoder().encode(body))))}`;
  };
  return { print, jws, x5c };
}

Deno.test("Apple: a real purchase passes, everything else doesn't", async () => {
  const c = await chain(), ok = (j: string) => checkApple(j, ["year"], now, c.print);
  assertEquals(await ok(await c.jws({})), { productId: "year", until: now + 9 * DAY });
  assertEquals(await ok(await c.jws({ expiresDate: now - 1 })), null);
  assertEquals(await ok(await c.jws({ revocationDate: now - 5 })), null);
  assertEquals(await ok(await c.jws({ bundleId: "com.other" })), null);
  assertEquals(await ok(await c.jws({ productId: "else" })), null);
  assertEquals(await ok(await c.jws({}, undefined, { alg: "none" })), null);
  assertEquals(await ok("a.b"), null);
  // changed after signing
  const [h, , s] = (await c.jws({ expiresDate: now - 1 })).split(".");
  assertEquals(await ok(`${h}.${b64u(JSON.stringify({ bundleId: "com.stayodds.app", productId: "year", signedDate: now, expiresDate: now + DAY }))}.${s}`), null);
  // signed by somebody else's key
  const other = (await crypto.subtle.generateKey(alg, true, ["sign", "verify"])) as CryptoKeyPair;
  assertEquals(await ok(await c.jws({}, other.privateKey)), null);
});
Deno.test("Apple: a home-made chain is refused", async () => {
  const c = await chain(), jws = await c.jws({});
  await assertRejects(() => checkApple(jws, ["year"], now), Error, "root");
  const d = await chain(["1.2.3", "1.2.4"]), bad = await d.jws({});
  await assertRejects(() => checkApple(bad, ["year"], now, d.print), Error, "oid");
  // a genuine root on top of someone else's certificates
  const swapped = [d.x5c[0], c.x5c[1], c.x5c[2]];
  await assertRejects(() => appleKey(swapped, new Date(now), c.print));
});
Deno.test("Apple's own root and intermediate really verify", async () => {
  const get = async (u: string) => new x509.X509Certificate(await (await fetch(u)).arrayBuffer());
  const root = await get("https://www.apple.com/certificateauthority/AppleRootCA-G3.cer");
  const mid = await get("https://www.apple.com/certificateauthority/AppleWWDRCAG6.cer");
  assertEquals(hex(await crypto.subtle.digest("SHA-256", root.rawData)), "63343abfb89a6a03ebb57e9b3f5fa7be7c4f5c756f3017b3a8c488c3653e9179");
  assertEquals(await mid.verify({ publicKey: root.publicKey, date: new Date() }), true);
  assertEquals(!!mid.getExtension("1.2.840.113635.100.6.2.1"), true);
});
Deno.test("Google: active, grace and cancelled-but-paid pass; the rest don't", () => {
  const end = new Date(now + DAY).toISOString(), j = (s: string, e = end, p = "year") => ({ subscriptionState: `SUBSCRIPTION_STATE_${s}`, lineItems: [{ productId: p, expiryTime: e }] });
  for (const s of ["ACTIVE", "IN_GRACE_PERIOD", "CANCELED"]) assertEquals(readGoogle(j(s), ["year"], now)?.productId, "year");
  for (const s of ["PENDING", "ON_HOLD", "PAUSED", "EXPIRED"]) assertEquals(readGoogle(j(s), ["year"], now), null);
  assertEquals(readGoogle(j("ACTIVE", new Date(now - 1).toISOString()), ["year"], now), null);
  assertEquals(readGoogle(j("ACTIVE", end, "else"), ["year"], now), null);
  assertEquals(readGoogle(null, ["year"], now), null);
});
Deno.test("passes: only ours, only until they end", async () => {
  const p = await makePass(now + DAY, "k");
  assertEquals(await passOk(p, "k", now), true);
  assertEquals(await passOk(p, "other", now), false);
  assertEquals(await passOk(p, "k", now + 2 * DAY), false);
  assertEquals(await passOk(p.replace(/^\d+/, String(now + 99 * DAY)), "k", now), false);
  for (const x of [null, "", "x", `${now + DAY}.`]) assertEquals(await passOk(x, "k", now), false);
});
Deno.test("the website's switch", async () => {
  assertEquals(readFlags(null).on, false);
  assertEquals(readFlags({ flightPlus: { on: true, ios: ["a"], android: [] } }), { on: true, ios: ["a"], android: [], freeShare: 0.5 });
  assertEquals((await (await fetch("https://stayodds.com/data/app-flags.json")).json()).flightPlus.on, false);
});
Deno.test("paywall off: the monthly limits can't go over today's", async () => {
  assertEquals(await capFor(1_000_000, null, 95), 95);
  assertEquals(await capFor(90, null, 95), 90);
  assertEquals(await capFor(0, "x", 95), 0);
});
