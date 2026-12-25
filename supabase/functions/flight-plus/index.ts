// Supabase Edge Function: flight-plus. The app sends the store's proof of purchase and gets a pass for live flight
// lookups (_shared/plus.ts). Nothing is stored. A pass lasts 3 days at most, so a refund or a cancelled subscription
// stops by itself when the app asks again. Does nothing while the paywall is off (data/app-flags.json).
//   POST { platform: "ios", proofs: [signed transaction] } or { platform: "android", proofs: [purchase token] }
//   -> { ok: true, pass, until } | { ok: false, reason: "off" | "not_bought" | "not_configured" | "busy" }
// Secret for Android, added by Oliver: PLAY_BILLING_SA_JSON (a Google service account that may only view this app's
// orders and subscriptions). Apple needs none.
import { makePass, plusFlags } from "../_shared/plus.ts";
import { type Bought, checkApple, checkGoogle } from "./verify.ts";

const DAY = 86_400_000;
const json = (x: Record<string, unknown>, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

Deno.serve(async (req) => {
  if (req.method !== "POST") return json({ ok: false, reason: "bad_request" }, 405);
  const b = await req.json().catch(() => null);
  const proofs: string[] = (Array.isArray(b?.proofs) ? b.proofs : []).filter((x: unknown) => typeof x === "string" && x.length < 20_000).slice(0, 5);
  if (!proofs.length || !["ios", "android"].includes(b?.platform)) return json({ ok: false, reason: "bad_request" }, 400);
  const flags = await plusFlags();
  if (!flags.on) return json({ ok: false, reason: "off" });
  const sa = Deno.env.get("PLAY_BILLING_SA_JSON");
  if (b.platform === "android" && !sa) return json({ ok: false, reason: "not_configured" });
  let best: Bought | null = null, broke = false;
  for (const p of proofs) {
    try {
      const x = b.platform === "ios" ? await checkApple(p, flags.ios) : await checkGoogle(p, flags.android, sa!);
      if (x && x.until > (best?.until ?? 0)) best = x;
    } catch (e) {
      // Apple: a bad signature. Google: could not be asked, which must not read as "not bought"
      if (b.platform === "android") broke = true;
      console.log("check failed", b.platform, String(e).slice(0, 80));
    }
  }
  if (!best) return json({ ok: false, reason: broke ? "busy" : "not_bought" });
  // a day over the end, so a renewal has time to arrive
  const until = Math.min(best.until + DAY, Date.now() + 3 * DAY);
  return json({ ok: true, pass: await makePass(until), until });
});
