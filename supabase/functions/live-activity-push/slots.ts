// When a flight's Lock Screen card is started (epoch ms). Apple ends a card 8 hours after it starts, so a fresh one follows
// every 7.5 hours until the plane is about to land.
export const SLOT = 7.5 * 3600000;
export function startSlots(first: number, land: number): number[] {
  const out: number[] = [];
  for (let at = first; at < land - 30 * 60000 && out.length < 6; at += SLOT) out.push(at);
  return out;
}
