// When a flight's Lock Screen card is started (epoch ms). Apple ends a card 8 hours after it starts, so a fresh one follows
// every 7.5 hours until the plane is about to land.
export const SLOT = 7.5 * 3600000;
export function startSlots(first: number, land: number): number[] {
  const out: number[] = [];
  for (let at = first; at < land - 30 * 60000 && out.length < 6; at += SLOT) out.push(at);
  return out;
}
/** the next times after that, up to 6 hours past the timetable's landing: used only when the flight is so late that it is still to land */
export function spareSlots(first: number, land: number): number[] {
  const all = startSlots(first, land), out: number[] = [];
  for (let at = all.length ? all[all.length - 1] + SLOT : first; at <= land + 6 * 3600000 && out.length < 2; at += SLOT) if (at >= land - 30 * 60000) out.push(at);
  return out;
}
