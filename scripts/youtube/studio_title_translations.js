// Run inside a YouTube Studio /video/<id>/translations page (full page load per video).
// Adds the title translations from data/youtube-title-translations.json through Studio's own Add language dialog.
window.__ytRun = async (vid, T) => {
  const sl = ms => new Promise(r => setTimeout(r, ms));
  const W = async (fn, ms = 8000) => { const t = Date.now(); while (Date.now() - t < ms) { const x = fn(); if (x) return x; await sl(150); } return null; };
  const LN = {'ja':'Japanese','zh-Hans':'Chinese (Simplified)','ko':'Korean','fa':'Persian','id':'Indonesian','de':'German','fr':'French','es':'Spanish','it':'Italian','pt-BR':'Portuguese (Brazil)','ar':'Arabic'};
  const vis = s => [...document.querySelectorAll(s)].filter(e => e.offsetParent);
  const btn = t => vis('ytcp-button, button').find(b => b.innerText.trim() === t);
  const fill = async title => {
    const tb = await W(() => vis('[contenteditable=true][aria-label="Title"]')[0]); if (!tb) return 'no title box';
    tb.focus(); document.execCommand('selectAll'); document.execCommand('insertText', false, title); await sl(300);
    const up = await W(() => { const b = btn('Update'); return b && !b.hasAttribute('disabled') && b.getAttribute('aria-disabled') !== 'true' ? b : null; }, 4000);
    if (!up) { const c = vis('#close-button, [aria-label=Cancel]')[0]; c && c.click(); return 'update not enabled'; }
    up.click(); const gone = await W(() => !btn('Update'), 8000); await sl(400); return gone ? 'ok' : 'dialog still open';
  };
  const tr = T[vid]; if (!tr) return { vid, err: 'no data' };
  const ok = await W(() => location.pathname.includes(vid) && btn('Add language'), 15000); if (!ok) return { vid, err: 'page not ready' };
  await sl(1500);
  const existing = new Set(vis('*').filter(e => e.children.length === 0).map(e => (e.innerText || '').trim()).filter(t => Object.values(LN).includes(t)));
  const out = {};
  for (const [l, t] of Object.entries(tr)) {
    const n = LN[l]; if (existing.has(n)) { out[l] = 'exists'; continue; }
    const a = btn('Add language'); if (!a) { out[l] = 'no add'; continue; } a.click();
    const it = await W(() => vis('tp-yt-paper-item').find(e => e.innerText.trim() === n), 4000);
    if (!it) { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', keyCode: 27, bubbles: true })); out[l] = 'not in list'; continue; }
    it.click(); try { out[l] = await fill(t); } catch (e) { out[l] = 'err ' + e; }
  }
  window.__ytLast = { vid, ok: Object.values(out).filter(v => v === 'ok').length, ex: Object.values(out).filter(v => v === 'exists').length, bad: Object.entries(out).filter(([k, v]) => v !== 'ok' && v !== 'exists') };
  return window.__ytLast;
};
