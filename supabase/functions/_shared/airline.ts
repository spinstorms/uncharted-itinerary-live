// What Air France and KLM say about their own flights, free (Oliver, 27 Dec 2026): times, gate, terminal, desks, belt and the
// plane. Their Flight Status API; the key AFKLM_KEY is a Supabase secret, and without it this is left out.
// Their terms (developer.airfranceklm.com, Terms of Use, read 27 Dec 2026), kept here:
//   8.2, 8.5  their data is never changed and never blended with anybody else's: when they answer, their answer stands alone,
//             with nothing from an airport or a paid service in it. Where the plane is stays a separate thing beside it
//   5.6       never past the limit on looks: one look for everybody, kept for as long as keepFor says (100 looks a day is all we get), and none for a while after a refusal
//   10.3      not kept in the shared flight table, only in memory for those minutes. A Lock Screen card that is running holds its
//             own gate, delay and times until it ends (live-activity-push)
//   6.1       their names are the credit next to the data, and are not used in anything that advertises StayOdds
import type { Says } from "./airports.ts";
const MIN = 60_000, HOUR = 60 * MIN;
export type Own = { d: Says; a: Says; aircraft: string | null; /** off the runway */ off?: string; diverted?: boolean; /** where it is really going */ divertedTo?: string };
const WHO: Record<string, { by: "Air France" | "KLM"; url: string }> = { AF: { by: "Air France", url: "https://www.airfrance.com" }, KL: { by: "KLM", url: "https://www.klm.com" } };

/** a moment as that airport's own clock, "2026-12-26T20:15" */
export function clockAt(ms: number, zone: string): string {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(ms).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}
// "2026-12-27T09:50:00.000+01:00" is the airport's own clock with its offset. "…Z" (London in winter) is turned into the airport's
// clock by its own time zone; with no zone known, or no offset at all, it is not used: never a guess
const local = (v: unknown, zone?: string) => {
  if (typeof v !== "string" || !/^\d{4}-\d\d-\d\dT\d\d:\d\d.*(Z|[+-]\d\d:?\d\d)$/.test(v) || !Number.isFinite(Date.parse(v))) return undefined;
  return !v.endsWith("Z") ? v.slice(0, 16) : zone ? clockAt(Date.parse(v), zone) : undefined;
};
// "AIRBUS A220-300 PASSENGER" → "Airbus A220-300", "EMBRAER 190" → "Embraer E190"
const plane = (v: string) => {
  const s = v.replace(/\bpassenger\b|\([^)]*\)/gi, " ").replace(/\s+/g, " ").trim(), e = /^embraer\D*(170|175|190|195)\b(.*\bE2\b)?/i.exec(s);
  return e ? `Embraer E${e[1]}${e[2] ? "-E2" : ""}` : s.replace(/^(boeing|airbus)/i, (m) => m[0].toUpperCase() + m.slice(1).toLowerCase()).replace(/NEO\b/, "neo");
};
const txt = (v: unknown): string | undefined => {
  const l = (Array.isArray(v) ? v : [v]).filter((x) => typeof x === "number" || typeof x === "string").map((x) => String(x).trim()).filter(Boolean);
  return l.length ? [...new Set(l)].join(", ") : undefined;
};
// the same facts, written the way the signs are: "02" is terminal 2, "F09" is gate F9, desks 09, 10, 11 are 9-11
const sign = (v?: string) => v?.split(", ").map((x) => x.replace(/^([A-Z]*)0+(?=\d)/, "$1")).join(", ");
const row = (v?: string) => { const l = v?.split(", ").map((x) => x.replace(/^0+(?=\d)/, "")) ?? [], n = l.map(Number); return l.length > 2 && n.every((x, i) => Number.isInteger(x) && (!i || x === n[i - 1] + 1)) ? `${l[0]}-${l[l.length - 1]}` : l.join(", ") || undefined; };
const first = (...v: unknown[]) => { for (const x of v) { const s = txt(x); if (s) return s; } return undefined; };

/** this flight's own leg out of their list; null when it is not there */
export function fromAirline(list: any[], flight: string, from: string | null, to: string | null, departMs: number, zones: Record<string, string> = {}): Own | null {
  const code = flight.slice(0, 2), no = Number(/\d+/.exec(flight.slice(2))?.[0]), who = WHO[code];
  if (!who || !Number.isFinite(no)) return null;
  const legs = (Array.isArray(list) ? list : []).filter((f) => f?.airline?.code === code && Number(f.flightNumber) === no)
    .flatMap((f) => (Array.isArray(f.flightLegs) ? f.flightLegs : []).map((l: any) => {
      const dep = l?.departureInformation ?? {}, arr = l?.arrivalInformation ?? {};
      return { l, dep, arr, from: dep.airport?.code, to: arr.airport?.code, at: Date.parse(dep.times?.scheduled ?? "") };
    })).filter((x) => Math.abs(x.at - departMs) <= 6 * HOUR && (!from || x.from === from));
  const off = (x: { l: any }) => x.l.irregularity?.cancelled === "Y" || x.l.legStatusPublic === "CANCELLED";
  const near = (a: { at: number }, b: { at: number }) => Math.abs(a.at - departMs) - Math.abs(b.at - departMs);
  const x = legs.filter((l) => !to || l.to === to).sort((a, b) => Number(off(a)) - Number(off(b)) || near(a, b))[0];
  if (!x) return null;
  // sent to another airport: they list the planned leg as cancelled, with a second one from the same place to somewhere else
  const diverted = x.l.legStatusPublic === "DIVERTED" || !!x.l.irregularity?.divertedTo || (off(x) && legs.some((l) => l !== x && l.from === x.from && l.to !== x.to && l.at === x.at && !off(l)));
  const code3 = (v: any) => [v, v?.code, v?.airport?.code].find((c) => typeof c === "string" && /^[A-Z]{3}$/.test(c));
  const real = diverted ? code3(x.l.irregularity?.divertedTo) ?? legs.find((l) => l !== x && l.from === x.from && l.to !== x.to && l.at === x.at && !off(l))?.to : undefined;
  const dt = x.dep.times ?? {}, at = x.arr.times ?? {}, dp = x.dep.airport?.places ?? {}, ap = x.arr.airport?.places ?? {};
  const dl = (v: unknown) => local(v, zones[x.from]), al = (v: unknown) => local(v, zones[x.to]);
  const dDue = dl(dt.scheduled), aDue = al(at.scheduled);
  const left = dl(dt.actual) ?? dl(dt.actualTakeOffTime), down = al(at.actualTouchDownTime) ?? al(at.actual);
  const dSoon = dl(dt.estimatedPublic) ?? dl(dt.modified), aSoon = al(at.estimatedPublic) ?? al(at.estimatedArrival) ?? al(at.modified);
  const cancelled = (off(x) && !diverted) || undefined, type = x.l.aircraft ?? {};
  return {
    d: { ...who, gate: sign(txt(dp.gateNumber)), terminal: sign(first(dp.boardingTerminal, dp.departureTerminal, dp.terminalCode)), desks: row(txt(dp.checkInZone)), scheduled: dDue, estimated: !left && dSoon !== dDue ? dSoon : undefined, done: left, cancelled },
    a: { ...who, gate: sign(txt(ap.gateNumber)), terminal: sign(first(ap.arrivalTerminal, ap.terminalCode)), belt: sign(txt(ap.baggageBelt)), scheduled: aDue, estimated: !down && aSoon !== aDue ? aSoon : undefined, done: diverted ? undefined : down, cancelled },
    aircraft: /boeing|airbus|embraer/i.test(type.typeName ?? "") ? plane(String(type.typeName)) : first(type.typeCode) ?? null, off: dl(dt.actualTakeOffTime), diverted: diverted || undefined, ...(real ? { divertedTo: real } : {}),
  };
}

/**
 * How long one answer serves everybody: the phone, the watch and our own Lock Screen sender all ask about the same flight, and two
 * flights used 93 of the day's 100 looks (1 Jan 2027). 5 minutes while things change (the hour before it leaves until it is up, and
 * from half an hour before it lands until the belt is known), 15 minutes the rest of the time, and no more once it is over.
 */
export function keepFor(list: any[], flight: string, departMs: number, now: number): number {
  const code = flight.slice(0, 2), no = Number(/\d+/.exec(flight.slice(2))?.[0]), t = (...v: unknown[]) => { for (const x of v) { const n = Date.parse(String(x ?? "")); if (Number.isFinite(n)) return n; } return NaN; };
  const leg = (Array.isArray(list) ? list : []).filter((f) => f?.airline?.code === code && Number(f.flightNumber) === no)
    .flatMap((f) => (Array.isArray(f.flightLegs) ? f.flightLegs : []) as any[])
    .map((l) => ({ l, d: l?.departureInformation?.times ?? {}, a: l?.arrivalInformation?.times ?? {} }))
    .sort((x, y) => Math.abs(t(x.d.scheduled) - departMs) - Math.abs(t(y.d.scheduled) - departMs))[0];
  if (!leg) return 5 * MIN;
  const down = t(leg.a.actualTouchDownTime, leg.a.actual), up = t(leg.d.actualTakeOffTime);
  if (Number.isFinite(down)) return txt(leg.l.arrivalInformation?.airport?.places?.baggageBelt) || now - down > 30 * MIN ? 6 * HOUR : 5 * MIN;
  const lands = t(leg.a.estimatedPublic, leg.a.estimatedArrival, leg.a.modified, leg.a.scheduled), leaves = t(leg.d.estimatedPublic, leg.d.modified, leg.d.scheduled);
  const next = Number.isFinite(up) ? lands - 30 * MIN : Math.min(leaves, t(leg.d.scheduled)) - HOUR;
  // never kept past the moment things start to change
  return Number.isFinite(next) ? Math.max(5 * MIN, Math.min(15 * MIN, next - now)) : 5 * MIN;
}

const kept = new Map<string, { at: number; flight: string; dep: number; till: number; v: Promise<any[]> }>();
let quiet = 0;
async function ask(flight: string, departMs: number, key: string): Promise<any[]> {
  const at = (ms: number) => new Date(ms).toISOString().slice(0, 19) + "Z";
  const q = new URLSearchParams({ startRange: at(departMs - 6 * HOUR), endRange: at(departMs + 6 * HOUR), movementType: "D", timeOriginType: "S", timeType: "U", carrierCode: flight.slice(0, 2), flightNumber: (/\d+/.exec(flight.slice(2))?.[0] ?? "").padStart(4, "0") });
  const r = await fetch(`https://api.airfranceklm.com/opendata/flightstatus?${q}`, { signal: AbortSignal.timeout(6000), headers: { "API-Key": key, Accept: "application/hal+json", "Accept-Language": "en-GB" } });
  if (r.ok) return (await r.json())?.operationalFlights ?? [];
  await r.body?.cancel();
  // 404: no such flight in that time. The key refused, or too many looks: nothing more is asked for a quarter of an hour
  if (r.status !== 404) { console.log("Air France/KLM: look refused", r.status); if (r.status === 401 || r.status === 403 || r.status === 429) quiet = Date.now() + 15 * MIN; }
  return [];
}
/** what the airline says about its own flight; null: another airline, not found, or no answer */
export async function airlineSays(flight: string, from: string | null, to: string | null, departMs: number, zone: (code: string) => Promise<string | null | undefined>): Promise<Own | null> {
  const key = Deno.env.get("AFKLM_KEY")?.trim() ?? "";
  if (!WHO[flight.slice(0, 2)] || key.length < 10) return null;
  // the phone, the watch and the sender can be a few minutes apart about when it leaves: it is the same flight
  const now = Date.now(), had = [...kept.values()].find((x) => x.flight === flight && Math.abs(x.dep - departMs) < 2 * HOUR && now < x.till);
  let v = had?.v ?? null;
  if (!v) {
    if (now < quiet) return null;
    v = ask(flight, departMs, key).catch(() => []);
    for (const [k, x] of kept) if (now >= x.till) kept.delete(k);
    const one = { at: now, flight, dep: departMs, till: now + 5 * MIN, v };
    kept.set(`${flight} ${departMs}`, one);
    v.then((l) => { one.till = now + keepFor(l, flight, departMs, Date.now()); });
  }
  const list = await v, zones: Record<string, string> = {};
  const codes = new Set<string>(list.flatMap((f: any) => (f?.flightLegs ?? []).flatMap((l: any) => [l?.departureInformation?.airport?.code, l?.arrivalInformation?.airport?.code])).filter(Boolean));
  await Promise.all([...codes].map(async (c) => { const z = await zone(c).catch(() => null); if (z) zones[c] = z; }));
  return fromAirline(list, flight, from, to, departMs, zones);
}
