// A whole flight, start to finish, through the real sender and the real flight-status, every five minutes, with and without news
// (scenarios S1 to S17 of flight-scenarios-1jan.md, 1 Jan 2027). The world around them is made up: see world.ts.
// deno-lint-ignore-file no-explicit-any
import { assert, assertEquals } from "jsr:@std/assert@1";
import { clock, MIN, Phone, reset, start, swift, world } from "./world.ts";
const { push, status } = await start();
const H = 60 * MIN, TOKEN = "ab".repeat(20);
// BA 700, London to Rome, 10 January 2027: 10:00 (London is on UTC) to 13:30 in Rome, which is 12:30 in London
const DEP = Date.UTC(2027, 0, 10, 10), ARR = Date.UTC(2027, 0, 10, 12, 30), LHR = [51.47, -0.4543], FCO = [41.8045, 12.2508];
const iso = (ms: number, add = 0) => `${new Date(ms + add * H).toISOString().slice(0, 16)}:00+00:00`;
const call = async (body: any) => await (await push(new Request("https://x.test", { method: "POST", body: JSON.stringify(body) }))).json();
const state = (more: any = {}) => ({ subtitle: "Hotel Eden", statusLabel: "FLIGHT", stayOdds: 91, homeArrive: "12:30", shortStale: true, flightNumber: "BA700", flightDate: "2027-01-10", schedDepartAt: DEP, schedArriveAt: ARR, departDue: "2027-01-10T10:00", landDue: "2027-01-10T13:30", fromCode: "LHR", toCode: "FCO", ...more });
const sign = (more: any = {}) => call({ action: "register", token: TOKEN, state: state(more), departAt: DEP, arriveAt: ARR, targetAt: ARR, flightCode: "BA 700" });
/** an Android phone on the same flight (one card a phone: its next flight takes the place of the last) */
const droid = (more: any = {}, dep = DEP, arr = ARR) => call({ action: "register_android", token: "phone".repeat(6), state: state({ schedDepartAt: dep, schedArriveAt: arr, ...more }), departAt: dep, arriveAt: arr, targetAt: arr });
/** the flight data: times in minutes from the timetable */
type Real = { off?: number; on?: number; gate?: [number, string][]; belt?: [number, string]; late?: [number, number][]; cancelled?: number; diverted?: number; silent?: boolean };
const last = <T>(l: [number, T][] | undefined, t: number) => (l ?? []).filter(([m]) => t >= DEP + m * MIN).pop()?.[1];
function feed(r: Real) {
  return (t: number) => {
    if (r.silent) return null;
    const up = r.off != null && t >= DEP + r.off * MIN, down = r.on != null && t >= ARR + r.on * MIN, late = last(r.late, t) ?? 0;
    return {
      flight_date: "2027-01-10", flight_status: r.cancelled != null && t >= DEP + r.cancelled * MIN ? "cancelled" : r.diverted != null && t >= DEP + r.diverted * MIN ? "diverted" : down ? "landed" : up ? "active" : "scheduled",
      departure: { iata: "LHR", terminal: "5", gate: last(r.gate, t) ?? null, delay: late || null, scheduled: iso(DEP), estimated: iso(DEP + late * MIN), actual: up ? iso(DEP + r.off! * MIN) : null, actual_runway: up ? iso(DEP + r.off! * MIN) : null },
      arrival: { iata: "FCO", terminal: "3", baggage: r.belt && t >= ARR + r.belt[0] * MIN ? r.belt[1] : null, delay: null, scheduled: iso(ARR, 1), estimated: down ? iso(ARR + r.on! * MIN, 1) : iso(ARR + late * MIN, 1) },
    };
  };
}
/** the plane, `f` of the way there at each moment */
const sky = (off: number, on: number, heard: (t: number) => boolean = () => true) => (t: number) => {
  const a = DEP + off * MIN, b = ARR + on * MIN, f = Math.min(1, Math.max(0, (t - a) / (b - a)));
  if (!heard(t) || t > b + 30 * MIN) return null;
  return { lat: LHR[0] + (FCO[0] - LHR[0]) * f, lng: LHR[1] + (FCO[1] - LHR[1]) * f, ground: f === 0 || f === 1, at: t, altM: f && f < 1 ? 11000 : 0, kmh: f && f < 1 ? 780 : 0, climb: 0, track: 138, type: "A320", reg: "G-EUUU" };
};
const lol = (p: any) => p && { lat: p.lat, lon: p.lng, alt_baro: p.ground ? "ground" : 36000, gs: p.ground ? 0 : 421, track: 138, baro_rate: 0, seen_pos: 1, t: "A320", r: "G-EUUU", hex: "400abc" };
/** plays it from `a` to `b` (minutes from take-off time), a tick every five minutes; `see` after each */
async function play(a: number, b: number, see: (m: number) => void, phones: Phone[] = []) {
  for (let m = a; m <= b; m += 5) { clock.now = DEP + m * MIN; await call({ action: "tick" }); phones.forEach((p) => p.look()); see(m); }
}
const test = (name: string, fn: () => Promise<void>) => Deno.test({ name, sanitizeOps: false, sanitizeResources: false, fn: async () => {
  reset(); await fn(); assertEquals(world.odd, []);
  // every Live Activity push there was: the stale date inside the card too, in seconds since 2001, and all of it within Apple's 4 KB
  for (const x of world.apns.filter((x) => x.type === "liveactivity")) {
    assertEquals(x.aps["content-state"].staleAt, x.aps["stale-date"] - Date.UTC(2001, 0, 1) / 1000);
    assert(new TextEncoder().encode(JSON.stringify({ aps: x.aps })).length <= 4096);
  }
  // every push as it was sent, to be read by the apps' own code: SAVE=folder
  const to = Deno.env.get("SAVE"); if (to) await Deno.writeTextFile(`${to}/${name.replace(/[^a-z0-9]+/gi, "-").slice(0, 60)}.json`, JSON.stringify({ name, apns: world.apns, fcm: world.fcm }));
} });
const LAND = (ARR - DEP) / MIN;
/** no card, of today or tomorrow, says it is in the air once it is down; and the stale date, Apple's one drawing with no internet, is take-off before it leaves and the landing time after */
function honest(m: number, p: Phone, down: number) {
  if (!p.shown) return;
  for (const app of ["shops", "next"] as const) if (clock.now >= down + 5 * MIN) assert(!/air|landing now|due/.test(p.says(app)), `${app} at ${m}: ${p.says(app)}`);
  // sent before it left: take-off, so a phone with no internet shows the flight under way; sent after: the landing time
  const dep = p.card.departAt == null ? NaN : swift(p.card.departAt), sent = p.card.pushedAt == null ? NaN : swift(p.card.pushedAt);
  const due = sent < dep ? dep : swift(p.card.arriveAt);
  if (clock.now < swift(p.card.arriveAt) && Number.isFinite(sent)) assert(Math.abs(p.card.stale - due) < 1000, `stale at ${m}`);
}

test("S1 S5 S7 S11 a whole flight with news: every stage in turn, one alert for each thing, and gone an hour after landing", async () => {
  world.feed = feed({ off: 32, on: 12, late: [[-100, 20]], gate: [[-60, "B36"], [-30, "B40"]], belt: [15, "7"] });
  world.plane = (t) => lol(sky(32, 12)(t)); world.position = sky(32, 12);
  clock.now = DEP - 5 * H; await sign();
  const phone = new Phone(TOKEN), stage: Record<number, any> = {};
  await play(-295, LAND + 120, (m) => { stage[m] = { ...phone.card, phase: phone.says(), on: phone.shown }; honest(m, phone, ARR + 12 * MIN); }, [phone]);
  if (Deno.env.get("SHOW")) console.log("PAID", world.paid.map((t) => (t - DEP) / MIN).join(" "), phone.alerts);
  assertEquals(stage[-290].liveKnown, true);                       // 3, 4: on the Lock Screen, no gate made up
  assertEquals(stage[-290].gate, undefined);
  assertEquals([stage[-85].departNew, stage[-85].delayMinutes, stage[-85].arriveNew], ["10:20", 20, "13:50"]); // 6: late
  assertEquals(stage[-30].gate, "B36"); assertEquals(stage[-10].gate, "B40"); // 5, 7
  assertEquals(stage[25].phase, "waiting");                        // 9: its time has come, it is still there
  assert(stage[25].downAt, "waiting to take off is said"); assertEquals(stage[25].leftAt, undefined);
  for (let m = 40; m < LAND + 10; m += 5) assert(/^(air|landing now)$/.test(stage[m].phase), `${m} ${stage[m].phase}`); // 10, 11, 12
  assert(JSON.parse(stage[90].plane).kmh > 700);
  assertEquals(stage[LAND + 20].phase, "landed (heard)");                  // 14
  assertEquals(stage[LAND + 30].baggage, "7");                     // 15, until an hour after landing
  assert(stage[LAND + 65].on); assertEquals(stage[LAND + 80].on, false); assertEquals(stage[LAND + 120].on, false); // 17
  assertEquals(phone.alerts.filter((a) => /delayed/.test(a)).length, 1, phone.alerts.join("\n"));
  for (const w of ["gate B36", "gate B40", "boarding soon", "Bags on belt 7"]) assertEquals(phone.alerts.filter((a) => a.includes(w)).length, 1, w);
});

test("S6 online, nobody hears anything: nothing is claimed, Landed by the clock, and gone 30 minutes later", async () => {
  world.feed = () => null;
  clock.now = DEP - 4 * H; await sign(); await droid();
  const phone = new Phone(TOKEN);
  await play(-235, LAND + 60, (m) => {
    for (const k of ["phase", "gate", "baggage", "liveKnown", "leftAt", "landedAt", "downAt"]) assertEquals(phone.card[k], undefined, `${k} at ${m}`);
    assertEquals(phone.shown, m < LAND + 30, `at ${m}`);
    assertEquals([phone.says("shops"), phone.says()], m < -45 ? ["before", "before"] : m < 0 ? [m === -45 ? "before" : "boarding", "boarding"] : m < LAND ? ["air", "due"] : m === LAND ? ["landing now", "landed"] : m < LAND + 30 ? ["landed", "landed"] : ["", ""], `at ${m}`);
    honest(m, phone, ARR);
  }, [phone]);
  assertEquals(phone.alerts.filter((a) => !/boarding soon/.test(a)), []);
  assert(world.fcm.length > 40 && world.fcm.every((x) => !x.data.phase && !x.data.landedAtMs && !x.data.baggage && !x.data.alertTitle));
});

test("S1 heard only by plane-position, under another name: in the air, then landed by its own word, never sent back to the air", async () => {
  world.position = sky(5, -6);
  clock.now = DEP - 2 * H; await sign();
  const phone = new Phone(TOKEN), stage: Record<number, any> = {};
  await play(-115, LAND + 80, (m) => { stage[m] = { ...phone.card, phase: phone.says(), on: phone.shown }; honest(m, phone, ARR - 6 * MIN); }, [phone]);
  assertEquals(stage[60].phase, "air");
  for (let m = LAND; m < LAND + 55; m += 5) assertEquals(stage[m].phase, "landed (heard)", `${m}`);
  assert(Math.abs(swift(stage[LAND].landedAt) - (ARR - 5 * MIN)) <= 5 * MIN);
  assertEquals(stage[LAND + 30].on, true); assertEquals(stage[LAND + 60].on, false);
});

test("S3 S15 the phone is out of reach from boarding until hours after landing: the card goes as soon as it is back", async () => {
  world.feed = feed({ off: 0, on: 0 }); world.plane = (t) => lol(sky(0, 0)(t)); world.position = sky(0, 0);
  clock.now = DEP - 2 * H; await sign();
  const phone = new Phone(TOKEN, (t) => t > DEP - 30 * MIN && t < ARR + 5 * H);
  const said: Record<number, string[]> = {};
  await play(-115, LAND + 4 * 60, (m) => { said[m] = [phone.says("shops"), phone.says()]; honest(m, phone, ARR); }, [phone]);
  assertEquals([said[-35][1], said[60], said[LAND + 5]], ["boarding", ["air", "due"], ["landed", "landed"]]); // by the clock alone
  assertEquals(phone.shown, true); assertEquals(world.rows.length, 1);
  clock.now = ARR + 5 * H + MIN; phone.look();
  assertEquals(phone.shown, false);
});

test("S4 Apple is busy when the card should end: the end is said again, and an alert that went nowhere is told at the next tick", async () => {
  world.feed = feed({ off: 0, on: 0, gate: [[-60, "B36"]] }); world.plane = (t) => lol(sky(0, 0)(t)); world.position = sky(0, 0);
  let bad = 0; world.apple = (x) => (x.aps.alert?.title.includes("gate") && !bad++ ? 503 : x.aps.event === "end" && clock.now < ARR + 90 * MIN ? 429 : x.aps.event === "end" && clock.now > ARR + 150 * MIN ? 410 : 200);
  clock.now = DEP - 2 * H; await sign();
  await play(-115, LAND + 180, () => {});
  assertEquals(world.apns.filter((x) => x.aps.alert?.title === "BA 700: gate B36").length, 2);
  const ends = world.apns.filter((x) => x.aps.event === "end");
  assert(ends.length > 12 && ends.length < 22, `${ends.length}`); assertEquals(ends[0].aps["dismissal-date"] * 1000, ends[0].at); assertEquals(new Set(ends.map((x) => x.aps["dismissal-date"])).size, 1);
  assert(ends.every((x) => x.expires * 1000 >= x.at + 11 * H)); assertEquals(world.rows.length, 0);
});

test("S11 a belt half an hour after landing still reaches the card, which goes an hour after landing", async () => {
  world.feed = feed({ off: 0, on: 0 }); world.plane = (t) => lol(sky(0, 0)(t)); world.position = sky(0, 0);
  clock.now = DEP - 2 * H; await sign(); await droid();
  const phone = new Phone(TOKEN);
  await play(-115, LAND + 85, (m) => { if (m === LAND + 30) world.cache.find((r) => r.flight_iata === "BA700").payload.arrive.baggage = "9"; }, [phone]);
  assert(phone.alerts.includes("Bags on belt 9 / BA 700 · T3"), phone.alerts.join("\n"));
  assertEquals(world.fcm.filter((x) => x.data.alertTitle === "Bags on belt 9" && x.android.priority === "high").length, 1);
  const end = world.apns.find((x) => x.aps.event === "end")!;
  assert(end.at >= ARR + 55 * MIN && end.at <= ARR + 65 * MIN, `${(end.at - ARR) / MIN}`);
});

test("one paid look for the belt, and only when it can be there: not at the timetable landing of a late flight, not for a cancelled one", async () => {
  const paid = (from: number) => world.paid.map((t) => Math.round((t - DEP) / MIN)).filter((m) => m >= from);
  const ask = (no: string) => status(new Request(`https://x.test/?flight=${no}&date=2027-01-10&departUtc=${iso(DEP).slice(0, 19)}Z&arriveUtc=${iso(ARR).slice(0, 19)}Z&from=LHR&to=FCO`)).then((r) => r.json());
  // over three hours late, known to the receivers only by its other name
  world.feed = feed({ late: [[0, 200]] }); world.position = sky(200, 160);
  clock.now = DEP - H; await sign({ flightNumber: "BA791" });
  await play(-55, LAND + 250, () => {});
  const late = paid(LAND - 10); assertEquals(late.length, 1, late.join(" ")); assert(late[0] >= LAND + 160, `${late}`);
  // still climbing when the timetable says it lands: no landing time to be had from it yet, and nobody has any data
  reset(); world.feed = feed({ silent: true }); world.plane = (t) => { const p = sky(140, 140)(t); return lol(p) && { ...lol(p), baro_rate: p!.ground ? 0 : 1500 }; }; world.position = sky(140, 140);
  clock.now = DEP - H; await sign({ flightNumber: "BA792" });
  await play(-55, LAND + 40, () => {});
  assertEquals(paid(LAND + 5), []);
  // cancelled, and the app goes on asking
  reset(); world.feed = feed({ cancelled: 20 });
  for (const m of [-30, 0, 20, 40, LAND - 5, LAND + 10, LAND + 30]) { clock.now = DEP + m * MIN; await ask("BA793"); }
  assertEquals((await ask("BA793")).flightStatus, "cancelled"); assertEquals(paid(LAND - 10), []);
});

test("S12 cancelled: told once, no time in the air, and gone an hour later", async () => {
  world.feed = feed({ cancelled: -170 });
  clock.now = DEP - 7 * H; await sign(); await droid();
  const phone = new Phone(TOKEN); let seen = 0;
  await play(-415, 60, (m) => { if (phone.card.cancelled && !seen) seen = m; if (seen && m > seen + 60) assertEquals(phone.shown, false); }, [phone]);
  assert(seen && seen < 0); assertEquals(phone.alerts.length, 1); assert(/cancelled/.test(phone.alerts[0]));
  assertEquals(world.fcm.filter((x) => x.data.alertTitle).map((x) => x.data.alertTitle), ["BA 700 is cancelled"]);
});

test("S13 sent to another airport: told once, and the card that can't name it goes", async () => {
  world.feed = feed({ off: 0, diverted: 60 }); world.position = sky(0, 60, (t) => t < DEP + 70 * MIN);
  clock.now = DEP - H; await sign();
  const phone = new Phone(TOKEN); await play(-55, LAND + 60, () => {}, [phone]);
  assertEquals(phone.alerts.filter((a) => /diverted/.test(a)), ["BA 700 is diverted / Not landing at FCO. Check the airline app"]);
  assertEquals(phone.shown, false); assert(!world.apns.some((x) => x.aps["content-state"]?.phase === "landed"));
});

test("S12 cancelled, and the app signs the card up again without knowing it: not told a second time", async () => {
  world.feed = feed({ cancelled: -170 }); clock.now = DEP - 4 * H; await sign();
  const phone = new Phone(TOKEN); await play(-235, -150, () => {}, [phone]);
  await sign({ cancelled: false }); await play(-145, -120, () => {}, [phone]);
  assertEquals(phone.alerts.filter((a) => /cancelled/.test(a)).length, 1); assertEquals(phone.card.cancelled, true);
});

test("S13 sent to another airport that is known: a card that can name it says so for an hour; Android hears the name", async () => {
  world.feed = feed({ off: 0 }); world.position = sky(0, 60, (t) => t < DEP + 70 * MIN);
  clock.now = DEP - H; await sign({ facts: true });
  await call({ action: "register_android", token: "phone".repeat(6), state: state(), departAt: DEP, arriveAt: ARR, targetAt: ARR });
  const phone = new Phone(TOKEN), on: Record<number, any> = {};
  await play(-55, LAND + 60, (m) => { const c = world.cache.find((r) => r.flight_iata === "BA700"); if (m === 60 && c) Object.assign(c.payload, { flightStatus: "diverted", divertedTo: "NAP", divertedCity: "Naples" }); on[m] = phone.shown; }, [phone]);
  assertEquals(phone.alerts.filter((a) => /diverted/.test(a)), ["BA 700 is diverted / Now going to Naples"]);
  assertEquals([phone.card.divertedTo, phone.card.divertedCity, on[65], on[115], on[135]], ["NAP", "Naples", true, true, false]);
  const told = world.fcm.filter((x) => x.data.diverted === "1"); assertEquals([told[0].data.divertedCity, told[0].android.priority], ["Naples", "high"]);
  assert(!world.apns.some((x) => x.aps["content-state"]?.phase === "landed"));
});

test("S16 leaves at 20:20, lands at 00:20 instead of 23:50: never a day out, here or at home", async () => {
  const dep = Date.UTC(2027, 0, 12, 20, 20), arr = Date.UTC(2027, 0, 12, 22, 50), M = (m: number) => dep + m * MIN; // ten to midnight in Rome. Another number, as the functions remember when they last asked about one
  world.feed = (t) => ({ flight_date: "2027-01-12", flight_status: t >= M(180) ? "landed" : t >= M(30) ? "active" : "scheduled", departure: { iata: "LHR", scheduled: iso(dep), estimated: iso(dep), actual: t >= M(30) ? iso(M(30)) : null, actual_runway: t >= M(30) ? iso(M(30)) : null }, arrival: { iata: "FCO", terminal: "3", baggage: null, scheduled: iso(arr, 1), estimated: t >= M(30) ? iso(arr + 30 * MIN, 1) : iso(arr, 1) } });
  const at = (t: number) => { const f = Math.min(1, Math.max(0, (t - M(30)) / (150 * MIN))); return t > M(210) ? null : { ...sky(0, 0)(DEP + f * (ARR - DEP))!, at: t }; };
  world.position = at; world.plane = (t) => lol(at(t));
  const s = state({ flightNumber: "BA750", flightDate: "2027-01-12", schedDepartAt: dep, schedArriveAt: arr, departDue: "2027-01-12T20:20", landDue: "2027-01-12T23:50", homeArrive: "22:50" });
  clock.now = M(-120); await call({ action: "register", token: TOKEN, state: s, departAt: dep, arriveAt: arr, targetAt: arr, flightCode: "BA 750" }); await droid(s, dep, arr);
  const phone = new Phone(TOKEN);
  for (let m = -115; m <= 270; m += 5) {
    clock.now = M(m); await call({ action: "tick" }); phone.look();
    if (phone.card) assert(Math.abs(swift(phone.card.arriveAt) - arr) <= 60 * MIN, `${m}`);
    if (m === 100) {
      // the plane's own place puts it a few minutes either side
      assertEquals(phone.says(), "air"); assert(/^00:[12]\d$/.test(phone.card.arriveNew), phone.card.arriveNew);
      assertEquals(phone.card.homeArrive, phone.card.arriveNew.replace("00:", "23:"));
    }
    if (m === 190) assertEquals(phone.says(), "landed (heard)");
  }
  assertEquals(phone.shown, false);
});

test("S14 two flights the same day, each with its own card: neither hears the other's news, and the second carries on when the first has gone", async () => {
  const dep2 = ARR + 2 * H, arr2 = dep2 + 2.5 * H, TWO = "cd".repeat(20);
  const first = feed({ off: 0, on: 0, gate: [[-60, "B36"]], belt: [10, "7"] });
  const second = (t: number) => ({ flight_date: "2027-01-10", flight_status: t >= arr2 ? "landed" : t >= dep2 ? "active" : "scheduled", departure: { iata: "FCO", gate: t >= dep2 - 80 * MIN ? "E9" : null, scheduled: iso(dep2, 1), estimated: iso(dep2, 1), actual: t >= dep2 ? iso(dep2, 1) : null, actual_runway: t >= dep2 ? iso(dep2, 1) : null }, arrival: { iata: "LHR", scheduled: iso(arr2), estimated: iso(arr2), baggage: null } });
  const back = (t: number) => { const p = sky(0, 0)(t - (dep2 - DEP)); return t < dep2 - H || !p ? null : { ...p, lat: LHR[0] + FCO[0] - p.lat, lng: LHR[1] + FCO[1] - p.lng, at: t }; };
  world.feed = (t, f) => (f === "BA700" ? first(t) : f === "BA701" ? second(t) : null);
  world.position = (t, f) => (f === "BA700" ? sky(0, 0)(t) : back(t)); world.plane = (t, c) => lol(/700$/.test(c ?? "") ? sky(0, 0)(t) : back(t));
  const next = state({ flightNumber: "BA701", schedDepartAt: dep2, schedArriveAt: arr2, departDue: "2027-01-10T15:30", landDue: "2027-01-10T17:00", homeArrive: "17:00", fromCode: "FCO", toCode: "LHR" });
  clock.now = DEP - 2 * H; await sign(); await droid();
  await call({ action: "register", token: TWO, state: next, departAt: dep2, arriveAt: arr2, targetAt: arr2, flightCode: "BA 701" });
  const a = new Phone(TOKEN), b = new Phone(TWO), at: Record<number, any> = {}, see = (m: number) => { at[m] = [a.says(), b.says()]; };
  await play(-115, LAND + 15, see, [a, b]);
  // the Android phone goes on to its second flight while the first still has its belt: nothing of the first comes along
  await droid(next, dep2, arr2); const old = world.fcm.length;
  await play(LAND + 20, (arr2 - DEP) / MIN + 80, see, [a, b]);
  const after = world.fcm.slice(old).map((x) => x.data);
  assert(after.length && after.every((d) => d.flightNumber === "BA701" && !d.baggage && d.gate !== "B36")); assertEquals([after[0].phase ?? "", after.at(-1)!.phase], ["", "landed"]);
  assertEquals(at[60], ["air", "before"]); assertEquals(at[LAND + 10], ["landed (heard)", "before"]);
  assertEquals(at[(dep2 - DEP) / MIN + 60], ["", "air"]); assertEquals(at[(arr2 - DEP) / MIN + 10][1], "landed (heard)");
  assert(!b.alerts.some((x) => /B36|belt 7|BA 700/.test(x)) && !a.alerts.some((x) => /E9|BA 701/.test(x)), [...a.alerts, ...b.alerts].join("\n"));
  assertEquals(b.alerts.filter((x) => /gate E9/.test(x)).length, 1); assertEquals(b.shown, false);
});

test("S8 still flying an hour after its last known landing time: the card stays while the plane is heard", async () => {
  world.position = sky(0, 60);
  clock.now = DEP - H; await sign();
  const phone = new Phone(TOKEN);
  await play(-55, LAND + 60, (m) => { if (m > 0 && m <= LAND + 55) assertEquals(phone.says(), "air", `${m}`); }, [phone]);
  assertEquals(phone.card.phase, "landed");
});

test("S1 Android: every message says whose it is and when it was sent; the landing wakes the phone; a last word at the end", async () => {
  world.feed = feed({ off: 0, on: 0, gate: [[-60, "B36"]] }); world.plane = (t) => lol(sky(0, 0)(t)); world.position = sky(0, 0);
  clock.now = DEP - 2 * H;
  const up = () => call({ action: "register_android", token: "phone".repeat(6), state: { flightNumber: "BA700", flightDate: "2027-01-10", schedDepartAt: DEP, schedArriveAt: ARR, departDue: "2027-01-10T10:00", landDue: "2027-01-10T13:30", fromCode: "LHR", toCode: "FCO", homeArrive: "12:30", gate: null }, departAt: DEP, arriveAt: ARR, targetAt: ARR });
  await up();
  await play(-115, LAND + 80, (m) => { if (m === 60) void 0; });
  const all = world.fcm;
  assert(all.every((x) => x.data.flightNumber === "BA700" && x.data.flightDate === "2027-01-10" && Number(x.data.sentAtMs) === x.at && x.android.ttl === "3600s"));
  // the apps in the shops: "air" is not said, so their own clock says "Landed" if nothing more arrives
  assert(all.every((x) => x.data.phase !== "air" || Number(x.data.arriveAtMs) <= x.at));
  assertEquals(all.filter((x) => x.android.priority === "high").map((x) => x.data.alertTitle ?? x.data.phase), ["BA 700: gate B36", "landed", "landed"]);
  assertEquals(all.filter((x) => x.data.ended).length, 1); assertEquals(all.at(-1)!.data.ended, "1"); assertEquals(world.rows.length, 0);
});

test("S11 Android signs up again in the air: the gate is not told again", async () => {
  world.feed = feed({ off: 30, on: 20, late: [[-100, 30]], gate: [[-60, "B36"]] }); world.plane = (t) => lol(sky(30, 20)(t));
  const up = () => call({ action: "register_android", token: "phone".repeat(6), state: { flightNumber: "BA700", flightDate: "2027-01-10", schedDepartAt: DEP, schedArriveAt: ARR, fromCode: "LHR", toCode: "FCO", homeArrive: "12:30", gate: null }, departAt: DEP, arriveAt: ARR, targetAt: ARR });
  clock.now = DEP - 2 * H; await up(); await play(-115, 60, () => {});
  const n = world.fcm.filter((x) => x.data.alertTitle).length; assert(n >= 2);
  await up(); await play(65, LAND, () => {});
  assertEquals(world.fcm.filter((x) => x.data.alertTitle).length, n);
});

test("S14 S16 cards that start by themselves: not for a cancelled flight, not while the flight before is in the air, and again for one still to land", async () => {
  const payload = { flightNumber: "BA700", flightDate: "2027-01-10", flightCode: "BA 700", fromCode: "LHR", toCode: "FCO", subtitle: "Hotel Eden", statusLabel: "FLIGHT", stayOdds: 91, homeArrive: "12:30", wxTemp: "14°", homeTz: "Europe/London", homeName: "UK", homeAway: true };
  const starts = () => world.apns.filter((x) => x.aps.event === "start");
  const list = (flights: any[]) => call({ action: "register_start", token: TOKEN, flights });
  // cancelled
  world.feed = feed({ cancelled: -480 }); clock.now = DEP - 12.1 * H; await list([{ payload, departAt: DEP, arriveAt: ARR }]);
  await play(-720, -400, () => {}); assertEquals(starts().length, 1); // 12 hours before: nobody can know yet
  world.cache.push({ flight_iata: "BA700", flight_date: "2027-01-10", lookups: 1, fetched_at: iso(DEP - 6 * H), payload: { ...JSON.parse(JSON.stringify({ flightStatus: "cancelled", depart: { iata: "LHR", scheduled: "2027-01-10T10:00" }, arrive: { iata: "FCO", scheduled: "2027-01-10T13:30" } })) } });
  await play(-395, 300, () => {}); assertEquals(starts().length, 1);
  // four hours late: the card of 4.5 hours before ends after Apple's 8 hours, so another comes at +3 h
  reset(); world.feed = feed({ off: 240, on: 240, late: [[-400, 240]] }); world.plane = (t) => lol(sky(240, 240)(t));
  clock.now = DEP - 12.1 * H; await list([{ payload, departAt: DEP, arriveAt: ARR }]); await sign(); await play(-720, LAND + 400, () => {});
  assertEquals(starts().map((x) => (x.at - DEP) / H), [-12, -4.5, 3]);
  // the flight before (BA 1, due in at 8:00) is an hour late: its card first
  reset(); const first = { ...payload, flightNumber: "BA1", flightCode: "BA 1", fromCode: "JFK", toCode: "LHR" };
  clock.now = DEP - 30 * H; await list([{ payload: first, departAt: DEP - 9 * H, arriveAt: DEP - 2 * H }, { payload, departAt: DEP, arriveAt: ARR }]);
  const before = (s: string) => ({ flight_iata: "BA1", flight_date: "2027-01-10", lookups: 1, fetched_at: iso(DEP - 3 * H), payload: { flightStatus: s, depart: { iata: "JFK", scheduled: "2027-01-09T20:00" }, arrive: { iata: "LHR", scheduled: "2027-01-10T08:00", estimated: "2027-01-10T09:00" } } });
  world.cache.push(before("active")); world.rows.forEach((r) => { if (r.state.payload.flightNumber === "BA1") r.state.kind = "sent"; });
  await play(-115, -70, () => {}); assertEquals(starts().length, 0);
  world.cache[0].payload.flightStatus = "landed"; await play(-65, -50, () => {}); assertEquals(starts().length, 1);
});

test("the card Apple started: its own home time and weather, and a trip already on the new time is not moved twice", async () => {
  // the trip was saved as 10:00 to 12:30 (14:30 there less an hour): the data's timetable is an hour later, and it is an hour early on that
  const other = { flightCode: "BA 700", flightNumber: "BA700", flightDate: "2027-01-10", fromCode: "LHR", toCode: "FCO", subtitle: "The Hassler", statusLabel: "FLIGHT", stayOdds: 88, homeArrive: "07:30", wxTemp: "57°" };
  const mine = { ...other, subtitle: "Hotel Eden", stayOdds: 91, homeArrive: "12:30", wxTemp: "14°", homeTz: "Europe/London", homeName: "UK", homeAway: true };
  clock.now = DEP - 5 * H;
  for (const [t, payload] of [["cd".repeat(20), other], [TOKEN, mine]] as const) await call({ action: "register_start", token: t, flights: [{ payload, departAt: DEP, arriveAt: ARR }] });
  const late = (h: number) => `2027-01-10T${h}:30:00+00:00`;
  world.feed = () => ({ flight_date: "2027-01-10", flight_status: "scheduled", departure: { iata: "LHR", scheduled: iso(DEP), estimated: iso(DEP) }, arrival: { iata: "FCO", scheduled: late(14), estimated: late(13) } });
  await call({ action: "register", token: "ef".repeat(20), state: { subtitle: "Hotel Eden", statusLabel: "FLIGHT", hasStarlink: false, shortStale: true, stayOdds: 91, homeArrive: "12:30" }, departAt: DEP, arriveAt: ARR, targetAt: ARR, flightCode: "BA 700" });
  const phone = new Phone("ef".repeat(20)); await play(-295, -280, () => {}, [phone]);
  assertEquals([swift(phone.card.arriveAt), phone.card.homeArrive, phone.card.wxTemp, phone.card.homeTz, phone.card.homeAway], [ARR, "12:30", "14°", "Europe/London", true]);
});

test("S9 S10 what the person typed in, and the landing their phone heard, are not undone at the next tick", async () => {
  world.feed = feed({ off: 60, on: 50 });
  clock.now = DEP - H; await sign({ yours: { delay: 45, at: DEP - H } });
  const phone = new Phone(TOKEN); await play(-55, -10, () => {}, [phone]);
  assertEquals([phone.card.delayMinutes, phone.card.departNew, phone.card.arriveNew], [45, "10:45", "14:15"]);
  reset(); world.feed = feed({ off: 0 });
  clock.now = DEP - H; await sign(); await play(-55, LAND - 15, () => {});
  await sign({ heardDown: ARR - 13 * MIN }); const two = new Phone(TOKEN); await play(LAND - 10, LAND, () => {}, [two]);
  assertEquals([two.says(), swift(two.card.arriveAt), two.card.homeArrive], ["landed (heard)", ARR - 13 * MIN, "12:17"]);
});

test("the phone signs up while a tick is under way: what it said stands", async () => {
  clock.now = DEP - 2 * H; await sign();
  world.feed = (t) => { world.rows[0].state = { ...world.rows[0].state, reg: 1, subtitle: "New hotel" }; return feed({ gate: [[-130, "B36"]] })(t); };
  clock.now += 5 * MIN; await call({ action: "tick" });
  assertEquals([world.rows[0].state.subtitle, world.rows[0].state.gate ?? null], ["New hotel", null]);
  clock.now += 5 * MIN; world.feed = feed({ gate: [[-130, "B36"]] }); await call({ action: "tick" }); assertEquals(world.rows[0].state.gate, "B36");
});

test("no Apple key: Android phones still hear", async () => {
  const key = Deno.env.get("APNS_KEY_ID")!; Deno.env.delete("APNS_KEY_ID"); clock.now = DEP + 400 * 24 * H; // past the kept sign-in
  const dep = clock.now + H; await call({ action: "register_android", token: "phone".repeat(6), state: { flightNumber: "BA700", flightDate: "2028-02-14", schedDepartAt: dep, schedArriveAt: dep + 2 * H, fromCode: "LHR", toCode: "FCO" }, departAt: dep, arriveAt: dep + 2 * H, targetAt: dep + 2 * H });
  await call({ action: "tick" }); Deno.env.set("APNS_KEY_ID", key); assertEquals(world.fcm.length, 1);
});

test("S12 Tel Aviv's own board says at 3 hours late that it is cancelled: it is passed on, and nothing is paid for it", async () => {
  const board = (said: string) => [{ CHOPER: "LY", CHFLTN: "315", CHSTOL: "2027-01-10T12:00:00", CHPTOL: "2027-01-10T17:00:00", CHAORD: "D", CHTERM: 3, CHCINT: null, CHRMINE: said }];
  world.telAviv = (t) => board(t < DEP + 4 * H ? "DELAYED" : "CANCELED");
  const at = (m: number) => { clock.now = DEP + m * MIN; return status(new Request(`https://x.test/?flight=LY315&date=2027-01-10&departUtc=${new Date(DEP).toISOString()}&arriveUtc=${new Date(DEP + 5 * H).toISOString()}&from=TLV&to=LHR`)).then((r) => r.json()); };
  const late = await at(100); assertEquals([late.status, late.depart?.estimated], ["live", "2027-01-10T17:00"]);
  const off = await at(250); assertEquals([off.status, off.flightStatus], ["live", "cancelled"]); assertEquals(world.paid.length, 0);
});

test("S2 S17 saved, then no internet: a start kept for the phone runs out before the landing; a deleted flight is never heard of again", async () => {
  const payload = { flightNumber: "BA700", flightDate: "2027-01-10", flightCode: "BA 700", fromCode: "LHR", toCode: "FCO", subtitle: "Hotel Eden", statusLabel: "FLIGHT" };
  clock.now = DEP - 13 * H; await call({ action: "register_start", token: TOKEN, flights: [{ payload, departAt: DEP, arriveAt: ARR }] });
  await play(-770, LAND + 9 * 60, () => {});
  const starts = world.apns.filter((x) => x.aps.event === "start");
  assertEquals(starts.length, 2); assert(starts.every((x) => x.expires * 1000 <= ARR - 30 * MIN && x.aps["stale-date"] * 1000 === ARR)); assertEquals(world.rows.length, 0);
  // deleted: its starts go with the phone's new list, its cards with "unregister"
  reset(); clock.now = DEP - 13 * H; await call({ action: "register_start", token: TOKEN, flights: [{ payload, departAt: DEP, arriveAt: ARR }] }); await sign(); await droid();
  await call({ action: "register_start", token: TOKEN, flights: [] }); await call({ action: "unregister", token: TOKEN }); await call({ action: "unregister", token: "phone".repeat(6) });
  assertEquals(world.rows.length, 0); const n = world.apns.length; await play(-720, 0, () => {}); assertEquals([world.apns.length, world.fcm.length], [n, 0]);
});

test("S4 S8 in and out of reach, the landing an hour late: Landed by the clock while out, back to the time left with news, then landed for real", async () => {
  world.feed = feed({ off: 0, on: 60 }); world.position = sky(0, 60); world.plane = (t) => lol(sky(0, 60)(t));
  clock.now = DEP - H; await sign({ flightNumber: "BA790" }); // its own number: the functions remember when they last asked about one
  // out from 30 minutes in, when nothing was known of the delay, back 10 minutes after the timetable's landing
  let out = false; const phone = new Phone(TOKEN, () => out), said: Record<number, string> = {};
  for (let m = -55; m <= LAND + 140; m += 5) {
    clock.now = DEP + m * MIN; if (m === 5) { world.position = () => null; world.plane = () => null; } if (m === LAND - 60) { world.position = sky(0, 60); world.plane = (t) => lol(sky(0, 60)(t)); }
    out = m >= 30 && m < LAND + 10; await call({ action: "tick" }); phone.look(); said[m] = phone.says(); honest(m, phone, ARR + 60 * MIN);
  }
  assertEquals([said[25], said[LAND + 5], said[LAND + 65], said[LAND + 125]], ["air", "landed", "landed (heard)", ""]);
  assertEquals([said[LAND + 15], said[LAND + 40]], ["air", "air"]);
});

test("S16 over eight hours: Apple drops the card, its row goes, and the next start brings one back with news", async () => {
  const dep = Date.UTC(2027, 0, 14, 10), arr = dep + 14 * H, L = { flightNumber: "BA780", flightDate: "2027-01-14", fromCode: "LHR", toCode: "SIN", schedDepartAt: dep, schedArriveAt: arr, departDue: "2027-01-14T10:00", landDue: "2027-01-15T08:00" };
  clock.now = dep - 12.2 * H;
  await call({ action: "register_start", token: TOKEN, flights: [{ payload: { ...L, flightCode: "BA 780", subtitle: "Hotel" }, departAt: dep, arriveAt: arr }] });
  const began = dep - 4.5 * H; world.apple = (x) => (x.token.startsWith("cd") && clock.now > began + 8 * H ? 410 : 200);
  for (let t = dep - 12 * H; t <= arr + H; t += 5 * MIN) {
    clock.now = t; if (t === began) await call({ action: "register", token: "cd".repeat(20), state: state(L), departAt: dep, arriveAt: arr, targetAt: arr, flightCode: "BA 780" });
    await call({ action: "tick" });
  }
  assertEquals(world.apns.filter((x) => x.aps.event === "start").map((x) => (x.at - dep) / H), [-12, -4.5, 3, 10.5]);
  assertEquals(world.rows.filter((r) => r.token.startsWith("cd")).length, 0);
});

test("S14 a connection on one iPhone: the first card makes way five minutes after it has landed", async () => {
  world.feed = (t, f) => (f === "BA700" ? feed({ off: 0, on: 0 })(t) : null); world.position = (t, f) => (f === "BA700" ? sky(0, 0)(t) : null); world.plane = (t, c) => (/700$/.test(c ?? "") ? lol(sky(0, 0)(t)) : null);
  const dep2 = ARR + 2 * H, widgetToken = "ef".repeat(20), a = new Phone(TOKEN), b = new Phone("cd".repeat(20));
  clock.now = DEP - H; await sign({ widgetToken });
  await call({ action: "register", token: "cd".repeat(20), state: state({ widgetToken, flightNumber: "BA705", schedDepartAt: dep2, schedArriveAt: dep2 + 2 * H, fromCode: "FCO", toCode: "LHR" }), departAt: dep2, arriveAt: dep2 + 2 * H, targetAt: dep2 + 2 * H, flightCode: "BA 705" });
  await play(-55, LAND + 15, (m) => { if (m === LAND) assertEquals(a.says(), "landed (heard)"); }, [a, b]);
  assertEquals([a.shown, b.says()], [false, "before"]);
});
