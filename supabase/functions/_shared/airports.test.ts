// Run: deno test --no-check --allow-env supabase/functions/_shared/airports.test.ts   (nothing here goes online)
import test from "node:test";
import assert from "node:assert/strict";
import { airportSays, fromGeneva, fromHamburg, fromTaiwan, fromTelAviv, withAirports } from "./airports.ts";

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

test("Tel Aviv: no gates or belts in its list, so the looks for those go on, until it has left or is cancelled", () => {
  const row = (dir: "D" | "A", says: string) => [{ CHOPER: "LY", CHFLTN: "315", CHAORD: dir, CHSTOL: "2026-12-17T10:00:00", CHPTOL: "2026-12-17T10:12:00", CHTERM: 3, CHCINT: "A-B", CHRMINE: says }];
  const tlv = (dir: "D" | "A", says: string) => fromTelAviv(row(dir, says), "LY315", dir, Date.parse("2026-12-17T08:00:00Z"))!;
  const early = tlv("D", "ON TIME");
  assert.equal(early.thin, true); assert.equal(early.terminal, "3"); assert.equal(early.gate, undefined); assert.equal(early.estimated, "2026-12-17T10:12");
  const left = tlv("D", "DEPARTED");
  assert.equal(left.thin, undefined); assert.equal(left.done, "2026-12-17T10:12");
  const down = tlv("A", "LANDED"); // it says landed itself; the belt still has to come from somewhere
  assert.equal(down.thin, true); assert.equal(down.done, "2026-12-17T10:12"); assert.equal(down.belt, undefined);
  for (const d of ["D", "A"] as const) { const off = tlv(d, "CANCELED"); assert.equal(off.cancelled, true); assert.equal(off.thin, undefined); }
});

/** airportSays with a pretend internet: what was asked for, and with which key */
async function ask(code: string, dir: "D" | "A", keys: Record<string, string>) {
  const asked: { url: string; key?: string }[] = [], real = globalThis.fetch, env = (globalThis as any).Deno.env, soon = Date.now() + 2 * 3600_000;
  const body = JSON.stringify([{ ...muc, plannedArrivalTime: new Date(soon).toISOString() }]);
  (globalThis as any).fetch = async (url: string, o: any) => { asked.push({ url: String(url), key: o?.headers?.["Ocp-Apim-Subscription-Key"] }); return new Response(body); };
  for (const k of ["HAMBURG_KEY", "GENEVA_KEY"]) keys[k] ? env.set(k, keys[k]) : env.delete(k);
  try { return { asked, says: await airportSays(code, "LH2084", dir, soon) }; } finally { globalThis.fetch = real; }
}
test("Hamburg and Geneva: not asked without their key", async () => {
  for (const c of ["HAM", "GVA"]) for (const d of ["A", "D"] as const) { const r = await ask(c, d, {}); assert.equal(r.says, null); assert.equal(r.asked.length, 0); }
});
test("Hamburg departures and Geneva: asked at the airport's own address, with the key only in the header", async () => {
  const h = await ask("HAM", "D", { HAMBURG_KEY: "test" });
  assert.deepEqual(h.asked, [{ url: "https://rest.api.hamburg-airport.de/v2/flights/departures", key: "test" }]);
  for (const [d, w] of [["A", "Arrivals"], ["D", "Departures"]] as const) {
    const g = await ask("GVA", d, { GENEVA_KEY: "test" }); assert.equal(g.asked.length, 1); assert.equal(g.asked[0].key, "test");
    assert.match(g.asked[0].url, new RegExp(`^https://api\\.gva\\.ch/ao/open/api/v1/Flights/${w}\\?dayOffset=[01]$`));
  }
});
test("Hamburg: landings are asked for once for everybody, with the key in the header and never in the address", async () => {
  const r = await ask("HAM", "A", { HAMBURG_KEY: "test" });
  assert.equal(r.says?.by, "Hamburg Airport");
  assert.deepEqual(r.asked, [{ url: "https://rest.api.hamburg-airport.de/v2/flights/arrivals", key: "test" }]);
  assert.equal((await ask("HAM", "A", { HAMBURG_KEY: "test" })).asked.length, 0);
});

// ---- departures: the portal lists no field names, so they come from saved answers other people published ----
test("Hamburg departures: terminal, timetable and a new time", () => {
  const row = { plannedDepartureTime: "2026-12-17T22:05:00.000+01:00[Europe/Berlin]", expectedDepartureTime: "2026-12-17T22:20:00.000+01:00[Europe/Berlin]", departureTerminal: "1", flightnumber: "LH 2085", flightStatusDeparture: "DEP", cancelled: false, diverted: false };
  const s = fromHamburg([row], "LH2085", "D", due, before)!;
  assert.equal(s.scheduled, "2026-12-17T22:05"); assert.equal(s.estimated, "2026-12-17T22:20"); assert.equal(s.terminal, "1"); assert.equal(s.done, undefined);
});

const gva = (dir: "D" | "A", more: object = {}, end: object = {}) => ({ flightStatus: "Scheduled", isCanceled: false, flightNumber: { airlineCode: "LX", trackNumber: "0354", suffix: "" }, codeShares: [{ airlineCode: "LH", trackNumber: "5740", suffix: "" }],
  [dir === "D" ? "departure" : "arrival"]: { scheduled: "2026-12-17T10:00:00Z", terminal: "1", ...end }, ...more });
const gdue = Date.parse("2026-12-17T10:00:00Z");
test("Geneva departures: gate, desks, terminal and a new time, UTC turned into the airport's clock", () => {
  const s = fromGeneva([gva("D", {}, { publishedGate: "A3", publishedEstimated: "2026-12-17T10:20:00", checkInInfo: { checkInRange: "40-46" } })], "LX354", "D", gdue)!;
  assert.equal(s.scheduled, "2026-12-17T11:00"); assert.equal(s.estimated, "2026-12-17T11:20"); assert.equal(s.gate, "A3"); assert.equal(s.desks, "40-46"); assert.equal(s.terminal, "1"); assert.equal(s.done, undefined);
});
test("Geneva landings: belt and landed, also by the number of a partner airline", () => {
  const s = fromGeneva([gva("A", { flightStatus: "Landed" }, { actual: "2026-12-17T09:55:00Z", baggageClaim: { carousel: "5" } })], "LH5740", "A", gdue)!;
  assert.equal(s.belt, "5"); assert.equal(s.done, "2026-12-17T10:55"); assert.equal(s.estimated, undefined);
});
test("Geneva: cancelled only by its status word; diverted, another day or a broken answer say nothing", () => {
  assert.equal(fromGeneva([gva("D", { flightStatus: "Cancelled", isCanceled: true })], "LX354", "D", gdue)!.cancelled, true);
  assert.equal(fromGeneva([gva("D", { flightStatus: "Diverted", isCanceled: true })], "LX354", "D", gdue), null);
  assert.equal(fromGeneva([gva("D")], "LX354", "D", gdue + 24 * 3600_000), null);
  for (const v of [null, {}, [], [null], [{}]]) assert.equal(fromGeneva(v as any, "LX354", "D", gdue), null);
});

// the fields as TDX's own description has them (FIDSDeparture, FIDSArrival); times are the clock in Taiwan, with no offset
const khh = { FlightDate: "2026-12-30", FlightNumber: "0104", AirlineID: "CI", DepartureAirportID: "KHH", ArrivalAirportID: "NRT", ScheduleDepartureTime: "2026-12-30T07:20", EstimatedDepartureTime: "2026-12-30T07:20", Gate: "25", Terminal: "I", CheckCounter: "12-15", DepartureRemark: "準時", DepartureRemarkEn: "ON TIME", CodeShare: [{ AirlineID: "JL", FlightNumber: "5120" }], IsCargo: false };
const tw = Date.parse("2026-12-29T23:20:00Z"), tsays = (more: object, flight = "CI104", dir: "D" | "A" = "D", now = tw - 3600_000) => fromTaiwan([{ ...khh, ...more }], flight, dir, tw, now);
test("Taiwan: gate, terminal and desks, by its own number or a shared one", () => {
  const want = { by: "Taiwan TDX", url: "https://tdx.transportdata.tw", gate: "25", terminal: "I", desks: "12-15", scheduled: "2026-12-30T07:20" };
  assert.deepEqual(JSON.parse(JSON.stringify(tsays({}))), want);
  assert.deepEqual(JSON.parse(JSON.stringify(tsays({}, "JL5120"))), want);
  assert.equal(tsays({}, "CI105"), null);
  assert.equal(tsays({ IsCargo: true }), null);
});
test("Taiwan: late, left, cancelled", () => {
  assert.equal(tsays({ EstimatedDepartureTime: "2026-12-30T08:05" })!.estimated, "2026-12-30T08:05");
  assert.equal(tsays({ ActualDepartureTime: "2026-12-30T07:31", DepartureRemarkEn: "DEPARTED" }, "CI104", "D", tw + 3600_000)!.done, "2026-12-30T07:31");
  // filled in before it has happened, or not said to have left
  assert.equal(tsays({ ActualDepartureTime: "2026-12-30T07:31", DepartureRemarkEn: "DEPARTED" })!.done, undefined);
  assert.equal(tsays({ ActualDepartureTime: "2026-12-30T07:31" }, "CI104", "D", tw + 3600_000)!.done, undefined);
  const c = tsays({ DepartureRemark: "取消", DepartureRemarkEn: "CANCELLED", EstimatedDepartureTime: "2026-12-30T09:00" })!;
  assert.equal(c.cancelled, true); assert.equal(c.estimated, undefined);
});
test("Taiwan: the belt for a landing, and dashes are nothing", () => {
  const s = fromTaiwan([{ AirlineID: "CX", FlightNumber: "430", ScheduleArrivalTime: "2026-12-30T07:20", BaggageClaim: "3", Gate: "--", Terminal: "" }], "CX430", "A", tw, tw)!;
  assert.equal(s.belt, "3"); assert.equal(s.gate, undefined); assert.equal(s.terminal, undefined);
});

test("off its stand is not in the air: a quarter of an hour for driving to the runway", () => {
  const dep = Date.parse("2026-12-18T09:00:00Z"), d = { by: "Finavia" as const, url: "", scheduled: "2026-12-18T11:00", done: "2026-12-18T11:20" };
  const at = (min: number, real: any = null) => withAirports(real, d, null, "HEL", "LHR", dep, dep + min * 60_000).flightStatus;
  assert.deepEqual([at(21), at(34), at(35), at(200)], ["scheduled", "scheduled", "active", "active"]);
  assert.equal(at(21, { flightStatus: "scheduled", depart: { runway: "2026-12-18T11:21" }, arrive: {} }), "active");
  assert.equal(at(21, { flightStatus: "active", depart: {}, arrive: {} }), "active");
  assert.equal(withAirports(null, d, null, "HEL", "LHR").flightStatus, "active"); // no time given: as it was
});
