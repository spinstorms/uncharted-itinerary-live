// Award badge wording and list links (Oliver, 21 Dec 2026: "No. 6 Hotel in the World" didn't say whose list it was,
// and every award should open its list). Same rules as scripts/award_labels.py and the apps (lib/awards.ts).

const LIST_SLUGS = {
  w50: "worlds-50-best-hotels-2026",
  tl100: "travel-leisure-worlds-best-hotels-2026",
  laliste: "laliste-top-1000-hotels-2026",
  michelin3: "michelin-3-keys-2026",
  michelin2: "michelin-2-keys-2026",
  michelin1: "michelin-1-key-2026",
};

export function awardListIdOf(a) {
  const body = String(a?.awardBody || "");
  const label = String(a?.label || "");
  const text = `${body} ${label}`;
  if (/50\s*best/i.test(body) && /No\.\s*\d+\s+in the World/i.test(label)) return "w50";
  if (/travel\s*\+\s*leisure/i.test(body) && /No\.\s*\d+\s+Hotel in the World/i.test(label)) return "tl100";
  if (/la\s*liste/i.test(text)) return "laliste";
  const k = label.match(/([123])\s*michelin\s*key/i);
  if (k && /michelin/i.test(text)) return `michelin${k[1]}`;
  return null;
}

/** "No. 6 · T+L World's Best 2026" / "No. 3 · World's 50 Best Hotels 2026"; other awards keep their label. */
export function awardShortLabel(a) {
  const label = String(a?.label || "").trim();
  const id = awardListIdOf(a);
  if (id !== "tl100" && id !== "w50") return label;
  const year = String(a?.year || "").match(/\d{4}/)?.[0] || label.match(/\((\d{4})\)/)?.[1] || "";
  const n = label.match(/No\.\s*(\d+)/i)?.[1] || "";
  return `No. ${n} · ${id === "tl100" ? "T+L World's Best" : "World's 50 Best Hotels"}${year ? ` ${year}` : ""}`;
}

/** The list page on stayodds.com, or null when the award has no list. */
export function awardListHref(a) {
  const id = awardListIdOf(a);
  if (!id) return null;
  const onSite = /(^|\.)stayodds\.com$|^localhost$|^127\.0\.0\.1$/.test(window.location.hostname);
  return `${onSite ? "" : "https://stayodds.com"}/lists/${LIST_SLUGS[id]}/`;
}

/** Link attributes for an award chip: its list page, else the award's own source page in a new tab. */
export function awardLinkAttrs(a, esc) {
  const href = awardListHref(a);
  if (href) return `href="${esc(href)}" title="${esc(`${a.label}: see the list`)}"`;
  return `href="${esc(a?.sourceUrl || "#")}" target="_blank" rel="noopener noreferrer"`;
}

/** A chip that opens the award's list, or plain text when the award has no list. innerHtml is already escaped. */
export function awardTag(a, cls, innerHtml, esc) {
  const href = awardListHref(a);
  return href
    ? `<a class="${cls}" href="${esc(href)}" title="${esc(`${a.label}: see the list`)}" style="text-decoration:none;">${innerHtml}</a>`
    : `<span class="${cls}">${innerHtml}</span>`;
}
