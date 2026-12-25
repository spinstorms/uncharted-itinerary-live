/* Higher or Lower, the website's version of the app's game (components/HigherLowerScreen.tsx): same deck rules, same words. */
import { esc, shortHotel, word } from "./stayodds-compare-map.js?v=1";

const BEST = "stayodds_higher_lower_best_v1";
const el = document.getElementById("hlGame");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((r) => setTimeout(r, calm ? Math.min(ms, 500) : ms));
let deck = [], a = null, b = null, streak = 0, best = 0, seen = [], state = "ask", said = "";
try { best = Number(localStorage.getItem(BEST)) || 0; } catch {}

const any = (xs) => xs[Math.floor(Math.random() * xs.length)] || null;
/** Never the same score, not one seen lately, from another country and 2 to 25 points away when there is one. */
function next(cur) {
  const fresh = deck.filter((c) => !seen.includes(c.id) && c.id !== cur?.id);
  const base = fresh.length ? fresh : deck.filter((c) => c.id !== cur?.id);
  if (!cur) return any(base);
  const differ = base.filter((c) => c.score !== cur.score);
  const gap = (c) => Math.abs(c.score - cur.score);
  return any(differ.filter((c) => c.country !== cur.country && gap(c) >= 2 && gap(c) <= 25)) || any(differ.filter((c) => c.country !== cur.country)) || any(differ);
}
function deal(from) {
  a = from || next(null);
  seen = [...seen, a.id].slice(-60);
  b = next(a);
  if (b) seen = [...seen, b.id].slice(-60);
  state = "ask";
  // the photo after this one is ready before it is needed
  const n = b && next(b);
  if (n) new Image().src = n.photo;
}

const card = (h, side) => {
  const hide = side === "b" && state === "ask";
  return `<article class="hl-card${side === "b" && state !== "ask" ? (state === "right" ? " is-right" : " is-wrong") : ""}" data-no-i18n>
    <img class="hl-photo" src="${esc(h.photo)}" alt="" />
    ${h.logo ? `<span class="hl-logo"><img src="${esc(h.logo)}" alt="" /></span>` : ""}
    <div class="hl-foot"><h2>${esc(shortHotel(h.name))}</h2><p>${esc(h.place)}</p>
    ${hide ? `<div class="hl-ask"><span>${esc(word("Higher or lower than {n}%?", { n: a.score }))}</span><div><button type="button" data-go="1">▲ ${esc(word("Higher"))}</button><button type="button" data-go="-1">▼ ${esc(word("Lower"))}</button></div></div>` : `<strong class="hl-score" data-score="${h.score}">${h.score}%</strong>`}</div></article>`;
};
function paint() {
  document.getElementById("hlTitle").textContent = word("Higher or Lower");
  document.getElementById("hlSub").textContent = word("Which hotel do guests and critics love more? Guess higher or lower and see how long your streak lasts.");
  el.innerHTML = `<div class="hl-bar" data-no-i18n><b>${esc(word("Streak {n}", { n: streak }))}</b><span>${esc(word("Best {n}", { n: best }))}</span></div>
    <div class="hl-cards">${card(a, "a")}${b ? card(b, "b") : ""}</div>
    ${state === "over" ? `<div class="hl-over" data-no-i18n><strong>${streak}</strong><span>${esc(word("right in a row"))}</span><em>${esc(said)}</em><p>${esc(word("{b} scores {x}%, {dir} than {a} at {y}%.", { b: shortHotel(b.name), x: b.score, dir: word(b.score > a.score ? "higher" : "lower"), a: shortHotel(a.name), y: a.score }))}</p>
      <div><button type="button" class="btn btn-primary" data-again>${esc(word("Play again"))}</button><button type="button" class="btn btn-outline" data-share>${esc(word("Share"))}</button><a class="btn btn-outline" href="/stayodds/${esc(b.id)}/">${esc(word("See hotel"))}</a></div></div>` : ""}`;
}

async function guess(dir) {
  if (state !== "ask") return;
  const right = dir > 0 ? b.score > a.score : b.score < a.score;
  state = right ? "right" : "wrong";
  if (right) streak++;
  paint();
  const n = el.querySelector(".hl-cards .hl-card:last-child .hl-score");
  if (!calm) {
    const to = b.score, t0 = performance.now();
    await new Promise((done) => {
      const step = (t) => {
        const p = Math.min(1, (t - t0) / 700);
        n.textContent = `${Math.round(to * (1 - (1 - p) ** 3))}%`;
        p < 1 ? requestAnimationFrame(step) : done();
      };
      // a hidden tab never draws a frame: carry on without the count
      setTimeout(() => { n.textContent = `${to}%`; done(); }, 900);
      requestAnimationFrame(step);
    });
  }
  await wait(right ? 900 : 1100);
  if (right) {
    deal(b);
    paint();
    el.querySelector("[data-go]")?.focus({ preventScroll: true });
    return;
  }
  const beat = streak > best;
  if (beat) { best = streak; try { localStorage.setItem(BEST, String(best)); } catch {} }
  said = beat ? word("New best!") : word("Your best: {n}", { n: best });
  state = "over";
  paint();
  el.querySelector("[data-again]")?.focus({ preventScroll: true });
  el.querySelector(".hl-over")?.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

el.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.go) return guess(Number(t.dataset.go));
  if (t.dataset.again != null) { streak = 0; deal(null); paint(); document.getElementById("hlTitle").scrollIntoView({ block: "center" }); return; }
  if (t.dataset.share != null) {
    const text = word("I got {n} in a row on StayOdds Higher or Lower. Can you beat it?", { n: streak }), url = "https://stayodds.com/higher-or-lower/";
    try {
      if (navigator.share) await navigator.share({ text, url });
      else { await navigator.clipboard.writeText(`${text} ${url}`); t.textContent = "✓"; }
    } catch {}
  }
});

fetch("/data/higher-lower.json").then((r) => r.json()).then((rows) => {
  deck = rows.map(([id, name, place, country, score, photo, logo]) => ({ id, name, place, country, score, photo, logo }));
  deal(null);
  paint();
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
}).catch(() => { el.textContent = ""; });
