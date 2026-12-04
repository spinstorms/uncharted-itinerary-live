# Tripadvisor ratings via Oliver's browser (no Tripadvisor API)

How it works: one normal Google search per hotel ("<name> <town> tripadvisor") in the built-in browser, 20–30 s apart.
A small function kept in google.com localStorage (`soTAfn`, source below) reads the first Tripadvisor Hotel_Review
result: its URL, rating and review count from Google's result line ("4.7(249)"). Results pile up in localStorage `soTA`.

1. `python3 make_batch.py START END` → browser_batch actions for hotels START..END-1 of `ta-todo.json` (2 per call).
2. After ~24 hotels, dump: run `'TASTART'+localStorage.getItem('soTA')+'TAEND'+' '.repeat(110000)` in the Google tab
   (the long result is saved to a file), then `python3 dump2json.py /tmp/batch.json`.
3. `python3 ingest.py /tmp/batch.json [force_id,...]` adds matches to data/tripadvisor.json (name check, >=20 reviews,
   skips partial counts for very big hotels), `python3 tally.py`, commit, run publish-stayodds.yml, clear `soTA`.
Check titles by eye: drop clear wrong-property hits (e.g. Courtyard Chiang Mai -> Chiang Mai Marriott).

soTAfn source:
(ID,NM)=>{const toks=NM.toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]/g,' ').split(/\s+/).filter(t=>t.length>3&&!['hotel','resort','resorts','luxury','collection','boutique','villas','suites','lodge','the'].includes(t)); const cap=/unusual traffic|not a robot|recaptcha/i.test(document.body.innerText)||/sorry/.test(location.pathname); let hit=null; for(const h of document.querySelectorAll('a h3')){const a=h.closest('a'); if(!/tripadvisor\.[a-z.]+\/Hotel_Review-/.test(a.href)) continue; let box=a; for(let i=0;i<6&&box.parentElement;i++){box=box.parentElement; if(/\(\d[\d,]*\)/.test(box.innerText))break;} const m=(box.innerText||'').match(/(\d\.\d)\s*\((\d[\d,]*)\)/); const t=h.innerText.toLowerCase().normalize('NFKD'); const ok=toks.length?toks.filter(x=>t.includes(x)).length/toks.length:0; hit={title:h.innerText.slice(0,90),url:a.href.split('?')[0],r:m&&+m[1],n:m&&+m[2].replace(/,/g,''),match:Math.round(ok*100)/100}; break;} const S=JSON.parse(localStorage.getItem('soTA')||'{}'); if(!cap) S[ID]={...(hit||{none:true}),nm:NM,checked:new Date().toISOString().slice(0,10)}; localStorage.setItem('soTA',JSON.stringify(S)); return JSON.stringify({id:ID,cap,r:hit&&hit.r,n:hit&&hit.n,m:hit&&hit.match,total:Object.keys(S).length})}

## Update 4 Dec 2026 (04:00): queue + background runner, then back to page loads
- `queue.json` = interleaved work list `[id, name, query, mode]` (mode `ta` Tripadvisor, `x` "<name> <town> reviews",
  `xb` "<name> <town> booking.com", `s` official-site search for thin photo galleries).
- `runner.js` (background same-origin fetch, 22-32 s apart) worked for ~30 searches, then Google started returning a
  JS-redirect interstitial to fetch() (no CAPTCHA). Do NOT use the fetch runner again.
- Current method: normal page loads. `pagestep.js` source lives in google.com localStorage `soStep`;
  `python3 make_batch2.py START END` makes the browser_batch (2 searches per call, ~20 s apart).
- `xparse.js` (`soXc()`) compacts soX/soXB into rows; `/tmp/so/x_in.py`-style ingest writes data/browser-extra-sources.json.
