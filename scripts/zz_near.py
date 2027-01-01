import json,os,sys,time,re,math,collections as C,urllib.request,urllib.error,urllib.parse,unicodedata,difflib
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'scripts')
from price_keepup import feed_ids,load
from live_rate_policy import blocked_ids
K=os.environ['NUITEE_API_KEY'];H={"X-API-Key":K,"Accept":"application/json"}
bad=C.Counter()
def get(path,q):
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.liteapi.travel/v3.0'+path+'?'+urllib.parse.urlencode(q),headers=H),timeout=60) as r: return json.load(r).get('data') or []
        except urllib.error.HTTPError as e:
            bad[e.code]+=1
            if e.code not in(429,500,502,503,504): return []
        except Exception as e: bad[type(e).__name__]+=1
        time.sleep(2*(a+1))
    bad['gave up']+=1;return []
def norm(s): return re.sub(r'\s+',' ',re.sub(r'[^a-z0-9 ]+',' ',unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower().replace("'",''))).strip()
STOP=set('the a hotel hotels resort resorts and at by of spa collection autograph luxury de la le el du a member'.split())
words=lambda s:{w for w in norm(s).split() if w not in STOP}
CC={c['name']:c['code'] for c in get('/data/countries',{})}
CC.update({'United Arab Emirates':'AE','UAE':'AE','UK':'GB','United Kingdom':'GB','USA':'US','United States':'US','Turkey':'TR','Czech Republic':'CZ','Czechia':'CZ','Saint Lucia':'LC','St. Lucia':'LC','Turks & Caicos':'TC','Turks and Caicos Islands':'TC','St. Barths':'BL','St Barths':'BL','Saint Barthélemy':'BL','South Korea':'KR','Vietnam':'VN','Laos':'LA','Tanzania':'TZ','Russia':'RU','Macau':'MO','Hong Kong':'HK','The Bahamas':'BS','Bahamas':'BS','Curaçao':'CW','Ivory Coast':'CI'})
fix=load('property-corrections.json')['properties'];ck=load('price-checks.json')['hotels'];pos=load('hotel-position-fixes.json') if os.path.exists('data/hotel-position-fixes.json') else {}
ids=feed_ids();linked={s:n for n,l in ids.items() for s in l}
SEEN=set(json.load(open('scripts/zz_seen.json')))
todo=[p for p in load('app-tables.json')['properties'] if p['id'] in linked and p['id'] not in SEEN and len(ck.get(p['id'],{}))<42]
print(len(todo),'hotels to look for',len(CC),'countries',flush=True)
def km(a,b,c,d):
    a,b,c,d=map(math.radians,(a,b,c,d));return 6371*2*math.asin(math.sqrt(math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2))
def one(p):
    q=fix.get(p['id'],{});la,ln=q.get('lat',p.get('lat')),q.get('lng',p.get('lng'));name=q.get('name') or p['name'];w=words(name);rows={}
    if la is not None and ln is not None:
        for r in get('/data/hotels',{'latitude':la,'longitude':ln,'radius':3000,'limit':1000}): rows[r['id']]=r
    near=len(rows)
    cc=CC.get(p.get('country'))
    if cc:
        for r in get('/data/hotels',{'hotelName':name,'countryCode':cc,'limit':20}): rows.setdefault(r['id'],r)
    out=[]
    for r in rows.values():
        v=words(r.get('name'));common=len(w&v)/max(1,len(w|v));s=difflib.SequenceMatcher(None,norm(name),norm(r.get('name'))).ratio()
        d=km(float(la),float(ln),r['latitude'],r['longitude']) if la is not None and r.get('latitude') is not None else None
        if common>=.3 or s>=.55 or (d is not None and d<.12): out.append([r['id'],r.get('name'),r.get('address'),r.get('city'),None if d is None else round(d,2),round(common,2),round(s,2),r.get('stars'),r.get('reviewCount'),r.get('deletedAt')])
    out.sort(key=lambda x:(-x[5]-x[6],x[4] or 0))
    return p['id'],dict(name=name,city=p.get('city'),country=p.get('country'),lat=la,lng=ln,linked=linked.get(p['id']),blocked=p['id'] in blocked_ids(),near=near,cand=out[:12])
t0=time.time()
with ThreadPoolExecutor(2) as ex: R=dict(ex.map(one,todo))
json.dump(R,open('feed.json','w'),ensure_ascii=False);print('done',len(R),'in',round(time.time()-t0),'s; problems',dict(bad),'nothing near',sum(r['near']==0 for r in R.values()),'no candidate',sum(not r['cand'] for r in R.values()))
