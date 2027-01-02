// Run: deno test --no-check --allow-env --allow-read --allow-net=127.0.0.1 supabase/functions/plane-position/
import type { Airport, Plane, Route } from "../_shared/air.ts";
import { better, nexts, numberBody, off, othersOf } from "./leg.ts";

const same = (a: unknown, b: unknown) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${JSON.stringify(a)} is not ${JSON.stringify(b)}`); };
const ok = (v: unknown, why: string) => { if (!v) throw new Error(why); };
const port = (code: string, lat: number, lng: number, city = code): Airport => ({ code, lat, lng, city, name: city });
const ORD = port("ORD", 41.9786, -87.9048, "Chicago"), EWR = port("EWR", 40.6925, -74.1687, "Newark"), IAD = port("IAD", 38.9531, -77.4565, "Washington");
const DEN = port("DEN", 39.8617, -104.6731, "Denver");
const listed: Route = { airline: "United Airlines", from: ORD, to: EWR };
const at = Date.UTC(2027, 0, 2, 1, 30);
const plane = (lat: number, lng: number, more: Partial<Plane> = {}): Plane => ({ lat, lng, altM: 10000, kmh: 850, track: null, ground: false, climb: 0, at, type: "B738", reg: "N12345", ...more });
/** a place part of the way along the straight line between two airports (near enough for these distances) */
const along = (a: Airport, b: Airport, part: number) => ({ lat: a.lat + (b.lat - a.lat) * part, lng: a.lng + (b.lng - a.lng) * part });

Deno.test("our list's next stops from an airport, every trip", () => {
  same(nexts("BZN ORD IAD", "ORD"), ["IAD"]);
  same(nexts("BZN ORD IAD", "IAD"), []);
  same(nexts("LAX AUS ORD|LAX EWR", "LAX"), ["AUS", "EWR"]);
  same(nexts("DEN MCO|SBP DEN", "DEN"), ["MCO"]);
  same(nexts("", "ORD"), []);
  same(nexts(undefined, "ORD"), []);
});

Deno.test("km off a leg's line: UA 2202's plane was on Chicago to Washington and far off Chicago to Newark", () => {
  const p = { lat: 39.6557, lng: -79.6641 };
  ok(off(p, ORD, IAD) < 30, `off the Washington line by ${off(p, ORD, IAD)}`);
  ok(off(p, ORD, EWR) > 150, `off the Newark line by ${off(p, ORD, EWR)}`);
  ok(off(ORD, ORD, EWR) < 1 && off(EWR, ORD, EWR) < 1, "the ends are on the line");
  // behind the start and past the end: the distance from that end
  ok(Math.abs(off(DEN, ORD, EWR) - 1430) < 40, `Denver is ${off(DEN, ORD, EWR)} from Chicago`);
});

Deno.test("UA 2202, 2 Jan 2027: the route list said Newark, the plane was flying to Washington", () => {
  // with the direction the plane sent, and without one
  for (const track of [112, null]) {
    const p = plane(39.6557, -79.6641, { track });
    same(better(p, listed, [IAD])?.code, "IAD");
    // before: the old answer named Newark and called the plane "on" that leg
    const old = numberBody(listed, [p]) as any;
    same([old.to.code, old.now.on, old.toBy], ["EWR", true, undefined]);
    const b = numberBody(listed, [p], [IAD]) as any;
    same([b.status, b.airline, b.from.code, b.to.code, b.to.city, b.toBy], ["found", "United Airlines", "ORD", "IAD", "Washington", "position"]);
    same([b.now.on, b.now.lat, b.now.lng, b.now.ground], [true, 39.6557, -79.6641, false]);
    ok(b.now.left > 180 && b.now.left < 210, `${b.now.left} km left to Washington`);
    ok(b.now.done > 690 && b.now.done < 760, `${b.now.done} km done from Chicago`);
    ok(b.now.gateAt > at && b.now.gateAt < at + 40 * 60_000, "a landing time at Washington in the next 40 minutes");
    same(b.source, "adsb.lol, adsbdb.com, stayodds.com");
  }
});

Deno.test("the route list is right: our list's other leg never takes over", () => {
  // a plane really going Chicago to Newark, all the way, with Washington as our list's other leg
  for (const part of [0.1, 0.25, 0.5, 0.75, 0.9, 0.98]) {
    const p = plane(along(ORD, EWR, part).lat, along(ORD, EWR, part).lng, { track: 95 });
    same(better(p, listed, [IAD]), null);
    const b = numberBody(listed, [p], [IAD]) as any;
    same([b.to.code, b.now.on, b.toBy], ["EWR", true, undefined]);
    same(b, numberBody(listed, [p]));
  }
  // on the ground at either end of the listed leg
  same(better(plane(EWR.lat, EWR.lng, { ground: true }), listed, [IAD]), null);
  same(better(plane(ORD.lat, ORD.lng, { ground: true }), listed, [IAD]), null);
});

Deno.test("too early or too unclear to say: today's answer stands", () => {
  // just after take-off every leg looks the same
  const early = along(ORD, IAD, 0.08);
  same(better(plane(early.lat, early.lng, { track: 110 }), listed, [IAD]), null);
  // a third of the way: the two lines are still under 100 km apart
  const third = along(ORD, IAD, 0.3);
  same(better(plane(third.lat, third.lng, { track: 110 }), listed, [IAD]), null);
  // near the Washington line but flying away from Washington (the way back, or another flight)
  same(better(plane(39.6557, -79.6641, { track: 290 }), listed, [IAD]), null);
  // somewhere that fits neither leg
  same(better(plane(33.0, -84.0, { track: 180 }), listed, [IAD]), null);
  // two of our own legs that both fit: Washington Dulles and Washington National are 38 km apart
  const DCA = port("DCA", 38.8521, -77.0377, "Washington");
  same(better(plane(39.6557, -79.6641, { track: 112 }), listed, [IAD, DCA]), null);
  // nothing in our list
  same(better(plane(39.6557, -79.6641, { track: 112 }), listed, []), null);
});

Deno.test("the listed leg is not being flown at all and ours fits: ours is named", () => {
  // the route list says Chicago to Newark, the plane is half way to Denver
  const p = plane(along(ORD, DEN, 0.5).lat, along(ORD, DEN, 0.5).lng, { track: 262 });
  same((numberBody(listed, [p]) as any).now.on, false);
  const b = numberBody(listed, [p], [IAD, DEN]) as any;
  same([b.to.code, b.now.on, b.toBy], ["DEN", true, "position"]);
});

Deno.test("landed: standing at our list's airport, far from the listed one", () => {
  const p = plane(38.9470, -77.4600, { ground: true, altM: 0, kmh: 20 });
  const b = numberBody(listed, [p], [IAD]) as any;
  same([b.to.code, b.now.on, b.now.ground, b.toBy], ["IAD", true, true, "position"]);
  ok(b.now.left < 3, `${b.now.left} km from Washington`);
  // standing somewhere else entirely
  same(better(plane(39.0, -84.0, { ground: true }), listed, [IAD]), null);
});

Deno.test("nothing heard, or no route: the answer is as it always was", () => {
  same(numberBody(null, []), { status: "none" });
  same(numberBody(listed, [], [IAD]), { status: "found", airline: "United Airlines", from: ORD, to: EWR, now: null, source: "adsb.lol, adsbdb.com" });
  const p = plane(39.6557, -79.6641, { by: "OpenSky" });
  const b = numberBody(null, [p], [IAD]) as any;
  same([b.status, b.from, b.to, b.now.on, b.source], ["found", null, null, false, "OpenSky, adsbdb.com"]);
});

Deno.test("our list is read from the website once, kept in memory, and a failure changes nothing", async () => {
  const real = globalThis.fetch, asked: string[] = [];
  try {
    globalThis.fetch = ((url: string) => {
      asked.push(String(url));
      if (String(url).endsWith("/numbers/UA.json")) return Promise.resolve(new Response(JSON.stringify({ "2202": "BZN ORD IAD", "1990": "LAX AUS ORD|LAX EWR" })));
      if (String(url).endsWith("/airports/I.json")) return Promise.resolve(new Response(JSON.stringify({ IAD: [38.9531, -77.4565, "Washington Dulles", "US", "America/New_York", "Washington"] })));
      if (String(url).endsWith("/airports/A.json")) return Promise.resolve(new Response(JSON.stringify({ AUS: ["bad"] })));
      return Promise.resolve(new Response("no", { status: 404 }));
    }) as typeof fetch;
    const one = await othersOf("UA", "2202", "ORD", "EWR");
    same(one, [{ code: "IAD", lat: 38.9531, lng: -77.4565, name: "Washington Dulles", city: "Washington" }]);
    same(await othersOf("UA", "2202", "ORD", "EWR"), one);
    same(asked, ["https://stayodds.com/assets/flight/numbers/UA.json", "https://stayodds.com/assets/flight/airports/I.json"]);
    // the route list already names our list's airport: nothing to compare
    same(await othersOf("UA", "2202", "ORD", "IAD"), []);
    // an airport our files have no place for, and one whose file is missing
    same(await othersOf("UA", "1990", "LAX", "XXX"), []);
    // a number, and an airline, our list does not have
    same(await othersOf("UA", "9999", "ORD", "EWR"), []);
    same(await othersOf("ZZ", "1", "ORD", "EWR"), []);
    const p = plane(39.6557, -79.6641, { track: 112 });
    same((numberBody(listed, [p], one) as any).to.code, "IAD");
  } finally { globalThis.fetch = real; }
});
