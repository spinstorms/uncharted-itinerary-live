// WhataHotel! (Lorraine Travel) live perks rates for one hotel and one set of dates.
// GET ?id=<WhataHotel hotelID>&name=<hotel name>&city=<city>&checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&adults=2
// The API key lives only in the Supabase secret WHATAHOTEL_API_KEY (never in app or page code).
// Answers are small (about 1 KB) and cached by the CDN and the browser for 30 minutes, to keep Supabase egress tiny.

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};

const json = (body: unknown, status = 200, cache = "public, max-age=1800, s-maxage=1800") =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...cors, "Content-Type": "application/json", "Cache-Control": cache },
  });

const num = (s: unknown) => {
  const n = Number(String(s ?? "").replace(/[^0-9.]/g, ""));
  return Number.isFinite(n) && n > 0 ? n : null;
};

const plain = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");

// roomDesc looks like "-<perks>-<room name>-<room details>"; the perks are the part before the room name
function perksOf(desc: string, group: string): string {
  let p = desc;
  const at = group ? desc.indexOf(group) : -1;
  if (at > 0) p = desc.slice(0, at);
  return p.replace(/^[\s-]+|[\s-]+$/g, "").replace(/\s{2,}/g, " ").trim();
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const u = new URL(req.url);
  const id = (u.searchParams.get("id") || "").replace(/\D/g, "");
  const name = (u.searchParams.get("name") || "").slice(0, 120);
  const city = (u.searchParams.get("city") || "").slice(0, 80);
  const checkin = u.searchParams.get("checkin") || "";
  const checkout = u.searchParams.get("checkout") || "";
  const adults = Math.min(8, Math.max(1, Number(u.searchParams.get("adults") || "2") || 2));
  const okDate = (d: string) => /^\d{4}-\d{2}-\d{2}$/.test(d);
  if (!id || !name || !okDate(checkin) || !okDate(checkout) || checkout <= checkin) {
    return json({ error: "bad request" }, 400, "no-store");
  }
  const key = (Deno.env.get("WHATAHOTEL_API_KEY") || "").replace(/\s+/g, "");
  if (!key) return json({ error: "not configured" }, 503, "no-store");

  const api =
    `https://www.whatahotel.com/data/api.cfm?method=namerates&cached=1` +
    `&hotelName=${encodeURIComponent(plain(name))}&hotelCity=${encodeURIComponent(plain(city))}` +
    `&guests=${adults}&checkIn=${checkin}&checkOut=${checkout}&refer=uncharted&apiKey=${encodeURIComponent(key)}`;
  try {
    const r = await fetch(api, { headers: { Accept: "application/json" } });
    if (!r.ok) return json({ rates: [] }, 200, "public, max-age=300");
    const data = await r.json();
    const rooms: any[] = Array.isArray(data?.wahData?.rooms) ? data.wahData.rooms : [];
    // only rooms of the hotel we asked for (the API matches by name, so check the hotel id in the booking link)
    const mine = rooms
      .filter((x) => String(x?.bookingURL || "").match(/[?&]hotel=(\d+)/)?.[1] === id)
      .map((x) => ({
        room: String(x.roomName || x.roomGroup || "").replace(/[,\s]+$/, ""),
        perks: perksOf(String(x.roomDesc || ""), String(x.roomGroup || "")),
        total: num(x.rateTotal),
        nightly: num(x.rateDaily),
        currency: String(x.currency || "USD"),
        cancelBy: String(x.cancelDate || ""),
        url: String(x.bookingURL || ""),
      }))
      .filter((x) => x.total && x.url.includes("referCode=uncharted"))
      .sort((a, b) => (a.total! - b.total!));
    // cheapest room for each different perks package, at most 3
    const seen = new Set<string>();
    const offers = mine.filter((x) => {
      const k = x.perks.toLowerCase();
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    }).slice(0, 3);
    const note = mine.length ? undefined : String(data?.wahData?.status?.message || "").slice(0, 160) || undefined;
    return json({ rates: offers, rooms: mine.length, note }, 200, offers.length ? undefined : "public, max-age=300");
  } catch (_e) {
    return json({ rates: [] }, 200, "public, max-age=300");
  }
});
