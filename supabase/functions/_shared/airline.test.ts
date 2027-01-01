import assert from "node:assert/strict";
import test from "node:test";
import { fromAirline, keepFor } from "./airline.ts";

const MIN = 60_000, HOUR = 60 * MIN, dep = Date.parse("2027-01-01T15:45:00Z"), arr = dep + 75 * MIN;
const iso = (ms: number) => new Date(ms).toISOString().replace("Z", "+00:00");
/** what KLM would say at this moment about a flight that leaves and lands on time, its belt known ten minutes after */
const says = (now: number) => [{ airline: { code: "KL" }, flightNumber: 1013, flightLegs: [{
  departureInformation: { times: { scheduled: iso(dep), ...(now > dep + 15 * MIN ? { actualTakeOffTime: iso(dep + 15 * MIN) } : {}) } },
  arrivalInformation: { times: { scheduled: iso(arr), ...(now > arr ? { actualTouchDownTime: iso(arr) } : {}) }, airport: { places: now > arr + 10 * MIN ? { baggageBelt: "4" } : {} } },
}] }];

test("five minutes while things change, fifteen in between, done when it is over", () => {
  const at = (ms: number) => keepFor(says(ms), "KL1013", dep, ms) / MIN;
  assert.equal(at(dep - 4 * HOUR), 15);
  assert.equal(at(dep - 70 * MIN), 10); // never past the moment it starts to matter
  assert.equal(at(dep - 40 * MIN), 5);
  assert.equal(at(dep + 5 * MIN), 5);
  assert.equal(at(dep + 20 * MIN), 15);
  assert.equal(at(arr - 20 * MIN), 5);
  assert.equal(at(arr + 2 * MIN), 5);
  assert.equal(at(arr + 12 * MIN), 360);
  assert.equal(keepFor([], "KL1013", dep, dep) / MIN, 5);
});

test("fewer looks for one flight, nothing older than five minutes when it matters", () => {
  let old = 0, now_ = 0, tOld = -Infinity, till = -Infinity;
  // the sender every 5 min, the phone every 10 and the watch every 15, from 4 h before until 1 h after
  for (let m = dep - 4 * HOUR; m <= arr + HOUR; m += MIN) {
    const k = (m - dep) / MIN;
    if (k % 5 && k % 10 !== 3 && k % 15 !== 7) continue;
    if (m - tOld >= 5 * MIN) { old++; tOld = m; }
    if (m >= till) { now_++; till = m + keepFor(says(m), "KL1013", dep, m); }
  }
  console.log(`one flight: ${old} looks before, ${now_} now`);
  assert.ok(now_ < old * 0.6, `${now_} of ${old}`);
});

test("sent somewhere else: where it is really going", () => {
  const leg = (to: string, more: object) => ({ departureInformation: { airport: { code: "AMS" }, times: { scheduled: iso(dep) } }, arrivalInformation: { airport: { code: to }, times: { scheduled: iso(arr) } }, ...more });
  const f = (flightLegs: object[]) => fromAirline([{ airline: { code: "KL" }, flightNumber: 1013, flightLegs }], "KL1013", "AMS", "LHR", dep);
  const two = f([leg("LHR", { irregularity: { cancelled: "Y" } }), leg("STN", {})])!;
  assert.equal(two.diverted, true); assert.equal(two.divertedTo, "STN"); assert.equal(two.d.cancelled, undefined);
  assert.equal(f([leg("LHR", { legStatusPublic: "DIVERTED" })])!.divertedTo, undefined);
  assert.equal(f([leg("LHR", {})])!.diverted, undefined);
});
