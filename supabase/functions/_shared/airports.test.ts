// Run: deno test --no-check --allow-env supabase/functions/_shared/airports.test.ts   (nothing here goes online)
import test from "node:test";
import assert from "node:assert/strict";
import { airportSays, fromHamburg, withAirports } from "./airports.ts";

// the airport's own example on the front page of portal.api.hamburg-airport.de, word for word but for the date
const muc = {
  plannedArrivalTime: "2026-12-17T22:05:00.000+01:00[Europe/Berlin]", viaAirportName: null, originAirport3LCode: "MUC", originAirportName: "M\u00fcnchen", originAirportLongName: "M\u00fcnchen",
  originAirportNameInt: "M\u00fcnchen", flightnumber: "LH 2084", arrivalTerminal: "2", expectedArrivalTime: null, flightStatusArrival: null, codeShareInfoFlightNumbers: [] as string[],
};
const due = Date.parse("2026-12-17T21:05:00Z"), before = due - 3 * 3600_000;
const says = (more: object, flight = "LH2084", dir: "D" | "A" = "A", at = due, now = before) => fromHamburg([{ ...muc, ...more }], flight, dir, at, now);

test("Hamburg: the published example gives the terminal and the timetable, and nothing it does not have", () => {
  const s = says({})!;
  assert.deepEqual(JSON.parse(JSON.stringify(s)), { by: "Hamburg Airport", url: "https://www.hamburg-airport.de/en", thin: true, terminal: "2", scheduled: "2026-12-17T22:05" });
});
test("Hamburg: a new time, with an offset or in UTC, is told on the airport's clock", () => {
  assert.equal(says({ expectedArrivalTime: "2026-12-17T22:31:55.546+01:00[Europe/Berlin]" })!.estimated, "2026-12-17T22:31");
  assert.equal(says({ expectedArrivalTime: "2026-12-17T21:31:00Z" })!.estimated, "2026-12-17T22:31");
});
test("Hamburg: summer time", () => {
  const s = says({ plannedArrivalTime: "2026-07-01T14:50:00.000+02:00[Europe/Berlin]" }, "LH2084", "A", Date.parse("2026-07-01T12:50:00Z"), Date.parse("2026-07-01T10:00:00Z"))!;
  assert.equal(s.scheduled, "2026-07-01T14:50");
});
test("Hamburg: a time with no offset is not used", () => assert.equal(says({ expectedArrivalTime: "2026-12-17T22:31:00" })!.estimated, undefined));
test("Hamburg: a new time already gone by, or under a minute off, is not told", () => {
  const e = { expectedArrivalTime: "2026-12-17T22:31:00.000+01:00[Europe/Berlin]" };
  assert.equal(says(e, "LH2084", "A", due, due + 3600_000)!.estimated, undefined);
  assert.equal(says({ expectedArrivalTime: "2026-12-17T22:05:40.000+01:00[Europe/Berlin]" })!.estimated, undefined);
});
test("Hamburg: a status word never makes a flight landed, left or cancelled", () => {
  for (const flightStatusArrival of ["ONB", "TFO", "PDI", "TXR", "10m"]) { const s = says({ flightStatusArrival })!; assert.equal(s.done, undefined); assert.equal(s.cancelled, undefined); }
});
test("Hamburg: a flight marked cancelled or diverted is left to the other data", () => { assert.equal(says({ cancelled: true }), null); assert.equal(says({ diverted: true }), null); });
test("Hamburg: numbers with noughts, three letters and shared numbers", () => {
  assert.ok(says({ flightnumber: "LH  022" }, "LH22"));
  assert.ok(says({ flightnumber: "EJU2990", airline2LCode: "EC" }, "EC2990"));
  assert.ok(says({ codeShareInfoFlightNumbers: ["UA 9263"] }, "UA9263"));
  assert.ok(says({ codeShareInfoFlightNumbers: undefined, codeShareInfoFlightnumber: ["UA 9263"] }, "UA9263"));
  assert.equal(says({}, "LH2085"), null);
});
test("Hamburg: never the same number from another day; a broken answer says nothing", () => {
  assert.equal(says({}, "LH2084", "A", due - 24 * 3600_000), null);
  for (const v of [null, {}, [], [null], [{}]]) assert.equal(fromHamburg(v as any, "LH2084", "A", due, before), null);
});
test("Hamburg: laid over the rest, a gate the paid data has stays", () => {
  const real = { flightStatus: "scheduled", depart: { iata: "MUC", gate: "G12" }, arrive: { iata: "HAM", terminal: null, gate: "A4", baggage: "3", scheduled: "2026-12-17T22:05", estimated: null } };
  const out = withAirports(real, null, says({ expectedArrivalTime: "2026-12-17T22:31:00.000+01:00[Europe/Berlin]" }), "MUC", "HAM");
  assert.equal(out.arrive.terminal, "2"); assert.equal(out.arrive.gate, "A4"); assert.equal(out.arrive.baggage, "3"); assert.equal(out.arrive.delay, 26); assert.equal(out.flightStatus, "scheduled");
  assert.deepEqual(out.airports, [{ by: "Hamburg Airport", url: "https://www.hamburg-airport.de/en" }]);
});

/** airportSays with a pretend internet: what was asked for, and with which key */
async function ask(code: string, dir: "D" | "A", keys: Record<string, string>) {
  const asked: { url: string; key?: string }[] = [], real = globalThis.fetch, env = (globalThis as any).Deno.env, soon = Date.now() + 2 * 3600_000;
  const body = JSON.stringify([{ ...muc, plannedArrivalTime: new Date(soon).toISOString() }]);
  (globalThis as any).fetch = async (url: string, o: any) => { asked.push({ url: String(url), key: o?.headers?.["Ocp-Apim-Subscription-Key"] }); return new Response(body); };
  for (const k of ["HAMBURG_KEY", "GENEVA_KEY"]) keys[k] ? env.set(k, keys[k]) : env.delete(k);
  try { return { asked, says: await airportSays(code, "LH2084", dir, soon) }; } finally { globalThis.fetch = real; }
}
test("Hamburg: not asked without the key, nor for departures, and Geneva not at all", async () => {
  for (const [c, d, k] of [["HAM", "A", {}], ["HAM", "D", { HAMBURG_KEY: "test" }], ["GVA", "A", { GENEVA_KEY: "test" }], ["GVA", "D", { GENEVA_KEY: "test" }]] as const) {
    const r = await ask(c, d, k as any); assert.equal(r.says, null); assert.equal(r.asked.length, 0);
  }
});
test("Hamburg: landings are asked for once for everybody, with the key in the header and never in the address", async () => {
  const r = await ask("HAM", "A", { HAMBURG_KEY: "test" });
  assert.equal(r.says?.by, "Hamburg Airport");
  assert.deepEqual(r.asked, [{ url: "https://rest.api.hamburg-airport.de/v2/flights/arrivals", key: "test" }]);
  assert.equal((await ask("HAM", "A", { HAMBURG_KEY: "test" })).asked.length, 0);
});

// ---- departures, switched off: field names from saved answers other people published, not from the airport's own documentation ----
test("Hamburg departures: read, for the day they are switched on", () => {
  const row = { plannedDepartureTime: "2026-12-17T22:05:00.000+01:00[Europe/Berlin]", expectedDepartureTime: "2026-12-17T22:20:00.000+01:00[Europe/Berlin]", departureTerminal: "1", flightnumber: "LH 2085", flightStatusDeparture: "DEP", cancelled: false, diverted: false };
  const s = fromHamburg([row], "LH2085", "D", due, before)!;
  assert.equal(s.scheduled, "2026-12-17T22:05"); assert.equal(s.estimated, "2026-12-17T22:20"); assert.equal(s.terminal, "1"); assert.equal(s.done, undefined);
});
