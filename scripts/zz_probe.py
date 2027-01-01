import json,os,random,sys,time,collections as C,urllib.request,urllib.error,urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'scripts')
from price_keepup import feed_ids,load
K=os.environ['NUITEE_API_KEY'];H={"X-API-Key":K,"Content-Type":"application/json","Accept":"application/json"}
errs=C.Counter();samples={}
def post(b,path='/hotels/rates'):
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.liteapi.travel/v3.0'+path,data=json.dumps(b).encode(),headers=H),timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            t=e.read().decode()[:200];errs[e.code]+=1;samples.setdefault(e.code,t)
            if e.code not in(429,500,502,503,504): return {"err":t}
            time.sleep(2*(a+1))
        except Exception as e: errs[type(e).__name__]+=1;time.sleep(2)
    return {"err":"gave up"}
def ask(ids,ci,co,size,**kw):
    t0=time.time();out={};notes=C.Counter()
    def one(b):
        d=post({"hotelIds":b,"checkin":ci,"checkout":co,"currency":"GBP","guestNationality":"GB","occupancies":[{"adults":2}],**kw});return d
    bs=[ids[i:i+size] for i in range(0,len(ids),size)]
    with ThreadPoolExecutor(3) as ex:
        for d in ex.map(one,bs):
            if d.get('err') or d.get('error'): notes[str(d.get('err') or d.get('error'))[:150]]+=1
            for r in d.get('data') or []:
                v=[float(x['offerRetailRate']['amount']) for x in r.get('roomTypes') or [] if (x.get('offerRetailRate') or {}).get('amount')]
                if v: out[r['hotelId']]=min(v)
                else: notes['row without offer']+=1
    print(f"  {ci} size {size} {kw}: {len(out)}/{len(ids)} in {time.time()-t0:.0f}s of {len(bs)} requests {dict(notes)}",flush=True);return out
ids=feed_ids();ck=load('price-checks.json')['hotels'];snap=load('price-snapshots.json')['prices'];base=load('price-year-base.json')['hotels']
random.seed(9)
def n(nid): return max(len(ck.get(s,{})) for s in ids[nid])
few=sorted(i for i in ids if 0<n(i)<20);mid=sorted(i for i in ids if 20<=n(i)<40);none=sorted(i for i in ids if n(i)==0)
added=[x['nuitee_hotel_id'] for x in load('added-hotels.json')['properties'] if x.get('nuitee_hotel_id') in ids]
G={'added':added,'few':random.sample(few,105),'mid':random.sample(mid,105),'none':random.sample(none,210)}
res={}
def workers(k):
    global ThreadPoolExecutor
    import concurrent.futures as f;ThreadPoolExecutor=(lambda n:f.ThreadPoolExecutor(k))
def minr(ids,ci,co):
    t0=time.time();out={};notes=C.Counter()
    for i in range(0,len(ids),35):
        d=post({"hotelIds":ids[i:i+35],"checkin":ci,"checkout":co,"currency":"GBP","guestNationality":"GB","occupancies":[{"adults":2}],"timeout":25},'/hotels/min-rates')
        if d.get('err') or d.get('error'): notes[str(d)[:150]]+=1
        for r in d.get('data') or []: out[r['hotelId']]=r.get('price')
    print(f"  {ci} min-rates {len(out)}/{len(ids)} {time.time()-t0:.0f}s {dict(notes)}",flush=True);return out
for g,l in G.items():
    print(g,len(l))
    for ci,co in(('2027-05-12','2027-05-14'),('2027-10-06','2027-10-08')):
        V={}
        workers(1)
        V['d1']=ask(l,ci,co,35);V['d2']=ask(l,ci,co,35);V['d3']=ask(l,ci,co,35)
        V['m1']=ask(l,ci,co,35,timeout=25,maxRatesPerHotel=1);V['m2']=ask(l,ci,co,35,timeout=25,maxRatesPerHotel=1)
        V['c1']=ask(l,ci,co,len(l),timeout=25,maxRatesPerHotel=5);V['min']=minr(l,ci,co)
        V['t1']=ask(l,ci,co,35,timeout=25);time.sleep(20);V['t2']=ask(l,ci,co,35,timeout=25);V['ten']=ask(l,ci,co,10,timeout=25)
        u=set().union(*V.values());print('  union',len(u),{k:len(v) for k,v in V.items()})
        seen=C.Counter(sum(x in v for v in V.values()) for x in u);print('  times a hotel answered, out of',len(V),sorted(seen.items()))
        # hotels that answered only once or twice: asked alone, three times
        rare=[x for x in u if sum(x in v for v in V.values())<=3][:25]
        a=[ask(rare,ci,co,1,timeout=25) for _ in range(3)] if rare else []
        for x in rare[:25]: print('   ',x,ids[x][0],{k:round(float(v[x]))for k,v in V.items() if v.get(x)},'alone',[round(q[x]) if x in q else None for q in a])
        both=[x for x in u if sum(x in v for v in V.values())>=4]
        for x in both[:12]: print('    =',ids[x][0],{k:round(float(v[x])) for k,v in V.items() if v.get(x)})
        sys.stdout.flush()
print('errors',errs,samples);json.dump({},open('feed.json','w'))
