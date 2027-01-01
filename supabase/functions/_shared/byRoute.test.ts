import test from "node:test";
import assert from "node:assert/strict";
// @ts-ignore node --test reads the .ts file directly
import { flownAs, offBy, theOne } from "./byRoute.ts";

const AMS = { lat: 52.3086, lng: 4.7639 }, LHR = { lat: 51.4706, lng: -0.4619 }, dep = Date.UTC(2027, 0, 1, 15, 45), t = { dep, arr: dep + 75 * 60_000 }, at = (m: number) => dep + m * 60_000;

test("KL 1013 driving to the runway at Amsterdam fits; the same plane on the ground in London does not", () => {
  assert.notEqual(offBy({ lat: 52.3, lng: 4.77, ground: true }, AMS, LHR, t, at(11)), null);
  assert.equal(offBy({ lat: 51.47, lng: -0.46, ground: true }, AMS, LHR, t, at(11)), null);
});
test("the flight an hour before it, nearly at London, is not taken for it", () => {
  assert.equal(offBy({ lat: 51.6, lng: 0.3, ground: false }, AMS, LHR, t, at(8)), null);
});
test("in the air where its times put it fits; far off the way does not", () => {
  const off = offBy({ lat: 52, lng: 2.5, ground: false }, AMS, LHR, t, at(40));
  assert.ok(off != null && Math.abs(off) < 15, String(off));
  assert.equal(offBy({ lat: 56, lng: 3, ground: false }, AMS, LHR, t, at(30)), null);
});
test("two that fit as well as each other: neither", () => {
  assert.equal(theOne([{ off: 3, x: "a" }, { off: -8, x: "b" }]), null);
  assert.equal(theOne([{ off: 3, x: "a" }, { off: 30, x: "b" }]), "a");
  assert.equal(theOne([]), null);
});
test("KLM's own and its Cityhopper names", () => assert.deepEqual(flownAs("KL"), ["KLM", "KLC"]));
