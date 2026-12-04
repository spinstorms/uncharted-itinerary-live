// Compacts localStorage soX/soXB (raw Google result snippets) into rows:
// [id, source, score, scale, reviews, byline, url, nameMatch]
// Load in the google.com tab: eval(await (await fetch(RAW+'scripts/browser/ta/xparse.js')).text()); soXc()
window.soXc=function(keys){
 const STOPW=['hotel','resort','resorts','luxury','collection','boutique','villas','suites','lodge','the','spa','and'];
 const toks=NM=>NM.toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]/g,' ').split(/\s+/).filter(t=>t.length>3&&!STOPW.includes(t));
 const host=u=>{try{return new URL(u).hostname}catch(e){return ''}};
 const out=[];const seen={};
 for(const K of ['soX','soXB']){const S=JSON.parse(localStorage.getItem(K)||'{}');
  for(const [id,v] of Object.entries(S)){if(keys&&!keys.includes(id))continue;const tk=toks(v.nm||'');
   for(const h of v.hits||[]){const H=host(h.url);let src=h.src;
    if(src==='hotels.com'&&!/(^|\.)hotels\.com$/.test(H))continue;
    if(src==='booking'&&!/(^|\.)booking\.com$/.test(H))continue;
    const key=id+'|'+src;if(seen[key])continue;
    const t=h.txt||'';const tl=(h.title+' '+decodeURIComponent(h.url)).toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]/g,' ');
    const nm=tk.length?Math.round(100*tk.filter(x=>tl.includes(x)).length/tk.length)/100:0;
    let score=null,scale=null,n=null,by=null,m;
    if(src==='booking'||src==='expedia'||src==='hotels.com'){
     if((m=t.match(/(\d+(?:\.\d)?)\/10\s*\((\d[\d,]*)\)/))){score=+m[1];scale=10;n=+m[2].replace(/,/g,'')}
     else if((m=t.match(/Rated:?\s*\w+(?:\s\w+)?\s(\d+(?:\.\d)?),\s*based on (\d[\d,]*) reviews/i))){score=+m[1];scale=10;n=+m[2].replace(/,/g,'')}
     else if((m=t.match(/(\d+(?:\.\d)?)\/10\b/))){score=+m[1];scale=10}
     else if((m=t.match(/Reviews?\s+(\d+(?:\.\d)?)\s+(Exceptional|Wonderful|Excellent|Very good|Good|Superb|Fabulous)/i))){score=+m[1];scale=10}
     if((m=t.match(/(\d[\d,]*)\s+(?:verified\s+)?reviews/i))&&!n)n=+m[1].replace(/,/g,'');}
    else if(src==='holidaycheck'){if((m=t.match(/(\d[.,]\d)\s*\/\s*6/))){score=+m[1].replace(',','.');scale=6}if((m=t.match(/(\d[\d.]*)\s+(?:Bewertungen|reviews)/i)))n=+m[1].replace(/\./g,'');}
    else if(src==='telegraph'){if((m=t.match(/(\d+)\/10\s*·\s*Review by ([^·‎\n]+?)\s*(?:·|‎|$)/))){score=+m[1];scale=10;by=m[2].trim()}
     else if((m=t.match(/(\d+) out of 10 Telegraph expert rating/))){score=+m[1];scale=10}}
    else if(src==='forbes'){if((m=t.match(/(Five|Four|Three)[- ]Star/i))){score={five:5,four:4,three:3}[m[1].toLowerCase()];scale=5}else if(/Recommended/i.test(t)){score='Recommended'}}
    if((m=t.match(/Review by ([A-Z][^·‎\n]{2,40}?)\s*(?:·|‎|$)/))&&!by)by=m[1].trim();
    if((m=t.match(/(\d+(?:\.\d)?)\/(10|5)\s*·\s*Review by/))&&score==null){score=+m[1];scale=+m[2]}
    seen[key]=1;out.push([id,src,score,scale,n,by,h.url,nm]);}}}
 return out;};
