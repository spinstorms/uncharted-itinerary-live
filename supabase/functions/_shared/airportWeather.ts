// Fog, storms, snow or strong wind at the two airports of a flight, around the time it leaves and lands (Oliver, 27 Dec 2026: "add that
// weather service"). These are the airports' own reports (METAR, what it is like now) and forecasts (TAF, the next 24 to 30 hours), the
// ones pilots get, read from the US National Weather Service's aviationweather.gov: free, worldwide, no key, at most 100 looks a minute.
// Nothing is guessed: an airport with no forecast for that time gets no answer, and "clear" is only said when a forecast covers it all.
import { icaoOf } from "./icao.ts";

const MIN = 60_000, HOUR = 60 * MIN;
export type Kind = "storms" | "ice" | "snow" | "fog" | "wind" | "dust" | "rain" | "clear";
export type How = /** seen at the airport now */ "now" | "forecast" | /** at times, or a chance of it */ "possible";
export type Sky = { code: string; at: "leave" | "land"; kind: Kind; how: How };
/** worst first */
const ORDER: Kind[] = ["storms", "ice", "snow", "fog", "wind", "dust", "rain", "clear"];
const HOWS: How[] = ["now", "forecast", "possible"];

type State = { wxString?: string | null; visib?: number | string | null; wspd?: number | null; wgst?: number | null };
export type Part = State & { timeFrom: number; timeTo: number; timeBec?: number | null; fcstChange?: string | null; probability?: number | null };
export type Taf = { icaoId: string; validTimeFrom: number; validTimeTo: number; fcsts?: Part[]; rawTAF?: string };
export type Metar = State & { icaoId: string; obsTime: number; rawOb?: string };

/** what in this could hold a flight up. "unclear" is something not worth a warning, but which means it can't be called clear either */
export function read(x: State): { kinds: Set<Kind>; near: Set<Kind>; unclear: boolean } {
  const kinds = new Set<Kind>(), near = new Set<Kind>(), miles = x.visib == null || x.visib === "" ? null : parseFloat(String(x.visib));
  let unclear = miles != null && miles < 1;
  for (const w of (x.wxString ?? "").toUpperCase().split(/\s+/).filter(Boolean)) {
    // in the area, but not at the airport itself
    if (w.startsWith("VC")) { if (/TS/.test(w)) near.add("storms"); else if (!/SH/.test(w)) unclear = true; continue; }
    if (/TS|FC/.test(w)) kinds.add("storms");
    if (/FZRA|FZDZ|FZUP|PL/.test(w)) kinds.add("ice");
    if (/SN|SG/.test(w) && !/DRSN/.test(w)) kinds.add("snow");
    // fog that is only shallow, in patches or over part of the airport is not said to be fog; nor is any once you can see 1 km again
    if (/FG/.test(w)) { if (/MI|BC|PR/.test(w) || (miles != null && miles > 0.63)) unclear = true; else kinds.add("fog"); }
    if (/SS|DS|BLSA|BLDU/.test(w) || (/SA|DU/.test(w) && miles != null && miles < 1.9)) kinds.add("dust");
    if (/SQ/.test(w)) kinds.add("wind");
    if (/^\+.*RA/.test(w)) kinds.add("rain");
    if (/VA/.test(w)) unclear = true;
  }
  // gusts of a gale (34 knots, 63 km/h) or a near gale all the time (28 knots, 52 km/h)
  if (Number(x.wgst ?? 0) >= 34 || Number(x.wspd ?? 0) >= 28) kinds.add("wind");
  // windy, though not that windy: no warning, but "no strong wind" would not be true either
  else if (Number(x.wgst ?? 0) >= 28 || Number(x.wspd ?? 0) >= 22) unclear = true;
  return { kinds, near, unclear };
}

/** one airport around one moment (ms): everything found, worst first; one "clear"; or nothing when nobody can say */
export function skiesAt(taf: Taf | null, metar: Metar | null, time: number, now: number): { kind: Kind; how: How }[] {
  // what has passed doesn't matter any more
  const from = Math.max(time - HOUR, now), to = time + HOUR;
  if (to <= now) return [];
  const found = new Map<Kind, How>();
  const add = (k: Kind, h: How) => { const had = found.get(k); if (!had || HOWS.indexOf(h) < HOWS.indexOf(had)) found.set(k, h); };
  let unclear = false, covered = false, seen = false;
  if (metar && now - metar.obsTime * 1000 < 95 * MIN && time - now <= HOUR) {
    seen = true;
    const r = read(metar);
    r.kinds.forEach((k) => add(k, "now")); r.near.forEach((k) => add(k, "possible")); unclear ||= r.unclear;
  }
  const parts = taf?.fcsts ?? [];
  if (taf && parts.length) {
    // a new forecast starts up to an hour after it is put out: until then what is seen now fills the gap
    const start = taf.validTimeFrom * 1000;
    covered = (start <= from || (seen && start - now <= HOUR)) && taf.validTimeTo * 1000 >= to;
    parts.forEach((p, i) => {
      const passing = p.fcstChange === "TEMPO" || p.fcstChange === "PROB" || p.probability != null;
      let end = p.timeTo * 1000;
      // a slow change (BECMG): until it is done, it can still be as it was
      if (!passing) { const next = parts.slice(i + 1).find((q) => q.fcstChange === "BECMG" && q.probability == null && q.timeFrom === p.timeTo); if (next?.timeBec) end = next.timeBec * 1000; }
      if (p.timeFrom * 1000 >= to || end <= from) return;
      const r = read(p);
      r.kinds.forEach((k) => add(k, passing ? "possible" : "forecast")); r.near.forEach((k) => add(k, "possible")); unclear ||= r.unclear;
    });
  }
  if (found.size) return [...found].map(([kind, how]) => ({ kind, how }))
    // what is certain before what is only possible
    .sort((a, b) => Number(a.how === "possible") - Number(b.how === "possible") || ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
  return covered && !unclear ? [{ kind: "clear", how: "forecast" }] : [];
}

// ---- the looks themselves: one for everybody, kept in memory only ----
type Kept = { at: number; v: any };
const kept = { metar: new Map<string, Kept>(), taf: new Map<string, Kept>() };
let quietTill = 0, looks: number[] = [];
async function look(what: "metar" | "taf", ids: string[], mins: number): Promise<void> {
  const box = kept[what], now = Date.now(), want = [...new Set(ids)].filter((id) => now - (box.get(id)?.at ?? 0) > mins * MIN);
  looks = looks.filter((t) => now - t < MIN);
  // their limit is 100 a minute for each address; this stays well below it
  if (!want.length || now < quietTill || looks.length >= 40) return;
  looks.push(now);
  try {
    const r = await fetch(`https://aviationweather.gov/api/data/${what}?ids=${want.join(",")}&format=json`, { signal: AbortSignal.timeout(7000), headers: { "User-Agent": "StayOdds", Accept: "application/json" } });
    if (r.status === 429 || r.status === 403) { quietTill = now + 10 * MIN; await r.body?.cancel(); console.log("weather: told to wait", r.status); return; }
    if (!r.ok) { await r.body?.cancel(); return; }
    const list = r.status === 204 ? [] : await r.json();
    if (!Array.isArray(list)) return;
    if (box.size > 800) for (const [k, x] of box) if (now - x.at > HOUR) box.delete(k);
    // an airport left out of the answer has none just now: that is kept too
    for (const id of want) box.set(id, { at: now, v: list.find((x: any) => x?.icaoId === id) ?? null });
  } catch { /* down for a moment: the last answer is used while it is fresh */ }
}
const had = (what: "metar" | "taf", id: string) => { const x = kept[what].get(id); return x && Date.now() - x.at < HOUR ? x.v : null; };

/** both ends of a flight. A time of null leaves that end out */
export async function airportWeather(from: string, to: string, leave: number | null, land: number | null): Promise<Sky[]> {
  const now = Date.now();
  const ends = ([[from, "leave", leave], [to, "land", land]] as const).map(([code, at, time]) => ({ code, at, time, id: icaoOf(code) }))
    .filter((e): e is typeof e & { time: number; id: string } => !!e.id && e.time != null && Number.isFinite(e.time) && e.time > now - HOUR && e.time < now + 31 * HOUR);
  if (!ends.length) return [];
  const ids = ends.map((e) => e.id), soon = ends.filter((e) => e.time - now <= HOUR).map((e) => e.id);
  await Promise.all([look("taf", ids, 20), soon.length ? look("metar", soon, 10) : null]);
  return ends.flatMap((e) => skiesAt(had("taf", e.id), had("metar", e.id), e.time, now).map((s) => ({ code: e.code, at: e.at, ...s })));
}
