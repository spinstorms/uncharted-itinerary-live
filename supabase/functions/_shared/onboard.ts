// What a plane is doing right now, as one short text for the flight card's pushes (Oliver, 27 Dec 2026: "squeeze as much
// information as you can into the free messaging Wi-Fi... the height information and the speed information"). A plane's
// free messaging Wi-Fi lets Apple's and Google's push services through and nothing else, so everything the card and the
// app are to know on board has to be in the push. It is JSON inside one text field: a build that does not know a figure
// leaves it out, and a new figure can be added here without breaking a card.
import { placeName, planeOver, windOnNose } from "./over.ts";
import { km, type P } from "./air.ts";

const MIN = 60_000;
/** Apple and Google both allow 4,096 bytes for a whole push */
export const LIMIT = 4096;
const names = new Intl.DisplayNames(["en"], { type: "region" });
const country = (iso: string) => { try { return names.of(iso) ?? iso; } catch { return iso; } };
/** at most n of them, evenly spread, the first and the last always there */
const thin = <T>(list: T[], n: number): T[] => list.length <= n ? list : Array.from({ length: n }, (_, i) => list[Math.round((i * (list.length - 1)) / (n - 1))]);
const round = (v: number, places: number) => Math.round(v * 10 ** places) / 10 ** places;

/** the answer of plane-position as the push carries it, or null when it says nothing about this flight now */
export function facts(flight: string, p: any, a: P, b: P, leftAt: number, now: number): Record<string, unknown> | null {
  if (p?.status !== "live" || p.ground || !Number.isFinite(p.lat) || !Number.isFinite(p.lng)) return null;
  // the same number flies every day: only what was heard since this one left
  if (!(p.at > leftAt - 15 * MIN) || now - p.at > 3 * 60 * MIN || p.at > now + 5 * MIN) return null;
  const out: Record<string, unknown> = {
    flight, at: Math.round(p.at), lat: round(p.lat, 2), lng: round(p.lng, 2), over: placeName(p, (s: string) => s, country),
    left: Math.round(km(p, b)), done: Math.round(km(a, p)),
  };
  // the country's code, so a watch in another language names it in its own words
  const under = planeOver(p.lat, p.lng);
  if ("iso" in under) out.iso = under.iso;
  for (const k of ["altM", "kmh", "track", "climbM", "aimM", "airKmh", "outC", "windFrom", "windKmh", "built"]) if (Number.isFinite(p[k])) out[k] = Math.round(p[k]);
  if (Number.isFinite(p.mach)) out.mach = round(p.mach, 2);
  if (Number.isFinite(p.windFrom) && Number.isFinite(p.windKmh) && Number.isFinite(p.track)) out.nose = windOnNose(p.windFrom, p.windKmh, p.track);
  for (const k of ["type", "reg", "name", "callsign", "squawk", "turn", "source"]) if (typeof p[k] === "string" && p[k]) out[k] = p[k].slice(0, 40);
  // the line it has flown and its height on the way, for the app's map and page when it is opened on board
  if (Array.isArray(p.trail) && p.trail.length > 1) out.trail = thin(p.trail as [number, number][], 28).map(([x, y]) => [round(x, 1), round(y, 1)]);
  if (Array.isArray(p.profile) && p.profile.length > 1) out.profile = thin(p.profile as [number, number, number][], 24).map((x) => x.map((v) => Math.round(v)));
  return out;
}

/** as one text that leaves the push under the limit: the drawings go first, then what only the app's page shows */
export function packed(f: Record<string, unknown> | null, sizeWith: (text: string) => number): string {
  if (!f) return "";
  const slim = { ...f };
  for (const drop of [[], ["profile"], ["trail"], ["source", "name", "built", "callsign", "squawk", "type", "reg", "mach", "airKmh"]]) {
    for (const k of drop) delete slim[k];
    const text = JSON.stringify(slim);
    if (sizeWith(text) <= LIMIT - 96) return text;
  }
  return "";
}
