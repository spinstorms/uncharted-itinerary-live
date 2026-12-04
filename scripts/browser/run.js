(async(ID,CODE)=>{let r;try{r=JSON.parse(await (async()=>{
await new Promise(r=>setTimeout(r,2500));
for(let y=0;y<document.body.scrollHeight&&y<20000;y+=900){window.scrollTo(0,y);await new Promise(r=>setTimeout(r,120));}
await new Promise(r=>setTimeout(r,1200));
const C=new Set(); const add=(u,base)=>{try{if(!u)return; u=u.trim().replace(/^url\(["']?|["']?\)$/g,''); if(!u||u.startsWith('data:')||/\.svg(\?|$)/i.test(u))return; const h=new URL(u,base||location.href).href; C.add(h); if(/\/styles\/[^/]+\/public\//.test(h)) C.add(h.replace(/\/styles\/[^/]+\/public\//,'/').split('?')[0]); if(/-\d{2,4}x\d{2,4}(?=\.(jpe?g|png|webp))/i.test(h)) C.add(h.replace(/-\d{2,4}x\d{2,4}(?=\.(jpe?g|png|webp))/i,''));}catch(e){}};
const best=ss=>{if(!ss)return null;let b=null,bw=0;ss.split(',').forEach(p=>{const [u,w]=p.trim().split(/\s+/);const n=parseInt(w)||1;if(n>=bw){bw=n;b=u}});return b};
const grab=(doc,base,live)=>{doc.querySelectorAll('img').forEach(i=>{add(best(i.getAttribute('srcset')||i.getAttribute('data-srcset')),base);if(live)add(i.currentSrc);['data-src','data-lazy-src','data-bg','data-original','src'].forEach(a=>add(i.getAttribute(a),base))});doc.querySelectorAll('source').forEach(s=>add(best(s.getAttribute('srcset')||s.getAttribute('data-srcset')),base));doc.querySelectorAll('meta[property="og:image"]').forEach(m=>add(m.content,base));doc.querySelectorAll('[style*="background"],[data-bg],[data-background]').forEach(e=>{add(e.getAttribute('data-bg'),base);add(e.getAttribute('data-background'),base);((e.getAttribute('style')||'').match(/url\([^)]+\)/g)||[]).forEach(u=>add(u,base))});};
grab(document,location.href,true);
document.querySelectorAll('*').forEach(e=>{const b=getComputedStyle(e).backgroundImage; if(b&&b!=='none'){(b.match(/url\([^)]+\)/g)||[]).forEach(u=>add(u))}});
const BADU=/logo|icon|sprite|favicon|\/map|badge|award|tripadvisor|avatar|flag|payment|arrow|placeholder|blank|pixel|\.gif|thumb/i;
const chk=u=>new Promise(r=>{const im=new Image();const t=setTimeout(()=>r(null),8000);im.onload=()=>{clearTimeout(t);r({u,w:im.naturalWidth,h:im.naturalHeight})};im.onerror=()=>{clearTimeout(t);r(null)};im.src=u});
const tested=new Set(); const res=[];
const run=async()=>{const cand=[...C].filter(u=>!tested.has(u)&&!BADU.test(u)).slice(0,140); cand.forEach(u=>tested.add(u)); for(let i=0;i<cand.length;i+=12){(await Promise.all(cand.slice(i,i+12).map(chk))).forEach(x=>x&&res.push(x));}};
const pick=()=>{const seen=new Set();return res.filter(x=>{const a=x.w/x.h; const good=(x.w>=1200&&a>=1.2&&a<=2.4)||(x.w>=1600&&a>=0.9&&a<1.2); if(!good)return false; const k=x.u.split('?')[0].replace(/[-_](\d{2,4}x\d{2,4}|scaled)(?=\.)/,'').replace(/^.*\//,''); if(seen.has(k))return false; seen.add(k); return true}).sort((a,b)=>b.w-a.w)};
await run();
if(pick().length<8){const links=[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0]).filter(h=>h.startsWith(location.origin)&&h!==location.href&&/gallery|photo|rooms|suites|villas|accommodation|stay|tented|lodge/i.test(h)))].sort((a,b)=>(/galler|photo/i.test(b)?1:0)-(/galler|photo/i.test(a)?1:0)).slice(0,2);
for(const l of links){try{const h=await (await fetch(l)).text(); grab(new DOMParser().parseFromString(h,'text/html'),l,false);}catch(e){}} await run();}
let P=pick(); if(P.length<4){const seen=new Set(P.map(x=>x.u)); const t2=res.filter(x=>!seen.has(x.u)&&x.w>=1000&&x.w<1200&&x.w/x.h>=1.25&&x.w/x.h<=2.4).sort((a,b)=>b.w-a.w); const k2=new Set(); P=P.concat(t2.filter(x=>{const k=x.u.split('?')[0].replace(/^.*\//,''); if(k2.has(k))return false; k2.add(k); return true}));}
return JSON.stringify({id:ID,loc:location.href,p:P.slice(0,12).map(x=>[x.u,x.w,x.h])})

})())}catch(e){r={id:ID,err:String(e).slice(0,80)}}
let W={a:[]};try{if(window.name.startsWith('SO:'))W=JSON.parse(window.name.slice(3))}catch(e){}
if(Array.isArray(W))W={a:W};W.a=W.a||[];W.a.push(r);if(CODE)W.c=CODE;window.name='SO:'+JSON.stringify(W);return r.id+' '+(r.p?r.p.length:r.err)+' (total '+W.a.length+')'})