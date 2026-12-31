// Supabase Edge Function: airport-board
// Every flight leaving and landing at an airport that gives its list away free (Oliver, 31 Dec 2026). No paid look, nothing about
// who asks, nothing saved. Our small Cloudflare service (stayscore-app server/boards) stands in front and keeps each answer a few
// minutes, so an airport is asked seldom however many people look. How it is read: _shared/board.ts
//   GET ?airport=OSL   -> Board, or 404 { error: "no board" }
import { board } from "../_shared/board.ts";
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
Deno.serve(async (req) => {
  if (req.method !== "GET") return json({ error: "GET only" }, 405);
  const q = new URL(req.url).searchParams, code = (q.get("airport") ?? "").trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(code)) return json({ error: "airport: a three-letter code" }, 400);
  try {
    const b = await board(code);
    return b ? json(b) : json({ error: "no board" }, 404);
  } catch (e) { console.log("board", code, String(e).slice(0, 120)); return json({ error: "the airport does not answer" }, 502); }
});
// 31 Dec 2026: checked with every kind of airport, Sweden one question at a time
// cargo flights are left out
// `late`: flights that left late in the last hours, for the warning on a flight that stops on the way
