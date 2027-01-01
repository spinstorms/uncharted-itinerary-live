import { test } from "node:test";
import assert from "node:assert/strict";
import { spareSlots, startSlots } from "./slots.ts";
const H = 3600000;
test("a card is always alive from 12 hours before take-off until landing", () => {
  for (const hours of [1, 2.5, 7, 11, 14.5, 18.7]) {
    const land = 12 * H + hours * H, s = startSlots(0, land);
    assert.equal(s[0], 0);
    for (let i = 1; i < s.length; i++) assert.ok(s[i] - s[i - 1] < 8 * H);
    assert.ok(land - s[s.length - 1] <= 8 * H, `${hours} h flight ends uncovered`);
  }
});
test("a connection starts when the flight before lands", () => assert.deepEqual(startSlots(5 * H, 9 * H), [5 * H]));
test("spare starts go on in the same rhythm, only past the landing and for 6 hours", () => {
  for (const hours of [1, 2.5, 7, 11, 14.5, 18.7]) {
    const land = 12 * H + hours * H, s = startSlots(0, land), x = spareSlots(0, land);
    assert.ok(x.length <= 1 || x[1] - x[0] === 7.5 * H);
    assert.ok(x.every((t) => t >= land - H / 2 && t <= land + 6 * H && !s.includes(t)));
    if (x.length) assert.equal(x[0] - s[s.length - 1], 7.5 * H);
  }
});
