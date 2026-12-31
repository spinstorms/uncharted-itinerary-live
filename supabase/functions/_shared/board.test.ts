import test from "node:test";
import assert from "node:assert/strict";
import { fold, leftLate, onTime, pick } from "./board.ts";
const now = Date.parse("2026-12-31T12:00:00Z");
const one = (f: string, mins: number, more: any = {}) => { const due = now + mins * 60_000; const c = (m: number) => new Date(due + m * 60_000 + 3600_000).toISOString().slice(0, 16); const { late, done, ...says } = more; return { f, due, to: "LHR", says: { by: "Avinor" as const, url: "", scheduled: c(0), estimated: late != null && !done ? c(late) : undefined, done: done ? c(late ?? 0) : undefined, ...says } }; };
test("a late flight stays on the board until it has gone; one that left over an hour ago does not", () => {
  assert.deepEqual(pick([one("AA1", -300, { late: 320 }), one("AA2", -90, { late: 0, done: true }), one("AA3", -90, { late: 60, done: true }), one("AA4", 20), one("AA5", 20 * 60)], now).map((r) => r.f), ["AA1", "AA3", "AA4"]);
});
test("a cancelled flight is said so, and the same flight twice is one row", () => {
  const r = pick([one("AA1", 10, { cancelled: true }), one("AA1", 10, { cancelled: true })], now);
  assert.equal(r.length, 1); assert.equal(r[0].x, 1);
});
test("partner numbers go inside the plane that really flies", () => {
  const p = [{ ...one("PR3191", 30, { gate: "A6" }), partner: true }, one("CI701", 30, { gate: "A6" }), one("VJ1", 30, { gate: "B2" }), { ...one("EY5", 45, { gate: "C1" }), partner: true }];
  const got = fold(p); assert.deepEqual(got.map((o) => o.f).sort(), ["CI701", "EY5", "VJ1"]); assert.deepEqual(got.find((o) => o.f === "CI701")!.n, ["PR3191"]);
});
test("two airlines' own planes at the same minute to the same place both stay", () => assert.equal(fold([one("AA1", 5), one("BB1", 5)]).length, 2));
test("on time: within 15 minutes, only flights that left today, and nothing from fewer than ten", () => {
  const l = Array.from({ length: 12 }, (_, i) => one(`AA${i + 1}`, -200 + i, { late: i < 3 ? 15 : 14, done: true }));
  assert.deepEqual(onTime(l, now, "Europe/Oslo"), [12, 9]); assert.equal(onTime(l.slice(0, 9), now, "Europe/Oslo"), undefined);
});
test("flights that left late are kept after they are off the board", () => {
  const l = [one("AA1", -300, { late: 100, done: true }), one("AA2", -300, { late: 10, done: true }), one("AA3", -40, { late: 30, done: true }), one("AA4", -300, { late: 100 }), one("AA5", -20 * 60, { late: 60, done: true })];
  assert.deepEqual(leftLate(l, now).map((r) => r.f), ["AA1"]);
});
