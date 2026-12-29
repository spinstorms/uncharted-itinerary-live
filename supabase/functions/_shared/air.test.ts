// Run: deno test --no-check --allow-env supabase/functions/_shared/air.test.ts
import { radioNames } from "./air.ts";
const same = (a: unknown, b: unknown) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${JSON.stringify(a)} is not ${JSON.stringify(b)}`); };
Deno.test("airlines that wear zeros are asked for with them first", () => {
  same(radioNames("AMX", "8"), ["AMX008", "AMX8"]);
  same(radioNames("EVA", "68"), ["EVA068", "EVA68"]);
  same(radioNames("IBE", "169"), ["IBE0169", "IBE169"]);
});
Deno.test("every other airline is asked for plainly first, and long numbers only once", () => {
  same(radioNames("QFA", "2"), ["QFA2", "QFA002"]);
  same(radioNames("BAW", "117"), ["BAW117"]);
  same(radioNames("EVA", "211"), ["EVA211"]);
  same(radioNames("BAW", "9A"), ["BAW9A", "BAW009A"]);
});
