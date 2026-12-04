// Per-page step for normal page loads (Google now serves an interstitial to fetch()).
// Stored in google.com localStorage 'soStep'; call: eval(localStorage.getItem('soStep'))(ID,NM,mode)
(ID,NM,mode)=>{var STOPW=['hotel','resort','resorts','luxury','collection','boutique','villas','suites','lodge','the'];
var toks=NM=>NM.toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]/g,' ').split(/\s+/).filter(t=>t.length>3&&!STOPW.includes(t));
var box=(a,re)=>{let b=a;for(let i=0;i<7&&b.parentElement;i++){b=b.parentElement;if(re.test(b.textContent||''))break;}return b;};
var X_SITES=[['booking',/booking\.com\/hotel\//],['expedia',/expedia\.[a-z.]+\/.*Hotel/i],['hotels.com',/\/\/([a-z]+\.)?hotels\.com\//i],
 ['holidaycheck',/holidaycheck\.[a-z]+\/hi\//],['cntraveller',/(cntraveller|cntraveler)[a-z]*\.com\//],['telegraph',/telegraph\.co\.uk\/travel\//],
 ['forbes',/forbestravelguide\.com\/hotels\//],['travelandleisure',/travelandleisure\.com\//]];
function parseTA(d,ID,NM){var tk=toks(NM);let hit=null;
 for(var h of d.querySelectorAll('a h3')){var a=h.closest('a');if(!/tripadvisor\.[a-z.]+\/Hotel_Review-/.test(a.href))continue;
  var b=box(a,/\d\.\d\s*\(\d[\d,]*\)/);var m=(b.textContent||'').match(/(\d\.\d)\s*\((\d[\d,]*)\)/);
  var t=h.textContent.toLowerCase().normalize('NFKD');var ok=tk.length?tk.filter(x=>t.includes(x)).length/tk.length:0;
  hit={title:h.textContent.slice(0,90),url:a.href.split('?')[0],r:m&&+m[1],n:m&&+m[2].replace(/,/g,''),match:Math.round(ok*100)/100};break;}
 return hit||{none:true};}
function parseS(d){return [...d.querySelectorAll('a h3')].slice(0,6).map(h=>[h.closest('a').href.split('#')[0].slice(0,200),h.textContent.slice(0,80)]);}
function parseX(d){var out=[];var seen={};
 for(var h of d.querySelectorAll('a h3')){var a=h.closest('a');var s=X_SITES.find(([k,re])=>re.test(a.href));if(!s||seen[s[0]])continue;seen[s[0]]=1;
  var b=box(a,/(\d+(\.\d)?\/10|\d\.\d\s*\(\d|Rating)/);out.push({src:s[0],title:h.textContent.slice(0,100),url:a.href.split('?')[0],txt:(b.textContent||'').replace(/\s+/g,' ').slice(0,420)});}
 return out;}

const d=document;const cap=/unusual traffic|not a robot|recaptcha/i.test(d.body.innerText)||/sorry/.test(location.pathname);const day=new Date().toISOString().slice(0,10);
if(cap)return 'CAPTCHA';const n=d.querySelectorAll('a h3').length;
if(mode==='ta'){const S=JSON.parse(localStorage.getItem('soTA')||'{}');const v={...parseTA(d,ID,NM),nm:NM,checked:day};S[ID]=v;localStorage.setItem('soTA',JSON.stringify(S));return ID+' '+(v.none?'none':v.r+'/'+v.n+' m'+v.match)+' h3:'+n;}
if(mode==='s'){const S=JSON.parse(localStorage.getItem('soS')||'{}');S[ID]=parseS(d);localStorage.setItem('soS',JSON.stringify(S));return ID+' s '+S[ID].length;}
const K=mode==='xb'?'soXB':'soX';const S=JSON.parse(localStorage.getItem(K)||'{}');S[ID]={hits:parseX(d),nm:NM,checked:day};localStorage.setItem(K,JSON.stringify(S));return ID+' '+mode+' '+S[ID].hits.map(h=>h.src).join(',');}
