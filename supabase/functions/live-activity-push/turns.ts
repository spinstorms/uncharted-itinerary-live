// Getting through a long list of phones in one tick (31 Dec 2026).
/** the whole list, 1,000 rows at a time (the most Supabase gives at once); null when it can't be read */
export async function pages(ask: (from: number, to: number) => PromiseLike<{ data: any[] | null; error: unknown }>, size = 1000): Promise<any[] | null> {
  const out: any[] = [];
  for (let at = 0; ; at += size) {
    const { data, error } = await ask(at, at + size - 1);
    if (error) return null;
    out.push(...(data ?? []));
    if ((data?.length ?? 0) < size) return out;
  }
}
/** do them all, at most n at once */
export async function inTurns<T>(list: T[], n: number, work: (x: T) => Promise<unknown>): Promise<void> {
  let i = 0;
  await Promise.all(Array.from({ length: Math.min(n, list.length) }, async () => { while (i < list.length) await work(list[i++]); }));
}
/** phones on the same flight together, the flights in a different order each time so nobody is always last */
export function byFlight<T extends { token: string; state: any }>(rows: T[], random = Math.random): T[][] {
  const m = new Map<string, T[]>();
  for (const r of rows) {
    const no = String(r.state?.flightNumber ?? "").toUpperCase().replace(/\s+/g, ""), k = no ? `${no}|${r.state?.flightDate ?? ""}` : r.token;
    (m.get(k) ?? m.set(k, []).get(k)!).push(r);
  }
  const out = [...m.values()];
  for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(random() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; }
  return out;
}
