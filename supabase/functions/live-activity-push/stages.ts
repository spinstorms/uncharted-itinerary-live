// What a flight's card says and when it goes: the decisions alone, with nothing asked and nothing sent, so a whole flight can be played in a
// test (stages.test.ts, 1 Jan 2027). index.ts asks, saves and sends.
import { dataClockMove } from "./dataClock.ts";
import { gateAt, km, type P } from "../_shared/air.ts";
import { clockAt } from "../_shared/airline.ts";

export const MIN = 60_000;
const HOUR = 60 * MIN;
// deno-lint-ignore no-explicit-any
export type State = Record<string, any>;
export type Row = { token: string; state: State; depart_at: string | null; arrive_at: string | null; target_at: string };
export type Alert = { title: string; body: string };
export type Place = P & { zone?: string };

const hhmm = (iso: string | null | undefined) => (iso && iso.length >= 16 ? iso.slice(11, 16) : "");
const isoMin = (x: string | null | undefined) => (x && x.length >= 16 ? Date.UTC(+x.slice(0, 4), +x.slice(5, 7) - 1, +x.slice(8, 10), +x.slice(11, 13), +x.slice(14, 16)) / MIN : null);
const num = (v: unknown) => (v == null || v === "" ? NaN : Number(v));
/** landing minutes the cards show: under five is no news. The local and the home time both move by this, or the card disagrees with itself */
const shown = (late: number) => (Math.abs(late) >= 5 ? late : 0);
const addClock = (v: string, mins: number) => v.replace(/^(\d{1,2}):(\d{2})/, (_m, h, m) => {
  const t = (((+h * 60 + +m + mins) % 1440) + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
});
/** how long the plane's own word that it is up holds once its landing time has come */
export const JUST = 10 * MIN;
const heardNow = (st: State, now: number) => now - num(st.heardUp) <= JUST;
/**
 * The stage that may be said at this moment (flight-scenarios-1jan.md): "air" until the landing time; after that only while the plane itself
 * was heard up in the last ten minutes. Otherwise nothing is said, and every card goes by its clock: "Landed" at the landing time.
 */
export function stageNow(row: Row, now: number): "air" | "landed" | "" {
  const st = row.state;
  if (st.cancelled === true || st.diverted === true) return "";
  if (st.phase === "landed") return "landed";
  return st.phase === "air" && (now < Date.parse(row.arrive_at ?? row.target_at) || heardNow(st, now)) ? "air" : "";
}
export const spaced = (flight: string) => flight.toUpperCase().replace(/\s+/g, "").replace(/^([A-Z0-9]{2})(\d)/, "$1 $2");

/**
 * Has it left the ground? Leaving the gate is not flying (BA612 drove about for 25 minutes): that counts only a quarter of an hour later,
 * for a flight nobody hears.
 */
// deno-lint-ignore no-explicit-any
export function tookOff(l: any, schedDep: number, now: number): boolean {
  if (l?.depart?.runway || l?.flightStatus === "active" || l?.flightStatus === "landed") return true;
  const act = isoMin(l?.depart?.actual), sch = isoMin(l?.depart?.scheduled);
  return act != null && sch != null && now >= schedDep + (act - sch + 15) * MIN;
}

/** minutes late leaving and landing. ONE landing rule, the same as the app's applyLiveTimes (lib/flightStatus.ts) */
// deno-lint-ignore no-explicit-any
export function lateness(l: any): { delay: number; arrDelay: number } {
  const act = isoMin(l.depart?.actual), sch = isoMin(l.depart?.scheduled);
  const delay = act != null && sch != null ? Math.max(0, Math.round(act - sch)) : Math.max(0, Math.round(l.depart?.delay ?? 0));
  // ONE landing rule, the same as the app's applyLiveTimes (lib/flightStatus.ts), so the Flights page, Lock Screen card,
  // watch and Android all show one arrival time (Oliver 19 Dec: Flights said "21:37, 23m early" while the card said 22:00
  // and LO 1285 landed after 22:00). Minutes late (negative = early): the data's own estimate when it differs from the
  // timetable, else its arrival delay, else a late departure (15+ min) carried over. While the departure is 15+ min late
  // (before or after take-off) it never lands sooner than the timetable plus (that delay - 20): about 20 minutes can be
  // made up, and a stale early estimate is ignored.
  const est = isoMin(l.arrive?.estimated), due = isoMin(l.arrive?.scheduled);
  const noArr = l.arrive?.delay == null && (est == null || est === due);
  const fromData = est != null && due != null && est !== due ? Math.round(est - due) : typeof l.arrive?.delay === "number" ? Math.round(l.arrive.delay) : noArr && delay >= 15 ? delay : 0;
  // (a landing time worked out from the plane itself needs no such floor: it is what the plane is doing)
  const arrDelay = l.flightStatus !== "landed" && l.arrive?.by !== "plane" && delay >= 15 ? Math.max(fromData, delay - 20, 0) : fromData;
  return { delay, arrDelay };
}

/** the landing heard for itself (the plane on the ground there), put into the row: times, home time and stage */
const down = (row: Row, at: number, zone?: string) => lands({ ...row, state: { ...row.state, phase: "landed", landedAt: at, heardDown: at } }, at, zone);
/** another landing time: the moment itself, the clock there and the clock at home */
function lands(row: Row, at: number, zone?: string): Row {
  const st = row.state, sched = num(st.schedArriveAt), out: State = { ...st };
  const late = Number.isFinite(sched) ? Math.round((at - sched) / MIN) : 0;
  const base = st.homeArriveBase ?? st.homeArrive;
  if (Number.isFinite(sched)) {
    out.arriveNew = shown(late) && zone ? clockAt(at, zone).slice(11) : "";
    if (typeof base === "string" && base) { out.homeArriveBase = base; out.homeArrive = addClock(base, shown(late)); }
  }
  return { ...row, state: out, arrive_at: new Date(at).toISOString() };
}

/** what the plane itself says: up, on the ground where it lands, or still on the ground where it leaves from */
// deno-lint-ignore no-explicit-any
export function hearPlane(row: Row, p: any, a: Place, b: Place, now: number): Row {
  const st = row.state, at = Number(p?.at), dep = Date.parse(row.depart_at ?? ""), arr = Date.parse(row.arrive_at ?? "");
  if (p?.status !== "live" || !Number.isFinite(at) || at > now + 5 * MIN || now - at > 3 * HOUR || !(dep < now) || st.cancelled === true) return row;
  if (!p.ground) {
    if (!(at > dep - 15 * MIN && at > num(st.heardUp ?? 0))) return row;
    // it should be landing about now and is still some way off: back to the time left, by where it is (to five minutes, or it would wobble)
    const g = now > arr - 10 * MIN && now - at <= JUST && st.phase !== "landed" ? gateAt(p, b) : null, late = g == null ? NaN : Math.ceil(g / (5 * MIN)) * 5 * MIN;
    if (late >= arr + 5 * MIN) row = lands(row, late, b.zone);
    return { ...row, state: { ...row.state, heardUp: at, downAt: null, ...(st.phase === "landed" || (now - at > JUST && !(now < arr)) ? {} : { phase: "air" }) } };
  }
  // the plane of the flight before can still stand there: it can't have flown the whole way in under 40% of the time
  if (km(p, b) < 12 && km(a, b) > 40) return st.phase !== "landed" && at > dep + 0.4 * (arr > dep ? arr - dep : 0) ? down(row, at, b.zone) : row;
  if (km(p, a) < 12 && at >= dep && !st.leftAt && !(num(st.heardUp) > dep) && st.phase !== "air" && st.phase !== "landed") return { ...row, state: { ...st, downAt: Math.max(at, num(st.downAt) || 0) } };
  return row;
}

const LIVE = ["delayMinutes", "departNew", "arriveNew", "phase", "gate", "baggage", "arriveTerminal", "cancelled", "liveKnown", "homeArrive", "diverted", "divertedTo", "divertedCity", "downAt", "leftAt", "landedAt"];

/**
 * The flight data's answer into the row, and the one alert it is worth. An alert goes by what this card was last TOLD, not by what the last
 * look said, so a delay that grows by 8 minutes each time is told as well, and two pieces of news at once are both in it.
 */
// deno-lint-ignore no-explicit-any
export function readNews(row: Row, l: any, now: number, from?: Place | null, to?: Place | null): { row: Row; alert?: Alert; changed: boolean } {
  const st = row.state, schedDep = num(st.schedDepartAt), schedArr = num(st.schedArriveAt), hasArr = Number.isFinite(schedArr);
  const zone = { from: from?.zone, to: to?.zone };
  // a card Apple started by itself does not say what its trip's times are on the airports' own clocks
  const departDue = st.departDue ?? (zone.from ? clockAt(schedDep, zone.from) : null), landDue = st.landDue ?? (hasArr && zone.to ? clockAt(schedArr, zone.to) : null);
  let { delay, arrDelay } = lateness(l);
  const landed = l.flightStatus === "landed", cancelled = l.flightStatus === "cancelled", diverted = l.flightStatus === "diverted";
  const left = tookOff(l, schedDep, now) || num(st.heardUp) > schedDep || !!st.heardDown;
  // what this person typed in themselves ("We're delayed", the landing time on the seat-back screen) stands as it does in the app
  // (a scan of the seat screen, plus or minus), until there is newer news: a time that has changed since then. The same old time read again is not news
  const newsKey = `${delay}/${arrDelay}/${l.flightStatus}`, heard = Date.parse(l.fetchedAt ?? "");
  const newsAt = st.newsKey === newsKey ? num(st.newsAt) : st.newsKey != null ? now : newsKey === "0/0/scheduled" ? 0 : Number.isFinite(heard) ? Math.min(heard, now) : now;
  const yours = st.yours && now - num(st.yours.at) < 12 * HOUR && !(newsAt > num(st.yours.at)) ? st.yours : null;
  let typed = false;
  if (yours && !left && num(yours.delay) > delay) { arrDelay = Math.max(arrDelay, 0) + yours.delay - delay; delay = yours.delay; typed = true; }
  if (yours && !landed && Number.isFinite(num(yours.land))) arrDelay = Math.round(yours.land);
  // a trip that already holds the new time goes onto the data's timetable first, or the minutes count twice (AM 8, 29 Dec 2026:
  // the card printed 03:29 and counted down to 02:19)
  const depMove = dataClockMove(departDue, l.depart?.scheduled), arrMove = dataClockMove(landDue, l.arrive?.scheduled);
  const landLate = shown(arrDelay) + arrMove;
  const depart = schedDep + (depMove + (delay >= 5 ? delay : 0)) * MIN;
  let arrive = hasArr ? schedArr + landLate * MIN : Date.parse(row.arrive_at ?? "");
  const term = l.arrive?.terminal ? String(l.arrive.terminal).trim() : "";
  // "12:55 at home" moves with the landing (BA612 18 Dec: the card said 14:05 in Tromsø but still 12:55 at home)
  const homeBase = typeof st.homeArriveBase === "string" ? st.homeArriveBase : typeof st.homeArrive === "string" ? st.homeArrive : "";
  const depSch = isoMin(l.depart?.scheduled), heardAt = heard;
  const gone = isoMin(l.depart?.runway), off = num(l.air?.off);
  const leftAt = !left ? null : st.leftAt ?? (gone != null && depSch != null ? schedDep + (gone - depSch) * MIN : off > 0 ? off : depart <= now ? depart : now);
  // past its time, and a look taken after it still says it is there (the same rule as the app and the watch)
  const held = !left && !cancelled && !diverted && now > depart && l.flightStatus === "scheduled" && heardAt > depart && now - heardAt < 20 * MIN ? heardAt : null;
  // the receivers flight-status asked may have heard it too
  const airAt = l.air?.up && !l.air.down ? num(l.air.at) : NaN;
  const heardUp = Math.max(num(st.heardUp ?? 0) || 0, airAt > schedDep - 15 * MIN && airAt <= now ? airAt : 0);
  const upNow = now - heardUp <= JUST;
  const next: State = {
    delayMinutes: delay >= 5 ? delay : 0,
    departNew: delay >= 5 ? (typed && depSch != null ? new Date((depSch + delay) * MIN).toISOString().slice(11, 16) : hhmm(l.depart?.actual || l.depart?.estimated)) : "",
    // only the airport it leaves from has spoken: the timetable's landing, as the app sent it (29 Dec 2026)
    arriveNew: (shown(arrDelay) || arrMove) && (l.arrive?.scheduled || landDue) ? new Date(Date.parse(`${(l.arrive?.scheduled || landDue).slice(0, 16)}Z`) + shown(arrDelay) * MIN).toISOString().slice(11, 16) : "",
    // the stage from the flight data. Past the landing time it is only up when the plane itself has just been heard (stageNow)
    phase: landed ? "landed" : left && !cancelled && !diverted && hasArr && (now < arrive || upNow) ? "air" : "",
    ...(heardUp ? { heardUp } : {}), newsKey, newsAt,
    ...(l.depart?.gate ? { gate: String(l.depart.gate) } : {}),
    ...(l.arrive?.baggage ? { baggage: String(l.arrive.baggage) } : {}),
    ...(term ? { arriveTerminal: /^\d+[A-Z]?$/i.test(term) ? `T${term}` : term } : {}),
    cancelled,
    diverted,
    ...(diverted && l.divertedTo ? { divertedTo: String(l.divertedTo), ...(l.divertedCity ? { divertedCity: String(l.divertedCity) } : {}) } : diverted ? {} : { divertedTo: "", divertedCity: "" }),
    // live data has been heard: the cards say "On time" only from here on, "Scheduled" before (N254)
    liveKnown: true,
    ...(homeBase ? { homeArrive: addClock(homeBase, landLate) } : {}),
    leftAt,
    downAt: held ?? (left || cancelled || diverted ? null : st.downAt ?? null),
    landedAt: landed ? st.landedAt ?? Math.min(now, Number.isFinite(arrive) ? arrive : now) : null,
  };
  // landed before the time it still gives: it is down now
  if (landed && arrive > now) arrive = next.landedAt;
  let out: Row = { ...row, state: { ...st, ...(homeBase ? { homeArriveBase: homeBase } : {}), ...next }, depart_at: new Date(depart).toISOString(), arrive_at: Number.isFinite(arrive) ? new Date(arrive).toISOString() : row.arrive_at };
  if (st.heardDown && !landed && !cancelled && !diverted) out = down(out, st.heardDown, zone.to);

  const s = out.state, code = spaced(String(st.flightNumber ?? "")), isDown = s.phase === "landed";
  const wasLate = Date.parse(row.arrive_at ?? "") - schedArr;
  const told = {
    delay: num(st.toldDelay ?? st.delayMinutes ?? 0), gate: st.toldGate ?? st.gate ?? "", belt: st.toldBelt ?? st.baggage ?? "",
    late: st.toldLate ?? (Number.isFinite(wasLate) ? Math.round(wasLate / MIN) - arrMove : 0),
  };
  s.cancelledAt = cancelled ? st.cancelledAt ?? now : null;
  s.divertedAt = diverted ? st.divertedAt ?? now : null;
  s.beltAt = s.baggage ? st.beltAt ?? now : null;
  const news: { title: string; more: string; body: string }[] = [];
  const route = `${st.fromCode ?? ""} → ${st.toCode ?? ""}`.trim();
  if (cancelled) { if (st.cancelled !== true && !st.cancelledAt) news.push({ title: `${code} is cancelled`, more: "", body: "Check the airline app for your new flight" }); }
  else if (diverted) { if (st.diverted !== true && !st.divertedAt) news.push({ title: `${code} is diverted`, more: "", body: s.divertedCity || s.divertedTo ? `Now going to ${s.divertedCity || s.divertedTo}` : `Not landing at ${st.toCode ?? "its airport"}. Check the airline app` }); }
  else {
    if (s.baggage && s.baggage !== told.belt) { news.push({ title: `Bags on belt ${s.baggage}`, more: `Bags on belt ${s.baggage}`, body: `${code}${s.arriveTerminal ? ` · ${s.arriveTerminal}` : ""}` }); told.belt = s.baggage; }
    // a later delay that shrinks is followed down, so the next growth is told again
    told.delay = Math.min(told.delay, s.delayMinutes);
    if (!left && s.delayMinutes >= 5 && s.delayMinutes - told.delay >= 10) { news.push({ title: `${code} delayed ${s.delayMinutes} min`, more: "", body: s.departNew ? `Now leaves ${s.departNew}` : "New times on your Lock Screen" }); told.delay = s.delayMinutes; told.late = arrDelay; }
    if (!left && s.gate && s.gate !== told.gate) news.push({ title: `${code}: gate ${s.gate}`, more: `Gate ${s.gate}`, body: route });
    if (s.gate) told.gate = s.gate;
    // the plane's own landing time moves by a few minutes now and then: the card always follows, the screen only lights up
    // for ten minutes or more
    // (before it leaves, a landing that only moves along with the delay is the same news)
    if (!isDown && (left || Math.abs(arrDelay - delay) >= 10) && Math.abs(arrDelay - told.late) >= (l.arrive?.by === "plane" ? 10 : 5) && (s.arriveNew || shown(told.late))) {
      const t = s.arriveNew || hhmm(l.arrive?.scheduled || landDue);
      if (t) { news.push({ title: `${code} now lands ${t}`, more: `Now lands ${t}`, body: st.toCode ? `Arriving ${st.toCode}` : "New landing time" }); told.late = arrDelay; }
    }
  }
  Object.assign(s, { toldDelay: told.delay, toldGate: told.gate, toldBelt: told.belt, toldLate: told.late });
  const alert = news.length ? { title: news[0].title, body: [news[0].body, ...news.slice(1).map((n) => n.more)].filter(Boolean).join(" · ") } : undefined;
  return { row: out, alert, changed: differs(row, out) };
}
/** something a card or a widget shows is new */
export const differs = (a: Row, b: Row) => a.depart_at !== b.depart_at && Date.parse(a.depart_at ?? "") !== Date.parse(b.depart_at ?? "") || Date.parse(a.arrive_at ?? "") !== Date.parse(b.arrive_at ?? "") && !!(a.arrive_at || b.arrive_at)
  || LIVE.some((k) => (a.state[k] || "") !== (b.state[k] || ""));

/**
 * When the card is over (ms), and gone from the screen (flight-scenarios-1jan.md). Landed, by somebody's word: an hour later. Nobody heard it
 * land: 30 minutes after its time, or after it was last heard up. `next`: this phone already has the card of its next flight, so this one goes
 * as soon as "Landed" has been said. Cancelled or sent elsewhere: an hour after it was told.
 */
export function endsAt(row: Row, now: number, next = false): number {
  const st = row.state;
  if (st.endedAt) return st.endedAt;
  if (st.cancelled === true && st.cancelledAt) return st.cancelledAt + HOUR;
  // the cards already out can't name another airport and would count to the old one: once it has been told, the card goes
  if (st.diverted === true && st.divertedAt) return st.divertedAt + (st.facts === true && st.divertedTo ? HOUR : 4 * MIN);
  const arrive = Date.parse(row.arrive_at ?? row.target_at);
  if (st.phase === "landed") return Math.min(st.landedAt ?? arrive, Math.max(arrive, 0) || Infinity) + (next ? 5 * MIN : HOUR);
  return Math.max(arrive, num(st.heardUp) || 0) + (next && !heardNow(st, now) ? 5 : 30) * MIN;
}
/** the end is said again for a phone without internet: every tick for an hour, then every quarter of an hour up to this. Apple keeps only the
 * newest push for an app, so the next flight's news could take the place of the first one. It is sent to that one card, never to another */
export const AGAIN = 12 * HOUR;
export const sayEnd = (since: number, now: number) => now - since < HOUR || Math.floor((now - since) / (5 * MIN)) % 3 === 0;

/**
 * When the card on show counts as out of date: Apple draws it once more then, also with no internet, and it says "Landed". So it is the
 * landing time itself, the newest one known. Once that has passed with the plane still up: when "Landing now" has had its five minutes.
 */
export function staleAt(row: Row, now: number): number {
  // before it leaves that one redraw is at take-off: the card then shows the flight under way and no countdown standing at 0 (2 Jan 2027).
  // The first push after take-off moves it on to the landing time
  const dep = Date.parse(row.depart_at ?? "");
  if (Number.isFinite(dep) && now < dep) return dep;
  const arr = Date.parse(row.arrive_at ?? ""), land = Number.isFinite(arr) ? arr : Date.parse(row.target_at);
  return land <= now && stageNow(row, now) === "air" ? num(row.state.heardUp) + 5 * MIN : land;
}

const TOLD = ["toldBoarding", "toldDelay", "toldGate", "toldBelt", "toldLate", "liveKnown", "heardUp", "heardDown", "leftAt", "downAt", "landedAt", "beltAt", "cancelledAt", "diverted", "divertedAt", "divertedTo", "divertedCity", "endedAt", "phase", "newsKey", "newsAt"];
/** the same card signs up again each time the app is opened: what was told stays told, and what was heard stays heard */
export function keepOld(given: State, old: State | null | undefined): State {
  const s = { ...given };
  const no = (v: unknown) => String(v ?? "").toUpperCase().replace(/\s+/g, "");
  if (!old?.flightNumber || no(old.flightNumber) !== no(s.flightNumber) || old.flightDate !== s.flightDate) return s;
  for (const k of [...TOLD, "gate", "delayMinutes", "departNew", "arriveNew", "baggage", "arriveTerminal"]) if (s[k] == null && old[k] != null) s[k] = old[k];
  // the app has told something itself since then
  if (given.delayMinutes != null && given.delayMinutes !== old.delayMinutes) s.toldDelay = given.delayMinutes;
  if (given.gate && given.gate !== old.gate) s.toldGate = given.gate;
  if (given.baggage && given.baggage !== old.baggage) s.toldBelt = given.baggage;
  if (given.arriveNew != null && given.arriveNew !== (old.arriveNew ?? "")) delete s.toldLate;
  return s;
}

/** the app signs a card up again that had ended by the clock alone, and its flight is still to land: it goes on */
export function revive(st: State, arrive: number, now: number): State {
  return st.endedAt && arrive > now && st.phase !== "landed" && st.cancelled !== true && st.diverted !== true ? { ...st, endedAt: null } : st;
}

/**
 * Should the card Apple starts by itself go up now? skip: cancelled, landed, sent elsewhere, or a spare time that is not needed.
 * wait: the flight before it is still up, so two cards would stand there. No news is no reason to hold it back.
 */
// deno-lint-ignore no-explicit-any
export function startNow(x: { depart: number; arrive: number; spare?: boolean; news: any; before?: { arrive: number; news: any } | null }, now: number): "start" | "wait" | "skip" {
  const l = x.news, over = (n: any) => ["cancelled", "landed", "diverted"].includes(n?.flightStatus);
  if (over(l)) return "skip";
  const late = l ? lateness(l) : { delay: 0, arrDelay: 0 }, lands = x.arrive + late.arrDelay * MIN, leaves = x.depart + late.delay * MIN;
  if ((x.spare || now > x.arrive - 30 * MIN) && !(l && lands > now + 30 * MIN)) return "skip";
  const b = x.before;
  if (b?.news && !over(b.news) && now < leaves - 30 * MIN && b.arrive + lateness(b.news).arrDelay * MIN > now - 5 * MIN) return "wait";
  return "start";
}
