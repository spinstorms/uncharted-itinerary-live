import { assertEquals } from "jsr:@std/assert@1";
import { againAfter, belts, monthlyCalls, PER_HOUR, saving, soonDown, step, tooMany, worthIt } from "./budget.ts";
const day = (d: number) => Date.UTC(2027, 0, d);
Deno.test("the cap: today's plan, a bigger one, never silly", () => {
  assertEquals([undefined, "2400", "20000", "999999", "-5", "x"].map(monthlyCalls), [2400, 2400, 20000, 24000, 0, 2400]);
});
Deno.test("cutting back goes by how much of the month is left", () => {
  assertEquals(saving(100, 2400, day(2)), 0);
  assertEquals(saving(1300, 2400, day(5)), 1);   // over half gone in the first days
  assertEquals(saving(1300, 2400, day(25)), 0);  // over half gone near the end is fine
  assertEquals(saving(1900, 2400, day(10)), 2);
  assertEquals(saving(2300, 2400, day(30)), 2);
  assertEquals(saving(0, 0), 2);
});
Deno.test("the gate, the take-off and one look halfway go last", () => {
  const all = ["A", "B", "C", "G", "H", "D", "M", "E"];
  assertEquals(all.filter((w) => worthIt(w, 0)).join(""), "ABCGHDME");
  assertEquals(all.filter((w) => worthIt(w, 1)).join(""), "ACGHDME");
  assertEquals(all.filter((w) => worthIt(w, 2)).join(""), "CDM");
  assertEquals([0, 1, 2].map((l) => againAfter(l as 0) / 60000), [15, 30, 60]);
});
Deno.test("warning steps", () => assertEquals([0, 1199, 1200, 1800, 2160, 2400].map((n) => step(n, 2400)), [0, 0, 50, 75, 90, 100]));
Deno.test("one address: sixty an hour, then it waits", () => {
  const t = day(1);
  assertEquals(Array.from({ length: PER_HOUR + 2 }, () => tooMany("1.2.3.4", t)).filter(Boolean).length, 2);
  assertEquals(tooMany("1.2.3.4", t + 3600_001), false);
  assertEquals(tooMany(null, t), false);
});
Deno.test("the belt's one look: from 5 minutes after landing, never while it is about to come", () => {
  const M = 60_000, at = (after: number) => [belts(-after * M), soonDown(-after * M)];
  assertEquals([-11, -10, 0, 4, 5, 59, 60].map(at), [[false, false], [false, true], [false, true], [false, true], [true, false], [true, false], [false, false]]);
});
