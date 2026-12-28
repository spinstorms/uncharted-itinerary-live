#!/usr/bin/env node
/* Is a flight number a normal person types found? Runs the website's own code (assets/flight/number.js) over our own files, with no
   network at all, so it never costs a lookup. Run it before each change to the finder or the lists:  node scripts/test_flight_finder.mjs
   1. the ways people type a number  2. every number in the lists  3. real flights heard in the air (flight_finder_sample.json).
   Ends with an error if anything typed is misread or the share found drops. */
import fs from 'node:fs';
const ROOT = new URL('../', import.meta.url), at = (p) => new URL(p, ROOT), read = (p) => JSON.parse(fs.readFileSync(at(p), 'utf8'));
const src = fs.readFileSync(at('assets/flight/number.js'), 'utf8'), mod = { exports: {} };
new Function('module', 'window', src)(mod, undefined);
const SF = mod.exports, all = process.argv.includes('--all');
const load = (dir) => Object.fromEntries(fs.readdirSync(at(dir)).map((f) => [f.slice(0, -5), read(dir + f)]));
const numbers = load('assets/flight/numbers/'), ports = Object.assign({}, ...Object.values(load('assets/flight/airports/')));
const pc = (n, of) => `${n} of ${of} (${(100 * n / of).toFixed(1)}%)`, bad = [];

// 1. typing
const typed = {
  QF2: ['QF2', 'qf 2', 'QF002', 'qf02', 'QF-2', 'QF\u20132', 'QF\u20142', 'QF\u00a02', 'QF\u202f2', ' QF2 ', 'QFA2', 'qfa 2', 'Qantas 2', 'qantas2', 'QANTAS  2', 'flight QF2', 'Flight number QF 2', 'QF2A', 'Q F 2', 'Qantas QF2', '\uff31\uff26\uff12', 'QF \u0662', 'QF.2', '#QF2'],
  BA15: ['British Airways 15', 'BA 0015', 'BA15', 'BAW15', 'BA15 ', 'ba 15', 'british airways flight 15', 'BA15 LHR-SYD', 'BA 15 on 3 January', 'flight BA15 to Sydney', 'BA15/QF3015'],
  U28001: ['U2 8001', 'easyJet 8001', 'U28001', 'EZY8001', 'easy jet 8001'], '6E1': ['6E 1', '6e001', 'IndiGo 1', 'IGO1'], '3K501': ['3K 501', '3k0501'], '9W12': ['9W 12'], S712: ['S7 12', 'S7 Airlines 12'],
  SQ322: ['Singapore Airlines 322', 'SIA322', 'sq322', 'SQ 322'], LS123: ['Jet2 123'], KL1001: ['KLM 1001', 'KL1001'], SK501: ['SAS 501'], AM404: ['Aerom\u00e9xico 404', 'Aeromexico 404'], TW101: ['T\u2019way Air 101'], AF6: ['Air France 6'], DL1: ['Delta 1', 'Delta Air Lines 1', 'DAL1'], MU551: ['China Eastern 551', 'CES551'], VA328: ['Virgin Australia 328', 'VOZ328'], EK2: ['Emirates EK 2', 'UAE2'], AA5123: ['AA 5123', 'American Airlines 5123'],
};
let ok = 0, n = 0;
for (const [want, l] of Object.entries(typed)) for (const x of l) { n++; const got = SF.read(x); if (got === want) ok++; else bad.push(`typed ${JSON.stringify(x)}: ${got}, not ${want}`); }
for (const x of ['', 'QF', '123', '12 345', 'hello', 'Lomprayah ferry 3', 'BA0', null, undefined]) { n++; const got = SF.read(x); if (got === null) ok++; else bad.push(`${JSON.stringify(x)} is no flight, read as ${got}`); }
console.log('Typed the ways people type:', pc(ok, n));

// 2. every number we hold: read back as itself, in three spellings, and it leads to airports we know
let every = 0, good = 0;
for (const [c, d] of Object.entries(numbers)) for (const [k, v] of Object.entries(d)) {
  every++; const f = c + k, legs = SF.ways(SF.trips(v)).legs;
  if (SF.read(f) === f && SF.read(`${c.toLowerCase()} ${k}`) === f && SF.read(`${c}-0${k}`.replace(/-0(\d{4})$/, '-$1')) === f && legs.length && legs.every((l) => ports[l[0]] && ports[l[1]])) good++; else bad.push(`${f}: ${v}`);
}
console.log('Every number in our lists: ', pc(good, every));

// 3. real flights in the air
const km = (a, b) => { const r = Math.PI / 180, x = Math.sin((b[0] - a[0]) * r / 2), y = Math.sin((b[1] - a[1]) * r / 2); return 12742 * Math.asin(Math.min(1, Math.sqrt(x * x + Math.cos(a[0] * r) * Math.cos(b[0] * r) * y * y))); };
const fits = (l, p) => { const a = ports[l[0]], b = ports[l[1]]; return !!a && !!b && km(a, p) + km(p, b) <= km(a, b) * 1.25 + 250; };
// flown for a big airline and sold under its code: that is the number on the ticket. Which one is not said on the radio for the last two
const FOR = { ENY: ['AA'], JIA: ['AA'], PDT: ['AA'], EDV: ['DL'], GJS: ['UA'], ASH: ['UA'], UCA: ['UA'], RPA: ['AA', 'DL', 'UA'], SKW: ['UA', 'DL', 'AS', 'AA'], JZA: ['AC'], QXE: ['AS'] };
const CARGO = new Set('FDX UPS GTI CKS GEC CLX BOX DHK DHL BCS ABX ATN CAO CKK SQC TAY MPH ABW LCO AIH YZR FIA'.split(' ')), HIRE = new Set('EJA LXJ VJT WUK JSX SRN RCH TIV CNV JES GAJ BPO QQE'.split(' '));
const S = read('scripts/flight_finder_sample.json'), out = {}, add = (k, x) => (out[k] = out[k] || []).push(x);
const usable = [];
for (const [call, la, lo] of S.heard) {
  const m = /^([A-Z]{3})0*(\d{1,4})([A-Z]{0,2})$/.exec(call);
  if (!m) { add('left out: a private plane or no airline name', call); continue; }
  if (CARGO.has(m[1])) { add('left out: cargo', call); continue; }
  if (HIRE.has(m[1])) { add('left out: private hire or military', call); continue; }
  if (m[3]) { add('left out: letters at the end, so the ticket number is not said', call); continue; }
  if (!+m[2]) continue;
  const codes = FOR[m[1]] || (SF.icao[m[1]] ? [SF.icao[m[1]]] : null);
  if (!codes) { add('left out: airline without a two-letter code we know', call); continue; }
  usable.push({ call, code: m[1], codes, n: String(+m[2]), p: [la, lo] });
}
let found = 0, right = 0; const miss = {}, cause = (k, x) => (miss[k] = miss[k] || []).push(x);
for (const u of usable) {
  const hits = u.codes.filter((c) => numbers[c]?.[u.n]);
  if (!hits.length) {
    cause(FOR[u.code] ? 'American partner airline, number not listed' : !numbers[u.codes[0]] ? 'whole airline missing from the lists (no logo)' : +u.n >= 6000 ? 'extra or cargo number (6000 and up)' : 'number not in the lists', u.codes[0] + u.n);
    continue;
  }
  found++;
  const f = hits.map((c) => c + u.n), legs = f.flatMap((x) => SF.ways(SF.trips(numbers[x.slice(0, 2)][u.n])).legs);
  if (legs.some((l) => fits(l, u.p))) right++; else cause('found, but the plane is somewhere else (the number flies another route now)', `${f[0]} ${legs[0].join(' to ')}`);
}
console.log(`\nHeard in the air: ${S.heard.length} names, ${usable.length} of them a number somebody has on a ticket`);
for (const [k, l] of Object.entries(out)) console.log(`  ${k}: ${l.length}${all ? ' ' + l.join(' ') : ''}`);
console.log('Found in our own lists:    ', pc(found, usable.length));
console.log('And on the right route:    ', pc(right, usable.length));
for (const [k, l] of Object.entries(miss).sort((a, b) => b[1].length - a[1].length)) console.log(`  ${k}: ${l.length}, like ${l.slice(0, all ? 999 : 6).join(', ')}`);

// 4. the 40 we also asked the free lookup about: how the page answered before and how it answers now
const was = [0, 0, 0], now = [0, 0, 0];
for (const [f, [a, b, on, how]] of Object.entries(S.lookup)) {
  if (how !== 'random') continue;
  const u = usable.find((x) => x.n === f.slice(2) && (x.codes.includes(f.slice(0, 2)) || SF.icao[x.code] === f.slice(0, 2))); if (!u) continue;
  const f2 = u.codes.find((c) => numbers[c]?.[u.n]) || f.slice(0, 2), legs = SF.ways(SF.trips((numbers[f2] || {})[u.n]), a, b, on).legs;
  for (const [t, l] of [[was, a && b ? [[a, b]] : []], [now, legs]]) { t[0]++; if (l.length) t[1]++; if (l.some((x) => fits(x, u.p))) t[2]++; }
}
console.log(`\nWith the free lookup as well (${now[0]} picked at random): found ${pc(was[1], was[0])} before, ${pc(now[1], now[0])} now; right route ${pc(was[2], was[0])} before, ${pc(now[2], now[0])} now`);
const rest = Object.values(S.lookup).filter((x) => x[3] === 'missing');
console.log(`Numbers not in our lists: the free lookup knew ${pc(rest.filter((x) => x[0]).length, rest.length)}`);
if (found / usable.length < 0.85) bad.push('fewer real flights found than before (85%)');
if (bad.length) { console.log(`\n${bad.length} wrong:\n  ` + bad.slice(0, 20).join('\n  ')); process.exit(1); }
console.log('\nAll good.');
