// Pictures of every finding on stayodds.com/insights, for the connector's get_insight_card. Run by
// .github/workflows/mcp-connector-data.yml in the free GitHub Actions browser.
//   node scripts/mcp_insight_cards.mjs <out folder> [old manifest.json] [only ids,comma separated]
// It opens the live page and uses the page's own Share card (assets/stayodds-insights-share.js):
//   full                     the picture the Share button makes, as it is
//   4x5, 1x1, 9x16, 16x9     the same card, set out to fill that shape: the same words, numbers and colours, with only as many
//                            rows as can be read at that size
// A finding whose numbers have not changed keeps its pictures. Needs puppeteer-core and CHROME (path to Chrome).
import fs from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";
import { BY_MONTH, finding, MONTHS, nextMonth, readPage, SECTIONS } from "../supabase/functions/stayodds-mcp/insights.js";

const SITE = "https://stayodds.com", LOOK = 1; // raise LOOK when the pictures should all be made again
const [out, oldFile, only] = process.argv.slice(2);
const SHAPES = { "4x5": [1080, 1350, [540, 600, 660, 740]], "1x1": [1080, 1080, [540, 600, 660, 720, 780, 840]], "9x16": [1080, 1920, [540, 600]], "16x9": [1920, 1080, [960, 1060, 1160, 1280]] };
fs.mkdirSync(out, { recursive: true });
const old = oldFile && fs.existsSync(oldFile) ? JSON.parse(fs.readFileSync(oldFile, "utf8")) : { cards: {} };

const html = await (await fetch(`${SITE}/insights/`, { cache: "no-store" })).text();
const page = readPage(html), month = nextMonth();
const value = (await (await fetch(`${SITE}/insights/brands/index.json`)).json()).value;
const manifest = { made: new Date().toISOString(), pageUpdated: page.updated, look: LOOK, cards: {} };

const browser = await puppeteer.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox"] });
const tab = await browser.newPage();
await tab.setRequestInterception(true);
tab.on("request", async (r) => {
  if (!/\/assets\/stayodds-insights-share\.js/.test(r.url())) return r.continue();
  let js = await (await fetch(r.url())).text();
  // the page's own code, with its card width and its card maker within reach
  const was = js;
  js = js.replace("var WIDE = 540, SCALE = 2", "var SCALE = 2; var UNUSED = 0").replace(/\bWIDE\b/g, "(window.__wide || 540)").replace("window.soInsightImage = makeImage;", "window.soInsightImage = makeImage; window.__build = buildCard;");
  if (js === was || !js.includes("window.__build = buildCard")) throw new Error("the Share card code has changed shape");
  r.respond({ contentType: "text/javascript", body: js });
});
await tab.setViewport({ width: 1280, height: 1400 });
await tab.goto(`${SITE}/insights/`, { waitUntil: "networkidle2", timeout: 90000 });
await tab.waitForFunction(() => window.__build && document.getElementById("brand-value"), { timeout: 30000 });
await tab.evaluate((m) => ["yiMonths", "yiSwimMonths"].forEach((id) => document.querySelector(`#${id} button[data-m="${m}"]`)?.click()), month);

/** in the page: build the card at one width, then take rows away from the bottom until it fits */
const fit = async ([id, wide, high, last, monthName]) => {
  const sec = [...document.querySelectorAll("section.panel")].find((s) => s.getAttribute("aria-labelledby") === id || s.querySelector(`#${CSS.escape(id)}.eyebrow`));
  document.querySelector(".gi .wrap").dataset.tab = sec.dataset.t || "guests";
  document.querySelectorAll(".so-share-shot").forEach((c) => c.remove());
  window.__wide = wide;
  const card = await window.__build(sec);
  if (monthName) card.querySelectorAll(".eyebrow").forEach((e) => (e.textContent = `${e.textContent.replace(/ EACH MONTH$/, "")} IN ${monthName.toUpperCase()}`));
  const body = card.querySelector(".panel"), charts = [...body.querySelectorAll(".chart[id]")].filter((c) => window.giCharts?.[c.id]);
  const like = (n) => n.tagName + (n.classList[0] || "");
  const lists = () => [...body.querySelectorAll("div,ol,ul")].filter((l) => {
    if (l.closest("svg") || l.closest(".chart") || l.closest(".yi-swap") || l.matches(".yi-strip,.gi-brandstrip,.yi-row *") || l.children.length < 2) return false;
    const k = [...l.children].filter((c) => c.offsetHeight >= 34);
    return k.length === l.children.length && k.every((c) => like(c) === like(k[0])) && (new Set(k.map((c) => c.offsetTop)).size > 1 || k[0].matches(".idea,.pt,a,.yi-swap,li"));
  });
  const tall = () => card.offsetHeight > high;
  if (wide > high) { // a wide picture: the words on the left, the finding on the right
    const left = document.createElement("div"), right = document.createElement("div");
    // their looks come from being straight inside the panel: written on them before they move
    body.querySelectorAll(":scope > .eyebrow, :scope > h2, :scope > .sub").forEach((e) => {
      const cs = getComputedStyle(e);
      ["display", "background-color", "border-radius", "color", "padding", "margin", "font-size", "line-height", "font-weight"].forEach((k) => e.style.setProperty(k, cs.getPropertyValue(k), "important"));
    });
    [...body.children].forEach((c) => (c.matches(".gi-brandstrip,.eyebrow,h2,.sub") && !right.children.length ? left : right).appendChild(c));
    body.append(left, right);
    body.style.setProperty("display", "grid", "important");
    body.style.setProperty("grid-template-columns", "minmax(0,36fr) minmax(0,64fr)", "important");
    body.style.gap = "28px";
    body.style.alignItems = "center";
    charts.forEach((c) => window.giCharts[c.id](c, Math.floor(c.clientWidth), 8));
  }
  let rows = 8;
  // the lists under a chart go first: the chart is the finding
  if (charts.length && tall()) lists().forEach((l) => l.remove());
  const least = charts[0]?.id === "tiers" ? 6 : wide === high ? 4 : 5; // awards: the row with no award is the comparison
  while (tall() && charts.length && rows > least && charts[0].id !== "scatter") charts.forEach((c) => window.giCharts[c.id](c, Math.floor(c.clientWidth), rows - 1)), rows--;
  const dots = body.querySelector("#scatter svg");
  if (dots && tall()) dots.style.height = Math.max(200, dots.getBoundingClientRect().height - (card.offsetHeight - high)) + "px";
  const range = body.querySelector("#yiRange");
  while (tall() && range) {
    const groups = [[], []];
    let g = -1;
    [...range.children].forEach((c) => (c.classList.contains("yi-row") ? groups[g].push(c) : g++));
    const longer = groups[0].length > groups[1].length ? groups[0] : groups[1]; // as many of each kind
    if (longer.length <= 1) break;
    longer.pop().remove();
  }
  for (let l; !range && tall() && (l = lists().filter((x) => !x.parentElement.closest(".yi-row")).sort((a, b) => b.offsetHeight - a.offsetHeight)[0]); ) {
    const n = l.children.length, across = [...l.children].filter((c) => c.offsetTop === l.children[0].offsetTop).length;
    const floor = l.children[0].matches(".mod") ? 3 : l.children[0].matches(".pt,.idea,.yi-swap") ? 1 : Math.max(last ? 2 : 3, across);
    if (n <= floor) break;
    for (let i = 0; i < (n % across || across) && l.children.length > floor; i++) l.lastElementChild.remove();
  }
  if (tall()) body.querySelectorAll(".gi-brandstrip").forEach((n) => n.remove());
  if (tall()) [...body.querySelectorAll("p.sub")].slice(1).forEach((n) => n.remove());
  if (tall() && !last) { card.remove(); return null; }
  const over = card.offsetHeight / high;
  if (!tall()) { // any room left goes evenly above and below
    card.style.height = high + "px"; card.style.display = "flex"; card.style.flexDirection = "column"; card.style.justifyContent = "center";
    [...card.children].forEach((c) => (c.style.flex = "none"));
  }
  card.style.left = "0"; card.style.zIndex = "2147483647";
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  return { h: card.offsetHeight, over, bg: getComputedStyle(card).backgroundColor };
};

let kept = 0, made = 0;
for (const id of Object.keys(SECTIONS)) {
  if (only && !only.split(",").includes(id)) continue;
  const f = await finding(id, page, value, month);
  if (!f) continue;
  const was = old.cards[id];
  if (was && old.look === LOOK && was.print === f.print) {
    manifest.cards[id] = was;
    kept++;
    continue;
  }
  const sizes = {};
  const uri = await tab.evaluate(async (id) => {
    window.__wide = 540;
    const sec = [...document.querySelectorAll("section.panel")].find((s) => s.getAttribute("aria-labelledby") === id || s.querySelector(`#${CSS.escape(id)}.eyebrow`));
    document.querySelector(".gi .wrap").dataset.tab = sec.dataset.t || "guests";
    const bm = await createImageBitmap(await window.soInsightImage(sec)), c = document.createElement("canvas");
    c.width = bm.width; c.height = bm.height; c.getContext("2d").drawImage(bm, 0, 0);
    return [c.toDataURL("image/jpeg", 0.92), bm.width, bm.height];
  }, id);
  fs.writeFileSync(path.join(out, `${id}-full.jpg`), Buffer.from(uri[0].split(",")[1], "base64"));
  sizes.full = [uri[1], uri[2]];
  for (const [name, [W, H, widths]] of Object.entries(SHAPES)) {
    for (const wide of widths) {
      const high = (wide * H) / W, last = wide === widths.at(-1);
      await tab.setViewport({ width: 1280, height: 1400, deviceScaleFactor: W / wide });
      const r = await tab.evaluate(fit, [id, wide, high, last, BY_MONTH.has(id) ? MONTHS[month] : null]);
      if (!r) continue;
      const file = path.join(out, `${id}-${name}.jpg`);
      if (r.over > 1.001) throw new Error(`${id} ${name} does not fit (${r.over.toFixed(2)})`);
      await tab.screenshot({ path: file, type: "jpeg", quality: 92, clip: { x: 0, y: 0, width: wide, height: high } });
      sizes[name] = [W, H];
      break;
    }
  }
  await tab.evaluate(() => document.querySelectorAll(".so-share-shot").forEach((c) => c.remove()));
  manifest.cards[id] = { print: f.print, month: f.month, made: manifest.made, pageUpdated: page.updated, sizes };
  made++;
  console.log(id, Object.keys(sizes).join(" "));
}
await browser.close();
fs.writeFileSync(path.join(out, "manifest.json"), JSON.stringify(manifest));
console.log(`${made} findings drawn, ${kept} unchanged`);
