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
random.seed(4)
def n(nid): return max(len(ck.get(s,{})) for s in ids[nid])
none=sorted(i for i in ids if n(i)==0);few=sorted(i for i in ids if 0<n(i)<20);many=sorted(i for i in ids if n(i)>=40)
print(len(none),len(few),len(many))
G={'none':random.sample(none,175),'few':random.sample(few,140),'many':random.sample(many,140)}
for g,l in G.items():
    print(g)
    for ci,co in(('2027-03-17','2027-03-19'),('2027-06-16','2027-06-18')):
        a=ask(l,ci,co,35);b=ask(l,ci,co,35,timeout=25);b2=ask(l,ci,co,35,timeout=25,maxRatesPerHotel=1)
        c=ask(l,ci,co,5,timeout=25);u=ask(l,ci,co,35,timeout=25,guestNationality='US')
        if g!='many': s=ask(l[:50],ci,co,1,timeout=25);print('   solo extra over batch35 default',len(set(s)-set(a)),'over t25',len(set(s)-set(b)))
        allv=set(a)|set(b)|set(c)|set(u)
        print('   union',len(allv),{k:len(allv-set(v)) for k,v in dict(default=a,t25=b,max1=b2,five=c,us=u).items()})
        print('   max1 differs in price from t25:',sum(abs(b2[x]/b[x]-1)>.03 for x in b2 if x in b),'default vs t25',sum(abs(a[x]/b[x]-1)>.03 for x in a if x in b),'us',sum(abs(u[x]/b[x]-1)>.03 for x in u if x in b),flush=True)
# what LiteAPI says about the silent ones
d=post({"hotelIds":none[:1],"checkin":'2027-03-17',"checkout":'2027-03-19',"currency":"GBP","guestNationality":"GB","occupancies":[{"adults":2}]});print('raw empty:',json.dumps(d)[:400])
def info(i):
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.liteapi.travel/v3.0/data/hotel?'+urllib.parse.urlencode({'hotelId':i}),headers=H),timeout=30) as r: return i,json.load(r).get('data') or {}
        except urllib.error.HTTPError as e:
            if e.code in(429,500,502,503,504): time.sleep(3*(a+1));continue
            return i,{'http':e.code}
        except Exception: time.sleep(2)
    return i,{'http':'failed'}
with ThreadPoolExecutor(3) as ex: I=dict(ex.map(info,none+few))
out={i:{k:v.get(k) for k in('http','name','address','city','country','location','deletedAt','starRating','reviewCount','rating')}|{'ours':ids[i]} for i,v in I.items()}
json.dump(out,open('feed.json','w'));print('info',len(out),C.Counter(str(v['http']) for v in out.values()),'deleted',sum(bool(v['deletedAt']) for v in out.values()))
print('errors',errs,samples)
