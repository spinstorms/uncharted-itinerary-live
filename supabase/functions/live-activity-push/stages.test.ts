import test from "node:test";
import assert from "node:assert/strict";
import { endsAt, hearPlane, keepOld, MIN, readNews, revive, type Row, stageNow, staleAt, startNow, tookOff } from "./stages.ts";
import { heardOf } from "../_shared/air.ts";
const H = 60 * MIN, DEP = Date.UTC(2027, 0, 1, 20), ARR = Date.UTC(2027, 0, 1, 23, 50); // lands ten to midnight
const LHR = { lat: 51.47, lng: -0.4543, zone: "Europe/London" }, LIS = { lat: 38.7742, lng: -9.1342, zone: "Europe/Lisbon" };
const iso = (ms: number) => new Date(ms).toISOString();
const row = (more = {}, dep = DEP, arr = ARR): Row => ({ token: "t", depart_at: iso(dep), arrive_at: iso(arr), target_at: iso(arr), state: { flightNumber: "BA 612", flightDate: "2027-01-01", fromCode: "LHR", toCode: "LIS", schedDepartAt: DEP, schedArriveAt: ARR, homeArrive: "23:50", shortStale: true, ...more } });
// deno-lint-ignore no-explicit-any
const says = (d: any = {}, a: any = {}, more: any = {}) => ({ status: "live", flightStatus: "scheduled", fetchedAt: iso(DEP - H), depart: { scheduled: "2027-01-01T20:00", ...d }, arrive: { scheduled: "2027-01-01T23:50", ...a }, ...more });

test("a delay that grows a little at a time is told when it has grown by ten, and again after the next ten", () => {
  let r = row(); const told: string[] = [];
  for (const d of [4, 8, 13, 20, 28, 36, 45]) { const x = readNews(r, says({ delay: d, estimated: iso(DEP + d * MIN).slice(0, 16) }), DEP - H, LHR, LIS); r = x.row; if (x.alert) told.push(x.alert.title.split("delayed ")[1]); }
  assert.deepEqual(told, ["13 min", "28 min", "45 min"]);
});
test("two things at once are both told, and neither twice", () => {
  const l = says({ delay: 40, estimated: "2027-01-01T20:40", gate: "A7" }), one = readNews(row(), l, DEP - H, LHR, LIS);
  assert.deepEqual(one.alert, { title: "BA 612 delayed 40 min", body: "Now leaves 20:40 · Gate A7" });
  assert.equal(readNews(one.row, l, DEP - H, LHR, LIS).alert, undefined);
  const down = readNews(one.row, says({ runway: "2027-01-01T20:45" }, { estimated: "2027-01-02T00:12", baggage: "4" }, { flightStatus: "landed" }), ARR + 25 * MIN, LHR, LIS);
  assert.equal(down.alert!.title, "Bags on belt 4"); assert.ok(!/lands/.test(down.alert!.body));
});
test("nothing about leaving once it has left: a card started in mid-air knows the gate and the delay, and stays quiet", () => {
  const x = readNews(row(), says({ delay: 40, gate: "A7", runway: "2027-01-01T20:40" }, { estimated: "2027-01-02T00:14", by: "plane" }, { flightStatus: "active" }), DEP + 2 * H, LHR, LIS);
  assert.ok(!/gate|delayed/i.test(JSON.stringify(x.alert ?? ""))); assert.equal(x.row.state.gate, "A7");
});
test("landing after midnight", () => {
  const x = readNews(row(), says({ runway: "2027-01-01T20:10" }, { estimated: "2027-01-02T00:20" }, { flightStatus: "active" }), DEP + H, LHR, LIS).row;
  assert.deepEqual([x.arrive_at, x.state.arriveNew, x.state.homeArrive], [iso(ARR + 30 * MIN), "00:20", "00:20"]);
});
test("a landing three minutes later moves neither the local nor the home time", () => {
  const x = readNews(row(), says({}, { estimated: "2027-01-01T23:53" }), DEP - H, LHR, LIS).row;
  assert.deepEqual([x.arrive_at, x.state.arriveNew, x.state.homeArrive], [iso(ARR), "", "23:50"]);
});
test("leaving the gate is not flying", () => {
  const l = says({ actual: "2027-01-01T20:10" });
  assert.deepEqual([12, 24, 25].map((m) => tookOff(l, DEP, DEP + m * MIN)), [false, false, true]);
  assert.equal(tookOff(says({ runway: "2027-01-01T20:10" }), DEP, DEP + 11 * MIN), true);
});
test("the plane of the flight before, still on the stand where this one lands, is not this one landing", () => {
  // deno-lint-ignore no-explicit-any
  const there = (at: number): any => ({ status: "live", ...LIS, ground: true, at });
  assert.notEqual(hearPlane(row(), there(DEP + 20 * MIN), LHR, LIS, DEP + 21 * MIN).state.phase, "landed");
  assert.equal(heardOf(there(DEP + 20 * MIN), LIS, DEP, ARR, DEP + 21 * MIN), null);
  const down = hearPlane(row(), there(ARR - 12 * MIN), LHR, LIS, ARR - 10 * MIN);
  assert.deepEqual([down.state.phase, down.arrive_at, down.state.arriveNew, down.state.homeArrive], ["landed", iso(ARR - 12 * MIN), "23:38", "23:38"]);
  assert.equal(heardOf(there(ARR), LIS, DEP, ARR, ARR + 2 * H), null); // an hour old says nothing about now
  // still at the stand it leaves from
  assert.equal(hearPlane(row(), { ...there(DEP + 5 * MIN), ...LHR }, LHR, LIS, DEP + 6 * MIN).state.downAt, DEP + 5 * MIN);
});
test("when the card goes", () => {
  const t = (s: object, now: number, next = false) => (endsAt(row(s), now, next) - ARR) / MIN;
  assert.equal(t({}, ARR), 30);                                    // nobody heard it land
  assert.equal(t({ phase: "landed", landedAt: ARR }, ARR), 60);
  assert.equal(t({ phase: "landed", landedAt: ARR, baggage: "4" }, ARR + 50 * MIN), 60);
  assert.equal(t({ phase: "landed", landedAt: ARR }, ARR, true), 5); // on to the next flight
  assert.equal(t({}, ARR, true), 5); assert.equal(t({ phase: "air", heardUp: ARR + 30 * MIN }, ARR + 31 * MIN, true), 60);
  assert.equal(t({ phase: "air", heardUp: ARR + 30 * MIN }, ARR + 31 * MIN), 60);
  assert.equal(endsAt(row({ cancelled: true, cancelledAt: DEP - 5 * H }), DEP), DEP - 4 * H);
  // a card that can name the other airport stays an hour, the ones already out go
  assert.equal(endsAt(row({ diverted: true, divertedAt: DEP, divertedTo: "OPO", facts: true }), DEP) - DEP, H);
  assert.equal(endsAt(row({ diverted: true, divertedAt: DEP, divertedTo: "OPO" }), DEP) - DEP, 4 * MIN);
});
test("out of date at take-off before it leaves, then at the landing time, and not before", () => {
  for (const now of [DEP - 9 * H, DEP - 2 * H, DEP - 1]) assert.equal(staleAt(row({}), now), DEP);
  for (const now of [DEP, DEP + H, ARR - 5 * MIN]) for (const shortStale of [true, false]) assert.equal(staleAt(row({ shortStale }), now), ARR);
  assert.equal(staleAt(row({}, DEP, ARR + 25 * MIN), DEP + H), ARR + 25 * MIN);
  // heard up past its time: when "Landing now" is over
  assert.equal(staleAt(row({ phase: "air", heardUp: ARR + 2 * MIN }), ARR + 3 * MIN), ARR + 7 * MIN);
});
test("in the air is said past the landing time only when the plane was heard in the last ten minutes", () => {
  const s = (more: object, min: number) => stageNow(row({ phase: "air", ...more }), ARR + min * MIN);
  assert.deepEqual([s({}, -1), s({}, 0), s({ heardUp: ARR - 9 * MIN }, 0), s({ heardUp: ARR - 9 * MIN }, 2), s({ heardUp: ARR + 20 * MIN }, 29), s({ heardUp: ARR + 20 * MIN }, 31)], ["air", "", "air", "", "air", ""]);
});
test("the newest word on the landing wins: yours over older news, a changed time over yours", () => {
  const news = (min: number, at: number) => ({ ...says({ runway: "2027-01-01T20:00" }, { estimated: iso(ARR + min * MIN).slice(0, 16) }, { flightStatus: "active" }), fetchedAt: iso(at) });
  let r = readNews(row(), news(10, DEP + H), DEP + H, LHR, LIS).row;
  r = { ...r, state: { ...r.state, yours: { land: 40, at: DEP + 70 * MIN } } };
  const late = (x: Row) => (Date.parse(x.arrive_at!) - ARR) / MIN;
  r = readNews(r, news(10, DEP + 75 * MIN), DEP + 75 * MIN, LHR, LIS).row; assert.equal(late(r), 40); // the same old time, read again
  r = readNews(r, news(25, DEP + 90 * MIN), DEP + 90 * MIN, LHR, LIS).row; assert.equal(late(r), 25);
  r = readNews(r, news(25, DEP + 95 * MIN), DEP + 95 * MIN, LHR, LIS).row; assert.equal(late(r), 25);
});
test("a card that ended by the clock goes on when the app signs it up with a landing still to come", () => {
  const st = { ...row().state, endedAt: ARR };
  assert.equal(revive(st, ARR + 2 * H, ARR + H).endedAt, null); assert.equal(revive(st, ARR, ARR + H).endedAt, ARR);
  assert.equal(revive({ ...st, phase: "landed" }, ARR + 2 * H, ARR + H).endedAt, ARR);
});
test("signing up again: what was told and heard stays; what the app says itself counts as told", () => {
  const old = { ...row().state, toldGate: "A7", gate: "A7", toldDelay: 20, delayMinutes: 20, heardDown: ARR, phase: "landed" };
  const same = keepOld(row().state, old); assert.deepEqual([same.toldGate, same.gate, same.toldDelay, same.heardDown, same.phase], ["A7", "A7", 20, ARR, "landed"]);
  assert.equal(keepOld({ ...row().state, gate: "B1", delayMinutes: 40 }, old).toldGate, "B1");
  assert.equal(keepOld({ ...row().state, delayMinutes: 40 }, old).toldDelay, 40);
  assert.equal(keepOld({ ...row().state, flightDate: "2027-01-02" }, old).toldGate, undefined);
});
test("the card that starts by itself", () => {
  const x = { depart: DEP, arrive: ARR, news: null, before: null }, at = DEP - 2 * H, soon = { arrive: DEP - 3 * H, news: says({}, { estimated: "2027-01-02T01:50" }, { flightStatus: "active" }) };
  assert.equal(startNow(x, at), "start");
  for (const flightStatus of ["cancelled", "landed", "diverted"]) assert.equal(startNow({ ...x, news: says({}, {}, { flightStatus }) }, at), "skip");
  assert.equal(startNow({ ...x, before: soon }, at), "wait");
  assert.equal(startNow({ ...x, before: soon }, DEP - 20 * MIN), "start"); // never later than that
  assert.equal(startNow({ ...x, before: { ...soon, news: null } }, at), "start");
  assert.equal(startNow({ ...x, spare: true }, ARR + H), "skip");
});
