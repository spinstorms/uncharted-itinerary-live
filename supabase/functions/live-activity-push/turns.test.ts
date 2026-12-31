import { assertEquals } from "jsr:@std/assert@1";
import { byFlight, inTurns, pages } from "./turns.ts";
Deno.test("2,345 phones: every one is reached, once", async () => {
  const all = Array.from({ length: 2345 }, (_, i) => ({ token: `t${i}`, state: { flightNumber: `BA ${i % 300}`, flightDate: "2027-01-02" } }));
  const got = await pages((a, b) => Promise.resolve({ data: all.slice(a, b + 1), error: null }));
  assertEquals(got?.length, 2345);
  const groups = byFlight(got!); assertEquals(groups.length, 300);
  let now = 0, most = 0; const seen = new Set<string>();
  await inTurns(groups, 10, async (g) => { most = Math.max(most, ++now); for (const r of g) { await Promise.resolve(); seen.add(r.token); } now--; });
  assertEquals(seen.size, 2345); assertEquals(most, 10);
});
Deno.test("a list that can't be read says so; exactly 1,000 is not cut", async () => {
  assertEquals(await pages(() => Promise.resolve({ data: null, error: "x" })), null);
  assertEquals((await pages((a) => Promise.resolve({ data: a ? [] : Array(1000).fill(0), error: null })))?.length, 1000);
});
