// Slow background runner for Oliver's built-in browser (google.com tab).
// One Google search page every 22-32 s via same-origin fetch, parsed with DOMParser.
// Pauses 35 min on any CAPTCHA / "unusual traffic" page (never tries to solve it).
// Load:  eval(await (await fetch(RAW+'scripts/browser/ta/runner.js')).text()); await soStart(RAW+'scripts/browser/ta/queue.json')
// Items: [id, name, query, mode]  mode 's' -> soS (top 6 result links, for finding official sites); 'xb' like 'x' but stored in soXB  mode 'ta' -> localStorage soTA (Tripadvisor line, same shape as soTAfn)
//                                 mode 'x'  -> localStorage soX  (Booking/Expedia/Hotels.com/HolidayCheck/critic results)
(function(){
const STOPW=['hotel','resort','resorts','luxury','collection','boutique','villas','suites','lodge','the'];
const toks=NM=>NM.toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]/g,' ').split(/\s+/).filter(t=>t.length>3&&!STOPW.includes(t));
const box=(a,re)=>{let b=a;for(let i=0;i<7&&b.parentElement;i++){b=b.parentElement;if(re.test(b.textContent||''))break;}return b;};
const X_SITES=[['booking',/booking\.com\/hotel\//],['expedia',/expedia\.[a-z.]+\/.*Hotel/i],['hotels.com',/\/\/([a-z]+\.)?hotels\.com\//i],
 ['holidaycheck',/holidaycheck\.[a-z]+\/hi\//],['cntraveller',/(cntraveller|cntraveler)[a-z]*\.com\//],['telegraph',/telegraph\.co\.uk\/travel\//],
 ['forbes',/forbestravelguide\.com\/hotels\//],['travelandleisure',/travelandleisure\.com\//]];
function parseTA(d,ID,NM){const tk=toks(NM);let hit=null;
 for(const h of d.querySelectorAll('a h3')){const a=h.closest('a');if(!/tripadvisor\.[a-z.]+\/Hotel_Review-/.test(a.href))continue;
  const b=box(a,/\d\.\d\s*\(\d[\d,]*\)/);const m=(b.textContent||'').match(/(\d\.\d)\s*\((\d[\d,]*)\)/);
  const t=h.textContent.toLowerCase().normalize('NFKD');const ok=tk.length?tk.filter(x=>t.includes(x)).length/tk.length:0;
  hit={title:h.textContent.slice(0,90),url:a.href.split('?')[0],r:m&&+m[1],n:m&&+m[2].replace(/,/g,''),match:Math.round(ok*100)/100};break;}
 return hit||{none:true};}
function parseS(d){return [...d.querySelectorAll('a h3')].slice(0,6).map(h=>[h.closest('a').href.split('#')[0].slice(0,200),h.textContent.slice(0,80)]);}
function parseX(d){const out=[];const seen={};
 for(const h of d.querySelectorAll('a h3')){const a=h.closest('a');const s=X_SITES.find(([k,re])=>re.test(a.href));if(!s||seen[s[0]])continue;seen[s[0]]=1;
  const b=box(a,/(\d+(\.\d)?\/10|\d\.\d\s*\(\d|Rating)/);out.push({src:s[0],title:h.textContent.slice(0,100),url:a.href.split('?')[0],txt:(b.textContent||'').replace(/\s+/g,' ').slice(0,420)});}
 return out;}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
window.soStatus=s=>{localStorage.setItem('soStatus',new Date().toISOString().slice(11,19)+' '+s);};
window.soStart=async function(qurl){window.soStop=false;if(qurl){const Q=await (await fetch(qurl+'?t='+Date.now())).json();localStorage.setItem('soQ',JSON.stringify(Q));localStorage.setItem('soQi','0');}
 if(window.soRunning)return 'already running';window.soRunning=true;
 try{while(!window.soStop){const Q=JSON.parse(localStorage.getItem('soQ')||'[]');let i=+(localStorage.getItem('soQi')||0);if(i>=Q.length){soStatus('done '+i);break;}
  const [ID,NM,q,mode]=Q[i];let r,txt;
  try{r=await fetch('/search?hl=en&q='+encodeURIComponent(q));txt=await r.text();}catch(e){soStatus('fetch error '+e);await sleep(120000);continue;}
  if(r.status!==200||/\/sorry\//.test(r.url)||/unusual traffic|not a robot|recaptcha/i.test(txt.slice(0,200000))){soStatus('CAPTCHA/'+r.status+' pause 35m at '+i);await sleep(35*60000);continue;}
  const d=new DOMParser().parseFromString(txt,'text/html');const day=new Date().toISOString().slice(0,10);
  if((mode||'ta')==='ta'){const S=JSON.parse(localStorage.getItem('soTA')||'{}');S[ID]={...parseTA(d,ID,NM),nm:NM,checked:day};localStorage.setItem('soTA',JSON.stringify(S));}
  else if(mode==='s'){const S=JSON.parse(localStorage.getItem('soS')||'{}');S[ID]=parseS(d);localStorage.setItem('soS',JSON.stringify(S));}
  else{const K=mode==='xb'?'soXB':'soX';const S=JSON.parse(localStorage.getItem(K)||'{}');S[ID]={hits:parseX(d),nm:NM,checked:day};localStorage.setItem(K,JSON.stringify(S));}
  localStorage.setItem('soQi',String(i+1));soStatus('ok '+(i+1)+'/'+Q.length+' '+ID);
  await sleep(22000+Math.random()*10000);}
 }finally{window.soRunning=false;}};
})();
