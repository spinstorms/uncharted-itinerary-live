// How much of the month's paid flight look-ups is left, and what to do about it (Oliver, 31 Dec 2026: warnings as we get close,
// cut back on look-ups first, then move to the next plan). Free sources (the plane itself, the airports, the airlines that
// answer for themselves) are never cut back.
const HOUR = 3600_000;

/** the plan we pay for now: 5,000 units a month, 2 a call, a little kept spare */
export const NOW_CALLS = 2400;
/** the most the secret can raise it to: the next plan up is 50,000 units. The data company's own limit still stands behind it */
export const MOST_CALLS = 24_000;

/** calls a month: AERODATABOX_PRO_MONTHLY_CALLS once the plan is bigger, else today's plan */
export function monthlyCalls(raw: string | undefined): number {
  const n = Number(raw ?? NOW_CALLS);
  return Number.isFinite(n) ? Math.min(Math.max(Math.floor(n), 0), MOST_CALLS) : NOW_CALLS;
}

/** 0 = plenty, 1 = using it faster than the month goes by, 2 = nearly gone */
export function saving(used: number, cap: number, now = Date.now()): 0 | 1 | 2 {
  if (cap <= 0) return 2;
  const d = new Date(now), start = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1), end = Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1);
  const part = used / cap, month = (now - start) / (end - start);
  if (part >= 0.95 || (part >= 0.75 && part > month + 0.1)) return 2;
  if (part >= 0.85 || (part >= 0.5 && part > month + 0.1)) return 1;
  return 0;
}

/**
 * Which paid looks still happen. The gate (C), the real take-off (D) and one look halfway (M) are worth the most, so they go last.
 * 1: no early second look (B). 2: only C, D and M.
 */
export function worthIt(window: string, level: 0 | 1 | 2): boolean {
  return level === 0 || (level === 1 ? window !== "B" : ["C", "D", "M"].includes(window));
}
/** the one look for the belt: 5 minutes to an hour after it lands (ms until it lands; less than 0 once it is down) */
export const belts = (toLand: number) => toLand <= -5 * 60_000 && toLand > -3600_000;
/** the quarter of an hour before that: nothing is paid for, the look is about to come */
export const soonDown = (toLand: number) => toLand <= 10 * 60_000 && toLand > -5 * 60_000;
/** how long until the same question is paid for again while a gate or a take-off is still missing */
export const againAfter = (level: 0 | 1 | 2) => [15, 30, 60][level] * 60_000;

/** the step a warning is given at: 0, 50, 75, 90 or 100 (per cent) */
export function step(used: number, cap: number): number {
  const p = cap > 0 ? (used / cap) * 100 : 100;
  return [100, 90, 75, 50].find((s) => p >= s) ?? 0;
}

/** at most this many paid looks an hour for one address, so one script can't use up everybody's month */
export const PER_HOUR = 60;
const seen = new Map<string, number[]>();
export function tooMany(who: string | null, now = Date.now()): boolean {
  if (!who) return false;
  if (seen.size > 5000) seen.clear();
  const times = (seen.get(who) ?? []).filter((t) => now - t < HOUR);
  const over = times.length >= PER_HOUR;
  if (!over) times.push(now);
  seen.set(who, times);
  return over;
}
