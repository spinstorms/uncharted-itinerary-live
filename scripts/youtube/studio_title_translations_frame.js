// Paste into one YouTube Studio tab. Opens each video's Languages page in a same-origin iframe and adds the
// title translations from data/youtube-title-translations.json through Studio's own Add language dialog.
(async () => {
  const T = window.__T || (window.__T = await (await fetch('https://raw.githubusercontent.com/spinstorms/uncharted-itinerary-live/9361392/data/youtube-title-translations.json')).json());
  const LN = {'ja':'Japanese','zh-Hans':'Chinese (Simplified)','ko':'Korean','fa':'Persian','id':'Indonesian','de':'German','fr':'French','es':'Spanish','it':'Italian','pt-BR':'Portuguese (Brazil)','ar':'Arabic'};
  const sl = ms => new Promise(r => setTimeout(r, ms));
  const W = async (fn, ms = 8000) => { const t = Date.now(); while (Date.now() - t < ms) { let x; try { x = fn(); } catch (e) {} if (x) return x; await sl(150); } return null; };
  let f = document.getElementById('__ytf');
  if (!f) { f = document.createElement('iframe'); f.id = '__ytf'; f.style.cssText = 'position:fixed;left:0;top:0;width:1500px;height:1000px;z-index:99999;background:#fff;border:0'; document.body.appendChild(f); }
  window.__ytRes = window.__ytRes || {};
  window.__ytRunOne = async vid => {
    const tr = T[vid]; if (!tr) return { err: 'no data' };
    f.src = '/video/' + vid + '/translations';
    const d = () => f.contentDocument;
    const vis = s => [...d().querySelectorAll(s)].filter(e => e.offsetParent);
    const btn = t => vis('ytcp-button, button').find(b => b.innerText.trim() === t);
    await sl(1500);
    const ok = await W(() => d().location.pathname.includes(vid) && btn('Add language'), 20000); if (!ok) return { err: 'page not ready' };
    await W(() => /\d+ translations?|add other languages manually/.test(d().querySelector('main')?.innerText || ''), 15000); await sl(1200);
    const esc = () => (d().activeElement || d().body).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, which: 27, bubbles: true, composed: true }));
    const out = {};
    for (const [l, t] of Object.entries(tr)) {
      const n = LN[l]; const a = btn('Add language'); if (!a) { out[l] = 'no add'; continue; }
      a.click(); let it = await W(() => vis('tp-yt-paper-item').find(e => e.innerText.trim() === n), 3000);
      if (!it) { a.click(); it = await W(() => vis('tp-yt-paper-item').find(e => e.innerText.trim() === n), 5000); }
      if (!it) { esc(); out[l] = 'not in list'; await sl(500); continue; }
      if (it.hasAttribute('disabled') || it.getAttribute('aria-disabled') === 'true') { esc(); await sl(600); if (vis('tp-yt-paper-item').length) { a.click(); await sl(600); } out[l] = 'exists'; continue; }
      it.click();
      const tb = await W(() => vis('[contenteditable=true][aria-label="Title"]')[0]); if (!tb) { out[l] = 'no title box'; continue; }
      tb.focus(); d().execCommand('selectAll'); d().execCommand('insertText', false, t); await sl(300);
      const up = await W(() => { const b = btn('Update'); return b && !b.hasAttribute('disabled') && b.getAttribute('aria-disabled') !== 'true' ? b : null; }, 4000);
      if (!up) { const c = vis('#close-button, [aria-label=Cancel]')[0]; c && c.click(); out[l] = 'update not enabled'; await sl(500); continue; }
      up.click(); const gone = await W(() => !btn('Update'), 8000); await sl(400); out[l] = gone ? 'ok' : 'dialog still open';
    }
    return { ok: Object.values(out).filter(v => v === 'ok').length, ex: Object.values(out).filter(v => v === 'exists').length, bad: Object.entries(out).filter(([k, v]) => v !== 'ok' && v !== 'exists') };
  };
  window.__ytLoop = async ids => { window.__ytBusy = true; for (const id of ids) { if (window.__ytRes[id] && !window.__ytRes[id].err && !window.__ytRes[id].bad?.length) continue; window.__ytCur = id; try { window.__ytRes[id] = await window.__ytRunOne(id); } catch (e) { window.__ytRes[id] = { err: String(e) }; } } window.__ytBusy = false; window.__ytCur = null; };
})();
