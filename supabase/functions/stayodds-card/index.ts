// Supabase Edge Function: stayodds-card
// The StayOdds hotel share card as a picture address, for the stayodds-mcp connector's get_share_card (29 Dec 2026).
//   GET /functions/v1/stayodds-card/<hotel id>-<4x5|1x1|9x16|16x9>.jpg          the card the site's Share button draws
//   GET /functions/v1/stayodds-card/<hotel id>-<size>-sharp.jpg                 same card, from the full-size original photo
// It runs the site's own drawing code (share-card.js, copied from assets/stayodds-share-card.js) on Skia, the engine Chrome
// draws with. Reads only public files on stayodds.com: never the database, no keys, nothing written, no paid APIs.
// It is a function of its own so that a heavy picture can never slow or stop the connector's answers.
// deno-lint-ignore-file no-explicit-any
import { makeCanvasKit } from "./canvaskit.js";
import { Canvas, Picture } from "./canvas.ts";
import { shareCard } from "./share-card.js";

const SITE = "https://stayodds.com";
const CDN = "https://cdn.jsdelivr.net/npm";
const WASM = { url: `${CDN}/canvaskit-wasm@0.42.0/bin/full/canvaskit.wasm`, sha256: "aca7fa6019f95d3de98d4a49ae60a3d66a09e9d5ca74091fbc369b9be959f959" };
const SIZES: Record<string, string> = { "4x5": "4:5", "1x1": "1:1", "9x16": "9:16", "16x9": "16:9" };
const HEAD = { "Access-Control-Allow-Origin": "*", "X-Robots-Tag": "noindex" };

const bytes = async (url: string) => {
  const r = await fetch(url);
  if (!r.ok) {
    await r.body?.cancel();
    throw new Error(`${new URL(url).pathname} -> ${r.status}`);
  }
  return new Uint8Array(await r.arrayBuffer());
};

type Kit = { CK: any; fonts: any; families: string[] };
let kit: Promise<Kit> | null = null;
/** Skia and our letters: fetched once for the life of the instance */
function loadKit(): Promise<Kit> {
  return (kit ??= (async () => {
    const poppins = [400, 600, 700, 800].flatMap((w) => ["latin", "latin-ext"].map((s) => [s === "latin" ? "Poppins" : "Poppins Ext", `poppins@6.0.0/files/poppins-${s}-${w}-normal.woff2`]));
    // the few hotel names with letters Poppins lacks (Vietnamese, Cyrillic)
    const noto = [600, 800].flatMap((w) => ["latin-ext", "vietnamese", "cyrillic"].map((s) => [`Noto ${s}`, `noto-sans@6.0.1/files/noto-sans-${s}-${w}-normal.woff2`]));
    const files = [...poppins, ...noto];
    const [wasm, ...faces] = await Promise.all([bytes(WASM.url), ...files.map(([, f]) => bytes(`${CDN}/@fontsource/${f}`))]);
    const sum = [...new Uint8Array(await crypto.subtle.digest("SHA-256", wasm))].map((b) => b.toString(16).padStart(2, "0")).join("");
    if (sum !== WASM.sha256) throw new Error("the drawing engine did not match its checksum");
    const CK = await (makeCanvasKit as any)(() => Promise.resolve(new Response(wasm, { headers: { "Content-Type": "application/wasm" } })))({});
    const provider = CK.TypefaceFontProvider.Make();
    files.forEach(([family], i) => provider.registerFont(faces[i], family));
    const fonts = CK.FontCollection.Make();
    fonts.setDefaultFontManager(provider);
    return { CK, fonts, families: [...new Set(files.map((f) => f[0]))] };
  })().catch((e) => {
    kit = null; // try again next time
    throw e;
  }));
}

const TTL = 30 * 60_000;
const kept = new Map<string, { at: number; text: Promise<string> }>();
/** the two lists every card needs, kept for half an hour */
function list(path: string) {
  const had = kept.get(path);
  if (had && Date.now() - had.at < TTL) return had.text;
  const text = bytes(SITE + path).then((b) => new TextDecoder().decode(b));
  kept.set(path, { at: Date.now(), text });
  text.catch(() => kept.delete(path));
  return text;
}

/** what the hotel page hands to its Share button, word for word */
async function shareState(id: string, hop = 0): Promise<{ hotel: any; odds: any } | null> {
  const r = await fetch(`${SITE}/stayodds/${id}/`);
  if (!r.ok) {
    await r.body?.cancel();
    if (r.status === 404) return null;
    throw new Error(`hotel page -> ${r.status}`);
  }
  const page = await r.text();
  const m = page.match(/const shareCardState = (\{.*\});\r?\n/);
  if (m) return JSON.parse(m[1]);
  const moved = page.match(/http-equiv="refresh" content="0; url=https:\/\/stayodds\.com\/stayodds\/([a-z0-9-]+)\/"/);
  return moved && hop < 2 ? shareState(moved[1], hop + 1) : null;
}

async function draw(id: string, size: string, sharp: boolean): Promise<Uint8Array | null> {
  const [skin, state] = await Promise.all([loadKit(), shareState(id)]);
  if (!state) return null;
  const { CK } = skin, made: any[] = [], canvases: Canvas[] = [];
  const canvas = () => {
    const c = new Canvas(skin);
    canvases.push(c);
    return c;
  };
  let big = "";
  if (sharp) {
    const full = JSON.parse(await list("/assets/connector/sharp.json").catch(() => "{}"))[state.hotel.id];
    if (typeof full === "string" && /^[\w.-]+$/.test(full)) big = `https://static.cupid.travel/hotels/${full}`;
  }
  const facts = JSON.parse(await list("/data/share-facts.json"))[state.hotel.id] || {};
  const cardPhoto = facts.p ? `${SITE}/${facts.p}` : "";
  /** a page's <img>: loads on src, then calls onload or onerror */
  class Img {
    onload: (() => void) | null = null;
    onerror: (() => void) | null = null;
    set src(u: string) {
      const url = new URL(u, SITE).href;
      const one = async (x: string) => {
        const sk = CK.MakeImageFromEncoded(await bytes(x));
        if (!sk) throw new Error("not a picture");
        made.push(sk);
        Object.assign(this, { sk, naturalWidth: sk.width(), naturalHeight: sk.height() });
      };
      const first = big && url === cardPhoto ? one(big).catch(() => one(url)) : one(url);
      first.then(() => this.onload?.(), () => this.onerror?.());
    }
  }
  const card = (shareCard as any)({
    document: { createElement: canvas },
    window: { location: { origin: SITE, href: SITE } },
    Image: Img,
    fetch: async (p: string) => new Response(await list(p)),
  });
  try {
    await card.v2Prep([state.hotel]);
    const c = canvas();
    card.renderSingleHotelCanvas(c, state.hotel, state.odds, SIZES[size]);
    return c.encode("jpeg");
  } finally {
    canvases.forEach((c) => c.free());
    made.forEach((i) => i.delete());
  }
}

const say = (status: number, text: string) => new Response(text + "\n", { status, headers: { ...HEAD, "Content-Type": "text/plain; charset=utf-8" } });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: HEAD });
  if (req.method !== "GET" && req.method !== "HEAD") return say(405, "Only reads: use GET.");
  const m = new URL(req.url).pathname.match(/\/([a-z0-9][a-z0-9-]{0,119})-(4x5|1x1|9x16|16x9)(-sharp)?\.jpg$/);
  if (!m) return say(404, "Use /<hotel id>-<4x5|1x1|9x16|16x9>.jpg, for example /aman-tokyo-4x5.jpg");
  try {
    const jpg = await draw(m[1], m[2], !!m[3]);
    if (!jpg) return say(404, "No StayOdds hotel has that id.");
    return new Response(req.method === "HEAD" ? null : (jpg as any), {
      headers: { ...HEAD, "Content-Type": "image/jpeg", "Content-Length": String(jpg.length), "Cache-Control": "public, max-age=21600", "Content-Disposition": `inline; filename="stayodds-${m[1]}-${m[2]}.jpg"` },
    });
  } catch (e) {
    console.error((e as Error).message);
    return say(503, "The card could not be drawn right now. Please try again in a minute.");
  }
});
