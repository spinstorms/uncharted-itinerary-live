/* "Did you mean": when a search finds nothing, the places and hotels spelt most like it (the app's rule, lib/onDeviceAI.ts). */
import { esc, word } from "./stayodds-compare-map.js?v=1";

const norm = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
/** Letters to change to turn a into b; two letters swapped count as one. */
function distance(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return 99;
  let two = [], one = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(one[j] + 1, row[j - 1] + 1, one[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], two[j - 2] + 1);
    }
    two = one;
    one = row;
  }
  return one[b.length];
}
const COMMON = new Set("a an the in near to at on for with and or best top luxury hotel hotels resort resorts villa villas beach family honeymoon under cheap spa pool ski city stay stays trip days nights week weekend january february march april may june july august september october november december".split(" "));

/** Up to four {label, query} for what was typed. */
export function didYouMean(typed, hotels, max = 4) {
  const whole = guess(typed, hotels, max);
  // "zanzibarr quiet": nothing like the whole of it, so try each longer word on its own
  return whole.length ? whole : norm(typed).split(" ").filter((w) => w.length >= 5).map((w) => guess(w, hotels, max)).find((l) => l.length) || [];
}
function guess(typed, hotels, max) {
  const p = norm(typed).split(" ").filter((w) => !COMMON.has(w) && !/^\d+$/.test(w)).join(" ");
  if (p.length < 3 || p.split(" ").length > 4) return [];
  const labels = new Map();
  const add = (raw, big, country) => {
    const name = String(raw || "").trim();
    const k = norm(name);
    if (k.length < 3) return;
    const cur = labels.get(k);
    if (cur) { cur.count++; if (big) { cur.big = true; cur.label = name; } }
    else labels.set(k, { label: !big && country && norm(country) !== k ? `${name}, ${country}` : name, query: name, count: 1, big });
  };
  for (const h of hotels) { add(h.country, true); for (const part of String(h.location || "").split(/[,/]/)) add(part, false, h.country); if (h.brand) add(h.brand, false); }
  const far = p.length >= 6 ? 3 : p.length >= 5 ? 2 : 1;
  const out = [];
  labels.forEach((v, k) => {
    const d = distance(p, k, far);
    if (d <= far) out.push({ ...v, rank: d - (v.big ? 0.75 : 0) - Math.min(0.5, Math.log10(v.count) / 4) });
  });
  for (const h of hotels) if (norm(h.name).split(" ").some((w) => w.length >= 5 && distance(p, w, 1) <= 1)) out.push({ label: h.name, query: h.name, rank: 1.5 });
  out.sort((a, b) => a.rank - b.rank);
  // a guess much further off than the best one is noise
  return out.filter((x, i) => x.rank <= out[0].rank + 1.5 && out.findIndex((y) => norm(y.query) === norm(x.query)) === i).slice(0, max);
}

/** The line of buttons, or "". Each button carries the search to run in data-mean. */
export function didYouMeanHtml(typed, hotels) {
  const list = didYouMean(typed, hotels);
  if (!list.length) return "";
  return `<div class="so-mean"><b>${esc(word("Did you mean:"))}</b>${list.map((x) => `<button type="button" data-mean="${esc(x.query)}">${esc(x.label)}</button>`).join("")}</div>`;
}
