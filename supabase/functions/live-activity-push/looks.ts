// How many paid looks a few hundred made-up flights cost: nothing here reaches the real internet (world.ts). Run it on this version and on
// an older one, and compare flight by flight:
//   [FROM=1 FLIGHTS=400] deno run -A looks.ts [folder of the other version's functions] > looks.json
// Every flight is the same for both: the same news at the same minute, a phone with the app open now and then, and our own tick.
// deno-lint-ignore-file no-explicit-any
import { clock, MIN, start, world } from "./world.ts";
const log = console.log; console.log = () => {};
const { push, status } = await start(Deno.args[0], true), H = 60 * MIN;
// waiting between two questions to AeroDataBox is real time: not here
const wait = globalThis.setTimeout; (globalThis as any).setTimeout = (f: any, ms: number, ...a: any[]) => wait(f, ms > 400 && ms < 4000 ? 0 : ms, ...a);
const LHR = [51.47, -0.4543];
const PLACES: [string, number, number, number, number][] = [["CDG", 49.0097, 2.5479, 75, 1], ["FCO", 41.8045, 12.2508, 150, 1], ["IST", 41.2753, 28.7519, 235, 3], ["DXB", 25.2528, 55.3644, 415, 4], ["SIN", 1.3502, 103.9944, 780, 8]];
/** the same numbers every time */
function dice(seed: number) { let x = seed * 2654435761 % 4294967296; return () => { x = (x * 1664525 + 1013904223) % 4294967296; return x / 4294967296; }; }
const out: any[] = [];
const FROM = Number(Deno.env.get("FROM") ?? 1);
for (let n = FROM; n < FROM + Number(Deno.env.get("FLIGHTS") ?? 400); n++) {
  const r = dice(n), pick = <T>(l: T[]) => l[Math.floor(r() * l.length)];
  for (let i = 0; i < 5; i++) r();
  const [to, lat, lng, mins, zone] = pick(PLACES);
  // one a day, so nothing is left over from the flight before
  const DEP = Date.UTC(2027, 1, 1, 6 + Math.floor(r() * 14)) + n * 72 * H, ARR = DEP + mins * MIN, no = String(1000 + n), day = new Date(DEP).toISOString().slice(0, 10);
  const off = pick([0, 5, 15, 30, 50, 100, 200]), on = off + pick([-40, -20, -5, 0, 10, 30]), kind = pick(["number", "number", "other name", "never heard", "lost halfway"]);
  const fate = pick(["fine", "fine", "fine", "fine", "cancelled", "diverted", "no data"]), known = pick([-300, -100, -30, 20]), gateAt = pick([-150, -70, -20, 9999]), beltAt = pick([-5, 8, 25, 50, 9999]), says = pick([true, true, false]);
  const iso = (ms: number, z = 0) => new Date(ms + z * H).toISOString().slice(0, 16), z = (v: string) => `${v}:00+00:00`, t2 = (v: string) => ({ local: v.replace("T", " ") + "+00:00", utc: v.replace("T", " ") + "Z" });
  const at = (t: number) => ({
    up: t >= DEP + off * MIN, down: t >= ARR + on * MIN, late: t >= DEP + known * MIN ? off : 0, gate: t >= DEP + gateAt * MIN ? "B3" : null, belt: t >= ARR + (on + beltAt) * MIN ? "7" : null,
    bad: fate === "cancelled" && t >= DEP + known * MIN ? "cancelled" : fate === "diverted" && t >= DEP + (off + 40) * MIN ? "diverted" : null,
  });
  const plane = (t: number) => {
    const a = DEP + off * MIN, b = ARR + on * MIN, f = Math.min(1, Math.max(0, (t - a) / (b - a)));
    if (fate === "cancelled" || kind === "never heard" || t > b + 30 * MIN || (kind === "lost halfway" && f > 0.5)) return null;
    return { lat: LHR[0] + (lat - LHR[0]) * f, lng: LHR[1] + (lng - LHR[1]) * f, ground: f === 0 || f === 1, at: t, altM: f && f < 1 ? 11000 : 0, kmh: f && f < 1 ? 800 : 0, climb: 0, track: 100, type: "A320", reg: "G-EUUU" };
  };
  Object.assign(world, { rows: [], ticks: [], cache: [], paid: [], dry: r() < 0.7, used: pick([0, 0, 1900, 2390]), odd: [] });
  const mark = () => world.paid.length;
  world.feed = (t) => { if (fate === "no data") return null; const x = at(t); return { flight_date: day, flight_status: x.bad ?? (x.down ? "landed" : x.up && says ? "active" : "scheduled"), departure: { iata: "LHR", terminal: "5", gate: x.gate, delay: x.late || null, scheduled: z(iso(DEP)), estimated: z(iso(DEP + x.late * MIN)), actual: x.up && says ? z(iso(DEP + off * MIN)) : null, actual_runway: x.up && says ? z(iso(DEP + off * MIN)) : null }, arrival: { iata: to, terminal: "1", baggage: x.belt, delay: null, scheduled: z(iso(ARR, zone)), estimated: z(iso(ARR + (x.up ? on : x.late) * MIN, zone)) } }; };
  world.adb = (t) => { if (fate === "no data") return []; const x = at(t); return [{ number: `BA ${no}`, status: x.bad ? { cancelled: "Canceled", diverted: "Diverted" }[x.bad] : x.down ? "Arrived" : x.up && says ? "EnRoute" : "Expected", departure: { airport: { iata: "LHR" }, gate: x.gate, terminal: "5", scheduledTime: t2(iso(DEP)), ...(x.late ? { revisedTime: t2(iso(DEP + x.late * MIN)) } : {}), ...(x.up && says ? { runwayTime: t2(iso(DEP + off * MIN)) } : {}) }, arrival: { airport: { iata: to }, terminal: "1", baggageBelt: x.belt ?? undefined, scheduledTime: { local: iso(ARR, zone).replace("T", " ") + "+00:00", utc: iso(ARR).replace("T", " ") + "Z" }, revisedTime: { local: iso(ARR + (x.up ? on : x.late) * MIN, zone).replace("T", " ") + "+00:00" } } }]; };
  world.plane = (t) => { const p = kind === "other name" ? null : plane(t); return p && { lat: p.lat, lon: p.lng, alt_baro: p.ground ? "ground" : 36000, gs: p.ground ? 0 : 430, track: 100, baro_rate: 0, seen_pos: 1, t: "A320", r: "G-EUUU", hex: "400abc" }; };
  world.position = plane;
  const card = { flightNumber: `BA${no}`, flightDate: day, schedDepartAt: DEP, schedArriveAt: ARR, fromCode: "LHR", toCode: to, subtitle: "Hotel", statusLabel: "FLIGHT", shortStale: true, homeArrive: iso(ARR).slice(11), departDue: iso(DEP), landDue: iso(ARR, zone) };
  const call = (body: any) => push(new Request("https://x.test", { method: "POST", body: JSON.stringify(body) })).then((x) => x.text());
  const first = -60 * pick([8, 5, 2, 1]), opens = pick([0, 0, 0.05, 0.3]), ios = r() < 0.5, TOKEN = no.padStart(40, "a");
  for (let m = first; m <= mins + 420; m += 5) {
    clock.now = DEP + m * MIN;
    if (m === first) await call(ios ? { action: "register", token: TOKEN, state: card, departAt: DEP, arriveAt: ARR, targetAt: ARR, flightCode: `BA ${no}` } : { action: "register_android", token: TOKEN, state: card, departAt: DEP, arriveAt: ARR, targetAt: ARR });
    const open = r() < opens;
    await call({ action: "tick" });
    if (open && m < mins + 90) await status(new Request(`https://x.test/?flight=BA${no}&date=${day}&departUtc=${iso(DEP)}:00Z&arriveUtc=${iso(ARR)}:00Z&from=LHR&to=${to}`)).then((x) => x.text());
  }
  out.push({ n, to, kind, fate, off, on, opens, dry: world.dry, used: world.used, paid: mark(), when: world.paid.map((t) => Math.round((t - DEP) / MIN)), odd: world.odd.slice(0, 2) });
}
log(JSON.stringify(out));
Deno.exit(0);
